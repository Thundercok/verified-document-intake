"""Audit: CORD conversion keeps splits apart and line vs word boxes differ only in boxes."""

import copy
import json
from pathlib import Path

import pytest

from kie import cord_bio as C

FIXTURE = Path(__file__).parent / "fixtures" / "cord_v2_test_rows.json"
ROWS = [row["ground_truth"] for row in json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]]
NAMES = C.bio_label_names(C.collect_entities(ROWS))


@pytest.mark.parametrize("key_mode", C.KEY_MODES)
def test_line_and_word_boxes_change_only_the_boxes(key_mode):
    """A word-box vs line-box comparison is only about boxes if words and labels are identical."""
    for gt in ROWS:
        w = C.convert_ground_truth(gt, box_level="word", key_mode=key_mode)
        l = C.convert_ground_truth(gt, box_level="line", key_mode=key_mode)
        assert (w.words, w.labels, w.is_key, w.line_index) == (l.words, l.labels, l.is_key, l.line_index)
        # every word of a line shares one box under box_level='line'
        for i in set(l.line_index):
            assert len({tuple(b) for b, j in zip(l.bboxes, l.line_index) if j == i}) == 1


def test_record_ids_are_unique_and_carry_the_split():
    ids = [C.to_funsd_record(gt, NAMES)["id"] for gt in ROWS]
    assert len(set(ids)) == len(ids)
    assert all(i.startswith("cord-test-") for i in ids)


def test_record_without_split_or_image_id_cannot_share_an_id():
    """'cord-unknown-None' for every such record would merge documents in word_predictions (finding VDI-04)."""
    a, b = copy.deepcopy(ROWS[0]), copy.deepcopy(ROWS[1])
    for gt in (a, b):
        gt["meta"].pop("split")
        gt["meta"].pop("image_id")
    try:
        ia = C.to_funsd_record(a, NAMES)["id"]
        ib = C.to_funsd_record(b, NAMES)["id"]
    except C.CordFormatError:
        return  # refusing is fine
    assert ia != ib, f"two different receipts both got id {ia!r}"


def test_same_receipt_in_train_and_test_is_detected():
    """CORD splits are taken as given; a duplicate across splits must be caught before training (VDI-04)."""
    fingerprint = getattr(C, "document_fingerprint", None)
    check = getattr(C, "check_disjoint_splits", None)
    assert fingerprint and check, "no split-disjointness check in kie.cord_bio"
    moved = copy.deepcopy(ROWS[0])
    moved["meta"]["split"], moved["meta"]["image_id"] = "train", 412
    assert fingerprint(moved) == fingerprint(ROWS[0])  # meta does not hide a duplicate
    assert fingerprint(ROWS[0]) != fingerprint(ROWS[1])
    assert check({"train": [ROWS[1]], "test": [ROWS[0]]}) == {"train": 1, "test": 1}
    with pytest.raises(C.CordFormatError, match="in both train and test"):
        check({"train": [moved], "test": [ROWS[0]]})
