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
    collect_entities,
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


ROW_1_MENU_LABELS = [
    "B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE",
    "B-MENU.NM", "B-MENU.PRICE",
    "B-MENU.NM", "I-MENU.NM", "B-MENU.PRICE",
]


def test_real_row_1_words_labels_and_boxes():
    example = convert_ground_truth(ground_truth(1))
    assert example.words == [
        "J.STB", "PROMO", "17500", "Y.B.BAT", "46000", "Y.BASO", "PROM", "27500",
        "TOTAL", "91000", "CASH", "91000",
    ]
    # Default key_mode="o": key words TOTAL and CASH are O, the span is the value only.
    assert example.labels == ROW_1_MENU_LABELS + [
        "O", "B-TOTAL.TOTAL_PRICE",
        "O", "B-TOTAL.CASHPRICE",
    ]
    assert example.is_key == [False] * 8 + [True, False, True, False]
    assert example.line_index == [0, 0, 1, 2, 3, 4, 4, 5, 6, 6, 7, 7]
    assert example.stats.key_words == 2
    # J.STB quad x 131..280, y 672..711 on a 960x1280 image.
    assert example.bboxes[0] == [136, 525, 291, 555]
    assert example.stats.clamped_boxes == 0
    assert example.stats.words == 12 and example.stats.lines == 8


def test_real_row_1_key_modes():
    assert convert_ground_truth(ground_truth(1), key_mode="key").labels == ROW_1_MENU_LABELS + [
        "B-TOTAL.TOTAL_PRICE.KEY", "B-TOTAL.TOTAL_PRICE",
        "B-TOTAL.CASHPRICE.KEY", "B-TOTAL.CASHPRICE",
    ]
    # "merge" is the d51d422 labelling: key words inside the value's span.
    assert convert_ground_truth(ground_truth(1), key_mode="merge").labels == ROW_1_MENU_LABELS + [
        "B-TOTAL.TOTAL_PRICE", "I-TOTAL.TOTAL_PRICE",
        "B-TOTAL.CASHPRICE", "I-TOTAL.CASHPRICE",
    ]


def test_real_row_0_skewed_quad_uses_axis_aligned_hull():
    example = convert_ground_truth(ground_truth(0), key_mode="merge")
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
    merged = convert_ground_truth(ground_truth(row), key_mode="merge")
    assert sum(label.startswith("B-") for label in merged.labels) == merged.stats.lines


@pytest.mark.parametrize("row", sorted(ROWS))
def test_key_modes_agree_on_words_boxes_and_non_key_labels(row):
    base = convert_ground_truth(ground_truth(row), key_mode="o")
    for mode in ("key", "merge"):
        other = convert_ground_truth(ground_truth(row), key_mode=mode)
        assert (other.words, other.bboxes, other.is_key, other.line_index, other.stats) == (
            base.words, base.bboxes, base.is_key, base.line_index, base.stats,
        )
    for label, is_key in zip(base.labels, base.is_key):
        assert (label == "O") == is_key
    keyed = convert_ground_truth(ground_truth(row), key_mode="key")
    for label, is_key in zip(keyed.labels, keyed.is_key):
        assert label.endswith(".KEY") == is_key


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


@pytest.mark.parametrize("key_mode", ["o", "key", "merge"])
@pytest.mark.parametrize("row", sorted(ROWS))
def test_line_level_keeps_words_labels_and_contains_word_boxes(row, key_mode):
    word_level = convert_ground_truth(ground_truth(row), key_mode=key_mode)
    line_level = convert_ground_truth(ground_truth(row), box_level="line", key_mode=key_mode)
    assert line_level.words == word_level.words
    assert line_level.labels == word_level.labels
    assert line_level.stats == word_level.stats
    by_line: dict[int, list[int]] = {}
    for position, line in enumerate(line_level.line_index):
        by_line.setdefault(line, []).append(position)
    for positions in by_line.values():
        boxes = [line_level.bboxes[position] for position in positions]
        assert all(box == boxes[0] for box in boxes)
        lx0, ly0, lx1, ly1 = boxes[0]
        for position in positions:
            x0, y0, x1, y1 = word_level.bboxes[position]
            assert lx0 <= x0 <= x1 <= lx1 and ly0 <= y0 <= y1 <= ly1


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


def test_key_words_between_values_restart_the_value_span():
    gt = synthetic([
        {"category": "total.total_price", "words": [
            word("1", 0, 0, 5, 5), word("TOTAL", 10, 0, 20, 5, is_key=1),
            word("RP", 25, 0, 30, 5, is_key=1), word("2", 35, 0, 40, 5),
        ]},
        {"category": "total.cashprice", "words": [word("CASH", 0, 10, 10, 15, is_key=1)]},
    ])
    assert convert_ground_truth(gt).labels == [
        "B-TOTAL.TOTAL_PRICE", "O", "O", "B-TOTAL.TOTAL_PRICE", "O",
    ]
    assert convert_ground_truth(gt, key_mode="key").labels == [
        "B-TOTAL.TOTAL_PRICE", "B-TOTAL.TOTAL_PRICE.KEY", "I-TOTAL.TOTAL_PRICE.KEY",
        "B-TOTAL.TOTAL_PRICE", "B-TOTAL.CASHPRICE.KEY",
    ]
    assert convert_ground_truth(gt, key_mode="merge").labels == [
        "B-TOTAL.TOTAL_PRICE", "I-TOTAL.TOTAL_PRICE", "I-TOTAL.TOTAL_PRICE",
        "I-TOTAL.TOTAL_PRICE", "B-TOTAL.CASHPRICE",
    ]


def test_line_box_covers_key_words_too():
    gt = synthetic([
        {"category": "total.total_price", "words": [
            word("TOTAL", 0, 0, 20, 20, is_key=1), word("9", 80, 0, 100, 20),
        ]},
    ])
    example = convert_ground_truth(gt, box_level="line")
    assert example.labels == ["O", "B-TOTAL.TOTAL_PRICE"]
    assert example.bboxes == [[0, 0, 1000, 100], [0, 0, 1000, 100]]


def test_collect_entities_per_key_mode():
    gt = synthetic([
        {"category": "menu.nm", "words": [word("A", 0, 0, 5, 5)]},
        {"category": "total.total_price", "words": [word("TOTAL", 0, 10, 5, 15, is_key=1)]},
        {"category": "total.cashprice", "words": [word(" ", 0, 20, 5, 25, is_key=1)]},
    ])
    plain = ["MENU.NM", "TOTAL.CASHPRICE", "TOTAL.TOTAL_PRICE"]
    assert collect_entities([gt]) == plain
    assert collect_entities([gt], key_mode="merge") == plain
    assert collect_entities([gt], key_mode="key") == sorted(plain + ["TOTAL.TOTAL_PRICE.KEY"])
    names = bio_label_names(collect_entities([gt], key_mode="key"))
    labels = convert_ground_truth(gt, key_mode="key").labels
    assert encode_labels(labels, names)


def test_words_entirely_outside_the_image_are_dropped_and_counted():
    gt = synthetic([
        {"category": "menu.nm", "words": [
            word("IN", 10, 10, 20, 20),
            word("RIGHT", 120, 10, 130, 20),
            word("BELOW", 10, 210, 20, 220),
            word("EDGE", 100, 10, 110, 20),
        ]},
        {"category": "menu.price", "words": [word("GONE", -20, 0, -10, 5)]},
    ])
    for box_level in ("word", "line"):
        example = convert_ground_truth(gt, box_level=box_level)
        assert example.words == ["IN"]
        assert example.labels == ["B-MENU.NM"]
        assert example.bboxes == [[100, 50, 200, 100]]
        assert example.stats.dropped_outside_words == 4
        assert example.stats.dropped_empty_lines == 1
        assert example.stats.lines == 1


def test_unknown_key_mode_is_rejected():
    with pytest.raises(ValueError, match="key_mode"):
        convert_ground_truth(ground_truth(1), key_mode="drop")
    with pytest.raises(ValueError, match="key_mode"):
        collect_entities([ground_truth(1)], key_mode="drop")
