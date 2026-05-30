# Vietnamese government-document OCR benchmark, v1 design

## Purpose and scope

Measure faithful transcription of Vietnamese government documents and identify failure modes that
plain CER can hide. The benchmark is for model and pipeline comparison; it does not certify a system
for autonomous publication. People continue to approve operational documents.

Use international evaluation methods by task: NIST TRAIT-style text recognition metrics for full
transcriptions; an ICDAR Robust Reading scorer for line detection plus recognition; and the ICDAR
structured-text protocol for named administrative fields. These tracks have separate gold labels
and leaderboards. Do not combine them into one score. ANLS/DocVQA and TEDS are outside v1 because
question answering and table reconstruction are separate tasks from exact OCR transcription.

## Corpus size and split

Target **500 or more real pages** from government documents:

| Split | Minimum pages | Use |
|---|---:|---|
| Development | 100 | Debug annotation, input handling and scoring |
| Validation | 100 | Select models and preprocessing |
| Locked test | 300 | Final comparison, opened only after configurations are frozen |

Split by source document and near-duplicate family before page sampling. Every page from a document
stays in one split. Freeze source IDs and image hashes. Keep the locked test out of training, prompt
examples, dictionary construction, and preprocessing tuning. Do not use generated scans in the real
government headline score; if useful, publish a separate synthetic stress-test track.

## Sampling plan

Sample multiple central and provincial agencies, document types, years, and image sources. Include
decisions, official letters, decrees/circulars, notices, plans, and resolutions. Include first,
middle, and final pages, annexes, numbered lists, tables, stamps/seals, faint print, skew, blur,
watermarks, and phone photos. Preserve naturally occurring difficulty; do not rebalance away the
prevalence of ordinary clean pages. Publish per-stratum counts and report each stratum alongside the
overall result.

Store a sampling stratum for each page: issuing level/agency family, document type, year band, scan
source (born-digital render, archival scan, photocopy, phone photo), quality (clean/degraded),
skew band, stamp/seal presence, table presence, and page position. Use neutral IDs in the release.

## Annotation tracks

### Track A: full-page transcription (required)

One exact human-verified reading-order transcription per page, including visible punctuation,
diacritics, headings, page furniture, and stamps when legible. Mark unreadable spans explicitly in
the annotation; do not silently omit them from the gold. Preserve line breaks and a normalized
reading-order representation. Every locked-test page receives a full visual review. A second person
independently checks a stratified 20% of pages; adjudicate every disagreement found in the audit
sample and every disagreement on a critical field.

Primary metrics: strict NFC code-point micro-CER and whitespace-token WER. Also report macro-page
CER, exact-page rate, 1−CER, 1−WER, macro normalized edit similarity, and the TRAIT-style unordered
word recall/precision/F1 at thresholds 0, 0.1, 0.2, and 0.3. Keep strict legal-text and retrieval-
normalized scores separate. Resample documents as clusters for confidence intervals and paired
engine comparisons.

### Track B: text-line detection plus recognition (required for complete OCR comparison)

For each visible text line, annotate a tight polygon in original-image pixel coordinates, exact line
text, reading-order index, and a legibility/ignore flag. Include stamps and marginal text when
legible. Mark illegible or intentionally excluded regions as ignore regions. Annotation polygons
must not be inferred from any candidate model output.

Report the official ICDAR Robust Reading detection precision, recall, and H-mean under the chosen
scorer/version, then report end-to-end localization-plus-recognition using that scorer's matching
and text normalization rules. Also report recognition CER/WER on matched line crops (recognition
only, with gold locations). This separates detector failures from character-recognition failures.

### Track C: administrative critical fields (required)

Annotate presence/absence and exact visible value(s) for document number, issue date, issuer,
signer, legal citations, amounts, and effective date where present. Link each value to evidence line
IDs from Track B. Preserve punctuation and digits in gold values. Report exact field precision,
recall, and F1 (missing, extra, and wrong values count as errors), plus normalized edit similarity
for matched values following the selected ICDAR structured-text protocol. Report exact-match rates
for high-risk values separately, especially dates, references, negation and amounts. Empty values
are not positives; absence must be explicitly annotated.

### Tables (optional v1 extension)

If structured table extraction is a product requirement, annotate table regions and cell text with
row/column spans. Report TEDS and structure-only TEDS as a separate track. Do not hold OCR systems
to TEDS if table ground truth is absent, and do not mix it into Track A.

## Human quality control and data rights

Keep provenance, license basis, collection date, source-document hash, page-image hash, and reviewer
audit trail with each record. Do not place restricted source PDFs, page images, or transcripts in
Git. Only release records whose rights permit it; otherwise keep the benchmark private and publish
aggregate metrics and a reproducibility manifest. Review pages for personal information before any
public release. Public officials named in official capacity do not make every page free of other
personal data.

Annotators work from the image without seeing model predictions for the initial transcription.
Store reviewer identity and timestamps privately; public exports use reviewer role and adjudication
status without personal contact details. Require adjudication for the second-review sample and all
critical-field conflicts.

## Local sampling and annotation workflow

The private v1 sample is created with source-document grouping and deduplication by:

> **The scripts named below are not on `main`.** They were left out when the TypeScript workbench was merged into this history (merge `cba186f`). Run them from the last commit that has them: `git worktree add ../vdi-scripts fd9e934 && cd ../vdi-scripts`.

```bash
python audits/pii_fulltext/make_vn_ocr_benchmark_sample.py
python audits/pii_fulltext/render_vn_ocr_benchmark.py --dpi 200
python audits/pii_fulltext/make_vn_benchmark_review_app.py
```

The generated review page is `data/private/fulltext/vn_gov_ocr_benchmark_v1/review_app.html`. Open it locally in a browser; it shows only the page image, never OCR candidates. Progress stays in that browser's local storage, with a downloadable backup. The app exports page transcriptions only after every sampled page is marked reviewed. Line polygons/text and critical fields can be annotated in the same interface for their separate tracks. Keep the manifest, app, images, annotations, and backups private; do not commit them.

The current private manifest has development/validation/locked-test splits of 165/135/300 pages (144/124/300 source documents). Development and validation draw on the existing 300-page pilot; locked test pages come from 300 separate source documents. This is a first executable sample, not yet a claim of representative coverage: strata and the source/license basis still need review before interpreting leaderboard results or releasing anything.

## Record format

Use one JSONL record per page, validated against [`vn_gov_ocr_page.schema.json`](vn_gov_ocr_page.schema.json).
The schema carries document-level split/source grouping, per-page strata and hashes, exact page text,
reading-order line polygons, critical-field annotations, review state, and optional table cells.
Images are stored separately under neutral IDs; the JSONL stores relative paths and checksums.

## Run protocol and publication

For each engine, record model and dictionary hashes, software versions, hardware, image resolution,
preprocessing, decoding settings, failure count, empty-output count, page coverage, median/p95
latency, and scoring-code revision. Run all candidates on the same frozen test images. Score
failures as empty predictions; never drop hard pages. Report micro and macro metrics, 95% document-
cluster bootstrap intervals, paired deltas, and per-stratum results. Publish metric scripts and
aggregate-only reports. State whether the run is recognition-only or end-to-end.

Do not claim “SOTA” from this dataset alone until the split and annotations are independently
audited, at least one separate source batch replicates the result, and all compared systems use the
same locked images, normalization, and scorer version.
