# Verified Document Intake

A local research workbench for **selective verification of Vietnamese administrative documents**.

The core idea is to avoid silently accepting plausible-looking extracted values when the evidence is weak. Deterministic field checks return explicit match, mismatch, or undetermined results; the surrounding workbench exposes corpus records, audit outcomes, and coverage summaries.

> **Status:** research software and a local workbench, not a production document-processing service. The repository does not contain the older Python `document_intake` package or a general end-to-end OCR pipeline for arbitrary uploaded documents.

## What is included

- **Verification Workbench:** deterministic checks for CCCD/identity-number consistency, tax codes, numeric and written amounts, dates, addresses, and copied PDF text.
- **VBCP-NumDate Corpus:** browse document metadata, portal labels, text-layer availability, and recorded gate decisions.
- **OCR & Gate Audits:** inspect real-scan evaluation, OCR benchmarks, and accept/abstain decisions.
- **Form Coverage:** explore critical-field coverage and province-merger mappings represented in the research data.
- **Local API:** health, overview, dataset, OCR benchmark, and verifier endpoints.

The verifier distinguishes missing evidence from contradictory evidence: empty fields are undetermined, while present but unparseable values can be rejected. An API acceptance is not a legal or production certification.

## Run locally

### Requirements

- Node.js 22+
- npm

~~~bash
git clone https://github.com/Thundercok/verified-document-intake.git
cd verified-document-intake
npm ci
npm run dev
~~~

Open http://localhost:3000.

The development server binds to 127.0.0.1 by default. It has no authentication. Do not expose it to an untrusted network.

Sections have their own links: `/#dataset` (corpus), `/#audits`, `/#coverage`; the verifier is `/`.

To serve the production build instead of the Vite dev server:

~~~bash
npm run build
npm start
~~~

`PORT` (default 3000; 0 picks a free port, and the one used is printed) and `HOST` (default 127.0.0.1) set where either server listens, e.g. `PORT=8080 npm run dev`.

### Checks

~~~bash
npm run lint
npm test
npm run build
~~~

The GitHub Actions workflow also runs the Python training-data and audit-script test jobs. Their dependencies and commands are defined in .github/workflows/ci.yml.

## API

The local server exposes:

| Endpoint | Purpose |
| --- | --- |
| GET /api/health | Process and dataset-load status |
| GET /api/overview | Corpus, audit, and coverage summaries |
| GET /api/dataset | Paginated corpus records and filters |
| GET /api/benchmarks/ocr | OCR benchmark metrics |
| POST /api/verify | Deterministic verifier groups |

POST /api/verify accepts JSON with a kind and payload. Supported kinds are cccd, mst_amount, date_address, and pdf_text. The payload fields and response shape are listed in [docs/GUIDE.md](docs/GUIDE.md#3-api-contracts) and covered by API tests.

Example:

~~~bash
curl http://localhost:3000/api/health
curl http://localhost:3000/api/overview

curl -X POST http://localhost:3000/api/verify \
  -H 'Content-Type: application/json' \
  -d '{"kind":"pdf_text","payload":{"text":"Example copied PDF text"}}'
~~~

## Research status

The audit record is mixed and intentionally preserved as such.

- Real-scan evaluations include both passing and failed certification attempts, coverage shortfalls, OCR errors, and disagreements between portal listings and document pages.
- The latest recorded batch (14, December 2026) did **not** meet the pre-registered certification threshold: 382 accepts, one wrong accept; one error required at least 388 accepts.
- Of the 12 out-of-sample batches whose certificate was pre-registered (3–14), 7 certified against the page as adjudicated. In 4 of those 7 (batches 5, 8, 11, 13) at least one accepted value disagreed with the portal listing and was ruled correct by reading the page; scored against the listing, those 4 do not certify (3 of 12 would). Batch 13 is the only certification of the current version (v13); the next batch (14) failed. Adjudication was done by agents, not a person. Counts: `audits/real_scans/records/b<N>_v<K>.csv`.
- Across the reported batches, multiple OCR engines made shared errors. Agreement between engines is therefore not proof of correctness.
- Handwriting remains outside the supported target scope after poor measured results.
- The CCCD QR pilot used synthetic payloads, not real-card validation.
- The VBCP-NumDate dataset described here contains metadata and OCR text; it is not a fully human-corrected end-to-end intake benchmark.
- The workbench is not a production safety, privacy, or legal-compliance certification.

Use the audit records as the source of detail:

- [Real-scan audit overview](audits/real_scans/README.md)
- [Real-scan results](audits/real_scans/RESULTS.md)
- [Real-scan preregistration and protocol](audits/real_scans/PREREG.md)
- [Public dataset documentation](dataset/README.md)
- [OCR benchmark protocol](audits/pii_fulltext/OCR_BENCHMARK_PROTOCOL.md)
- [Research plan](docs/RESEARCH_PLAN.md)

The detailed audit tables, batch-level numbers, protocols, and failure analyses belong in those documents rather than being duplicated in this README.

## Privacy and deployment

- Do not commit real citizen records, CCCD numbers, birth certificates, or unredacted scans.
- Keep private scans and raw outputs outside version control. A gitignore rule is not a privacy review.
- The server binds to loopback by default. Setting HOST=0.0.0.0 exposes it on all network interfaces; the API has no authentication or authorization.
- The HTML entry point loads fonts from Google Fonts, so the browser may make an external request even though verifier logic runs locally.

## Repository map

~~~text
src/                  # React workbench and deterministic TypeScript verifiers
server.ts             # Express API and Vite/production server
audits/               # Preregistrations, results, and benchmark artifacts
dataset/              # VBCP-NumDate metadata and OCR-text artifacts
training/             # Python KIE data preparation and tests
docs/                 # Research plan and development/privacy notes
reports/              # Research reports
research_notes/       # Supporting research notes
~~~

Some older audit READMEs refer to scripts that are not on the current main branch; they identify the historical commit where those scripts were retained. Check the relevant audit README before copying an old command.

## License

MIT. See [LICENSE](LICENSE).
