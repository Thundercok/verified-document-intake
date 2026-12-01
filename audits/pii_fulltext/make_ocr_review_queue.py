"""Create a private page-level queue where the two full-page OCR reads disagree."""

from __future__ import annotations

import argparse
import csv
import json
import difflib
import unicodedata
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--primary", type=Path, default=Path("data/private/fulltext/pages_final_reviewed.jsonl"))
    ap.add_argument("--verification", type=Path, default=Path("data/private/fulltext/tesseract_verification.jsonl"))
    ap.add_argument("--paddle", type=Path, help="Optional PP-OCRv6 candidate JSONL")
    ap.add_argument("--indra", type=Path, help="Optional Indra OCR v1 candidate JSONL")
    ap.add_argument("--sample-map", type=Path, help="TSV mapping sample_index to doc_id/page (required with sampled candidates)")
    ap.add_argument("--jobs", type=Path, default=Path("data/private/fulltext/jobs.tsv"))
    ap.add_argument("--out", type=Path, default=Path("data/private/fulltext/ocr_review_queue.jsonl"))
    ap.add_argument("--tsv-out", type=Path)
    args = ap.parse_args()

    paddle, indra = {}, {}
    if args.paddle or args.indra:
        if not args.sample_map:
            raise SystemExit("--sample-map is required when adding a sampled OCR candidate")
        for candidate_path, results, label in (
            (args.paddle, paddle, "PP-OCRv6"), (args.indra, indra, "Indra OCR v1")
        ):
            if not candidate_path:
                continue
            with candidate_path.open(encoding="utf-8") as fh:
                for line in fh:
                    record = json.loads(line)
                    index = int(record["sample_index"])
                    if index in results:
                        raise SystemExit(f"duplicate {label} sample index: {index}")
                    results[index] = record
        sample_index_by_page = {}
        with args.sample_map.open(encoding="utf-8", newline="") as fh:
            for sample in csv.DictReader(fh, delimiter="\t"):
                key = (sample["doc_id"], int(sample["page"]))
                sample_index_by_page[key] = int(sample["sample_index"])
    else:
        sample_index_by_page = {}

    jobs = {}
    with args.jobs.open(encoding="utf-8") as fh:
        for line in fh:
            doc_id, path = line.rstrip("\n").split("\t")
            jobs[doc_id] = path
    pages = {}
    with args.primary.open(encoding="utf-8") as fh:
        for line in fh:
            page = json.loads(line)
            key = (page["doc_id"], page["page"])
            if key in pages:
                raise SystemExit(f"duplicate primary page: {page['doc_id']}:{page['page']}")
            pages[key] = {
                "doc_id": page["doc_id"], "page": page["page"], "pages": page["pages"],
                "pdf_path": jobs[page["doc_id"]], "primary_engine": page["source"],
                "primary_text": page["text"],
            }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pending = 0
    verification_seen = set()
    with args.verification.open(encoding="utf-8") as fh, args.out.open("w", encoding="utf-8") as dest:
        for line in fh:
            second = json.loads(line)
            key = (second["doc_id"], second["page"])
            if key not in pages:
                raise SystemExit(f"unexpected verification page: {second['doc_id']}:{second['page']}")
            if key in verification_seen:
                raise SystemExit(f"duplicate verification page: {second['doc_id']}:{second['page']}")
            verification_seen.add(key)
            row = pages[key]
            sample_index = sample_index_by_page.get(key)
            paddle_result = paddle.get(sample_index) if sample_index is not None else None
            indra_result = indra.get(sample_index) if sample_index is not None else None
            primary_form = "".join(
                c.casefold() for c in unicodedata.normalize("NFC", row["primary_text"]) if c.isalnum()
            )
            second_form = "".join(
                c.casefold() for c in unicodedata.normalize("NFC", second["text"]) if c.isalnum()
            )
            agreement = difflib.SequenceMatcher(
                None, primary_form, second_form
            ).ratio()
            indra_form = "".join(
                c.casefold() for c in unicodedata.normalize("NFC", (indra_result or {}).get("text", "")) if c.isalnum()
            )
            indra_primary_agreement = difflib.SequenceMatcher(None, primary_form, indra_form).ratio() if indra_form else None
            indra_tesseract_agreement = difflib.SequenceMatcher(None, second_form, indra_form).ratio() if indra_form else None
            same_engine = row["primary_engine"] == "tesseract"
            row.update({
                "sample_index": sample_index,
                "verification_engine": "tesseract-vie",
                "verification_source": second["source"],
                "verification_text": second["text"],
                "paddle_engine": "paddleocr-pp-ocrv6-vi" if args.paddle else None,
                "paddle_source": "paddle" if paddle_result and not paddle_result.get("error") else "error" if args.paddle else None,
                "paddle_error": paddle_result.get("error") if paddle_result else "missing" if args.paddle else None,
                "paddle_text": paddle_result.get("full_text", "") if paddle_result else None,
                "indra_engine": "indra-ocr-v1-vi" if args.indra else None,
                "indra_source": "indra" if indra_result and not indra_result.get("error") else "error" if args.indra else None,
                "indra_error": indra_result.get("error") if indra_result else "missing" if args.indra else None,
                "indra_text": indra_result.get("text", "") if indra_result else None,
                "indra_agreement_primary": round(indra_primary_agreement, 4) if indra_primary_agreement is not None else None,
                "indra_agreement_tesseract": round(indra_tesseract_agreement, 4) if indra_tesseract_agreement is not None else None,
                "agreement_ratio": round(agreement, 4),
                "same_engine_read": same_engine,
                "needs_review": same_engine or second["source"] != "tesseract" or not primary_form or agreement < 0.90
                or bool(args.paddle and (not paddle_result or paddle_result.get("error")))
                or bool(args.indra and (
                    not indra_result or indra_result.get("error") or not indra_form
                    or indra_primary_agreement < 0.90 or indra_tesseract_agreement < 0.90
                )),
                "status": "pending",
                "selected_engine": None,
                "corrected_text": None,
                "reviewer_type": "",
                "reviewer": "",
                "reviewed_at": "",
            })
            dest.write(json.dumps(row, ensure_ascii=False) + "\n")
            pending += 1
    if verification_seen != set(pages):
        raise SystemExit(f"review queue incomplete: {len(set(pages) - verification_seen)} pages have no second OCR")
    if args.paddle and set(paddle) != set(sample_index_by_page.values()):
        raise SystemExit(f"PP-OCRv6 inventory mismatch: {len(paddle)} results for {len(sample_index_by_page)} pages")
    if args.indra and set(indra) != set(sample_index_by_page.values()):
        raise SystemExit(f"Indra OCR inventory mismatch: {len(indra)} results for {len(sample_index_by_page)} pages")
    if args.paddle and set(sample_index_by_page) != set(pages):
        raise SystemExit("PP-OCRv6 sample map does not match the primary/verification page inventory")
    if args.tsv_out:
        args.tsv_out.parent.mkdir(parents=True, exist_ok=True)
        with args.tsv_out.open("w", encoding="utf-8", newline="") as fh:
            rows = [json.loads(line) for line in args.out.open(encoding="utf-8") if line.strip()]
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"Created private OCR review records for {pending} pages: {args.out}")


if __name__ == "__main__":
    main()
