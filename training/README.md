# KIE training data (CORD + FUNSD → LayoutLMv3)

Python data preparation for token classification with
`LayoutLMv3Processor(apply_ocr=False)`. It is separate from the TypeScript
workbench and is not used by the web app.

- `kie/cord_bio.py` converts CORD v2 `valid_line` annotations to word-level
  BIO tags in the `nielsr/funsd` row shape. Standard library only.
- `kie/joint.py` merges the FUNSD and CORD label lists and casts both
  datasets to one `datasets.Features` schema so they can be concatenated.

## Conversion rules

| Step | Rule |
| --- | --- |
| Words | Every word of every `valid_line`, in file order. Words whose text is empty after trimming are dropped. `roi`, `repeating_symbol` and `dontcare` are ignored. |
| Box | Axis-aligned hull of the quad (min/max over x1..x4, y1..y4), clamped to `meta.image_size`, then `int(1000 * v / size)` like the FUNSD loader. Clamped boxes are counted in `ConversionStats.clamped_boxes`. |
| Line boxes | Optional: `box_level="line"` (in `convert_ground_truth`, `to_funsd_record`, `convert_cord_split`) gives every word of a line the union of that line's clamped word boxes, normalised the same way. Default is `"word"`. FUNSD rows always keep their own word boxes. |
| Label | `category.upper()` as the entity: `menu.nm` → `B-MENU.NM`, `I-MENU.NM`. One span per line: the first kept word is `B-`, the rest `I-`, so two adjacent lines of the same category stay two spans. Key words (`is_key = 1`, e.g. `TOTAL`) are labelled with their line's category. |
| Label list | `["O", "B-X", "I-X", ...]`, entities sorted. Build it from every split you use (`cord_label_names_from_split(train, validation, test)`) and save it with the model. An unseen label raises; it is never mapped to `O`. |
| Joint space | `merge_label_names(funsd_names, cord_names)` keeps FUNSD ids 0-6 and appends the CORD labels. |

Schemas were checked against the Hugging Face Hub on 2026-12-14:
`naver-clova-ix/cord-v2` (`image`, `ground_truth` JSON string; 800/100/100
rows) and `nielsr/funsd` (`id`, `words`, `bboxes` already on the 0-1000
grid, `ner_tags` ClassLabel `O, B-HEADER, I-HEADER, B-QUESTION, I-QUESTION,
B-ANSWER, I-ANSWER`, `image`; 149/50 rows).

## Usage

```python
from datasets import concatenate_datasets, load_dataset
from kie.joint import (
    convert_cord_split, cord_label_names_from_split, merge_label_names, remap_funsd_split,
)

cord = load_dataset("naver-clova-ix/cord-v2")
funsd = load_dataset("nielsr/funsd")

cord_names = cord_label_names_from_split(cord["train"], cord["validation"], cord["test"])
funsd_names = funsd["train"].features["ner_tags"].feature.names
labels = merge_label_names(funsd_names, cord_names)

train = concatenate_datasets([
    remap_funsd_split(funsd["train"], labels),
    convert_cord_split(cord["train"], labels),  # box_level="line" for line boxes
])
# processor(batch["image"], batch["words"], boxes=batch["bboxes"], word_labels=batch["ner_tags"], ...)
```

`convert_cord_split` checks that each decoded image has the size given in
`meta.image_size` and raises if not; pass `check_image_size=False` to skip
the check.

## Tests

```bash
cd training
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

Without `datasets`/`transformers` installed, the three integration tests are
skipped and the converter tests still run. The fixture holds two real CORD v2
test rows (ground truth only, CC-BY-4.0). The processor test uses a toy
character-level tokenizer, so it checks word → token alignment of labels and
boxes, not the `microsoft/layoutlmv3-base` vocabulary.
