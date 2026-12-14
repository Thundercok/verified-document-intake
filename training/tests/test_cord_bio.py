import copy
import json
from pathlib import Path

import pytest

from kie.cord_bio import (
    BBOX_SCALE,
    CordFormatError,
    ImageSize,
    bio_label_names,
    collect_categories,
    convert_ground_truth,
    encode_labels,
    normalize_bbox,
    parse_ground_truth,
    quad_to_pixel_bbox,
    to_funsd_record,
)

FIXTURE = Path(__file__).parent / "fixtures" / "cord_v2_test_rows.json"
ROWS = {row["row"]: row for row in json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]}


def ground_truth(row: int) -> dict:
    return copy.deepcopy(ROWS[row]["ground_truth"])


def synthetic(lines: list[dict], width: int = 100, height: int = 200) -> dict:
    return {
        "meta": {"split": "train", "image_id": 7, "image_size": {"width": width, "height": height}},
        "valid_line": lines,
    }


def word(text: str, x0: float, y0: float, x1: float, y1: float, is_key: int = 0) -> dict:
    return {
        "text": text,
        "is_key": is_key,
        "quad": {"x1": x0, "y1": y0, "x2": x1, "y2": y0, "x3": x1, "y3": y1, "x4": x0, "y4": y1},
    }


def test_real_row_1_words_labels_and_boxes():
    example = convert_ground_truth(ground_truth(1))
    assert example.words == [
        "J.STB", "PROMO", "17500", "Y.B.BAT", "46000", "Y.BASO", "PROM", "27500",
        "TOTAL", "91000", "CASH", "91000",
    ]
    assert example.labels == [
        "B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE",
        "B-MENU.NM", "B-MENU.PRICE",
        "B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE",
        "B-TOTAL.TOTAL_PRICE", "I-TOTAL.TOTAL_PRICE",
        "B-TOTAL.CASHPRICE", "I-TOTAL.CASHPRICE",
    ]
    # J.STB quad x 131..280, y 672..711 on a 960x1280 image.
    assert example.bboxes[0] == [136, 525, 291, 555]
    assert example.stats.clamped_boxes == 0
    assert example.stats.words == 12 and example.stats.lines == 8


def test_real_row_0_skewed_quad_uses_axis_aligned_hull():
    example = convert_ground_truth(ground_truth(0))
    assert len(example.words) == len(example.bboxes) == len(example.labels) == 24
    disc = example.words.index("DISC")
    # DISC quad xs 188,223,225,190 ys 460,457,477,480 on 432x648.
    assert example.bboxes[disc] == [435, 705, 520, 740]
    start = example.words.index("TOTAL")
    assert example.labels[start:start + 4] == [
        "B-SUB_TOTAL.DISCOUNT_PRICE",
        "I-SUB_TOTAL.DISCOUNT_PRICE",
        "I-SUB_TOTAL.DISCOUNT_PRICE",
        "I-SUB_TOTAL.DISCOUNT_PRICE",
    ]


@pytest.mark.parametrize("row", sorted(ROWS))
def test_real_rows_boxes_are_valid_layoutlmv3_boxes(row):
    example = convert_ground_truth(ground_truth(row))
    for x0, y0, x1, y1 in example.bboxes:
        assert 0 <= x0 <= x1 <= BBOX_SCALE
        assert 0 <= y0 <= y1 <= BBOX_SCALE
    assert sum(label.startswith("B-") for label in example.labels) == example.stats.lines


@pytest.mark.parametrize("row", sorted(ROWS))
def test_fixture_image_size_matches_meta(row):
    meta_size = ground_truth(row)["meta"]["image_size"]
    assert (meta_size["width"], meta_size["height"]) == (
        ROWS[row]["image_width"], ROWS[row]["image_height"],
    )


def test_json_string_and_dict_inputs_agree():
    as_dict = convert_ground_truth(ground_truth(1))
    as_string = convert_ground_truth(json.dumps(ground_truth(1)))
    assert as_dict == as_string


def test_adjacent_lines_with_same_category_start_new_spans():
    example = convert_ground_truth(synthetic([
        {"category": "menu.nm", "words": [word("A", 0, 0, 10, 10), word("B", 10, 0, 20, 10)]},
        {"category": "menu.nm", "words": [word("C", 0, 20, 10, 30)]},
    ]))
    assert example.labels == ["B-MENU.NM", "I-MENU.NM", "B-MENU.NM"]


def test_empty_words_are_dropped_before_assigning_begin():
    example = convert_ground_truth(synthetic([
        {"category": "total.total_price", "words": [word("  ", 0, 0, 5, 5), word("TOTAL", 5, 0, 30, 10)]},
        {"category": "menu.nm", "words": [word("", 0, 20, 5, 30)]},
        {"category": "menu.cnt", "words": []},
    ]))
    assert example.words == ["TOTAL"]
    assert example.labels == ["B-TOTAL.TOTAL_PRICE"]
    assert example.stats.dropped_empty_words == 2
    assert example.stats.dropped_empty_lines == 2
    assert example.stats.lines == 1


def test_out_of_image_quads_are_clamped_and_counted():
    size = ImageSize(width=100, height=200)
    box, clamped = quad_to_pixel_bbox((-19, 173, 432, 188, 451, 687, 1, 699), size)
    assert clamped
    assert box == (0.0, 173.0, 100, 200)
    example = convert_ground_truth(synthetic([
        {"category": "menu.nm", "words": [word("X", -5, 190, 120, 250)]},
    ]))
    assert example.bboxes == [[0, 950, 1000, 1000]]
    assert example.stats.clamped_boxes == 1


def test_normalize_bbox_floors_and_rejects_boxes_outside_image():
    size = ImageSize(width=3, height=3)
    assert normalize_bbox((1, 1, 2, 3), size) == [333, 333, 666, 1000]
    with pytest.raises(ValueError):
        normalize_bbox((2, 0, 1, 1), size)
    with pytest.raises(ValueError):
        normalize_bbox((0, 0, 4, 1), size)


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda gt: gt.pop("meta"), "meta must be an object"),
        (lambda gt: gt["meta"]["image_size"].update(width=0), "positive integers"),
        (lambda gt: gt["meta"]["image_size"].update(height=True), "positive integers"),
        (lambda gt: gt.update(valid_line={}), "valid_line must be a list"),
        (lambda gt: gt["valid_line"][2].update(category=" "), r"valid_line\[2\]\.category"),
        (lambda gt: gt["valid_line"][0]["words"][1]["quad"].pop("y3"), r"valid_line\[0\]\.words\[1\]\.quad\.y3"),
        (lambda gt: gt["valid_line"][0]["words"][0]["quad"].update(x1=float("nan")), r"quad\.x1 must be a finite"),
        (lambda gt: gt["valid_line"][1]["words"][0].update(text=None), r"valid_line\[1\]\.words\[0\]\.text"),
        (lambda gt: gt["valid_line"][1]["words"][0].update(is_key=2), "is_key must be 0 or 1"),
    ],
)
def test_malformed_records_raise_with_location(mutate, message):
    record = ground_truth(1)
    mutate(record)
    with pytest.raises(CordFormatError, match=message):
        parse_ground_truth(record)


def test_invalid_json_string_raises():
    with pytest.raises(CordFormatError, match="not valid JSON"):
        parse_ground_truth("{not json")


def test_label_names_are_deterministic_and_cover_fixture_categories():
    categories = collect_categories([ground_truth(1), json.dumps(ground_truth(0))])
    assert categories == sorted(categories)
    assert "menu.nm" in categories and "sub_total.discount_price" in categories
    names = bio_label_names(reversed(categories))
    assert names[0] == "O"
    assert names == bio_label_names(categories)
    assert len(names) == 1 + 2 * len(categories)


def test_encode_labels_rejects_unknown_labels_instead_of_mapping_to_o():
    names = bio_label_names(["menu.nm"])
    assert encode_labels(["B-MENU.NM", "I-MENU.NM", "O"], names) == [1, 2, 0]
    with pytest.raises(KeyError, match="B-MENU.PRICE"):
        encode_labels(["B-MENU.PRICE"], names)


def test_to_funsd_record_has_funsd_columns():
    names = bio_label_names(collect_categories([ground_truth(1)]))
    record = to_funsd_record(ground_truth(1), names)
    assert set(record) == {"id", "words", "bboxes", "ner_tags"}
    assert record["id"] == "cord-test-1"
    assert [names[tag] for tag in record["ner_tags"]][:3] == ["B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE"]


def test_line_level_boxes_on_real_row_1():
    example = convert_ground_truth(ground_truth(1), box_level="line")
    # J.STB 131..280 x 672..711 and PROMO 312..451 x 672..709 -> 131..451 x 672..711 on 960x1280.
    assert example.bboxes[0] == example.bboxes[1] == [136, 525, 469, 555]
    # Single-word line: same box as word level (17500, 685..824 x 675..712).
    assert example.bboxes[2] == convert_ground_truth(ground_truth(1)).bboxes[2] == [713, 527, 858, 556]


def test_line_level_boxes_on_real_row_0_skewed_line():
    example = convert_ground_truth(ground_truth(0), box_level="line")
    start = example.words.index("TOTAL")
    # TOTAL, DISC, $, -60.000 -> 146..354 x 457..481 on 432x648.
    assert example.bboxes[start:start + 4] == [[337, 705, 819, 742]] * 4


@pytest.mark.parametrize("row", sorted(ROWS))
def test_line_level_keeps_words_labels_and_contains_word_boxes(row):
    word_level = convert_ground_truth(ground_truth(row))
    line_level = convert_ground_truth(ground_truth(row), box_level="line")
    assert line_level.words == word_level.words
    assert line_level.labels == word_level.labels
    assert line_level.stats == word_level.stats
    span_start = 0
    for index, label in enumerate(line_level.labels + ["B-END"]):
        if index > 0 and label.startswith("B-"):
            span = line_level.bboxes[span_start:index]
            assert all(box == span[0] for box in span)
            lx0, ly0, lx1, ly1 = span[0]
            for x0, y0, x1, y1 in word_level.bboxes[span_start:index]:
                assert lx0 <= x0 <= x1 <= lx1 and ly0 <= y0 <= y1 <= ly1
            span_start = index


def test_line_level_uses_clamped_word_boxes():
    example = convert_ground_truth(
        synthetic([
            {"category": "menu.nm", "words": [word("A", -5, 10, 20, 20), word("B", 30, 10, 140, 20)]},
        ]),
        box_level="line",
    )
    assert example.bboxes == [[0, 50, 1000, 100], [0, 50, 1000, 100]]
    assert example.stats.clamped_boxes == 2


def test_unknown_box_level_is_rejected():
    with pytest.raises(ValueError, match="box_level"):
        convert_ground_truth(ground_truth(1), box_level="segment")
