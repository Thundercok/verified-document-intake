"""Batch 13's docs.json and eligible download list, as PREREG.md (v13, Data) defines them.

docs.json: batch 12's listing (vbcp12/docs.json, indexes unchanged) followed by fetch_listing.py's
output for pages 216 onward, so every PDF keeps the index it already had. dl_list.tsv: batch 12's
eligible entries after the last one downloaded for batch 12 (index > 1084), then the new documents
whose first PDF is 0 < size <= 5,000,000 bytes, in listing order. Lines are "index<TAB>url".

    .venv/bin/python audits/real_scans/build_dl13.py
"""

from __future__ import annotations

import json
from pathlib import Path

P12, P13 = Path("data/private/vbcp12"), Path("data/private/vbcp13")
LAST12 = 1084
MAX_BYTES = 5_000_000


def main() -> None:
    base = json.loads((P12 / "docs.json").read_text(encoding="utf-8"))
    new = json.loads((P13 / "new_docs.json").read_text(encoding="utf-8"))
    nums = {d["number"] for d in base}
    assert not nums & {d["number"] for d in new}, "new pages repeat batch 12's listing"
    carried = [ln for ln in (P12 / "dl_list.tsv").read_text().splitlines() if int(ln.split("\t")[0]) > LAST12]
    fresh = [f"{len(base) + i}\t{d['pdfs'][0]}" for i, d in enumerate(new) if 0 < d["sizes"][0] <= MAX_BYTES]
    (P13 / "docs.json").write_text(json.dumps(base + new, ensure_ascii=False, indent=1), encoding="utf-8")
    (P13 / "dl_list.tsv").write_text("\n".join(carried + fresh) + "\n")
    print(f"carried {len(carried)} + new eligible {len(fresh)}/{len(new)} = {len(carried) + len(fresh)}")


if __name__ == "__main__":
    main()
