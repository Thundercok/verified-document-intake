"""In-sample cost of rule R (v13) on batches already scored, from the files on disk.

Reads each batch's scan_rows.json (written by run_scans.py, with v12's accepts and their truth) and
fulltext.jsonl (fulltext.swift output), applies rule R exactly as run_scans.py does, and prints the
PREREG table. Also lists the wrong reads of earlier versions (v4-v11) that R would have removed.

    .venv/bin/python audits/real_scans/insample13.py 1 2 3 4 5 6 7 8 12
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR))
spec = importlib.util.spec_from_file_location("run_scans", DIR / "run_scans.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def batch_dir(b: int) -> Path:
    return Path("data/private/vbcp" if b == 1 else f"data/private/vbcp{b}")


def load(b: int) -> tuple[list[dict], dict[int, list[dict]]]:
    os.environ["VBCP_DIR"] = str(batch_dir(b))
    R.PRIV = batch_dir(b)
    return json.loads((batch_dir(b) / "scan_rows.json").read_text(encoding="utf-8")), R.load_fulltext()


def main() -> None:
    batches = [int(b) for b in sys.argv[1:]]
    head = "| batch | " + " | ".join(map(str, batches)) + " | all |"
    cells: dict[str, list[str]] = {k: [] for k in ("v12", "v13", "ft")}
    tot = {"n": 0, "v12": 0, "v13": 0, "multi": 0, "ft": 0}
    removed, earlier = [], []
    for b in batches:
        rows, ft = load(b)
        a12 = [x for x in rows if x["v12"]["num"]]
        multi = [x for x in a12 if (x["r"].get("pages") or 0) > 1]
        kept = 0
        for x in a12:
            if R.apply_r(x["v12"]["num"], x["v12"]["date"], R.mentions13(ft.get(x["id"], []))):
                kept += 1
            else:
                removed.append((b, x["id"], x["v12"]["num"], x["v12"]["date"], x["v12"]["ok_page"]))
        for x in rows:  # earlier versions' wrong reads, scored on the read before any removal
            for k in ("v4", "v5", "v6", "v7", "v8", "v9", "v10", "v11"):
                v = x.get(k) or {}
                num = v.get("num") or v.get("register_num") or v.get("veto_num")
                if num and v.get("date") and v.get("ok_page") is False:
                    if x["id"] in ft:
                        earlier.append((b, x["id"], k, num, not R.apply_r(num, v["date"], R.mentions13(ft[x["id"]]))))
                    break
        n = len(rows)
        cells["v12"].append(f"{len(a12) / n:.1%}")
        cells["v13"].append(f"{kept / n:.1%}")
        cells["ft"].append(f"{sum(x['id'] in ft for x in multi)}/{len(multi)}")
        for k, v in (("n", n), ("v12", len(a12)), ("v13", kept), ("multi", len(multi))):
            tot[k] += v
        tot["ft"] += sum(x["id"] in ft for x in multi)
    print(head)
    print("|---|" + "---|" * (len(batches) + 1))
    print("| v12 accepted | " + " | ".join(cells["v12"]) + f" | {tot['v12']:,} |")
    print("| v13 accepted | " + " | ".join(cells["v13"]) + f" | {tot['v13']:,} |")
    print("| multi-page v12 accepts with full text | " + " | ".join(cells["ft"]) + f" | {tot['ft']}/{tot['multi']} |")
    print()
    print(f"Removed by R: {len(removed)}, wrong against the page: {sum(not r[4] for r in removed)}")
    for r in removed:
        print(f"  batch {r[0]} id {r[1]} {r[2]} {tuple(r[3])} {'ok' if r[4] else 'WRONG'}")
    print(f"Earlier versions' wrong reads with full text: {len(earlier)}, removed by R: {sum(bool(e[4]) for e in earlier)}")
    for e in earlier:
        print(f"  batch {e[0]} id {e[1]} {e[2]} {e[3]} {'removed' if e[4] else 'kept'}")


if __name__ == "__main__":
    main()
