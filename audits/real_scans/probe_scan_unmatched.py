"""OCR every page of the 10 unmatched scans; list loose-keyword pages."""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, "audits/real_scans")
from run_scans import fold7
W = Path("audits/real_scans/work"); OUT = W / "ten"; OUT.mkdir(exist_ok=True)
r = json.load(open(W / "back_probe/result.json"))
pdfs = {Path(l.split("\t")[2].strip()).stem: l.split("\t")[0] for l in open(W / "scan_probe/jobs.tsv")}
miss = {k: v["pages"] for k, v in r.items() if not v["hit_page"]}
jobs = "".join(f"{pdfs[k]}\t{p}\t{OUT}/{k}-{p:03d}.png\n" for k, n in miss.items() for p in range(1, n + 1))
subprocess.run([str(W / "render_pages"), "--dpi", "200"], input=jobs, text=True, capture_output=True, check=True)
def ocr(png):
    t = subprocess.run(["tesseract", str(png), "-", "-l", "vie", "--psm", "3"], capture_output=True, text=True,
        env={"TESSDATA_PREFIX": "data/tessdata", "PATH": "/opt/homebrew/bin:/usr/bin", "OMP_THREAD_LIMIT": "1"}).stdout
    png.with_suffix(".txt").write_text(t)
    return png.stem, fold7(t)
with ThreadPoolExecutor(os.cpu_count()) as ex:
    res = dict(ex.map(ocr, sorted(OUT.glob("*.png"))))
for k, n in miss.items():
    found = []
    for p in range(1, n + 1):
        f = res[f"{k}-{p:03d}"]
        tags = [t for t, rx in [("XACTH", "XACTH"), ("VBHN", "VBHN"), ("HOPNHAT_BLOCK", r"VANBANHOPNHAT"), ("NOINHAN", "NOINHAN")] if re.search(rx, f)]
        if tags: found.append((p, tags))
    print(k, n, "pages", found[:3], "...", found[-6:])
from run_scans import AUTH7_RE
for k, n in miss.items():
    print(k, "strict matches (psm 3):", [p for p in range(1, n + 1) if AUTH7_RE.search(res[f"{k}-{p:03d}"])])
