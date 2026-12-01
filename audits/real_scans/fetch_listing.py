"""List documents (number, date, PDF links, first-PDF size) from vanban.chinhphu.vn listing pages.

The site ignores `?page=N` on GET (it always serves page 1) and rejects a postback that jumps to a
page its pager does not show, so pages are walked one postback at a time from page 2, 1 request per
second. Only pages FIRST..LAST are kept. Metadata and HEAD requests only; no PDF is downloaded.

Documents whose number is in any `--exclude` batch's docs.json are dropped, then duplicates within
the fetched pages. Output: a JSON list of {number, date, pdfs, sizes} (sizes: first PDF only, -1 on
error), in listing order.

    .venv/bin/python audits/real_scans/fetch_listing.py 216 250 data/private/vbcp13/new_docs.json \
        --exclude data/private/vbcp data/private/vbcp2 ... data/private/vbcp12
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://vanban.chinhphu.vn/he-thong-van-ban"
UA = {"User-Agent": "Mozilla/5.0 (research crawler, 1 req/s)"}
PAGER = "ctrl_191017_163$grvDocument"


def get(url: str = URL, data: bytes | None = None, method: str | None = None) -> tuple:
    for k in range(6):  # the site answers 504 at times; back off and retry
        try:
            req = urllib.request.Request(url, data=data, headers=UA, method=method)
            with urllib.request.urlopen(req, timeout=90) as r:  # read inside the retry: bodies time out too
                return r.headers, r.read()
        except Exception as e:  # noqa: BLE001
            print("retry", k, e, flush=True)
            time.sleep(15 * (k + 1))
    raise SystemExit("site unreachable")


def parse(s: str) -> list[dict]:
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S):
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", r))
        m = re.search(r"\| ([0-9][^|]*?/[^|]*?) \| \| (\d\d/\d\d/\d{4})", txt)
        pdfs = re.findall(r'href="(https://datafiles[^"]+\.pdf)"', r)
        if m and pdfs:
            out.append({"number": html.unescape(m.group(1).strip()), "date": m.group(2), "pdfs": pdfs})
    return out


def hidden(s: str) -> dict[str, str]:
    pat = r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"'
    return {html.unescape(n): html.unescape(v) for n, v in re.findall(pat, s)}


def walk(first: int, last: int) -> list[dict]:
    s = get()[1].decode("utf-8")
    docs = parse(s) if first <= 1 else []
    for p in range(2, last + 1):
        time.sleep(1)
        form = hidden(s) | {"__EVENTTARGET": PAGER, "__EVENTARGUMENT": f"Page${p}"}
        s = get(data=urllib.parse.urlencode(form).encode())[1].decode("utf-8")
        new = parse(s)
        print("page", p, len(new), new[0]["number"] if new else None, flush=True)
        if not new:
            raise SystemExit(f"page {p} parsed empty; the pager or the markup changed")
        if p >= first:
            docs += new
    return docs


def first_size(url: str) -> int:
    try:
        return int(get(url, method="HEAD")[0].get("Content-Length") or 0)
    except SystemExit:
        return -1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("out", type=Path)
    ap.add_argument("--exclude", nargs="*", type=Path, default=[])
    a = ap.parse_args()
    old = {d["number"] for b in a.exclude for d in json.loads((b / "docs.json").read_text(encoding="utf-8"))}
    docs = walk(a.first, a.last)
    print("fetched", len(docs), "| overlap with excluded batches:", sum(d["number"] in old for d in docs))
    seen: set[str] = set()
    uniq = []
    for d in docs:
        if d["number"] not in old and d["number"] not in seen:
            seen.add(d["number"])
            uniq.append(d)
    for d in uniq:
        time.sleep(0.5)
        d["sizes"] = [first_size(d["pdfs"][0])]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(uniq, ensure_ascii=False, indent=1), encoding="utf-8")
    mb = sum(d["sizes"][0] for d in uniq if d["sizes"][0] > 0) / 1e6
    print(len(uniq), "docs; first PDFs", round(mb, 1), "MB; dates", uniq[-1]["date"], "->", uniq[0]["date"])


if __name__ == "__main__":
    main()
