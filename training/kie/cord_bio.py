"""Convert CORD v2 ``valid_line`` annotations to word-level BIO tags.

The output has the same shape as ``nielsr/funsd`` rows (``words``,
``bboxes`` normalised to 0-1000 as ``[x0, y0, x1, y1]``, ``ner_tags``), so
CORD and FUNSD can feed one ``LayoutLMv3Processor(apply_ocr=False)``.

Schema checked against ``naver-clova-ix/cord-v2`` (test rows 0 and 1) and
``nielsr/funsd`` on 2026-12-14:

* CORD ``ground_truth`` is a JSON string with ``meta.image_size`` (pixels)
  and ``valid_line``: a list of lines, each with ``category`` and ``words``;
  each word has ``text``, ``is_key`` and a ``quad`` with keys x1..x4, y1..y4.
* FUNSD ``bboxes`` are already normalised to 0-1000 (row 0 of the test split
  has x = 839 on a 754-pixel-wide image).

This module only uses the standard library so it can be tested without the
training stack.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Iterable, Literal, Mapping, Sequence

BBOX_SCALE = 1000
OUTSIDE_LABEL = "O"
QUAD_KEYS = ("x1", "y1", "x2", "y2", "x3", "y3", "x4", "y4")
BOX_LEVELS = ("word", "line")
BoxLevel = Literal["word", "line"]
KEY_SUFFIX = ".KEY"
KEY_MODES = ("o", "key", "merge")
KeyMode = Literal["o", "key", "merge"]


class CordFormatError(ValueError):
    """A CORD ground-truth record does not have the expected structure."""


@dataclass(frozen=True)
class ImageSize:
    width: int
    height: int


@dataclass(frozen=True)
class CordWord:
    text: str
    quad: tuple[float, float, float, float, float, float, float, float]
    is_key: bool


@dataclass(frozen=True)
class CordLine:
    category: str
    words: tuple[CordWord, ...]


@dataclass(frozen=True)
class CordDocument:
    image_size: ImageSize
    lines: tuple[CordLine, ...]
    image_id: int | None
    split: str | None


@dataclass(frozen=True)
class ConversionStats:
    lines: int
    words: int
    dropped_empty_words: int
    dropped_empty_lines: int
    clamped_boxes: int
    dropped_outside_words: int = 0
    key_words: int = 0


@dataclass(frozen=True)
class BioExample:
    """One document as parallel word / box / BIO-label / is_key / line-index lists.

    ``is_key`` and ``line_index`` keep what the label scheme may hide, so a
    different ``key_mode`` can be derived later without re-reading CORD.
    """

    words: list[str]
    bboxes: list[list[int]]
    labels: list[str]
    stats: ConversionStats
    is_key: list[bool]
    line_index: list[int]


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _load(ground_truth: str | Mapping[str, Any]) -> Mapping[str, Any]:
    if isinstance(ground_truth, str):
        try:
            parsed = json.loads(ground_truth)
        except json.JSONDecodeError as error:
            raise CordFormatError(f"ground_truth is not valid JSON: {error}") from error
    else:
        parsed = ground_truth
    if not isinstance(parsed, Mapping):
        raise CordFormatError("ground_truth must be a JSON object")
    return parsed


def _parse_word(raw: Any, where: str) -> CordWord:
    if not isinstance(raw, Mapping):
        raise CordFormatError(f"{where} must be an object")
    text = raw.get("text")
    if not isinstance(text, str):
        raise CordFormatError(f"{where}.text must be a string")
    quad = raw.get("quad")
    if not isinstance(quad, Mapping):
        raise CordFormatError(f"{where}.quad must be an object")
    coords = []
    for key in QUAD_KEYS:
        value = quad.get(key)
        if not _is_number(value):
            raise CordFormatError(f"{where}.quad.{key} must be a finite number")
        coords.append(float(value))
    is_key = raw.get("is_key", 0)
    if is_key not in (0, 1) or isinstance(is_key, float):
        raise CordFormatError(f"{where}.is_key must be 0 or 1")
    return CordWord(text=text, quad=tuple(coords), is_key=bool(is_key))  # type: ignore[arg-type]


def parse_ground_truth(ground_truth: str | Mapping[str, Any]) -> CordDocument:
    """Parse and validate one CORD ``ground_truth`` value (string or dict)."""
    record = _load(ground_truth)

    meta = record.get("meta")
    if not isinstance(meta, Mapping):
        raise CordFormatError("meta must be an object")
    size = meta.get("image_size")
    if not isinstance(size, Mapping):
        raise CordFormatError("meta.image_size must be an object")
    width, height = size.get("width"), size.get("height")
    if not _positive_int(width) or not _positive_int(height):
        raise CordFormatError("meta.image_size.width/height must be positive integers")

    image_id = meta.get("image_id")
    if image_id is not None and (not isinstance(image_id, int) or isinstance(image_id, bool)):
        raise CordFormatError("meta.image_id must be an integer when present")
    split = meta.get("split")
    if split is not None and not isinstance(split, str):
        raise CordFormatError("meta.split must be a string when present")

    raw_lines = record.get("valid_line")
    if not isinstance(raw_lines, list):
        raise CordFormatError("valid_line must be a list")

    lines: list[CordLine] = []
    for line_index, raw_line in enumerate(raw_lines):
        where = f"valid_line[{line_index}]"
        if not isinstance(raw_line, Mapping):
            raise CordFormatError(f"{where} must be an object")
        category = raw_line.get("category")
        if not isinstance(category, str) or not category.strip():
            raise CordFormatError(f"{where}.category must be a non-empty string")
        raw_words = raw_line.get("words")
        if not isinstance(raw_words, list):
            raise CordFormatError(f"{where}.words must be a list")
        words = tuple(
            _parse_word(raw_word, f"{where}.words[{word_index}]")
            for word_index, raw_word in enumerate(raw_words)
        )
        lines.append(CordLine(category=category.strip(), words=words))

    return CordDocument(
        image_size=ImageSize(width=width, height=height),
        lines=tuple(lines),
        image_id=image_id,
        split=split,
    )


def quad_to_pixel_bbox(
    quad: Sequence[float], size: ImageSize
) -> tuple[tuple[float, float, float, float], bool]:
    """Axis-aligned hull of a quad, clamped to the image.

    ``quad`` is ``(x1, y1, x2, y2, x3, y3, x4, y4)``. Returns the box and
    whether any coordinate had to be clamped.
    """
    if len(quad) != 8:
        raise ValueError("quad must have 8 coordinates")
    xs = quad[0::2]
    ys = quad[1::2]
    raw = (min(xs), min(ys), max(xs), max(ys))
    clamped = (
        min(max(raw[0], 0.0), size.width),
        min(max(raw[1], 0.0), size.height),
        min(max(raw[2], 0.0), size.width),
        min(max(raw[3], 0.0), size.height),
    )
    return clamped, clamped != raw


def normalize_bbox(bbox: Sequence[float], size: ImageSize) -> list[int]:
    """Scale a pixel box to LayoutLMv3's 0-1000 grid (floor, like the FUNSD loader)."""
    x0, y0, x1, y1 = bbox
    if not (0 <= x0 <= x1 <= size.width and 0 <= y0 <= y1 <= size.height):
        raise ValueError(f"bbox {list(bbox)} is not inside a {size.width}x{size.height} image")
    return [
        int(BBOX_SCALE * x0 / size.width),
        int(BBOX_SCALE * y0 / size.height),
        int(BBOX_SCALE * x1 / size.width),
        int(BBOX_SCALE * y1 / size.height),
    ]


def category_to_entity(category: str) -> str:
    """``menu.nm`` -> ``MENU.NM`` (FUNSD-style upper-case entity name)."""
    return category.strip().upper()


def line_bio_labels(category: str, word_count: int) -> list[str]:
    entity = category_to_entity(category)
    return [f"{'B' if index == 0 else 'I'}-{entity}" for index in range(word_count)]


def word_entity(category: str, is_key: bool, key_mode: KeyMode) -> str | None:
    """Entity for one word under ``key_mode``; ``None`` means ``O``.

    * ``"o"``: key words (``is_key = 1``, e.g. ``TOTAL``) are ``O``; the span
      holds only the value, matching ``gt_parse``.
    * ``"key"``: key words get their own entity, ``<CATEGORY>.KEY``.
    * ``"merge"``: key words share the value's entity (the original d51d422
      behaviour).
    """
    entity = category_to_entity(category)
    if not is_key or key_mode == "merge":
        return entity
    if key_mode == "key":
        return entity + KEY_SUFFIX
    return None


def line_bio_labels_with_keys(category: str, key_flags: Sequence[bool], key_mode: KeyMode) -> list[str]:
    """BIO labels for one line: a new ``B-`` whenever the entity changes, ``O`` resets."""
    labels: list[str] = []
    previous: str | None = None
    for is_key in key_flags:
        entity = word_entity(category, is_key, key_mode)
        if entity is None:
            labels.append(OUTSIDE_LABEL)
        else:
            labels.append(f"{'I' if entity == previous else 'B'}-{entity}")
        previous = entity
    return labels


def quad_outside_image(quad: Sequence[float], size: ImageSize) -> bool:
    """True when the quad's hull has no area inside the image (clamping would give a zero-width box)."""
    xs = quad[0::2]
    ys = quad[1::2]
    return max(xs) <= 0 or min(xs) >= size.width or max(ys) <= 0 or min(ys) >= size.height


def union_bbox(
    boxes: Sequence[tuple[float, float, float, float]]
) -> tuple[float, float, float, float]:
    if not boxes:
        raise ValueError("union_bbox needs at least one box")
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def convert_document(
    document: CordDocument,
    *,
    box_level: BoxLevel = "word",
    key_mode: KeyMode = "o",
) -> BioExample:
    """BIO spans per ``valid_line``; empty-text and fully off-image words are dropped first.

    ``box_level="line"`` gives every word of a line the union of that line's
    (clamped) word boxes, key words included, instead of its own box.
    ``key_mode`` decides how ``is_key`` words are labelled (see ``word_entity``).
    """
    if box_level not in BOX_LEVELS:
        raise ValueError(f"box_level must be one of {BOX_LEVELS}, got {box_level!r}")
    if key_mode not in KEY_MODES:
        raise ValueError(f"key_mode must be one of {KEY_MODES}, got {key_mode!r}")
    words: list[str] = []
    bboxes: list[list[int]] = []
    labels: list[str] = []
    key_flags: list[bool] = []
    line_indices: list[int] = []
    dropped_words = dropped_lines = clamped = dropped_outside = 0

    for line_index, line in enumerate(document.lines):
        non_empty = [word for word in line.words if word.text.strip()]
        dropped_words += len(line.words) - len(non_empty)
        kept = [word for word in non_empty if not quad_outside_image(word.quad, document.image_size)]
        dropped_outside += len(non_empty) - len(kept)
        if not kept:
            dropped_lines += 1
            continue
        labels.extend(line_bio_labels_with_keys(line.category, [word.is_key for word in kept], key_mode))
        key_flags.extend(word.is_key for word in kept)
        line_indices.extend(line_index for _ in kept)
        pixel_boxes = []
        for word in kept:
            pixel_box, was_clamped = quad_to_pixel_bbox(word.quad, document.image_size)
            clamped += was_clamped
            pixel_boxes.append(pixel_box)
            words.append(word.text.strip())
        if box_level == "line":
            line_box = normalize_bbox(union_bbox(pixel_boxes), document.image_size)
            bboxes.extend([list(line_box) for _ in kept])
        else:
            bboxes.extend(normalize_bbox(box, document.image_size) for box in pixel_boxes)

    stats = ConversionStats(
        lines=len(document.lines) - dropped_lines,
        words=len(words),
        dropped_empty_words=dropped_words,
        dropped_empty_lines=dropped_lines,
        clamped_boxes=clamped,
        dropped_outside_words=dropped_outside,
        key_words=sum(key_flags),
    )
    return BioExample(
        words=words, bboxes=bboxes, labels=labels, stats=stats,
        is_key=key_flags, line_index=line_indices,
    )


def convert_ground_truth(
    ground_truth: str | Mapping[str, Any],
    *,
    box_level: BoxLevel = "word",
    key_mode: KeyMode = "o",
) -> BioExample:
    return convert_document(parse_ground_truth(ground_truth), box_level=box_level, key_mode=key_mode)


def collect_categories(ground_truths: Iterable[str | Mapping[str, Any]]) -> list[str]:
    """Sorted set of ``valid_line`` categories over the given records."""
    found: set[str] = set()
    for ground_truth in ground_truths:
        found.update(line.category for line in parse_ground_truth(ground_truth).lines)
    return sorted(found)


def collect_entities(
    ground_truths: Iterable[str | Mapping[str, Any]], *, key_mode: KeyMode = "o"
) -> list[str]:
    """Sorted entity names ``convert_document`` can emit under ``key_mode``.

    Every category is listed in every mode, so ``"o"`` and ``"merge"`` share
    one label list; ``"key"`` adds ``<CATEGORY>.KEY`` for categories that have
    at least one non-empty key word.
    """
    if key_mode not in KEY_MODES:
        raise ValueError(f"key_mode must be one of {KEY_MODES}, got {key_mode!r}")
    found: set[str] = set()
    for ground_truth in ground_truths:
        for line in parse_ground_truth(ground_truth).lines:
            found.add(category_to_entity(line.category))
            if key_mode == "key" and any(word.is_key and word.text.strip() for word in line.words):
                found.add(category_to_entity(line.category) + KEY_SUFFIX)
    return sorted(found)


def bio_label_names(categories: Iterable[str]) -> list[str]:
    """``["O", "B-X", "I-X", ...]`` with entities in sorted order.

    Build it from the training split (``kie.joint.cord_training_label_names``) and
    store it with the model; label ids are positions in this list.
    """
    entities = sorted({category_to_entity(category) for category in categories})
    if not entities:
        raise ValueError("no categories given")
    names = [OUTSIDE_LABEL]
    for entity in entities:
        names.extend((f"B-{entity}", f"I-{entity}"))
    return names


def encode_labels(labels: Sequence[str], label_names: Sequence[str]) -> list[int]:
    """Map BIO strings to ids; an unknown label is an error, never ``O``."""
    label2id = {name: index for index, name in enumerate(label_names)}
    if len(label2id) != len(label_names):
        raise ValueError("label_names contains duplicates")
    missing = sorted({label for label in labels if label not in label2id})
    if missing:
        raise KeyError(f"labels not in label set: {missing}")
    return [label2id[label] for label in labels]


def cord_record_id(document: CordDocument) -> str:
    """``cord-<split>-<image_id>``; refuses a record that has neither, so two documents never share an id.

    ``kie.evaluate.word_predictions`` keys predictions by this id: a shared id would merge two
    documents (or one train and one test document) under one key.
    """
    if document.split is None or document.image_id is None:
        raise CordFormatError("meta.split and meta.image_id are needed for a unique record id")
    return f"cord-{document.split}-{document.image_id}"


def document_fingerprint(ground_truth: str | Mapping[str, Any]) -> str:
    """sha256 of a document's content (image size + every line's category and word texts/quads),
    independent of ``meta.split``/``image_id``: equal fingerprints mean the same receipt annotation."""
    document = parse_ground_truth(ground_truth)
    payload = {
        "size": [document.image_size.width, document.image_size.height],
        "lines": [[line.category, [[w.text, list(w.quad), w.is_key] for w in line.words]] for line in document.lines],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def check_disjoint_splits(splits: Mapping[str, Iterable[str | Mapping[str, Any]]]) -> dict[str, int]:
    """Raise if any two named splits share a document fingerprint; return documents per split."""
    seen: dict[str, str] = {}
    counts: dict[str, int] = {}
    for name, ground_truths in splits.items():
        counts[name] = 0
        for ground_truth in ground_truths:
            counts[name] += 1
            fp = document_fingerprint(ground_truth)
            if fp in seen and seen[fp] != name:
                raise CordFormatError(f"document {fp[:12]} is in both {seen[fp]} and {name}")
            seen.setdefault(fp, name)
    return counts


def train_overlap(
    train: Iterable[str | Mapping[str, Any]],
    held_out: Mapping[str, Iterable[str | Mapping[str, Any]]],
) -> dict[int, str]:
    """``{train row index: held-out split name}`` for train receipts whose annotation is also in a
    held-out split (same ``document_fingerprint``).

    The published CORD v2 splits have such receipts: train 766 = test 69, and train 15 / 489 =
    validation 35 / 67 (checked 2026-12-28 on ``naver-clova-ix/cord-v2``). Training on them
    scores the test copy as if unseen.
    """
    owner: dict[str, str] = {}
    for name, ground_truths in held_out.items():
        for ground_truth in ground_truths:
            owner.setdefault(document_fingerprint(ground_truth), name)
    overlap: dict[int, str] = {}
    for index, ground_truth in enumerate(train):
        name = owner.get(document_fingerprint(ground_truth))
        if name is not None:
            overlap[index] = name
    return overlap


def to_funsd_record(
    ground_truth: str | Mapping[str, Any],
    label_names: Sequence[str],
    *,
    record_id: str | None = None,
    box_level: BoxLevel = "word",
    key_mode: KeyMode = "o",
) -> dict[str, Any]:
    """FUNSD-shaped dict: ``id``, ``words``, ``bboxes``, ``ner_tags`` (ids)."""
    document = parse_ground_truth(ground_truth)
    example = convert_document(document, box_level=box_level, key_mode=key_mode)
    if record_id is None:
        record_id = cord_record_id(document)
    return {
        "id": record_id,
        "words": example.words,
        "bboxes": example.bboxes,
        "ner_tags": encode_labels(example.labels, label_names),
    }
