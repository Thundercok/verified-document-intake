# Vietnamese government OCR benchmark protocol

## What “international standard” means here

There is no single international OCR accuracy standard that certifies full-page Vietnamese
government-document transcription. Use internationally established evaluation methods and state
their scope precisely:

- **ISO/IEC 30116:2016** specifies OCR-B string quality testing. ISO says parts of its methodology
  can apply to other OCR fonts. It is useful as a reference for controlled character-string quality
  tests, but it is not a full-page Vietnamese document benchmark and we must not claim general
  ISO/IEC 30116 conformity for this pipeline.
- **NIST TRAIT (NIST IR 8199)** defines character and word edit distance and normalized edit
  distance. Use character error rate (CER) as the primary full-text measure and word error rate
  (WER) as a complementary measure.
- **ICDAR Robust Reading / structured-text evaluation** uses normalized edit distance for recognized
  strings and task-specific field or detection scores. Borrow its principle of separately scoring
  fields and missing/extra outputs when evaluating administrative metadata; do not compare those
  field scores directly with full-page CER leaderboards.

## Evaluation corpus

Maintain three disjoint groups, split by source document (not page):

1. **Development:** used to debug extraction and tune preprocessing.
2. **Validation:** used to choose between candidate models and settings.
3. **Locked test:** opened only after the pipeline and thresholds are frozen.

For a credible comparison with published work, target at least 300 human-verified test pages from
real government documents, with more than one page where documents are multipage. Add pages until
each important stratum has useful coverage. Sample across issuing agency, document type, year,
scan source/resolution, skew, stamps or seals, contrast, tables, and page position. Keep all pages
from a document and near-duplicate versions in one split. The existing 9-page public subset is a
smoke test, not an adoption benchmark. Synthetic or born-digital pages are separate strata and
must never be mixed into a real-scan headline score.

Every locked-test transcription must be checked against the image by a named human reviewer. For
high-impact characters, a second reviewer should adjudicate disagreements: names, dates, document
numbers, legal citations, amounts, negation, and agency/signatory names. Keep original text and
corrections private when documents are not licensed for release. Publish only aggregate results,
sampling details, scoring code/version, and data fingerprints where permitted.

## Frozen text scoring rules

Before scoring, apply Unicode NFC and collapse runs of whitespace to one ASCII space. Preserve
Vietnamese diacritics, case, punctuation, digits, and word order in the primary score. Count
Unicode code points after NFC. Do not strip accents, ignore punctuation, or case-fold in the primary
metric. These choices make the score strict and auditable for legal text.

Report all of the following:

- **Primary:** micro-CER = total character substitutions + deletions + insertions divided by total
  reference characters across pages.
- **WER:** edit distance over whitespace-separated tokens divided by reference tokens. Vietnamese
  syllables are commonly separated by spaces, so call this whitespace-token WER; do not imply that
  it uses linguistic word segmentation.
- **Macro page CER:** mean of page CERs, so a long page does not hide failures on short pages.
- **Exact page rate:** fraction of pages whose normalized transcription is character-exact.
- **Critical-field exact match:** separate exact-match rates and denominators for document number,
  issue date, legal citation, issuer, signer, amount, and other selected high-risk fields. A partial
  string match is not a correct field. Missing or extra fields count as errors when the field is
  expected to be present.
- **Diagnostics:** CER without spaces and CER after diacritic removal. These explain error type but
  cannot replace the strict primary score.
- **Operational metrics:** coverage, empty output rate, runtime-error rate, median and p95 latency,
  and page-level latency distribution.

For an international recognition-metric suite, also expose the NIST TRAIT-style views: character
accuracy (`1 − CER`), ordered word accuracy (`1 − WER`), macro normalized edit similarity
(`1 − edit_distance / max(reference_length, output_length)` per page), and unordered word accuracy
at normalized token-edit thresholds 0.0, 0.1, 0.2, and 0.3. The unordered score is recall over
reference whitespace tokens; report precision and F1 beside it so extra output is visible. The
unordered-token view lowercases and removes punctuation (retaining internal hyphens), following the
TRAIT retrieval-oriented normalization; keep it separate from the strict legal-text scores.

Do not force every document-AI metric onto a plain transcript benchmark. Text-detection precision,
recall and F1, and ICDAR end-to-end detection-plus-recognition scores require human line/word
locations and a defined matching protocol. ICDAR key-field NED/F1 requires structured field labels;
DocVQA ANLS requires question-answer pairs; table TEDS requires table-structure ground truth. Mark
these as not applicable until the corresponding annotations and task are added.

Score missing OCR output as an empty string (all reference characters deleted). Never omit failed
pages from the denominator. Keep reading-order/layout errors visible in full-page CER; if reporting
layout-aware or block-level scores, give them separate names and results.

## Statistical comparison and release gate

Report micro and macro scores with 95% confidence intervals. For comparisons between engines,
resample **source documents as clusters** (all pages from one document stay together) and use paired
bootstrap samples on the same test documents. Also report the number of documents/pages and the
paired CER difference. Do not declare a winner from point estimates when the paired interval
crosses zero. Report critical-field error counts even when the aggregate interval is favorable.

Freeze a locked test set before tuning. Do not select preprocessing, prompts, or models on the same
pages used for the final claim. Require a second independent source batch before calling a result
state of the art. Compare against a published score only when the dataset, normalization, annotation
policy, and task are comparable; otherwise label it a reference target, not a head-to-head result.

## Current implementation and next benchmark step

`evaluate_ocr.py` already implements NFC, whitespace-collapsed strict CER/WER, macro page CER, page
exact match, no-space/no-diacritic diagnostics, optional human-labelled field exact match, latency,
and document-cluster confidence intervals. The NIST TRAIT-style scores are also included, with the
normalization policy recorded in aggregate output. The private 300-page OCR review queue has not yet
been human-finalized, so it cannot supply gold yet. The user does not need to transcribe pages: use the public 9-page set only for smoke/regression checks, and seek larger pre-labeled sources. Do not treat automatic OCR consensus or AI-corrected labels as human gold; report them in a separate silver track. The private 300-page queue remains optional and pending.

The proposed Vietnamese corpus, annotation tracks and review rules are specified in
[`VN_GOV_OCR_BENCHMARK_SPEC.md`](VN_GOV_OCR_BENCHMARK_SPEC.md), with a machine-readable per-page
record in [`vn_gov_ocr_page.schema.json`](vn_gov_ocr_page.schema.json).

The first extended international-metric run has been applied to the nine public government pages;
aggregate-only output is in [`public_ocr_metrics.json`](public_ocr_metrics.json). Character accuracy
and ordered word accuracy are complements of CER/WER, while macro normalized edit similarity gives
each page equal weight. The NIST-style unordered-word result is a retrieval diagnostic, not a legal
transcription quality gate. The current data lacks the line/word polygons, structured field gold,
question-answer pairs, and table structures required for detection F1, ICDAR end-to-end localization,
ICDAR structured extraction, DocVQA ANLS, or table TEDS; those remain unscored.

On this nine-page smoke set, Indra Otsu deskew scored 9.45% CER (90.55% `1 − CER`), 13.63% WER
(86.37% `1 − WER`), 90.87% macro normalized edit similarity, 93.24% exact unordered-word recall,
and 94.18% unordered-word recall at threshold 0.3. Plain Indra Otsu scored 10.37% CER, 14.75% WER,
89.91% macro normalized edit similarity, 93.09% exact unordered-word recall, and 94.18% at threshold
0.3. These are descriptive figures only: no page was exact, the sample is tiny, and the paired
deskew-versus-Otsu CER interval touched zero. Tesseract remains at 12.47% CER and 20.77% WER. Do not
select a winner from the unordered score; its task rewards search-oriented overlap and ignores order.

## References

- [ISO/IEC 30116:2016, OCR quality testing](https://www.iso.org/standard/53236.html)
- [NIST IR 8199, Text Recognition Algorithm Independent Evaluation (TRAIT)](https://nvlpubs.nist.gov/nistpubs/ir/2017/NIST.IR.8199.pdf)
- [ICDAR 2023 structured text extraction evaluation protocol](https://rrc.cvc.uab.cat/?ch=21&com=tasks)
- [H-OCR, KSE 2025](https://kse2025.kse-conferences.org/wp-content/uploads/sites/10/2025/10/kse-2025-proceedings.pdf), the most directly relevant published Vietnamese administrative-document result located (2.31% CER on 300 pages; not independently reproduced here).
