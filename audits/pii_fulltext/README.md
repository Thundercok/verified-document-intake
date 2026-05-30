# Full-text personal-data screen

OCR model comparisons use the [international metric protocol](OCR_BENCHMARK_PROTOCOL.md). The
proposed Vietnamese government-document benchmark and annotation record are described in
[`VN_GOV_OCR_BENCHMARK_SPEC.md`](VN_GOV_OCR_BENCHMARK_SPEC.md) and
[`vn_gov_ocr_page.schema.json`](vn_gov_ocr_page.schema.json).

This audit adds a page-level, on-device signal screen for the 3,226 PDFs in VBCP-NumDate. It
does not release page images or full-page OCR. Raw page text, OCR fallbacks, and masked review
snippets stay under ignored `data/private/` paths.

## Method

`fulltext.swift` reads a Vietnamese text layer when it appears valid; otherwise it renders pages
with PDFKit and runs Apple Vision (`vi-VT`, accurate). `recover_tesseract.py` can retry unreadable
pages, or run local Vietnamese Tesseract on **every** page as a second independent read. Comparing
both candidates catches more OCR omissions and disagreement; it does not make agreement proof of
correctness. Very short OCR outputs are marked unreadable.

`screen.py` searches values following cues for identity numbers, birth dates and residence, plus
person-related legal outcomes such as nationality changes, pardons and convictions. It records
category and page number in `dataset/pii_fulltext.json`. It writes snippets for private review to
`data/private/fulltext/flags.json`; those snippets can contain names and must not be published.

The screen runs against both OCR candidates and unions their PII signals. It also compares their
normalized text; pages below 0.90 similarity are marked for attention. The human reviewer sees
both base candidates, optional model candidates (currently Indra OCR v1 or PP-OCRv6), and the
source PDF, then approves one or enters a corrected transcript. The
finalizer refuses to write a transcript while any page is pending or lacks reviewer/date fields.
All OCR and corrected text stays under ignored `data/private/` paths.

For every-page cross-check and human correction:

> **The scripts named below are not on `main`.** They were left out when the TypeScript workbench was merged into this history (merge `cba186f`). Run them from the last commit that has them: `git worktree add ../vdi-scripts fd9e934 && cd ../vdi-scripts`.

```bash
audits/pii_fulltext/work/fulltext --dpi 200 --jobs 6 \
  < data/private/fulltext/jobs.tsv \
  > data/private/fulltext/pages.jsonl
PYTHONPATH=src python audits/pii_fulltext/recover_tesseract.py \
  --all-pages --pages data/private/fulltext/pages_final_reviewed.jsonl
PYTHONPATH=src python audits/pii_fulltext/screen.py \
  --pages data/private/fulltext/pages_final_reviewed.jsonl \
  --verification data/private/fulltext/tesseract_verification.jsonl \
  --md audits/pii_fulltext/RESULTS.md
python audits/pii_fulltext/make_ocr_review_queue.py \
  --tsv-out data/private/fulltext/ocr_review_queue.tsv
# Open the private TSV in a spreadsheet. Review each row against the PDF page. Set
# status=approved and selected_engine=primary/tesseract, or status=corrected and corrected_text.
# Fill reviewer_type=human, reviewer, and reviewed_at for every page.
python audits/pii_fulltext/finalize_ocr_review.py \
  --queue data/private/fulltext/ocr_review_queue.tsv
```

The queue contains every page, not just low-agreement pages. `needs_review=true` (normalized
similarity below 0.90, or a missing candidate) prioritizes pages, but the score is not a confidence
estimate. For each page, a person compares the image with all available reads, sets `reviewer_type` to
`human`, enters their name and date, then either approves the primary/Tesseract candidate or enters
the corrected text. The finalizer refuses pending rows and writes only to a private JSONL file.

## Local model comparison review

The Indra OCR v1 pilot adds a third candidate on the existing 300 pages. It completed locally with
0 runtime errors and 1 empty result; agreement with other OCR reads only prioritizes review and
does not estimate correctness. See [`TECH_RESEARCH.md`](TECH_RESEARCH.md) for the runner and
benchmark commands. The offline page-by-page reviewer at
`data/private/fulltext/ocr_review_indra.html` shows the rendered image and candidates together,
lets a human approve or correct the transcription, and exports JSONL accepted by the same finalizer.
The reviewer can also opt in to label the exact document number, issue date, issuing agency, signer,
and amount visible on a page. These optional labels are carried into the private human-gold file;
`evaluate_ocr.py` reports literal field-text exact match when those labels exist.

An exploratory pilot on 300 sampled pages read 299 with Tesseract, but 51 were same-engine
comparisons because the primary read had also used Tesseract. There were 112 pages below the 0.90
agreement-priority threshold, 51 same-engine pages, and one unreadable page (164 prioritized for
review total). These numbers measure disagreement, not correctness. The second OCR pass over all
53,068 pages has **not yet been run**. `dataset/build.py`
now requires fulltext-v2 metadata, so it refuses the older single-read screen until the two-engine
run is done.
It quarantines documents with PII flags, OCR disagreement, unreadable second reads, or manual-review
pages. The reviewer can resolve candidate text privately; the public build remains conservative.

## Current result

See [`RESULTS.md`](RESULTS.md) for counts by category and document type. On all 53,068 pages:

- 23,670 were read from PDF text layers;
- 20,862 were read by Apple Vision;
- 8,532 were recovered by Tesseract;
- 4 sparse pages were manually reviewed at 300 dpi and had no personal-data value visible;
- no pages remain unreadable.

The screen flags 119 documents: 9 with an ID-number signal, 4 with a birth-date signal, 16 with a
residence signal and 95 with a person-status signal. Categories overlap. These are heuristic
signals; they have not been adjudicated. A blinded visual audit of 100 pages by the implementing
agent found zero in-scope misses (one-sided exact 95% upper bound 2.95%). A second blinded audit of
300 additional unflagged pages by a separate agent found zero misses and no ambiguous pages (upper
bound 0.994%). The second review was done by another AI agent, not an external domain expert. These
samples do not establish zero risk or safe automated release. Four sparse pages were manually
resolved in the historical screening run; the automated release builder now excludes documents
with any such page.

## Reproduction

The commands below assume source PDFs are already in `data/private/`, a private jobs list exists
at `data/private/fulltext/jobs.tsv`, and the local Tesseract `vie` model is in `data/tessdata/`.
Do not commit files under `data/private/`.

```bash
swiftc -O audits/pii_fulltext/fulltext.swift -o audits/pii_fulltext/work/fulltext
audits/pii_fulltext/work/fulltext --dpi 200 --jobs 6 \
  < data/private/fulltext/jobs.tsv \
  > data/private/fulltext/pages.jsonl
PYTHONPATH=src python audits/pii_fulltext/recover_tesseract.py
PYTHONPATH=src python audits/pii_fulltext/screen.py \
  --pages data/private/fulltext/pages_final_reviewed.jsonl \
  --verification data/private/fulltext/tesseract_verification.jsonl \
  --md audits/pii_fulltext/RESULTS.md
```

If a run is interrupted, derive a jobs list only for documents/pages not yet complete. The Swift
scanner emits whole documents; do not append a partial duplicate document to the page JSONL.
