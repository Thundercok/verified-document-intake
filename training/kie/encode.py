"""LayoutLMv3 encoding that splits long documents into overlapping windows.

``processor(..., truncation=True)`` alone keeps the first ``max_length`` tokens
and silently drops the rest: on ``nielsr/funsd`` that cuts train id 3 and
test ids 44, 45, 47 and 49. Here every document becomes one or more windows
(``return_overflowing_tokens`` with ``stride`` tokens of overlap), and each word
is labelled exactly once: on its first sub-token, in the first window that
contains that sub-token. Every other position is ``-100``, so a token
classification loss or a word-level metric counts each word once, no matter
how many windows overlap it.
"""

from __future__ import annotations

from typing import Any, Sequence

IGNORE_INDEX = -100
NO_WORD = -1


def window_labels(
    word_ids_per_window: Sequence[Sequence[int | None]],
    word_labels: Sequence[int] | None,
    num_words: int,
) -> tuple[list[list[int]], list[list[int]]]:
    """Labels and word ids for the windows of one document.

    Returns ``(labels, labelled_word_ids)``, one list per window. In
    ``labelled_word_ids`` a position holds the word index it is labelled for,
    or ``NO_WORD``; use it to map predictions back to words. Raises if a word
    gets no first sub-token in any window, so nothing is lost silently.
    """
    owned: set[int] = set()
    labels: list[list[int]] = []
    labelled: list[list[int]] = []
    for word_ids in word_ids_per_window:
        window_label: list[int] = []
        window_word: list[int] = []
        previous: int | None = None
        for word_id in word_ids:
            first_sub_token = word_id is not None and word_id != previous
            previous = word_id
            if first_sub_token and word_id not in owned:
                owned.add(word_id)
                window_word.append(word_id)
                window_label.append(word_labels[word_id] if word_labels is not None else IGNORE_INDEX)
            else:
                window_word.append(NO_WORD)
                window_label.append(IGNORE_INDEX)
        labels.append(window_label)
        labelled.append(window_word)
    missing = num_words - len(owned)
    if missing:
        raise ValueError(f"{missing} of {num_words} words got no first sub-token in any window")
    return labels, labelled


def encode_documents(
    processor: Any,
    images: Sequence[Any],
    words: Sequence[Sequence[str]],
    boxes: Sequence[Sequence[Sequence[int]]],
    word_labels: Sequence[Sequence[int]] | None = None,
    *,
    max_length: int = 512,
    stride: int = 128,
    padding: bool | str = "max_length",
) -> dict[str, list[Any]]:
    """Batch of documents -> flat list of windows.

    ``processor`` is a ``LayoutLMv3Processor`` with ``apply_ocr=False`` and a
    fast tokenizer. The result has ``input_ids``, ``attention_mask``, ``bbox``,
    ``pixel_values``, ``labels`` (all ``-100`` when ``word_labels`` is None),
    ``word_index`` (see ``window_labels``) and ``document_index`` (position of
    the source document in this batch).
    """
    if not 0 <= stride < max_length:
        raise ValueError(f"stride must be in [0, max_length), got {stride}")
    # The tokenizer counts the window without its special tokens (<s>, </s>) and panics, not
    # raises, when the stride does not fit in what is left.
    special = processor.tokenizer.num_special_tokens_to_add()
    if stride >= max_length - special:
        raise ValueError(
            f"stride {stride} leaves no new tokens per window: max_length {max_length} minus "
            f"{special} special tokens is {max_length - special}; use a stride below that"
        )
    encoding = processor(
        list(images),
        [list(w) for w in words],
        boxes=[list(b) for b in boxes],
        truncation=True,
        max_length=max_length,
        stride=stride,
        return_overflowing_tokens=True,
        padding=padding,
    )
    mapping = list(encoding["overflow_to_sample_mapping"])
    out: dict[str, list[Any]] = {
        "input_ids": list(encoding["input_ids"]),
        "attention_mask": list(encoding["attention_mask"]),
        "bbox": list(encoding["bbox"]),
        "pixel_values": list(encoding["pixel_values"]),
        "labels": [None] * len(mapping),
        "word_index": [None] * len(mapping),
        "document_index": mapping,
    }
    for document in range(len(words)):
        windows = [index for index, source in enumerate(mapping) if source == document]
        labels, labelled = window_labels(
            [encoding.word_ids(index) for index in windows],
            word_labels[document] if word_labels is not None else None,
            len(words[document]),
        )
        for index, window_label, window_word in zip(windows, labels, labelled):
            out["labels"][index] = window_label
            out["word_index"][index] = window_word
    return out


def make_window_mapper(processor: Any, *, max_length: int = 512, stride: int = 128):
    """Function for ``Dataset.map(..., batched=True, remove_columns=...)``.

    Input rows need ``image``, ``words``, ``bboxes`` and ``ner_tags`` (the
    schema of ``kie.joint``); each output row is one window.
    """

    def mapper(batch: dict[str, list[Any]]) -> dict[str, list[Any]]:
        images = [image.convert("RGB") for image in batch["image"]]
        encoded = encode_documents(
            processor, images, batch["words"], batch["bboxes"], batch["ner_tags"],
            max_length=max_length, stride=stride,
        )
        source_ids = batch.get("id")
        if source_ids is not None:
            encoded["id"] = [source_ids[index] for index in encoded["document_index"]]
        del encoded["document_index"]
        return encoded

    return mapper
