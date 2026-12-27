import copy
import json
from pathlib import Path

import pytest

from kie.cord_bio import CordFormatError, bio_label_names, collect_categories
from kie.joint import merge_label_names, remap_tag_ids, validate_layout_record

FIXTURE = Path(__file__).parent / "fixtures" / "cord_v2_test_rows.json"
ROWS = json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]

# ClassLabel names of nielsr/funsd ner_tags, read from the Hub on 2026-12-14.
FUNSD_NAMES = ["O", "B-HEADER", "I-HEADER", "B-QUESTION", "I-QUESTION", "B-ANSWER", "I-ANSWER"]


def cord_names() -> list[str]:
    return bio_label_names(collect_categories(row["ground_truth"] for row in ROWS))


def test_merge_keeps_funsd_ids_and_appends_cord_labels():
    merged = merge_label_names(FUNSD_NAMES, cord_names())
    assert merged[: len(FUNSD_NAMES)] == FUNSD_NAMES
    assert merged[len(FUNSD_NAMES):] == cord_names()[1:]
    assert len(set(merged)) == len(merged)


def test_merge_rejects_non_bio_lists():
    with pytest.raises(ValueError, match="must start with 'O'"):
        merge_label_names(["B-X", "O"])
    with pytest.raises(ValueError, match="not a B-/I- label"):
        merge_label_names(["O", "HEADER"])


def test_remap_tag_ids_between_label_spaces():
    merged = merge_label_names(FUNSD_NAMES, cord_names())
    assert remap_tag_ids([0, 3, 6], FUNSD_NAMES, merged) == [0, 3, 6]
    cord = cord_names()
    begin_menu = cord.index("B-MENU.NM")
    assert remap_tag_ids([begin_menu], cord, merged) == [merged.index("B-MENU.NM")]
    with pytest.raises(IndexError):
        remap_tag_ids([7], FUNSD_NAMES, merged)
    with pytest.raises(KeyError):
        remap_tag_ids([1], FUNSD_NAMES, cord)


@pytest.mark.parametrize(
    "record, message",
    [
        ({"words": ["a"], "bboxes": [], "ner_tags": [0]}, "lengths differ"),
        ({"words": ["a"], "bboxes": [[0, 0, 1001, 5]], "ner_tags": [0]}, "not a 0-1000 box"),
        ({"words": ["a"], "bboxes": [[5, 0, 4, 5]], "ner_tags": [0]}, "not a 0-1000 box"),
        ({"words": ["a"], "bboxes": [[0, 0, 4]], "ner_tags": [0]}, "has 3 values"),
        ({"words": ["a"], "bboxes": [[1000, 100, 1000, 200]], "ner_tags": [0]}, "zero width or height"),
        ({"words": ["a"], "bboxes": [[100, 200, 300, 200]], "ner_tags": [0]}, "zero width or height"),
        ({"words": ["a"], "bboxes": [[0, 0, 4, 5]], "ner_tags": [7]}, "outside 7 labels"),
    ],
)
def test_validate_layout_record(record, message):
    with pytest.raises(ValueError, match=message):
        validate_layout_record(record, num_labels=7)


# --- datasets / transformers integration (skipped when not installed) ---


def _image(width: int, height: int):
    from PIL import Image

    return Image.new("RGB", (width, height), "white")


def _cord_split():
    datasets = pytest.importorskip("datasets")
    features = datasets.Features({"image": datasets.Image(), "ground_truth": datasets.Value("string")})
    return datasets.Dataset.from_dict(
        {
            "image": [_image(row["image_width"], row["image_height"]) for row in ROWS],
            "ground_truth": [json.dumps(row["ground_truth"]) for row in ROWS],
        },
        features=features,
    )


def _funsd_like_split():
    """Same features as nielsr/funsd; values are synthetic."""
    datasets = pytest.importorskip("datasets")
    features = datasets.Features(
        {
            "id": datasets.Value("string"),
            "words": datasets.Sequence(datasets.Value("string")),
            "bboxes": datasets.Sequence(datasets.Sequence(datasets.Value("int64"))),
            "ner_tags": datasets.Sequence(datasets.ClassLabel(names=FUNSD_NAMES)),
            "image": datasets.Image(),
        }
    )
    return datasets.Dataset.from_dict(
        {
            "id": ["0"],
            "words": [["DATE:", "Dec", "10"]],
            "bboxes": [[[135, 406, 194, 423], [555, 84, 582, 98], [588, 85, 608, 99]]],
            "ner_tags": [[3, 5, 6]],
            "image": [_image(754, 1000)],
        },
        features=features,
    )


def test_cord_and_funsd_splits_share_one_schema_and_concatenate():
    datasets = pytest.importorskip("datasets")
    from kie.joint import convert_cord_split, funsd_compatible_features, remap_funsd_split

    merged = merge_label_names(FUNSD_NAMES, cord_names())
    cord = convert_cord_split(_cord_split(), merged)
    funsd = remap_funsd_split(_funsd_like_split(), merged)

    expected = funsd_compatible_features(merged)
    assert cord.features == expected
    assert funsd.features == expected
    joint = datasets.concatenate_datasets([funsd, cord])
    assert joint.num_rows == 1 + len(ROWS)
    assert joint["id"] == ["funsd-0", "cord-test-0", "cord-test-1"]

    names = joint.features["ner_tags"].feature.names
    assert [names[tag] for tag in joint[0]["ner_tags"]] == ["B-QUESTION", "B-ANSWER", "I-ANSWER"]
    cord_row_1 = joint[2]
    assert cord_row_1["words"][:3] == ["J.STB", "PROMO", "17500"]
    assert [names[tag] for tag in cord_row_1["ner_tags"]][:3] == ["B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE"]
    assert cord_row_1["bboxes"][0] == [136, 525, 291, 555]


def test_convert_cord_split_line_level_boxes():
    pytest.importorskip("datasets")
    from kie.joint import convert_cord_split

    merged = merge_label_names(FUNSD_NAMES, cord_names())
    cord = convert_cord_split(_cord_split(), merged, box_level="line")
    assert cord[1]["bboxes"][:2] == [[136, 525, 469, 555], [136, 525, 469, 555]]


def test_convert_cord_split_rejects_image_that_disagrees_with_meta():
    datasets = pytest.importorskip("datasets")
    from kie.joint import convert_cord_split

    row = ROWS[1]
    split = datasets.Dataset.from_dict(
        {"image": [_image(480, 640)], "ground_truth": [json.dumps(row["ground_truth"])]},
        features=datasets.Features({"image": datasets.Image(), "ground_truth": datasets.Value("string")}),
    )
    with pytest.raises(CordFormatError, match="meta.image_size says"):
        convert_cord_split(split, merge_label_names(FUNSD_NAMES, cord_names()))


def _png_bytes(width: int, height: int) -> bytes:
    import io

    buffer = io.BytesIO()
    _image(width, height).save(buffer, format="PNG")
    return buffer.getvalue()


def _undecoded_cord_split(image_feature: str):
    """CORD rows whose image column is not a decoding ``Image()``.

    ``struct``: the layout a parquet file has when read without Hub metadata
    (``{"bytes", "path"}`` dicts). ``no_decode``: ``Image(decode=False)``.
    """
    datasets = pytest.importorskip("datasets")
    struct = {"bytes": datasets.Value("binary"), "path": datasets.Value("string")}
    image = datasets.Image(decode=False) if image_feature == "no_decode" else struct
    return datasets.Dataset.from_dict(
        {
            "image": [
                {"bytes": _png_bytes(row["image_width"], row["image_height"]), "path": None} for row in ROWS
            ],
            "ground_truth": [json.dumps(row["ground_truth"]) for row in ROWS],
        },
        features=datasets.Features({"image": image, "ground_truth": datasets.Value("string")}),
    )


@pytest.mark.parametrize("image_feature", ["struct", "no_decode"])
def test_convert_cord_split_decodes_raw_image_column(image_feature):
    pytest.importorskip("datasets")
    from kie.joint import convert_cord_split, funsd_compatible_features

    merged = merge_label_names(FUNSD_NAMES, cord_names())
    cord = convert_cord_split(_undecoded_cord_split(image_feature), merged)
    assert cord.features == funsd_compatible_features(merged)
    assert cord["id"] == ["cord-test-0", "cord-test-1"]
    assert [image.size for image in cord["image"]] == [
        (row["image_width"], row["image_height"]) for row in ROWS
    ]


def test_convert_cord_split_size_check_works_on_raw_image_column():
    datasets = pytest.importorskip("datasets")
    from kie.joint import convert_cord_split

    row = ROWS[1]
    struct = {"bytes": datasets.Value("binary"), "path": datasets.Value("string")}
    split = datasets.Dataset.from_dict(
        {"image": [{"bytes": _png_bytes(480, 640), "path": None}], "ground_truth": [json.dumps(row["ground_truth"])]},
        features=datasets.Features({"image": struct, "ground_truth": datasets.Value("string")}),
    )
    with pytest.raises(CordFormatError, match="meta.image_size says"):
        convert_cord_split(split, merge_label_names(FUNSD_NAMES, cord_names()))


def test_row_converter_names_undecoded_image_instead_of_attribute_error():
    from kie.joint import _cord_row_to_funsd

    example = {"image": {"bytes": b"", "path": None}, "ground_truth": json.dumps(ROWS[0]["ground_truth"])}
    with pytest.raises(CordFormatError, match="not a decoded PIL image"):
        _cord_row_to_funsd(example, cord_names(), True, "word", "o")


def test_convert_cord_split_errors_name_the_row_and_the_key_mode():
    datasets = pytest.importorskip("datasets")
    from kie.joint import convert_cord_split, cord_label_names_from_split

    gts = [json.dumps(row["ground_truth"]) for row in ROWS]
    split = datasets.Dataset.from_dict({"ground_truth": gts})
    names_o = cord_label_names_from_split(split, key_mode="o")
    with pytest.raises(KeyError, match=r"row 0: labels not in label set.*key_mode='key'"):
        convert_cord_split(split, names_o, key_mode="key")
    broken = datasets.Dataset.from_dict({"ground_truth": [gts[0], "{not json"]})
    with pytest.raises(CordFormatError, match="row 1: ground_truth is not valid JSON"):
        convert_cord_split(broken, names_o)


def _toy_layoutlmv3_processor():
    """LayoutLMv3 processor with a byte-level, character-per-token vocabulary.

    The real microsoft/layoutlmv3-base tokenizer is not downloaded in tests;
    this checks word -> token alignment of labels and boxes, not vocabulary.
    """
    pytest.importorskip("transformers")
    from tokenizers import pre_tokenizers
    from transformers import LayoutLMv3ImageProcessor, LayoutLMv3Processor, LayoutLMv3TokenizerFast

    specials = ["<s>", "<pad>", "</s>", "<unk>", "<mask>"]
    vocab = {token: index for index, token in enumerate(specials + sorted(pre_tokenizers.ByteLevel.alphabet()))}
    tokenizer = LayoutLMv3TokenizerFast(vocab=vocab, merges=[])
    return LayoutLMv3Processor(image_processor=LayoutLMv3ImageProcessor(apply_ocr=False), tokenizer=tokenizer)


@pytest.mark.parametrize("box_level", ["word", "line"])
def test_joint_rows_go_through_one_layoutlmv3_processor(box_level):
    datasets = pytest.importorskip("datasets")
    from kie.joint import convert_cord_split, remap_funsd_split

    processor = _toy_layoutlmv3_processor()
    merged = merge_label_names(FUNSD_NAMES, cord_names())
    joint = datasets.concatenate_datasets(
        [
            remap_funsd_split(_funsd_like_split(), merged),
            convert_cord_split(_cord_split(), merged, box_level=box_level),
        ]
    )
    batch = joint[:]
    encoding = processor(
        batch["image"],
        batch["words"],
        boxes=batch["bboxes"],
        word_labels=batch["ner_tags"],
        truncation=True,
        padding="max_length",
        max_length=512,
    )
    for index in range(joint.num_rows):
        word_ids = encoding.word_ids(index)
        labels = encoding["labels"][index]
        boxes = encoding["bbox"][index]
        first_subword_labels = [
            label for position, (label, word_id) in enumerate(zip(labels, word_ids))
            if word_id is not None and (position == 0 or word_ids[position - 1] != word_id)
        ]
        assert first_subword_labels == batch["ner_tags"][index]
        assert all(label == -100 for label, word_id in zip(labels, word_ids) if word_id is None)
        for box, word_id in zip(boxes, word_ids):
            if word_id is not None:
                assert box == batch["bboxes"][index][word_id]
    assert len(encoding["pixel_values"]) == joint.num_rows


def test_cord_label_list_comes_from_train_only_and_names_test_only_entities():
    """VDI-07: the label list must not depend on the test split."""
    from kie.joint import cord_training_label_names

    train_rows, test_rows = [ROWS[1]["ground_truth"]], [ROWS[0]["ground_truth"]]
    names, unseen = cord_training_label_names(train_rows, {"validation": train_rows, "test": train_rows})
    assert names == bio_label_names(collect_categories(train_rows)) and unseen == {}

    with pytest.raises(SystemExit, match=r"test: MENU\.CNT, .*--allow-eval-only-labels") as stop:
        cord_training_label_names(train_rows, {"validation": train_rows, "test": test_rows})
    assert "validation" not in str(stop.value)

    names, unseen = cord_training_label_names(train_rows, {"test": test_rows}, allow_eval_only=True)
    train_names = bio_label_names(collect_categories(train_rows))
    assert names[: len(train_names)] == train_names  # training ids unchanged by the test set
    only_test = set(collect_categories(test_rows)) - set(collect_categories(train_rows))
    assert unseen["test"] == sorted(c.upper() for c in only_test)
    assert set(names) == set(bio_label_names(collect_categories(train_rows + test_rows)))


def test_cord_label_list_key_mode_key_counts_key_entities():
    from kie.cord_bio import collect_entities
    from kie.joint import cord_training_label_names

    rows = [ROWS[1]["ground_truth"]]
    names, unseen = cord_training_label_names(rows, {"test": rows}, key_mode="key")
    assert names == bio_label_names(collect_entities(rows, key_mode="key")) and unseen == {}
