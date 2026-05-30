# OCR technology review and integration plan

Research date: 2026-11-29. Goal: improve Vietnamese page transcription while keeping all document
images and text on the local machine and retaining human approval of the final text.

## What the evidence supports

| Candidate | Evidence | Role in this repository |
|---|---|---|
| H-OCR Enhanced (published) | KSE 2025 paper reports 2.31% CER and 6.82% WER over 300 manually transcribed Vietnamese administrative pages, combining PaddleOCR detection, VietOCR recognition, preprocessing, stamp removal and Qwen3-8B correction. The article describes temporal sampling from 2015–2024 but does not provide a public evaluation corpus or a reproducible code/model artifact in the materials located for this review. | Strongest directly relevant published result found. Treat as a reported target, not a comparable result; must reproduce on shared held-out pages before claiming parity or SOTA. |
| Valid PDF text layer | Usually preserves exact digital text and avoids OCR errors; the existing scanner rejects short or mojibake layers. | Keep as the first candidate when validation passes. |
| Apple Vision + Tesseract `vie` | Existing local readers. In the 300-page pilot, Tesseract returned readable text on 299 pages, but 51 repeated a page already read with Tesseract; 112 pages had <90% normalized agreement and one was unreadable. No ground truth was used in that comparison. | Retain as candidates and route disagreement/same-engine cases to a person. |
| PaddleOCR PP-OCRv6 | The upstream project lists Vietnamese among its supported languages, but its current v6 recognition dictionaries appear to omit many composed Vietnamese tone-marked characters (`U+1EA0–U+1EF9`). An upstream issue reports the model therefore cannot emit those characters. Published summary metrics are from an internal multilingual set and are not Vietnamese administrative-document accuracy. | Adapter is experimental only. Do not use v6 as a preferred candidate until the exact model dictionary is checked and it can represent the complete Vietnamese character set. |
| PaddleOCR PP-OCRv5 Latin | Official docs list Vietnamese as supported, but the official `ppocrv5_latin_dict.txt` has none of the 90 Vietnamese precomposed letters in `U+1EA0–U+1EF9` (verified locally against the upstream file). | Reject the released dictionary for exact Vietnamese transcription; it cannot emit the missing characters. |
| VietOCR Seq2Seq / Transformer | Both official pretrained recognizers were evaluated with local Tesseract line boxes on the 9-page public government subset. CER was 32.56% (Seq2Seq), 32.00% (Transformer), and 25.88% when Seq2Seq received complete lines with wider input. This is not an H-OCR reproduction because the detector and preprocessing differ. | Reject these configurations as-is; only revisit with a stronger detector and a frozen re-evaluation. |
| SenOCR-Vi | A Vietnamese-specialized PaddleOCR-VL-1.6 fine-tune. Its model card reports 86.7% `1 - Edit_dist` on a 160-page Vietnamese slice, but that population is not the 300-page government-document pilot. Released under Apache-2.0. A local CPU trial of the pinned 0.96B checkpoint hit an API keyword mismatch between its custom model code and Transformers 4.55.0; after a temporary source-only compatibility edit, one page still did not finish within 90 seconds. | Do not rank yet. Needs a supported runtime or more capable local hardware and a completed, reproducible run. |
| Indra OCR Vietnamese v1 | Model card reports 1.49% CER on a held-out mix including administrative documents, academic text and forms. The test mix and evaluation code need independent reproduction; its modified OpenRAIL license needs review for the intended use. In our local 300-page run, it had zero runtime errors, one empty output, a 295 ms median and 467 ms p95 per page. On 9 public government pages, local gray input scored 10.69% CER, Otsu 10.37%, and Hough deskew plus Otsu 9.45%. | Promising local candidate, but the government-scan result remains far above the published 2.31% H-OCR result. Keep deskew opt-in because its 9-page paired interval versus Otsu includes zero. |
| PaddleOCR-VL-1.6 | Upstream reports 96.33% on OmniDocBench v1.6 with a 0.9B model, and stronger results on several document-layout tasks. This benchmark result is not a Vietnamese government-document CER. | Keep as a later, selective layout/hard-page proposal engine; do not let a generative model silently replace OCR text. |
| Qwen3-VL | Upstream says OCR support covers 32 languages. General VLM outputs may summarize, normalize, or omit page text, so language coverage alone does not establish exact transcription quality. | Optional suggestion for hard crops only, after a local benchmark. |

Sources: [PP-OCRv6 language/model documentation](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/pipeline_usage/OCR.en.md), [reported PP-OCRv6 Vietnamese character-set issue](https://github.com/PaddlePaddle/PaddleOCR/issues/18254), [SenOCR-Vi model card](https://huggingface.co/VietAlphaLabs/SenOCR-Vi), [Indra OCR Vietnamese v1 model card](https://huggingface.co/ANZ-Innovation/indra-v1), [PaddleOCR-VL-1.6 technical documentation](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PaddleOCR-VL/PaddleOCR-VL-1.6.en.md), [Qwen3-VL repository](https://github.com/QwenLM/Qwen3-VL), and the [VieDocOCR benchmark card](https://huggingface.co/datasets/GreenNode/VieDocOCR-Benchmark).

Additional sources: PaddleOCR's [PP-OCRv5 language table](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/algorithm/PP-OCRv5/PP-OCRv5_multi_languages.en.md), [official Latin dictionary](https://github.com/PaddlePaddle/PaddleOCR/blob/main/ppocr/utils/dict/ppocrv5_latin_dict.txt), and [VietOCR repository](https://github.com/pbcquoc/vietocr).

The directly relevant published comparison is [H-OCR (KSE 2025)](https://kse2025.kse-conferences.org/wp-content/uploads/sites/10/2025/10/kse-2025-proceedings.pdf), which reports 2.31% CER on 300 Vietnamese administrative pages. Its results are not directly comparable to the 9-page public smoke benchmark here: dataset, sampling, preprocessing, and post-correction differ, and its validation data/code were not found as a public reproducibility package. The paper's lower score is a concrete benchmark target for follow-up, not evidence this repository has reached it.

### Existing labeled evaluation data (no new transcription needed)

The usable gold available now is the 9-page `real` subset of [nrl-ai/vn-ocr-documents-eval](https://huggingface.co/datasets/nrl-ai/vn-ocr-documents-eval): real government scans with visually verified transcription and public-domain/CC0 provenance. It is suitable for a smoke check, but too small to establish a reliable ranking or SOTA claim.

The [VieDocOCR benchmark](https://huggingface.co/datasets/GreenNode/VieDocOCR-Benchmark) has 973 real administrative, financial, and education pages with block/layout/table labels. Its files are gated, the `meddies` source terms are mixed/unclear, and its labels were AI-corrected rather than fully human-verified; the card estimates about 1.8 label errors per 100 words and says residual error is unknown. The card says a person settled about 11 pages, but does not establish those as a complete low-error gold subset. Treat it only as a separately reported silver/layout stress set after access terms are accepted, never as clean gold or a source for training this evaluation.

The local 53,068-page corpus is not pre-annotated gold: source counts are PDF text-layer extraction, Apple Vision OCR, Tesseract OCR, and four manually inspected pages. The existing 300-page OCR pilot queue is still pending. We will not put manual transcription on the critical path; keep the small human-verified public set as gold and use larger AI/automatic labels only as explicitly marked silver evidence.

The external Vietnamese benchmark contains 12,700 pages, but subsets have different metrics and
licenses; some real-document subsets are marked research-only or have unclear redistribution terms.
This integration does not download or train on that data.

## Public government-scan smoke benchmark

Ran the CC0 `real` subset of [nrl-ai/vn-ocr-documents-eval](https://huggingface.co/datasets/nrl-ai/vn-ocr-documents-eval), pinned at snapshot `36f3060fd7628937c77c1b1e2a95892f24f562e0`. It has only 9 human-transcribed government scan pages. Using NFC, collapsed-whitespace micro-CER and 2,000 document-cluster bootstrap resamples (one page per document here):

| Local candidate | Pages | CER (95% document-bootstrap CI) | WER | Exact pages | Median latency |
|---|---:|---:|---:|---:|---:|
| Indra OCR v1 | 9/9 | 10.69% (8.54–13.09%) | 15.30% | 0/9 | 277 ms |
| Tesseract `vie+eng` | 9/9 | 12.47% (10.83–14.69%) | 20.77% | 0/9 | 2,414 ms |

Indra's paired CER improvement was 1.77 percentage points; the 95% paired document-bootstrap interval was −4.13 to +0.01 points, so this tiny sample does not establish a reliable advantage. The dataset card's Tesseract baseline is 12.62%, close to the local 12.47% result. This is a smoke/regression check only, not a SOTA comparison. All model inference ran locally; only public benchmark pages were used.

Four Indra input variants were also compared on the same pages: gray 10.69% CER / 15.30% WER, Otsu 10.37% / 14.75%, adaptive threshold 10.37% / 14.84%, and CLAHE plus 1.5× resize 10.42% / 14.54%. Otsu improved mean page CER by only 0.24 points over gray; its paired 95% interval includes zero.

An additional Hough-line skew estimate followed by Otsu binarization scored 9.45% CER / 13.63% WER (0/9 exact pages). Relative to plain Otsu, paired Δ CER was −0.92 percentage points with a 95% document-bootstrap interval [−2.85, 0.00], so the small sample does not establish a reliable gain. It beat local Tesseract by 3.02 points (95% interval −5.13 to −1.43). This option is now reproducible as `otsu_deskew`, but remains experimental; gray stays the default until a larger frozen sample confirms it and diverse scan layouts rule out Hough-line failures.

Qwen3 4B Instruct was tested locally as an OCR corrector on the same public pages. Whole-page rewriting worsened CER from 10.37% to 12.00%. A constrained JSON word-edit mode returned 10.358% CER / 14.72% WER versus 10.365% / 14.75% for Otsu, but took 5.3 seconds median versus 0.4 seconds and moved only one page's CER slightly; the difference is too small to establish a gain. Do not use either correction mode in the transcription path.

A consolidated run rescored 13 already available model/configuration outputs with the same gold and scorer. The best tested configuration was Indra + Hough skew estimate + Otsu at 9.45% CER (95% document-bootstrap CI 7.94–10.90%) and 13.63% WER; it had 0/9 exact pages. Plain Otsu was 10.36% CER (CI 8.12–13.04%), and Tesseract was 12.47% (CI 10.83–14.69%). The deskew run beat Tesseract on this tiny set (paired Δ −3.02 points, 95% CI −5.13 to −1.43); its comparison to plain Otsu still touches zero, so keep deskew experimental. Whole-page Qwen correction worsened CER to 12.00%; constrained word edits gave 10.358%, effectively tied with Otsu, at 5.3 seconds/page. VietOCR full-line and Tesseract-box configurations scored 25.88%, 32.56%, and 32.00% CER, so do not deploy those tested combinations.

The complete shared-scoring matrix is in [`public_ocr_metrics.json`](public_ocr_metrics.json). All figures are on 9 pages/9 documents and are descriptive only; zero systems produced an exact page. This update adds breadth of comparison, not statistical scale.

Against local Tesseract, the reproducible Otsu run scored 10.37% CER versus 12.47% (paired Δ −2.10 points; 95% document-bootstrap CI −4.39 to −0.27). This is evidence of a gain over that baseline on these nine pages only; it remains well short of H-OCR's reported result and too small a sample for adoption claims.

The international recognition metric suite and its aggregate-only output are documented in
[`OCR_BENCHMARK_PROTOCOL.md`](OCR_BENCHMARK_PROTOCOL.md) and
[`public_ocr_metrics.json`](public_ocr_metrics.json). The corpus design and annotation schema are
in [`VN_GOV_OCR_BENCHMARK_SPEC.md`](VN_GOV_OCR_BENCHMARK_SPEC.md).

VietOCR Seq2Seq and Transformer models were run with the same local Tesseract line detections. They scored 32.56% and 32.00% CER; using complete lines and wider input improved Seq2Seq to 25.88%, still worse than both Tesseract and Indra. This identifies the tested recognizer/detector combination as unsuitable; it does not invalidate the different PaddleOCR + VietOCR H-OCR pipeline.

Reproduce against the downloaded CC0 subset and local candidate JSONL files with:

> **The scripts named below are not on `main`.** They were left out when the TypeScript workbench was merged into this history (merge `cba186f`). Run them from the last commit that has them: `git worktree add ../vdi-scripts fd9e934 && cd ../vdi-scripts`.

```bash
python audits/pii_fulltext/benchmark_public_vn.py \
  --dataset-dir /private/tmp/vn-ocr-documents-eval \
  --candidate indra_v1=/private/tmp/vn-ocr-public-run/indra_v1.jsonl \
  --candidate tesseract_vie_eng=/private/tmp/vn-ocr-public-run/tesseract_vie_eng.jsonl \
  --out /private/tmp/vn-ocr-public-results.json
```

To reproduce a preprocessing candidate and score it beside existing outputs, set
`--run-indra-model /path/to/local/indra-v1 --indra-preprocess otsu_deskew --work-dir /private/tmp/indra-run`.
The other options are `gray`, `otsu`, `adaptive` and `clahe_up`; `otsu_deskew` is experimental and
does not change the default.

## Implemented

- Added a lazy optional `PaddleOCRV6Engine` adapter. It requires explicit local detection and
  recognition model directories, so inference will not fetch model weights at runtime.
- Added a batch pilot runner that records text, line boxes, scores, latency, and errors to a private
  JSONL file without printing recognized content.
- Added a local Indra OCR v1 runner (`run_indra_v1.py`) and wired its output into a separate
  three-candidate human review queue. The 300-page output is private; median latency was 295 ms/page,
  p95 467 ms/page, 0 runtime errors, and 1 empty page. Median normalized agreement was 95.99% with
  primary and 91.63% with Tesseract; 192/300 pages are prioritized across all signals. Agreement
  identifies pages to prioritize but is not an accuracy measure.
- Added an offline review app (`make_ocr_review_app.py`) showing the source page beside each
  candidate. A human can approve one, enter a correction, persist progress locally, and export JSONL;
  the existing finalizer still rejects pending rows or missing reviewer/date fields.
- Kept current OCR candidates separate. No automatic voting or language-model correction writes the
  final text. The human review queue remains the authority.
- Added `evaluate_ocr.py`: it only scores candidates against a complete, explicitly human-reviewed
  transcript, reports NFC CER, CER without spaces/diacritics, WER, page exact-match, document-cluster bootstrap
  intervals, optional strata and optional human-labelled field exact-match, and writes aggregate-only
  metrics.
- Extended the offline review app and finalizer with optional human annotations for document number,
  issue date, issuer, signer and amount. The evaluator checks exact value presence in OCR text and
  reports per-field counts plus an overall page-cluster bootstrap interval. No field results exist
  until a human reviews and finalizes the optional annotations.
- PP-OCRv6 has not run: PaddleOCR and its inference runtime are not installed, and the 300-page
  queue has no human-corrected gold transcript yet. No accuracy gain is claimed.
- A source review found an upstream report that the PP-OCRv6 medium and tiny recognition dictionaries
  omit Vietnamese tone-marked characters. Verify the exact weights and dictionary before any trial;
  do not treat v6 as a suitable Vietnamese reader until this is resolved.
- The cached Qwen3.5-4B MLX model could not initialize in this sandbox because no Metal device is
  exposed. The 300-page images are available locally, but there is no human-verified gold transcript
  yet, so no model ranking can be produced here.
- A one-page Apple Vision run (with language correction disabled) also returned a framework
  `nilError` in this sandbox, so no extra candidate was added to the human queue.
- The Indra runner writes a metadata sidecar with model-file, page-image, and manifest SHA-256 hashes
  plus runtime versions so later comparisons can be tied to the exact weights and inputs.

Indra OCR v1 was installed in a temporary Python 3.12 environment, and its 38.6 MB model snapshot
was placed under `/private/tmp`; neither was added to the project environment or Git. To reproduce
the local setup in a separate environment:

```bash
uv venv --python 3.12 data/private/indra-venv
uv pip install --python data/private/indra-venv/bin/python indra-ocr onnxruntime huggingface_hub
data/private/indra-venv/bin/hf download ANZ-Innovation/indra-v1 \
  --local-dir data/private/models/indra-v1
```

The model card describes a modified OpenRAIL license. Keep it as a research candidate until the
license terms are reviewed for the intended deployment.

In a dedicated optional environment, install `paddleocr>=3.7,<4`, then install a Paddle inference
runtime compatible with the host platform following the official [PaddleOCR quick start](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/quick_start.en.md).
Download PP-OCRv6 weights in a controlled environment and point the runner at those local folders.

To run it on the existing 300-page pilot after the local runtime and weights are installed:

```bash
PYTHONPATH=src python audits/pii_fulltext/run_paddle_v6.py \
  --manifest data/private/fulltext/independent_audit_300/manifest.tsv \
  --image-dir data/private/fulltext/independent_audit_300/images \
  --detection-model data/private/models/PP-OCRv6_det \
  --recognition-model data/private/models/PP-OCRv6_rec \
  --out data/private/fulltext/paddle_pilot.jsonl

PYTHONPATH=src python audits/pii_fulltext/make_ocr_review_queue.py \
  --primary data/private/fulltext/ocr_pilot_primary.jsonl \
  --verification data/private/fulltext/ocr_pilot_tesseract.jsonl \
  --paddle data/private/fulltext/paddle_pilot.jsonl \
  --sample-map data/private/fulltext/independent_audit_300/sample.tsv \
  --out data/private/fulltext/ocr_pilot_review_queue.jsonl \
  --tsv-out data/private/fulltext/ocr_pilot_review_queue.tsv

PYTHONPATH=src python audits/pii_fulltext/run_indra_v1.py \
  --manifest data/private/fulltext/independent_audit_300/manifest.tsv \
  --sample-map data/private/fulltext/independent_audit_300/sample.tsv \
  --image-dir data/private/fulltext/independent_audit_300/images \
  --model-dir data/private/models/indra-v1 \
  --out data/private/fulltext/indra_pilot.jsonl
```

This also writes `indra_pilot.metadata.json` next to the candidate output. It contains checksums and
runtime versions, not OCR text.

```bash
PYTHONPATH=src python audits/pii_fulltext/make_ocr_review_queue.py \
  --primary data/private/fulltext/ocr_pilot_primary.jsonl \
  --verification data/private/fulltext/ocr_pilot_tesseract.jsonl \
  --indra data/private/fulltext/indra_pilot.jsonl \
  --sample-map data/private/fulltext/independent_audit_300/sample.tsv \
  --out data/private/fulltext/ocr_pilot_review_queue_indra.jsonl \
  --tsv-out data/private/fulltext/ocr_pilot_review_queue_indra.tsv

python audits/pii_fulltext/make_ocr_review_app.py --queue data/private/fulltext/ocr_pilot_review_queue_indra.jsonl --image-dir data/private/fulltext/independent_audit_300/images --out data/private/fulltext/ocr_review_indra.html
# Open the private HTML file, review every page, download ocr_pilot_reviewed.jsonl, and place it under data/private/fulltext.

python audits/pii_fulltext/finalize_ocr_review.py \
  --queue data/private/fulltext/ocr_pilot_reviewed.jsonl \
  --out data/private/fulltext/pages_human_verified.jsonl

PYTHONPATH=src python audits/pii_fulltext/evaluate_ocr.py \
  --gold data/private/fulltext/pages_human_verified.jsonl \
  --candidate primary=data/private/fulltext/ocr_pilot_primary.jsonl \
  --candidate tesseract=data/private/fulltext/ocr_pilot_tesseract.jsonl \
  --candidate indra=data/private/fulltext/indra_pilot.jsonl \
  --out data/private/fulltext/ocr_pilot_scores.json
```

The scoring command intentionally fails until every gold page has a named human reviewer and a
finalized decision. Keep the score JSON under `data/private/`; it contains only aggregate metrics,
but the aligned gold and candidate transcripts are private source material.

## Validation gate before adoption

1. A human reviews the 300-page pilot TSV against the page images and finalizes a private gold
   transcript.
2. Run SenOCR-Vi, Indra OCR v1 (including a frozen preprocessing variant), Apple Vision, Tesseract,
   and any dictionary-validated PP-OCR model
   on the exact same images. Use `evaluate_ocr.py` for CER, CER without diacritics, WER, page exact
   match, latency (from candidate records), and strata. Report exact-match separately for dates,
   document numbers, names, and amounts where those fields can be aligned reliably.
3. Bootstrap confidence intervals by page and freeze a held-out set before tuning. Keep the current
   engine unless a candidate improves its target strata without increasing silent critical-field
   errors. Require independent replication on another source batch before claiming SOTA.
4. Expand by frozen batches. Human-reviewed corrections stay private and must not enter model
   training unless a separate data-rights review allows it.
