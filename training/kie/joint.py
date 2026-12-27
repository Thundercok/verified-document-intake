"""Put FUNSD and converted CORD into one label space and one ``datasets`` schema.

Label merging and id remapping are pure functions. The ``datasets`` helpers
import ``datasets`` lazily so the core converter stays dependency-free.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable, Mapping, Sequence

from .cord_bio import (
    BBOX_SCALE,
    BoxLevel,
    KeyMode,
    OUTSIDE_LABEL,
    CordFormatError,
    bio_label_names,
    collect_entities,
    cord_record_id,
    convert_document,
    encode_labels,
    parse_ground_truth,
)

if TYPE_CHECKING:
    from datasets import Dataset, Features


def _check_bio_names(names: Sequence[str], source: str) -> None:
    if not names or names[0] != OUTSIDE_LABEL:
        raise ValueError(f"{source}: label list must start with {OUTSIDE_LABEL!r}")
    for name in names[1:]:
        prefix, _, entity = name.partition("-")
        if prefix not in ("B", "I") or not entity:
            raise ValueError(f"{source}: {name!r} is not a B-/I- label")
    if len(set(names)) != len(names):
        raise ValueError(f"{source}: duplicate labels")


def validate_layout_record(record: dict[str, Any], num_labels: int) -> None:
    """Reject rows LayoutLMv3 would embed wrongly: misaligned lists, boxes off the 0-1000 grid or with zero area."""
    words, bboxes, tags = record["words"], record["bboxes"], record["ner_tags"]
    where = record.get("id", "<no id>")
    if not (len(words) == len(bboxes) == len(tags)):
        raise ValueError(
            f"{where}: words/bboxes/ner_tags lengths differ ({len(words)}/{len(bboxes)}/{len(tags)})"
        )
    for index, box in enumerate(bboxes):
        if len(box) != 4:
            raise ValueError(f"{where}: bbox {index} has {len(box)} values")
        x0, y0, x1, y1 = box
        if not (0 <= x0 <= x1 <= BBOX_SCALE and 0 <= y0 <= y1 <= BBOX_SCALE):
            raise ValueError(f"{where}: bbox {index} {list(box)} is not a 0-{BBOX_SCALE} box")
        if x0 == x1 or y0 == y1:
            raise ValueError(f"{where}: bbox {index} {list(box)} has zero width or height")
    for index, tag in enumerate(tags):
        if not 0 <= tag < num_labels:
            raise ValueError(f"{where}: ner_tag {index} = {tag} outside {num_labels} labels")


def merge_label_names(*label_lists: Sequence[str]) -> list[str]:
    """``O`` first, then each list's labels in order, without duplicates.

    Existing FUNSD ids stay valid when FUNSD is passed first
    (``O``, ``B-HEADER`` ... ``I-ANSWER`` keep ids 0-6).
    """
    merged = [OUTSIDE_LABEL]
    seen = {OUTSIDE_LABEL}
    for index, names in enumerate(label_lists):
        _check_bio_names(names, f"label list {index}")
        for name in names[1:]:
            if name not in seen:
                seen.add(name)
                merged.append(name)
    return merged


def remap_tag_ids(
    tag_ids: Sequence[int], source_names: Sequence[str], target_names: Sequence[str]
) -> list[int]:
    target = {name: index for index, name in enumerate(target_names)}
    remapped = []
    for tag_id in tag_ids:
        if not 0 <= tag_id < len(source_names):
            raise IndexError(f"tag id {tag_id} outside source label list")
        name = source_names[tag_id]
        if name not in target:
            raise KeyError(f"label {name!r} missing from target label list")
        remapped.append(target[name])
    return remapped


def cord_label_names_from_split(*splits: "Dataset", key_mode: KeyMode = "o") -> list[str]:
    """CORD BIO label list from every ``ground_truth`` in the given splits.

    Use the same ``key_mode`` here and in ``convert_cord_split``.
    """
    ground_truths = (gt for split in splits for gt in split["ground_truth"])
    return bio_label_names(collect_entities(ground_truths, key_mode=key_mode))


def cord_training_label_names(
    train_ground_truths: Iterable[str | Mapping[str, Any]],
    eval_ground_truths: Mapping[str, Iterable[str | Mapping[str, Any]]],
    *,
    key_mode: KeyMode = "o",
    allow_eval_only: bool = False,
) -> tuple[list[str], dict[str, list[str]]]:
    """CORD label list from the training split only, and the entities each eval split adds.

    The label list used to be built from train + validation + test, so the model's classes
    depended on the test set. A test-only entity is untrainable: with ``allow_eval_only`` it is
    appended after the training labels (its gold spans stay in the test set and count as misses);
    without it the run stops, naming the entities, before anything is trained.
    """
    names = bio_label_names(collect_entities(train_ground_truths, key_mode=key_mode))
    known = {name.partition("-")[2] for name in names[1:]}
    unseen = {
        split: sorted(set(collect_entities(gts, key_mode=key_mode)) - known)
        for split, gts in eval_ground_truths.items()
    }
    unseen = {split: entities for split, entities in unseen.items() if entities}
    if unseen and not allow_eval_only:
        listed = "; ".join(f"{split}: {', '.join(entities)}" for split, entities in unseen.items())
        raise SystemExit(
            f"CORD evaluation entities that the training split never shows ({listed}). The label list is built "
            "from train only; pass --allow-eval-only-labels to keep them as untrainable classes "
            "(their gold spans then count as misses)."
        )
    extra = sorted({entity for entities in unseen.values() for entity in entities})
    for entity in extra:
        names.extend((f"B-{entity}", f"I-{entity}"))
    return names, unseen


def funsd_compatible_features(label_names: Sequence[str]) -> "Features":
    from datasets import ClassLabel, Features, Image, Sequence as HfSequence, Value

    return Features(
        {
            "id": Value("string"),
            "words": HfSequence(Value("string")),
            "bboxes": HfSequence(HfSequence(Value("int64"))),
            "ner_tags": HfSequence(ClassLabel(names=list(label_names))),
            "image": Image(),
        }
    )


def _with_decoded_images(split: "Dataset") -> "Dataset":
    """Cast ``image`` to a decoding ``Image()`` when it is not one already.

    The Hub loader types the column from ``dataset_infos.json``; a parquet file
    read on its own gives ``{"bytes", "path"}`` structs, and ``Image(decode=False)``
    gives the same dicts. Both cast losslessly.
    """
    from datasets import Image

    feature = split.features.get("image")
    if feature is None or (isinstance(feature, Image) and feature.decode):
        return split
    return split.cast_column("image", Image())


def _cord_row_to_funsd(
    example: dict[str, Any],
    label_names: Sequence[str],
    check_image_size: bool,
    box_level: BoxLevel,
    key_mode: KeyMode,
) -> dict[str, Any]:
    document = parse_ground_truth(example["ground_truth"])
    image = example.get("image")
    if check_image_size and image is not None:
        if not hasattr(image, "size"):
            raise CordFormatError(
                f"image {document.split}/{document.image_id} is {type(image).__name__}, "
                "not a decoded PIL image; cast the column to datasets.Image()"
            )
        expected = (document.image_size.width, document.image_size.height)
        if tuple(image.size) != expected:
            raise CordFormatError(
                f"image {document.split}/{document.image_id} is {image.size}, "
                f"meta.image_size says {expected}"
            )
    converted = convert_document(document, box_level=box_level, key_mode=key_mode)
    record = {
        "id": cord_record_id(document),
        "words": converted.words,
        "bboxes": converted.bboxes,
        "ner_tags": encode_labels(converted.labels, label_names),
    }
    validate_layout_record(record, len(label_names))
    return record


def _cord_row_at(example: dict[str, Any], index: int, **kwargs: Any) -> dict[str, Any]:
    """``_cord_row_to_funsd`` with the row number in every error, so a bad row can be found."""
    try:
        return _cord_row_to_funsd(example, **kwargs)
    except CordFormatError as error:
        raise CordFormatError(f"row {index}: {error}") from error
    except KeyError as error:
        raise KeyError(
            f"row {index}: {error.args[0]}. Build label_names with cord_training_label_names(...,"
            f" key_mode={kwargs['key_mode']!r}); an entity only evaluation splits contain needs allow_eval_only"
        ) from error


def convert_cord_split(
    split: "Dataset",
    label_names: Sequence[str],
    *,
    check_image_size: bool = True,
    box_level: BoxLevel = "word",
    key_mode: KeyMode = "o",
) -> "Dataset":
    """``naver-clova-ix/cord-v2`` split -> FUNSD-schema split over ``label_names``.

    ``box_level="line"`` gives each word its CORD line's box; FUNSD rows keep
    their own (word-level) boxes either way. ``key_mode`` must match the one
    ``label_names`` was built with. An ``image`` column that is not a decoding
    ``Image()`` (e.g. parquet read without Hub metadata) is cast to one first.
    """
    converted = _with_decoded_images(split).map(
        _cord_row_at,
        with_indices=True,
        fn_kwargs={
            "label_names": list(label_names),
            "check_image_size": check_image_size,
            "box_level": box_level,
            "key_mode": key_mode,
        },
        remove_columns=["ground_truth"],
    )
    return converted.cast(funsd_compatible_features(label_names))


def remap_funsd_split(split: "Dataset", label_names: Sequence[str]) -> "Dataset":
    """``nielsr/funsd`` split -> same schema, ids prefixed, tags in ``label_names``."""
    source_names = split.features["ner_tags"].feature.names

    def remap(example: dict[str, Any]) -> dict[str, Any]:
        record = {
            "id": f"funsd-{example['id']}",
            "words": example["words"],
            "bboxes": example["bboxes"],
            "ner_tags": remap_tag_ids(example["ner_tags"], source_names, label_names),
        }
        validate_layout_record(record, len(label_names))
        return {"id": record["id"], "ner_tags": record["ner_tags"]}

    # Cast ner_tags to plain ints first so map can write ids from the new space.
    from datasets import Sequence as HfSequence, Value

    plain = split.cast_column("ner_tags", HfSequence(Value("int64")))
    return plain.map(remap).cast(funsd_compatible_features(label_names))
