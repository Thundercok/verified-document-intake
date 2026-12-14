"""Word-level predictions from LayoutLMv3 windows, and entity-level F1.

``kie.encode`` labels each word once, on its first sub-token in the first
window that holds it, and records the word in ``word_index``. Reading the
prediction at exactly those positions gives one prediction per word, however
many windows a document was split into.

Entity scoring follows conlleval / ``seqeval`` default mode: a span starts at
``B-X``, or at ``I-X`` when the previous tag is ``O`` or of another type, and
ends before the next tag that does not continue it. A predicted span counts
only if type, start and end all match a gold span. Standard library only.
"""

from __future__ import annotations

from collections import Counter
from typing import Mapping, Sequence

from .encode import NO_WORD

Span = tuple[str, int, int]  # (entity type, first word, last word)


def word_predictions(
    ids: Sequence[str],
    word_index: Sequence[Sequence[int]],
    predictions: Sequence[Sequence[int]],
    num_words: Mapping[str, int],
) -> dict[str, list[int]]:
    """Windows -> ``{document id: one predicted label id per word}``.

    ``ids``, ``word_index`` and ``predictions`` are per window (as produced by
    ``kie.encode.make_window_mapper`` plus an argmax over the logits);
    ``num_words`` gives each document's word count. Raises if a word is
    predicted twice or never, or a document has no windows.
    """
    collected: dict[str, dict[int, int]] = {doc: {} for doc in num_words}
    for doc, window_words, window_predictions in zip(ids, word_index, predictions, strict=True):
        if doc not in collected:
            raise KeyError(f"window of unknown document {doc!r}")
        if len(window_words) != len(window_predictions):
            raise ValueError(f"{doc}: word_index and predictions differ in length")
        for word, prediction in zip(window_words, window_predictions):
            if word == NO_WORD:
                continue
            if word in collected[doc]:
                raise ValueError(f"{doc}: word {word} predicted twice")
            collected[doc][word] = int(prediction)
    result: dict[str, list[int]] = {}
    for doc, count in num_words.items():
        got = collected[doc]
        if sorted(got) != list(range(count)):
            missing = count - len(got)
            raise ValueError(f"{doc}: {missing} of {count} words have no prediction")
        result[doc] = [got[word] for word in range(count)]
    return result


def bio_spans(tags: Sequence[str]) -> set[Span]:
    """Entity spans of one BIO sequence (conlleval rules, see module doc)."""
    spans: set[Span] = set()
    current: str | None = None
    start = 0
    for position, tag in enumerate(list(tags) + ["O"]):
        prefix, _, entity = tag.partition("-")
        if prefix not in ("B", "I", "O") or (prefix != "O" and not entity) or (prefix == "O" and entity):
            raise ValueError(f"not a BIO tag: {tag!r}")
        continues = prefix == "I" and entity == current
        if current is not None and not continues:
            spans.add((current, start, position - 1))
            current = None
        if prefix in ("B", "I") and not continues:
            current, start = entity, position
    return spans


def entity_scores(
    gold: Mapping[str, Sequence[str]],
    predicted: Mapping[str, Sequence[str]],
) -> dict[str, dict[str, float]]:
    """Micro precision / recall / F1 over all documents, overall and per type.

    Both mappings go from document id to one BIO tag string per word.
    Returns ``{"overall": {...}, "<TYPE>": {...}}`` with ``precision``,
    ``recall``, ``f1``, ``gold``, ``predicted`` and ``correct`` counts.
    """
    if set(gold) != set(predicted):
        raise ValueError("gold and predicted cover different documents")
    gold_count: Counter[str] = Counter()
    predicted_count: Counter[str] = Counter()
    correct_count: Counter[str] = Counter()
    for doc, gold_tags in gold.items():
        predicted_tags = predicted[doc]
        if len(gold_tags) != len(predicted_tags):
            raise ValueError(f"{doc}: {len(gold_tags)} gold tags, {len(predicted_tags)} predicted")
        gold_spans = bio_spans(gold_tags)
        predicted_spans = bio_spans(predicted_tags)
        for spans, counter in ((gold_spans, gold_count), (predicted_spans, predicted_count),
                               (gold_spans & predicted_spans, correct_count)):
            for entity, _, _ in spans:
                counter[entity] += 1
                counter["overall"] += 1

    def score(key: str) -> dict[str, float]:
        g, p, c = gold_count[key], predicted_count[key], correct_count[key]
        precision = c / p if p else 0.0
        recall = c / g if g else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {"precision": precision, "recall": recall, "f1": f1,
                "gold": g, "predicted": p, "correct": c}

    keys = sorted((set(gold_count) | set(predicted_count)) - {"overall"})
    return {"overall": score("overall"), **{key: score(key) for key in keys}}
