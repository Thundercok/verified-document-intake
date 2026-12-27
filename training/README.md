# KIE training data (CORD + FUNSD → LayoutLMv3)

Python data preparation for token classification with
`LayoutLMv3Processor(apply_ocr=False)`. It is separate from the TypeScript
workbench and is not used by the web app.

- `kie/cord_bio.py` converts CORD v2 `valid_line` annotations to word-level
  BIO tags in the `nielsr/funsd` row shape. Standard library only.
- `kie/joint.py` merges the FUNSD and CORD label lists and casts both
  datasets to one `datasets.Features` schema so they can be concatenated.
- `kie/encode.py` encodes rows for LayoutLMv3 in overlapping windows, so
  documents longer than `max_length` tokens are split instead of cut off.
- `kie/evaluate.py` turns window predictions back into one prediction per word
  and computes entity-level precision, recall and F1.
- `kie/train.py` fine-tunes LayoutLMv3 on FUNSD, CORD or both and writes
  per-test-set entity F1 to `metrics.json`.

## Conversion rules

| Step | Rule |
| --- | --- |
| Words | Every word of every `valid_line`, in file order. Words whose text is empty after trimming are dropped (`dropped_empty_words`), and so are words whose quad lies entirely outside the image, which clamping would turn into a zero-width box (`dropped_outside_words`). A line left with no words counts in `dropped_empty_lines`. `roi`, `repeating_symbol` and `dontcare` are ignored. |
| Box | Axis-aligned hull of the quad (min/max over x1..x4, y1..y4), clamped to `meta.image_size`, then `int(1000 * v / size)` like the FUNSD loader. Clamped boxes are counted in `ConversionStats.clamped_boxes`. |
| Line boxes | Optional: `box_level="line"` (in `convert_ground_truth`, `to_funsd_record`, `convert_cord_split`) gives every word of a line the union of that line's clamped word boxes, normalised the same way. Default is `"word"`. FUNSD rows always keep their own word boxes. |
| Label | `category.upper()` as the entity: `menu.nm` → `B-MENU.NM`, `I-MENU.NM`. Spans never cross lines, so two adjacent lines of the same category stay two spans. Inside a line a new `B-` starts whenever the entity changes. |
| Key words | `key_mode` decides how words with `is_key = 1` (e.g. `TOTAL`, `CASH`) are labelled. `"o"` (default): key words are `O`, so the span holds only the value, as in `gt_parse`. `"key"`: key words get their own entity `<CATEGORY>.KEY`. `"merge"`: key words share the value's span, which is the labelling of the first version of this converter. Every mode returns `is_key` and `line_index` per word, so the choice can be changed without re-reading CORD. |
| Label list | `["O", "B-X", "I-X", ...]`, entities sorted. Build it from the **training split only** with the same `key_mode` as the conversion (`cord_training_label_names(train_gts, {"validation": ..., "test": ...}, key_mode="o")`), so the model's classes do not depend on the test set, and save both with the model. An entity that only validation/test contain stops `kie.train` with its name; `--allow-eval-only-labels` keeps it as an untrainable class (gold spans stay and count as misses, listed under `eval_only_entities` in `metrics.json`). An unseen label raises; it is never mapped to `O`. |
| Joint space | `merge_label_names(funsd_names, cord_names)` keeps FUNSD ids 0-6 and appends the CORD labels. |

Schemas were checked against the Hugging Face Hub on 2026-12-14:
`naver-clova-ix/cord-v2` (`image`, `ground_truth` JSON string; 800/100/100
rows) and `nielsr/funsd` (`id`, `words`, `bboxes` already on the 0-1000
grid, `ner_tags` ClassLabel `O, B-HEADER, I-HEADER, B-QUESTION, I-QUESTION,
B-ANSWER, I-ANSWER`, `image`; 149/50 rows).

## Usage

`kie` is a plain package folder, not an installed one, so run the snippets with
`training/` on the import path: an interactive `python` started in `training/`,
or `PYTHONPATH=training` (from the repo root) for a script saved elsewhere.

```python
from datasets import concatenate_datasets, load_dataset
from kie.joint import (
    convert_cord_split, cord_training_label_names, merge_label_names, remap_funsd_split,
)

cord = load_dataset("naver-clova-ix/cord-v2")
funsd = load_dataset("nielsr/funsd")

# 3 CORD train receipts are also in validation/test; kie.train drops them (see Fine-tuning).
from kie.cord_bio import train_overlap
overlap = train_overlap(cord["train"]["ground_truth"],
                        {s: cord[s]["ground_truth"] for s in ("validation", "test")})
cord["train"] = cord["train"].select([i for i in range(len(cord["train"])) if i not in overlap])

cord_names, eval_only = cord_training_label_names(
    cord["train"]["ground_truth"], {s: cord[s]["ground_truth"] for s in ("validation", "test")},
)
funsd_names = funsd["train"].features["ner_tags"].feature.names
labels = merge_label_names(funsd_names, cord_names)

train = concatenate_datasets([
    remap_funsd_split(funsd["train"], labels),
    convert_cord_split(cord["train"], labels),  # box_level="line" for line boxes
])

from transformers import LayoutLMv3Processor
from kie.encode import make_window_mapper

processor = LayoutLMv3Processor.from_pretrained("microsoft/layoutlmv3-base", apply_ocr=False)
windows = train.map(make_window_mapper(processor, max_length=512, stride=128),
                    batched=True, batch_size=8, remove_columns=train.column_names)
```

Keep `batch_size` small, as `kie.train` does (8). With the `datasets` default of
1000 rows per batch, 200 CORD documents took peak memory from 3.9 to 6.9 GB in
one map on 2026-12-16 (1.1 GB at 8, same time), and the full FUNSD+CORD train
split was killed for running out of memory on a 16 GB machine.

### Long documents

`processor(..., truncation=True)` alone keeps the first 512 tokens and drops
the rest. With the `microsoft/layoutlmv3-base` tokenizer no CORD v2 document
goes over 512 tokens, but 5 FUNSD documents do: train id 3 (625 tokens) and
test ids 44, 45, 47 and 49 (519 to 954 tokens), checked on 2026-12-14.

`make_window_mapper` (and `encode_documents` underneath) splits each document
into windows of `max_length` tokens that overlap by `stride` tokens. Each word
is labelled exactly once, on its first sub-token in the first window that
contains it; every other position is `-100`. Each output row keeps the source
`id` and a `word_index` column (`-1` where nothing is labelled), so predictions
can be mapped back to words and scored once per word. With the defaults, the
FUNSD test split becomes 55 windows from 50 documents and CORD stays one window
per document.

### Evaluation

```python
from kie.evaluate import entity_scores, word_predictions

test = convert_cord_split(cord["test"], labels)
test_windows = test.map(make_window_mapper(processor), batched=True, batch_size=8,
                        remove_columns=test.column_names)
pred_ids = logits.argmax(-1)  # model output for test_windows, one row per window
per_word = word_predictions(test_windows["id"], test_windows["word_index"], pred_ids,
                            {row["id"]: len(row["words"]) for row in test})
gold = {row["id"]: [labels[t] for t in row["ner_tags"]] for row in test}
scores = entity_scores(gold, {doc: [labels[i] for i in ids] for doc, ids in per_word.items()})
scores["overall"]["f1"]
```

Spans follow conlleval rules (the default mode of `seqeval`). On 2026-12-14
`entity_scores` matched `seqeval` 1.2.2 precision, recall and F1 to six
decimals on randomly corrupted FUNSD and CORD test predictions. Feeding the
gold labels through the windows gives F1 1.0 on both test splits. Without
windows (first 512 tokens only), even perfect predictions reach FUNSD test
F1 0.9927, because 27 of 1998 entities fall past the cut.

### Comparing with published CORD scores

Published CORD SER F1 figures, such as LayoutLMv3-large at 97.46 (OCR lines)
and 96.78 (word boxes), come from their authors' own CORD preprocessing.
This converter has not been checked against that preprocessing, and the
default `key_mode="o"` labels key words differently from `"merge"`. Scores
from models trained on this data are therefore not directly comparable to
those figures; report the `key_mode` and `box_level` used with any result.

`convert_cord_split` checks that each decoded image has the size given in
`meta.image_size` and raises if not; pass `check_image_size=False` to skip
the check.

## Fine-tuning

Needs `torch` and `accelerate` on top of `requirements.txt`, and a GPU for a
full run:

```bash
python -m kie.train --data joint --output-dir runs/joint --fp16
```

`--data funsd|cord|joint`, `--key-mode`, `--box-level`, `--max-length`,
`--stride`, `--epochs` (default 20), `--learning-rate` (default 1e-5) and
`--batch-size` (default 2) are the main options. The model and processor go to
`<output-dir>/model`; `metrics.json` holds the settings, the training loss,
the label list and entity scores for `funsd-test` and/or `cord-test`.
No validation-based model selection is done: the last checkpoint is scored.

The published CORD v2 train split holds three receipts whose annotation is also in
validation (train 15, 489) or test (train 766 = test 69). `kie.train` drops them
from training, prints which, and lists them in `metrics.json` under
`settings.cord_train_dropped_overlap`, so CORD training uses 797 receipts and no
test receipt is seen in training (`kie.cord_bio.train_overlap`; checked on
`naver-clova-ix/cord-v2`, 2026-12-28).

A CPU smoke run of 4 steps on 4 documents per dataset completed on 2026-12-14
(torch 2.15.0, transformers 5.27.1); its scores mean nothing beyond "the
pipeline runs":

```bash
python -m kie.train --data joint --output-dir runs/smoke \
  --max-train-docs 4 --max-eval-docs 4 --max-steps 4
```

A short CPU run on 2026-12-14 checks that the model learns, not just that it
runs: CORD only, first 200 train documents, 75 steps of batch 4 (1.5 epochs),
learning rate 5e-5, defaults otherwise. On the full CORD test split (100
documents) it reached entity F1 0.5728 (P 0.5641, R 0.5819, 757 of 1301 gold
entities), train loss 1.963. This is a sanity check, not a baseline: a full
run trains on all data for 20 epochs.

```bash
python -m kie.train --data cord --output-dir runs/cpu-cord \
  --max-train-docs 200 --max-steps 75 --batch-size 4 --learning-rate 5e-5
```

## Tests

```bash
cd training
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Tests that need `datasets`, `transformers` or Pillow are skipped when those
packages are missing (`python -m pytest -rs` lists them); the converter and
label tests still run. The fixture holds two real CORD v2
test rows (ground truth only, CC-BY-4.0). The processor test uses a toy
character-level tokenizer, so it checks word → token alignment of labels and
boxes, not the `microsoft/layoutlmv3-base` vocabulary.
