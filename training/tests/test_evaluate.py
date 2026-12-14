import pytest

from kie.encode import NO_WORD
from kie.evaluate import bio_spans, entity_scores, word_predictions


def test_bio_spans_follow_conlleval_rules():
    tags = ["B-A", "I-A", "O", "I-A", "I-B", "B-B", "I-B", "B-A"]
    assert bio_spans(tags) == {("A", 0, 1), ("A", 3, 3), ("B", 4, 4), ("B", 5, 6), ("A", 7, 7)}


def test_bio_spans_keep_dotted_cord_types():
    assert bio_spans(["B-MENU.NM", "I-MENU.NM", "B-SUB_TOTAL.TAX_PRICE"]) == {
        ("MENU.NM", 0, 1), ("SUB_TOTAL.TAX_PRICE", 2, 2),
    }


@pytest.mark.parametrize("bad", ["X-A", "B-", "O-A", "B"])
def test_bio_spans_reject_non_bio_tags(bad):
    with pytest.raises(ValueError, match="not a BIO tag"):
        bio_spans([bad])


def test_entity_scores_exact_span_match():
    gold = {"d1": ["B-A", "I-A", "O", "B-B"], "d2": ["B-A", "O"]}
    pred = {"d1": ["B-A", "O", "O", "B-B"], "d2": ["B-A", "B-B"]}
    scores = entity_scores(gold, pred)
    # gold: A(0-1), B(3), A(0) -> 3; predicted: A(0), B(3), A(0), B(1) -> 4; correct: B(3), d2 A(0) -> 2
    assert scores["overall"]["gold"] == 3
    assert scores["overall"]["predicted"] == 4
    assert scores["overall"]["correct"] == 2
    assert scores["overall"]["precision"] == pytest.approx(0.5)
    assert scores["overall"]["recall"] == pytest.approx(2 / 3)
    assert scores["overall"]["f1"] == pytest.approx(2 * 0.5 * (2 / 3) / (0.5 + 2 / 3))
    assert scores["A"]["correct"] == 1 and scores["B"]["predicted"] == 2


def test_entity_scores_reject_length_or_document_mismatch():
    with pytest.raises(ValueError, match="different documents"):
        entity_scores({"a": ["O"]}, {"b": ["O"]})
    with pytest.raises(ValueError, match="gold tags"):
        entity_scores({"a": ["O"]}, {"a": ["O", "O"]})


def test_word_predictions_merge_windows_once_per_word():
    ids = ["d1", "d1", "d2"]
    word_index = [[NO_WORD, 0, NO_WORD, 1, NO_WORD], [NO_WORD, NO_WORD, 2, NO_WORD], [NO_WORD, 0, NO_WORD]]
    predictions = [[9, 3, 9, 4, 9], [9, 9, 5, 9], [9, 6, 9]]
    assert word_predictions(ids, word_index, predictions, {"d1": 3, "d2": 1}) == {"d1": [3, 4, 5], "d2": [6]}


def test_word_predictions_raise_on_duplicates_and_gaps():
    with pytest.raises(ValueError, match="predicted twice"):
        word_predictions(["d"], [[0, 0]], [[1, 1]], {"d": 1})
    with pytest.raises(ValueError, match="1 of 2 words"):
        word_predictions(["d"], [[0, NO_WORD]], [[1, 1]], {"d": 2})
    with pytest.raises(KeyError):
        word_predictions(["x"], [[0]], [[1]], {"d": 1})
