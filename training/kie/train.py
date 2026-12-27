"""Fine-tune LayoutLMv3 for token classification on FUNSD, CORD v2 or both.

    python -m kie.train --data joint --output-dir runs/joint

Training rows are encoded in overlapping windows (``kie.encode``), so no
document is cut at ``max_length``. Evaluation merges window predictions back to
one per word (``kie.evaluate.word_predictions``) and reports entity-level F1
per test set. ``metrics.json`` in the output directory records the scores and
every setting that changes them (``key_mode``, ``box_level``, ``max_length``,
``stride``), so results stay comparable.

Needs ``torch`` and ``accelerate`` besides ``requirements.txt``; a GPU is
assumed for full runs. ``--max-train-docs`` / ``--max-eval-docs`` and
``--max-steps`` make a small smoke run.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

DATA_CHOICES = ("funsd", "cord", "joint")
MODEL_COLUMNS = ["input_ids", "attention_mask", "bbox", "pixel_values", "labels"]
SPECIAL_TOKENS = 2  # <s> and </s> that the LayoutLMv3 tokenizer adds to every window


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0], formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--data", choices=DATA_CHOICES, default="joint", help="training data; joint = FUNSD + CORD v2")
    parser.add_argument("--model", default="microsoft/layoutlmv3-base", help="Hugging Face model id or local path")
    parser.add_argument("--output-dir", required=True, help="model/ and metrics.json are written here")
    parser.add_argument("--key-mode", choices=("o", "key", "merge"), default="o",
                        help="CORD key words (TOTAL, CASH): o = label O, key = own <CATEGORY>.KEY entity, "
                             "merge = part of the value span")
    parser.add_argument("--box-level", choices=("word", "line"), default="word",
                        help="CORD boxes: one per word, or the union box of each line")
    parser.add_argument("--max-length", type=int, default=512, help="tokens per window")
    parser.add_argument("--stride", type=int, default=128, help="tokens shared by consecutive windows")
    parser.add_argument("--epochs", type=float, default=20.0)
    parser.add_argument("--max-steps", type=int, default=-1, help="overrides --epochs when > 0")
    parser.add_argument("--learning-rate", type=float, default=1e-5)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-train-docs", type=int, default=None, help="per source dataset")
    parser.add_argument("--max-eval-docs", type=int, default=None, help="per test set")
    parser.add_argument("--fp16", action="store_true")
    parser.add_argument("--allow-eval-only-labels", action="store_true",
                        help="CORD labels come from the train split only; keep entities seen only in "
                             "validation/test as untrainable classes instead of stopping")
    args = parser.parse_args(argv)
    # LayoutLMv3 adds <s> and </s> to every window; the stride has to fit in what is left, or
    # the tokenizer panics in the first encoding step, after both datasets were downloaded.
    if args.max_length <= SPECIAL_TOKENS:
        parser.error(f"--max-length must be more than {SPECIAL_TOKENS}, got {args.max_length}")
    if not 0 <= args.stride < args.max_length - SPECIAL_TOKENS:
        parser.error(
            f"--stride {args.stride} must be in [0, {args.max_length - SPECIAL_TOKENS}) "
            f"(--max-length {args.max_length} minus the {SPECIAL_TOKENS} special tokens of each window); "
            f"pass a smaller --stride"
        )
    for flag, value in (("--batch-size", args.batch_size), ("--grad-accum", args.grad_accum),
                        ("--max-train-docs", args.max_train_docs), ("--max-eval-docs", args.max_eval_docs)):
        if value is not None and value < 1:
            parser.error(f"{flag} must be at least 1, got {value}")
    if args.max_steps <= 0 and not args.epochs > 0:
        parser.error(f"--epochs must be positive when --max-steps is not set, got {args.epochs}")
    if not args.learning_rate > 0:
        parser.error(f"--learning-rate must be positive, got {args.learning_rate}")
    return args


TRAINING_PACKAGES = ("torch", "accelerate", "datasets", "transformers")


def missing_training_packages() -> list[str]:
    from importlib.util import find_spec

    return [name for name in TRAINING_PACKAGES if find_spec(name) is None]


def position_limit(max_position_embeddings: int, pad_token_id: int | None) -> int:
    """Longest window the model can embed.

    LayoutLMv3 (like RoBERTa) numbers real tokens from ``pad_token_id + 1``, so
    ``microsoft/layoutlmv3-base`` (514 positions, pad id 1) takes 512 tokens.
    """
    return max_position_embeddings - (pad_token_id + 1 if pad_token_id is not None else 0)


def check_max_length(max_length: int, max_position_embeddings: int, pad_token_id: int | None, model: str) -> None:
    """Refuse a --max-length the model cannot embed, before anything is downloaded or encoded.

    A longer window used to pass encoding and fail mid-training with
    ``IndexError: index out of range in self`` on the first document longer
    than the model's limit (FUNSD train id 3 at --max-length 1024).
    """
    limit = position_limit(max_position_embeddings, pad_token_id)
    if max_length > limit:
        raise SystemExit(
            f"--max-length {max_length} is longer than {model} can embed ({limit} tokens). "
            f"Use --max-length {limit} or less; longer documents are split into windows anyway."
        )


def _head(split: Any, limit: int | None) -> Any:
    return split if limit is None else split.select(range(min(limit, len(split))))


def load_splits(
    args: argparse.Namespace,
) -> tuple[list[str], Any, dict[str, Any], dict[str, list[str]], list[dict[str, Any]]]:
    """Label names, the training split, ``{name: test split}`` in the joint schema, the CORD
    entities that only evaluation splits contain (``{split: [entity, ...]}``), and the CORD train
    receipts dropped because they are also in validation/test."""
    from datasets import concatenate_datasets, load_dataset

    from .joint import convert_cord_split, cord_training_label_names, merge_label_names, remap_funsd_split

    use_funsd = args.data in ("funsd", "joint")
    use_cord = args.data in ("cord", "joint")
    funsd = load_dataset("nielsr/funsd") if use_funsd else None
    cord = load_dataset("naver-clova-ix/cord-v2") if use_cord else None

    cord_dropped: list[dict[str, Any]] = []
    if cord:
        from .cord_bio import parse_ground_truth, train_overlap

        # CORD v2's published train split holds 3 receipts that are also in validation/test (one in
        # test). They are dropped from training so the test score is not on seen receipts; the
        # dropped ids go to metrics.json. (Refusing to train, as before, made cord/joint unusable.)
        overlap = train_overlap(
            cord["train"]["ground_truth"], {name: cord[name]["ground_truth"] for name in ("validation", "test")},
        )
        if overlap:
            ground_truths = cord["train"]["ground_truth"]
            for index, held_out in sorted(overlap.items()):
                cord_dropped.append({"train_image_id": parse_ground_truth(ground_truths[index]).image_id,
                                     "also_in": held_out})
            cord["train"] = cord["train"].select([i for i in range(len(cord["train"])) if i not in overlap])
            print(f"CORD: dropped {len(overlap)} train receipt(s) also in validation/test: "
                  + ", ".join(f"train {d['train_image_id']} ({d['also_in']})" for d in cord_dropped))
    funsd_names = funsd["train"].features["ner_tags"].feature.names if funsd else ["O"]
    cord_names, eval_only = ["O"], {}
    if cord:
        # train only: the model's classes must not depend on the test set (VDI-07)
        cord_names, eval_only = cord_training_label_names(
            cord["train"]["ground_truth"],
            {name: cord[name]["ground_truth"] for name in ("validation", "test")},
            key_mode=args.key_mode, allow_eval_only=args.allow_eval_only_labels,
        )
    label_names = merge_label_names(funsd_names, cord_names)

    train_parts, tests = [], {}
    if funsd:
        train_parts.append(remap_funsd_split(_head(funsd["train"], args.max_train_docs), label_names))
        tests["funsd-test"] = remap_funsd_split(_head(funsd["test"], args.max_eval_docs), label_names)
    if cord:
        convert = dict(label_names=label_names, box_level=args.box_level, key_mode=args.key_mode)
        train_parts.append(convert_cord_split(_head(cord["train"], args.max_train_docs), **convert))
        tests["cord-test"] = convert_cord_split(_head(cord["test"], args.max_eval_docs), **convert)
    train = concatenate_datasets(train_parts) if len(train_parts) > 1 else train_parts[0]
    return label_names, train, tests, eval_only, cord_dropped


def to_windows(split: Any, processor: Any, args: argparse.Namespace) -> Any:
    from .encode import make_window_mapper

    return split.map(
        make_window_mapper(processor, max_length=args.max_length, stride=args.stride),
        batched=True, batch_size=8, remove_columns=split.column_names,
    )


def score_split(trainer: Any, split: Any, windows: Any, label_names: Sequence[str]) -> dict[str, Any]:
    """Predict every window, merge to words, entity-level scores."""
    from .evaluate import entity_scores, word_predictions

    output = trainer.predict(windows.select_columns(MODEL_COLUMNS))
    predicted_ids = output.predictions.argmax(-1).tolist()
    per_word = word_predictions(
        windows["id"], windows["word_index"], predicted_ids,
        {row_id: len(words) for row_id, words in zip(split["id"], split["words"])},
    )
    gold = {row_id: [label_names[t] for t in tags] for row_id, tags in zip(split["id"], split["ner_tags"])}
    predicted = {doc: [label_names[i] for i in ids] for doc, ids in per_word.items()}
    return entity_scores(gold, predicted)


def main(argv: Sequence[str] | None = None) -> dict[str, Any]:
    args = parse_args(argv)
    # Without torch the run used to download and convert both datasets, then fail
    # in the first encoding step ("PyTorch needs to be installed ...").
    missing = missing_training_packages()
    if missing:
        raise SystemExit(
            f"kie.train needs {', '.join(missing)}, not installed here. Nothing was downloaded.\n"
            "Install: pip install -r requirements.txt torch accelerate (see training/README.md, Fine-tuning)."
        )
    from transformers import (
        AutoConfig, LayoutLMv3ForTokenClassification, LayoutLMv3Processor, Trainer, TrainingArguments,
        default_data_collator, set_seed,
    )

    config = AutoConfig.from_pretrained(args.model)
    check_max_length(args.max_length, config.max_position_embeddings, config.pad_token_id, args.model)
    set_seed(args.seed)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    label_names, train, tests, eval_only, cord_dropped = load_splits(args)
    processor = LayoutLMv3Processor.from_pretrained(args.model, apply_ocr=False)
    train_windows = to_windows(train, processor, args).select_columns(MODEL_COLUMNS).with_format("torch")
    test_windows = {name: to_windows(split, processor, args) for name, split in tests.items()}

    model = LayoutLMv3ForTokenClassification.from_pretrained(
        args.model,
        num_labels=len(label_names),
        id2label=dict(enumerate(label_names)),
        label2id={name: index for index, name in enumerate(label_names)},
    )
    training_args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        warmup_steps=0.1,  # a float in [0, 1) is a ratio of total steps
        weight_decay=0.01,
        logging_steps=10,
        save_strategy="no",
        report_to="none",
        fp16=args.fp16,
        seed=args.seed,
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model, args=training_args, train_dataset=train_windows,
        data_collator=default_data_collator,
    )
    train_result = trainer.train()
    trainer.save_model(str(output_dir / "model"))
    processor.save_pretrained(str(output_dir / "model"))

    metrics: dict[str, Any] = {
        "settings": {
            "data": args.data, "model": args.model, "key_mode": args.key_mode, "box_level": args.box_level,
            "max_length": args.max_length, "stride": args.stride, "epochs": args.epochs,
            "max_steps": args.max_steps, "learning_rate": args.learning_rate, "batch_size": args.batch_size,
            "grad_accum": args.grad_accum, "seed": args.seed, "fp16": args.fp16,
            "allow_eval_only_labels": args.allow_eval_only_labels,
            "train_documents": len(train), "train_windows": len(train_windows),
            "max_train_docs": args.max_train_docs, "max_eval_docs": args.max_eval_docs,
            "cord_train_dropped_overlap": cord_dropped,
        },
        "train_loss": train_result.training_loss,
        "label_names": label_names,
        "eval_only_entities": eval_only,
        "test": {
            name: {"documents": len(split), "windows": len(test_windows[name]),
                   **score_split(trainer, split, test_windows[name], label_names)}
            for name, split in tests.items()
        },
    }
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    for name, scores in metrics["test"].items():
        overall = scores["overall"]
        print(f"{name}: entity F1 {overall['f1']:.4f} (P {overall['precision']:.4f}, "
              f"R {overall['recall']:.4f}, {overall['correct']}/{overall['gold']} gold entities)")
    return metrics


if __name__ == "__main__":
    main()
