"""Read-only probe: for scan_probe misses, OCR pages from the second-last backwards until AUTH7_RE hits."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, "audits/real_scans")
from run_scans import AUTH7_RE, fold7
from pypdf import PdfReader

W = Path("audits/real_scans/work")
OUT = W / "back_probe"; OUT.mkdir(exist_ok=True)
miss = {r[0] for r in json.load(open(W / "scan_probe/result.json")) if not r[1]}
todo = {}
for line in open(W / "scan_probe/jobs.tsv"):
    pdf, _, png = line.rstrip("\n").split("\t")
    if Path(png).stem in miss:
        todo[Path(png).stem] = (pdf, len(PdfReader(pdf).pages))
res = {k: {"pages": n, "hit_page": None, "searched": 1} for k, (_, n) in todo.items()}

def ocr(png):
    t = subprocess.run(["tesseract", str(png), "-", "-l", "vie", "--psm", "6"], capture_output=True, text=True,
        env={"TESSDATA_PREFIX": "data/tessdata", "PATH": "/opt/homebrew/bin:/usr/bin", "OMP_THREAD_LIMIT": "1"}).stdout
    return bool(AUTH7_RE.search(fold7(t)))

back = 1
while todo:
    todo = {k: v for k, v in todo.items() if v[1] - back >= 1}
    if not todo:
        break
    jobs = "".join(f"{p}\t{n - back}\t{OUT / (k + '.png')}\n" for k, (p, n) in todo.items())
    subprocess.run([str(W / "render_pages"), "--dpi", "200"], input=jobs, text=True, capture_output=True, check=True)
    keys = list(todo)
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        hits = list(ex.map(ocr, [OUT / (k + ".png") for k in keys]))
    for k, h in zip(keys, hits):
        res[k]["searched"] += 1
        if h:
            res[k]["hit_page"] = todo.pop(k)[1] - back
        else:
            (OUT / (k + ".png")).unlink()
    json.dump(res, open(OUT / "result.json", "w"))
    print(f"back={back} found={sum(r['hit_page'] is not None for r in res.values())} open={len(todo)}", flush=True)
    back += 1
json.dump(res, open(OUT / "result.json", "w"))
print("DONE", len(res), sum(r['hit_page'] is not None for r in res.values()), sum(r['searched'] - 1 for r in res.values()))
