# Developer & Privacy Guide

This guide describes the repository as it exists today: a local TypeScript/React research workbench with an Express API and deterministic Vietnamese field verifiers.

It replaces older integration notes that referred to a Python `document_intake` package. That package is not present in the current repository tree.

## 1. Environment setup

Requirements:

- Node.js 22 or newer
- npm

Install dependencies and start the development server:

```bash
npm install
npm run dev
```

The app is served at `http://localhost:3000` by default.

Run the same checks used by CI:

```bash
npm run lint
npm run build
```

Run `npm test` for the core verifier contract tests. Type-checking and a successful build are separate checks, not substitutes for behavioral tests.

## 2. Application boundaries

- `server.ts` serves the API, loads the checked-in corpus/benchmark artifacts, and mounts Vite in development or `dist/` in production.
- `src/lib/verify/` contains deterministic parsing and verification logic.
- `src/components/` contains the four workbench areas: verification, corpus exploration, audit benchmarks, and form coverage.
- `src/data/` contains research data presented by the UI.
- `audits/` and `dataset/` are research artifacts; their documentation and limitations are part of the evidence, not optional marketing material.

The current workbench is not an OCR engine and does not process arbitrary uploaded PDFs end to end. Do not imply that the UI's deterministic checks independently establish that an OCR candidate matches the source image.

## 3. API contracts

The core verifier contracts have Node test-runner coverage in `tests/verify.test.ts`. Extend this suite when changing parsing, normalization, or gate behavior.\n\nThe current API routes are:

- `GET /api/health`
- `GET /api/overview`
- `GET /api/dataset`
- `GET /api/benchmarks/ocr`
- `POST /api/verify`

The verification endpoint dispatches on `kind`:

- `cccd`
- `mst_amount`
- `date_address`
- `pdf_text`

When changing these contracts, update the corresponding UI caller and keep invalid input behavior explicit. A deterministic consistency check is not the same thing as source-grounded verification.

## 4. Privacy and safe handling

- Never commit real citizen records, CCCD numbers, birth certificates, or unredacted scans.
- Keep private scans and raw outputs outside version control.
- Use synthetic or properly anonymized fixtures in public examples and CI.
- Review staged files before every commit. Existing `.gitignore` patterns reduce accidental inclusion but do not guarantee that sensitive material is absent.
- The server binds to `127.0.0.1` by default. Setting `HOST=0.0.0.0` exposes it on all network interfaces; do not do this on an untrusted network because the API has no authentication or authorization.
- The HTML page currently requests fonts from Google Fonts. If a fully offline browser experience is required, vendor an appropriately licensed font or use system fonts and remove the external font request.

## 5. Research integrity

Keep preregistration, raw audit provenance, aggregate results, and limitations together. Do not silently rewrite historical results when a scoring rule changes; record the change and retain the prior interpretation where it matters.

In particular:

- Report failed certification and coverage shortfalls.
- Distinguish OCR-engine agreement from independent ground truth.
- Separate synthetic QR tests from evaluation on real cards.
- Do not generalize from one passing batch to unseen document populations.
- Keep legal, privacy, and production-readiness claims within the evidence actually reviewed.
