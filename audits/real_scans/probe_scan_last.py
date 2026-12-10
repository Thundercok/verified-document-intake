"""Read-only feasibility probe: last page of VBHN scans (no text layer) -> render -> tesseract vie -> regex.
Step 1: python audits/real_scans/probe_scan_last.py jobs   (writes work/scan_probe/jobs.tsv)
Step 2: render_pages --dpi 200 < jobs.tsv
Step 3: python audits/real_scans/probe_scan_last.py ocr    (tesseract each PNG, apply AUTH7_RE on folded text)
"""
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, "audits/real_scans")
from run_scans import AUTH7_RE, auth_locate7, fold7  # noqa: E402
from pypdf import PdfReader  # noqa: E402

OUT = Path("audits/real_scans/work/scan_probe")
OUT.mkdir(parents=True, exist_ok=True)


def scans():
    for b in ["vbcp"] + [f"vbcp{i}" for i in range(2, 15)]:
        d = Path("data/private") / b
        if not (d / "docs.json").exists() or not (d / "dl_list.tsv").exists():
            continue
        vb = {u for doc in json.load(open(d / "docs.json")) if "VBHN" in doc["number"].upper() for u in doc["pdfs"]}
        for line in open(d / "dl_list.tsv"):
            i, url = line.rstrip("\n").split("\t")[:2]
            pdf = d / "pdf" / f"{int(i):03d}.pdf"
            if url in vb and pdf.exists():
                yield b, i, pdf


if sys.argv[1] == "jobs":
    n = 0
    with open(OUT / "jobs.tsv", "w") as f:
        for b, i, pdf in scans():
            try:
                if auth_locate7(pdf):
                    continue
                if "".join(fold7(p.extract_text() or "") for p in PdfReader(pdf).pages[-3:]) and len(
                    "".join(fold7(p.extract_text() or "") for p in PdfReader(pdf).pages[-3:])
                ) >= 50:
                    continue
            except Exception:  # noqa: BLE001
                pass
            f.write(f"{pdf}\t0\t{OUT / (b + '_' + i + '.png')}\n")
            n += 1
    print(n, "jobs")
else:
    res = []
    for png in sorted(OUT.glob("*.png")):
        t = subprocess.run(
            ["tesseract", str(png), "-", "-l", "vie", "--psm", "6"],
            capture_output=True, text=True, env={"TESSDATA_PREFIX": "data/tessdata", "PATH": "/opt/homebrew/bin:/usr/bin"},
        ).stdout
        res.append((png.stem, bool(AUTH7_RE.search(fold7(t))), len(t)))
    hit = sum(r[1] for r in res)
    print(f"{len(res)} scans, {hit} regex hits, {sum(r[2] < 50 for r in res)} near-empty OCR")
    json.dump(res, open(OUT / "result.json", "w"))
