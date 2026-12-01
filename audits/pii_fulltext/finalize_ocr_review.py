"""Finalize a private transcript only after a person reviews every page."""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path


QUEUE = Path("data/private/fulltext/ocr_review_queue.jsonl")
OUTPUT = Path("data/private/fulltext/pages_human_verified.jsonl")
FIELD_NAMES = {"document_number", "issue_date", "issuer", "signer", "amount"}


def _invalid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError):
        return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--queue", type=Path, default=QUEUE)
    ap.add_argument("--out", type=Path, default=OUTPUT)
    args = ap.parse_args()
    if args.queue.suffix.lower() == ".tsv":
        with args.queue.open(encoding="utf-8", newline="") as fh:
            records = list(csv.DictReader(fh, delimiter="\t"))
    else:
        records = [json.loads(line) for line in args.queue.open(encoding="utf-8") if line.strip()]
    pending = [r for r in records if r.get("status") not in {"approved", "corrected"}]
    invalid = [
        r for r in records
        if r.get("status") == "approved" and (
            r.get("selected_engine") not in {"primary", "tesseract", "paddle", "indra"}
            or r.get("selected_engine") == "primary" and not r.get("primary_text", "").strip()
            or r.get("selected_engine") == "tesseract" and (
                r.get("verification_source") != "tesseract"
                or not r.get("verification_text", "").strip()
            )
            or r.get("selected_engine") == "paddle" and (
                r.get("paddle_source") != "paddle" or not r.get("paddle_text", "").strip()
            )
            or r.get("selected_engine") == "indra" and (
                r.get("indra_source") != "indra" or not r.get("indra_text", "").strip()
            )
        )
        or r.get("status") == "corrected" and (
            not isinstance(r.get("corrected_text"), str) or not r["corrected_text"].strip()
        )
        or r.get("reviewer_type") != "human"
        or r.get("fields_reviewed") is True and (
            not isinstance(r.get("fields"), dict)
            or set(r["fields"]) != FIELD_NAMES
            or any(not isinstance(value, str) for value in r["fields"].values())
        )
        or not isinstance(r.get("reviewer"), str)
        or not r["reviewer"].strip()
        or not isinstance(r.get("reviewed_at"), str)
        or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["reviewed_at"])
        or _invalid_date(r.get("reviewed_at", ""))
    ]
    if pending or invalid:
        raise SystemExit(
            f"review incomplete: {len(pending)} pending/unreadable pages, {len(invalid)} invalid decisions"
        )

    with args.out.open("w", encoding="utf-8") as out:
        for r in records:
            if r["status"] == "corrected":
                text, source = r["corrected_text"], "human_corrected"
            elif r["selected_engine"] == "tesseract":
                text, source = r["verification_text"], "human_approved_tesseract"
            elif r["selected_engine"] == "paddle":
                text, source = r["paddle_text"], "human_approved_paddleocr_v6"
            elif r["selected_engine"] == "indra":
                text, source = r["indra_text"], "human_approved_indra_v1"
            else:
                text, source = r["primary_text"], "human_approved_primary"
            row = {
                "doc_id": r["doc_id"], "page": r["page"], "pages": r["pages"],
                "source": source, "text": text,
                "reviewer_type": r["reviewer_type"], "reviewer": r["reviewer"],
                "reviewed_at": r["reviewed_at"],
            }
            if r.get("fields_reviewed") is True:
                row["fields_reviewed"] = True
                row["fields"] = {name: r["fields"][name].strip() for name in sorted(FIELD_NAMES)}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(records)} human-verified private page transcripts to {args.out}")


if __name__ == "__main__":
    main()
