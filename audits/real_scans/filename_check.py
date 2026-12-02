"""Leading number of each primary accept against the first digit run of its PDF's file name.

The file name on datafiles.chinhphu.vn ("337-btc.signed.pdf") is typed by the publisher, apart from
the listing and from any reader of the page. Batch k is scored with version vk (batch 3: v3). Reads
each batch's scan_rows.json and docs.json; prints the counts and every accept where the two differ.
Descriptive only (PREREG.md, "Second reader of the truth"): no version uses it.

    .venv/bin/python audits/real_scans/filename_check.py 4 5 6 7 8 9 10 11 12 13
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def batch_dir(b: int) -> Path:
    return Path("data/private/vbcp" if b == 1 else f"data/private/vbcp{b}")


def file_number(url: str) -> int | None:
    m = re.match(r"\d+", url.rsplit("/", 1)[-1])
    return int(m.group(0)) if m else None


def lead(num: str) -> int:
    return int(re.match(r"\d+", num).group(0))


def check(rows: list[dict], docs: list[dict], key: str) -> tuple[int, int, list[dict]]:
    """(accepts, accepts with a number in the file name, the ones that differ)."""
    acc = [x for x in rows if x[key]["num"] and not x[key].get("full")]  # full: report-only re-read (batch 4)
    named, differ = 0, []
    for x in acc:
        fn = file_number(docs[x["id"]]["pdfs"][0])
        if fn is None:
            continue
        named += 1
        if fn != lead(x[key]["num"]):
            differ.append({"id": x["id"], "accept": x[key]["num"], "file": docs[x["id"]]["pdfs"][0].rsplit("/", 1)[-1],
                           "ok_page": x[key].get("ok_page")})
    return len(acc), named, differ


def listing_agreement(rows: list[dict], docs: list[dict]) -> tuple[int, int]:
    """(scored documents with a number in both the listing and the file name, the ones that differ)."""
    pairs = [(file_number(docs[x["id"]]["pdfs"][0]), docs[x["id"]]["number"]) for x in rows]
    pairs = [(f, lead(n)) for f, n in pairs if f is not None and re.match(r"\d", n)]
    return len(pairs), sum(f != n for f, n in pairs)


def main() -> None:
    for b in map(int, sys.argv[1:]):
        d = batch_dir(b)
        rows = json.loads((d / "scan_rows.json").read_text(encoding="utf-8"))
        docs = json.loads((d / "docs.json").read_text(encoding="utf-8"))
        n, named, differ = check(rows, docs, f"v{b}")
        wrong = sum(not x[f"v{b}"]["ok_page"] for x in rows if x[f"v{b}"]["num"] and not x[f"v{b}"].get("full"))
        caught = sum(x["ok_page"] is False for x in differ)
        print(f"batch {b}: {n} accepts, {named} with a file-name number, {len(differ)} differ "
              f"({caught} of {wrong} wrong accepts)")
        both, off = listing_agreement(rows, docs)
        print(f"  file name against the listing's own number: {both} documents, {off} differ")
        for x in differ:
            print(f"  id {x['id']}: accept {x['accept']}, file {x['file']}, "
                  f"{'WRONG' if x['ok_page'] is False else 'scored right'}")


if __name__ == "__main__":
    main()
