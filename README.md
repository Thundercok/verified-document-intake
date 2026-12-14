# Verified Document Intake

A research workbench for **selective verification of Vietnamese administrative documents**.

The project explores a specific safety problem: an OCR or extraction system should not silently accept a plausible-looking value when the evidence is weak. It combines deterministic field checks, explicit accept/abstain decisions, corpus exploration, and audit reporting.

> **Research software, not a production document-processing service.** The repository contains a local web workbench and research artifacts. It does not currently provide the Python `document_intake` package described in some older notes, nor an end-to-end OCR pipeline for arbitrary uploaded documents.

## What is in the workbench?

The app has four areas:

| Area | What it lets you inspect or do |
| --- | --- |
| **Verification Workbench** | Run deterministic checks for Vietnamese identity-number consistency, tax codes, amounts written in digits and words, dates, addresses, and copied PDF text. |
| **VBCP-NumDate Corpus** | Explore document metadata, portal labels, text-layer availability, and recorded gate decisions. |
| **OCR & Gate Audits** | Inspect real-scan risk/coverage results and the separate page-transcription OCR benchmark. |
| **Form Coverage & Reform** | Explore critical-field coverage across administrative form scenarios and the province-merger mapping represented in the research data. |

The server exposes a small JSON API for the workbench:

- `GET /api/health` — process and dataset-load status.
- `GET /api/overview` — corpus, audit, and coverage summaries.
- `GET /api/dataset` — paginated corpus records with optional filters.
- `GET /api/benchmarks/ocr` — OCR benchmark metrics.
- `POST /api/verify` — run one of the deterministic verifier groups.

The verifier API accepts a `kind` and a `payload`. The supported kinds are `cccd`, `mst_amount`, `date_address`, and `pdf_text`.

## Run locally

### Requirements

- Node.js 22 or newer
- npm

### Install and start

```bash
git clone https://github.com/Thundercok/verified-document-intake.git
cd verified-document-intake
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

The development command starts the Express server and mounts Vite middleware. The server listens on `127.0.0.1` by default and uses port `3000`; set `PORT` to change the port. Set `HOST` explicitly only when you intend to expose the workbench to another device on a trusted network. The API has no authentication.

### Verify the build

```bash
npm run lint
npm run build
```

- `npm run lint` runs the TypeScript compiler without emitting files.
- `npm run build` creates the production frontend in `dist/`.
- `npm start` serves the production build after it has been built.

Run `npm test` to execute the core verifier contract tests. The CI workflow runs type-checking, verifier tests, and a production build on Node.js 22.

### API smoke checks

With the server running:

```bash
curl http://localhost:3000/api/health
curl http://localhost:3000/api/overview
```

Example deterministic text-cleanup request:

```bash
curl -X POST http://localhost:3000/api/verify \
  -H 'Content-Type: application/json' \
  -d '{"kind":"pdf_text","payload":{"text":"Example copied PDF text"}}'
```

## How the repository is organized

```text
.
├── .github/workflows/       # CI: type-check and production build
├── audits/                  # Pre-registered protocols, results, and benchmark artifacts
├── dataset/                 # VBCP-NumDate metadata and OCR-text artifacts
├── docs/                    # Research plan and developer/privacy guide
├── research_notes/          # Supporting research notes
├── reports/                 # Research reports
├── training/                # Python KIE data prep: CORD/FUNSD → LayoutLMv3 (see training/README.md)
├── src/
│   ├── components/          # Verification, corpus, audit, and coverage UI
│   ├── data/                # Audit and coverage data used by the UI
│   └── lib/verify/          # Deterministic Vietnamese field verifiers
├── server.ts                # Express API and Vite/production server
├── package.json             # Node scripts and dependencies
└── vite.config.ts           # Vite configuration
```

## Research status and limitations

The research record is intentionally not presented as a clean success story. The real-scan evaluations include both successful and failed certification attempts, coverage shortfalls, shared OCR errors, ground-truth/listing disagreements, and reproducibility limitations.

A few important boundaries:

- The latest real-scan evaluation recorded in the audit summary (batch 14, 2026-12-02) **did not meet the pre-registered certification criterion**. Earlier batches also contain failures; do not generalize a passing batch to all documents.
- Agreement between OCR engines is not proof of correctness: multiple engines have made the same digit or character error.
- Handwriting remains outside the supported target scope after poor measured results.
- Real CCCD QR-card evaluation has not been completed; the reported QR pilot used synthetic payloads.
- The VBCP-NumDate release described by the dataset documentation contains metadata and OCR text, not a validated end-to-end intake dataset with human-corrected labels for every field.
- Results are bounded by the sampled sources, document types, and audit protocols. They are not a production safety or legal-compliance certification.

Start with the source records rather than relying on a headline metric:

- [Real-scan audit overview](audits/real_scans/README.md)
- [Real-scan results](audits/real_scans/RESULTS.md)
- [Real-scan preregistration and protocol](audits/real_scans/PREREG.md)
- [Public dataset documentation](dataset/README.md)
- [OCR benchmark protocol](audits/pii_fulltext/OCR_BENCHMARK_PROTOCOL.md)
- [Research plan](docs/RESEARCH_PLAN.md)

## Privacy and deployment notes

- Do not commit real citizen records, CCCD numbers, birth certificates, or unredacted scans.
- Keep private scans and raw outputs outside version control. The repository's `.gitignore` includes common private-data paths, but **a gitignore rule is not a privacy review**; inspect every file before committing.
- The current app is a local research workbench, not a hardened multi-user service. It binds to loopback by default. Setting `HOST=0.0.0.0` exposes it on all network interfaces; do not do this on an untrusted network because the API has no authentication or authorization.
- The HTML entry point currently loads fonts from Google Fonts, so the browser may make an external request even though the verifier logic runs in the local app.

## Development checks

The GitHub Actions workflow runs:

```bash
npm ci --no-audit --no-fund
npm run lint
npm test
npm run build
```

The `tests/` directory covers core selective-gate, Vietnamese text, amount, date, CCCD, tax-code, and copied-PDF-text contracts. Add regression tests alongside changes to verifier behavior.

## License

MIT. See [LICENSE](LICENSE).
