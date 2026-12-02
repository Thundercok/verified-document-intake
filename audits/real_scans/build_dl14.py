"""Batch 14's docs.json and download list, as PREREG.md ("Fourteenth batch", Data) defines them.

docs.json: batch 13's, unchanged. dl_list.tsv: batch 13's eligible entries after the last one
downloaded for batch 13 (index > 1662), without any number already scored in batches 1-13.

    .venv/bin/python audits/real_scans/build_dl14.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path("data/private")
LAST13 = 1662


def used_numbers() -> set[str]:
    out = set()
    for b in range(1, 14):
        d = ROOT / ("vbcp" if b == 1 else f"vbcp{b}")
        docs = json.loads((d / "docs.json").read_text(encoding="utf-8"))
        out |= {docs[int(p.stem)]["number"] for p in (d / "pdf").glob("*.pdf")}
    return out


def eligible(lines: list[str], docs: list[dict], used: set[str], last: int) -> list[str]:
    rest = [ln for ln in lines if int(ln.split("\t")[0]) > last]
    return [ln for ln in rest if docs[int(ln.split("\t")[0])]["number"] not in used]


def main() -> None:
    old, new = ROOT / "vbcp13", ROOT / "vbcp14"
    text = (old / "docs.json").read_text(encoding="utf-8")
    lines = (old / "dl_list.tsv").read_text().splitlines()
    keep = eligible(lines, json.loads(text), used_numbers(), LAST13)
    (new / "pdf").mkdir(parents=True, exist_ok=True)
    (new / "docs.json").write_text(text, encoding="utf-8")
    (new / "dl_list.tsv").write_text("\n".join(keep) + "\n")
    print(f"{len(keep)} eligible of {sum(int(ln.split(chr(9))[0]) > LAST13 for ln in lines)} after index {LAST13}")


if __name__ == "__main__":
    main()
