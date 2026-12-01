"""Personal-data screen over the full text of every VBCP-NumDate page (see README.md).

Input: data/private/fulltext/pages.jsonl from fulltext.swift (one line per page: doc_id, page,
source = layer | ocr | error, text). Output:
- data/private/fulltext/flags.json: per flagged document, the categories with page numbers and
  masked snippets (private: the snippets can hold names);
- dataset/pii_fulltext.json: per screened document, the categories and pages only, no text. This is
  what build.py puts in the release;
- with --md, an aggregate report.

A category fires only on a *value*: "Ngày sinh: ......" in a blank form template does not fire,
"sinh ngày 12/03/1985" does. Categories:
- id_number: a 12-digit run with a valid CCCD structure, or a number after CCCD/CMND/căn cước/hộ chiếu;
- birth_date: a date or year after sinh ngày / ngày sinh / năm sinh / sinh năm;
- residence: an address after thường trú / nơi cư trú / trú tại / chỗ ở hiện nay / quê quán;
- person_status: nationality grants or withdrawals, pardons, convictions (decisions about named people).

Usage: uv run python audits/pii_fulltext/screen.py [--md audits/pii_fulltext/RESULTS.md]
"""

from __future__ import annotations

import argparse
import collections
import difflib
import json
import re
import unicodedata
from pathlib import Path

from document_intake.verify import Verdict, check_cccd_format

PAGES = Path("data/private/fulltext/pages.jsonl")
FLAGS = Path("data/private/fulltext/flags.json")
PUBLIC = Path("dataset/pii_fulltext.json")
INDEX = Path("dataset/vbcp-numdate/documents.jsonl")

SEP = r"[\s:,.\-–]*"
DATE_VALUE = r"(?:\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*(?:19|20)\d{2}|(?:19|20)\d{2}\b)"
ADDRESS_VALUE = r"(?:số\s*\d|\d+[A-Za-z]?\s*,|thôn|ấp|bản|tổ\s*\d|khu phố|xóm|phường|xã|thị trấn)"
PATTERNS = {
    "id_number": re.compile(
        r"(?:căn cước(?: công dân)?|CCCD|CMND|CMTND|chứng minh nhân dân|hộ chiếu|định danh cá nhân)"
        rf"(?:\s*số)?{SEP}([A-Z]?\d[\d\s]{{6,14}}\d)",
        re.IGNORECASE,
    ),
    "birth_date": re.compile(rf"(?:sinh ngày|ngày sinh|năm sinh|sinh năm|ngày, tháng, năm sinh){SEP}{DATE_VALUE}", re.I),
    "residence": re.compile(
        rf"(?:nơi thường trú|thường trú tại|hộ khẩu thường trú|nơi cư trú|hiện cư trú tại|trú tại|chỗ ở hiện nay"
        rf"|quê quán){SEP}{ADDRESS_VALUE}",
        re.IGNORECASE,
    ),
    "person_status": re.compile(
        r"(?:cho|được)\s+(?:nhập|thôi|trở lại)\s+quốc tịch|đặc xá cho|danh sách người được đặc xá|bị kết án|phạm nhân",
        re.IGNORECASE,
    ),
}
DIGITS12 = re.compile(r"(?<!\d)(\d{12})(?!\d)")


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def mask(s: str) -> str:
    """Keep the shape of a value, hide all but its last two digits."""
    return re.sub(r"\d(?=[\d\s/.\-]*\d{2}(?!\d))", "•", s)


def screen_text(text: str) -> dict[str, list[str]]:
    text = nfc(text)
    hits: dict[str, list[str]] = collections.defaultdict(list)
    for name, pat in PATTERNS.items():
        for m in pat.finditer(text):
            hits[name].append(mask(text[max(0, m.start() - 60) : m.end() + 40].replace("\n", " ")))
    for m in DIGITS12.finditer(text):
        if check_cccd_format(m.group(1)).verdict is Verdict.MATCH:
            hits["id_number"].append(mask(text[max(0, m.start() - 60) : m.end() + 20].replace("\n", " ")))
    return dict(hits)


def comparison_form(text: str) -> str:
    return "".join(c.casefold() for c in nfc(text) if c.isalnum())


def screen(pages_path: Path, verification_path: Path) -> tuple[dict, dict, collections.Counter]:
    flags: dict[str, dict[str, dict]] = {}
    seen: dict[str, dict] = {}
    sources: collections.Counter = collections.Counter()
    with open(pages_path, encoding="utf-8") as fh:
        for p in map(json.loads, fh):
            sources[p["source"]] += 1
            doc = seen.setdefault(p["doc_id"], {
                "pages": p["pages"], "read": 0, "errors": 0, "page_numbers": [],
                "sources": collections.Counter(), "verification_read": 0, "verification_errors": 0,
                "primary_text": {}, "primary_page_sources": {},
                "verification_disagreement_pages": [], "verification_same_engine_pages": [],
            })
            if p["pages"] != doc["pages"]:
                raise ValueError(f"inconsistent page count for {p['doc_id']}")
            doc["page_numbers"].append(p["page"])
            doc["sources"][p["source"]] += 1
            doc["read"] += p["source"] != "error"
            doc["errors"] += p["source"] == "error"
            doc["primary_text"][p["page"]] = p["text"]
            doc["primary_page_sources"][p["page"]] = p["source"]
            for cat, snippets in screen_text(p["text"]).items():
                entry = flags.setdefault(p["doc_id"], {}).setdefault(cat, {"pages": [], "snippets": []})
                entry["pages"].append(p["page"])
                entry["snippets"] += snippets[:3]
    for doc_id, doc in seen.items():
        expected = list(range(1, doc["pages"] + 1))
        if sorted(doc["page_numbers"]) != expected:
            raise ValueError(f"missing or duplicate pages for {doc_id}")

    verification_sources: collections.Counter = collections.Counter()
    verification_seen: set[tuple[str, int]] = set()
    with verification_path.open(encoding="utf-8") as fh:
        for p in map(json.loads, fh):
            key = (p["doc_id"], p["page"])
            if p["doc_id"] not in seen or p["page"] not in range(1, seen[p["doc_id"]]["pages"] + 1):
                raise ValueError(f"unexpected verification page {p['doc_id']}:{p['page']}")
            if key in verification_seen:
                raise ValueError(f"duplicate verification page {p['doc_id']}:{p['page']}")
            verification_seen.add(key)
            verification_sources[p["source"]] += 1
            seen[p["doc_id"]]["verification_read"] += p["source"] == "tesseract"
            seen[p["doc_id"]]["verification_errors"] += p["source"] != "tesseract"
            if p["source"] == "tesseract" and seen[p["doc_id"]]["primary_page_sources"][p["page"]] == "tesseract":
                seen[p["doc_id"]]["verification_same_engine_pages"].append(p["page"])
            if p["source"] == "tesseract":
                primary = comparison_form(seen[p["doc_id"]]["primary_text"][p["page"]])
                verifier = comparison_form(p["text"])
                similarity = difflib.SequenceMatcher(None, primary, verifier).ratio()
                if not primary or similarity < 0.90:
                    seen[p["doc_id"]]["verification_disagreement_pages"].append(p["page"])
            for cat, snippets in screen_text(p["text"]).items():
                entry = flags.setdefault(p["doc_id"], {}).setdefault(cat, {"pages": [], "snippets": []})
                entry["pages"].append(p["page"])
                entry["snippets"] += snippets[:3]
    expected_verification = {
        (doc_id, page)
        for doc_id, doc in seen.items()
        for page in range(1, doc["pages"] + 1)
    }
    if verification_seen != expected_verification:
        missing = len(expected_verification - verification_seen)
        extra = len(verification_seen - expected_verification)
        raise ValueError(f"Tesseract verification inventory mismatch: {missing} missing, {extra} extra pages")
    return flags, seen, sources


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pages", type=Path, default=PAGES)
    ap.add_argument(
        "--verification", type=Path,
        default=Path("data/private/fulltext/tesseract_verification.jsonl"),
    )
    ap.add_argument("--md", type=Path)
    args = ap.parse_args()

    flags, seen, sources = screen(args.pages, args.verification)
    FLAGS.write_text(json.dumps(flags, ensure_ascii=False, indent=1), encoding="utf-8")
    public = {
        d: {
            "screen": "fulltext-v2",
            "pages_read": s["read"],
            "pages_unread": s["errors"],
            "page_sources": dict(sorted(s["sources"].items())),
            "verification_engine": "tesseract-vie",
            "verification_pages_read": s["verification_read"],
            "verification_pages_unread": s["verification_errors"],
            "verification_disagreement_pages": sorted(set(s["verification_disagreement_pages"])),
            "verification_same_engine_pages": sorted(set(s["verification_same_engine_pages"])),
            "flags": {c: sorted(set(v["pages"])) for c, v in sorted(flags.get(d, {}).items())},
        }
        for d, s in sorted(seen.items())
    }
    PUBLIC.write_text(json.dumps(public, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    docs = {d["doc_id"]: d for d in map(json.loads, INDEX.open(encoding="utf-8"))}
    by_cat = collections.Counter(c for f in flags.values() for c in f)
    by_type: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for d, f in flags.items():
        for c in f:
            by_type[c][docs[d]["doc_type"]] += 1
    lines = [
        f"Documents screened: {len(seen)} of {len(docs)}; pages: {sum(sources.values())} "
        f"(text layer {sources['layer']}, Vision OCR {sources['ocr']}, "
        f"Tesseract fallback {sources['tesseract']}, manual review {sources['manual_review']}, "
        f"unreadable {sources['error']}); Tesseract second read "
        f"{sum(s['verification_read'] for s in seen.values())} readable, "
        f"{sum(s['verification_errors'] for s in seen.values())} unreadable).",
        f"Documents with at least one flag: {len(flags)}.",
        "",
        "| Category | Documents | Most common types |",
        "|---|---:|---|",
    ]
    for c in PATTERNS:
        top = ", ".join(f"{t} {n}" for t, n in by_type[c].most_common(5))
        lines.append(f"| `{c}` | {by_cat[c]} | {top} |")
    report = "\n".join(lines) + "\n"
    print(report)
    if args.md:
        args.md.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
