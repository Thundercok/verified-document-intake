"""Rescore frozen versions of run_scans.py from the files on disk, one command for every batch.

Each version is frozen at its pre-registration commit (`frozen.json`). For a batch, this script:

1. extracts `audits/real_scans`, `audits/ocr_pilot`, `audits/verifier_eval` and the
   `src/document_intake` package at that commit into a sandbox under
   `audits/real_scans/work/rescore/` (gitignored), and checks every code file against the blob hash
   recorded in `frozen.json`;
2. clones the batch folder `data/private/vbcpN` into the sandbox with APFS copy-on-write
   (`cp -c`), so the frozen code can rewrite page crops and `scan_rows.json` without touching the
   real data;
3. runs the frozen `run_scans.py --skip-ocr --confirmK` there, with the cached OCR, Qwen, Gemma
   and full-text reads of that batch;
4. writes one row per document to `records/b<N>_<ver>.csv` (ids and booleans only, no read
   values) and a meta file with the commit, input hashes and three counts:
   the claim in the RESULTS file, what the frozen code prints today, and an independent recount
   of the records.

Usage (repo root):
    .venv/bin/python audits/real_scans/rescore.py verify         # frozen.json matches git
    .venv/bin/python audits/real_scans/rescore.py run all        # every frozen batch, own version
    .venv/bin/python audits/real_scans/rescore.py run 13 14
    .venv/bin/python audits/real_scans/rescore.py run 3 4 5 --as 11   # v11 frozen code, in-sample
    .venv/bin/python audits/real_scans/rescore.py summary        # rebuild records/SUMMARY.md

Batches 1 and 2 are not in `frozen.json`: their scoring code was written after their runs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "audits" / "real_scans"
MANIFEST = HERE / "frozen.json"
RECORDS = HERE / "records"
SANDBOX = HERE / "work" / "rescore"
PY = ROOT / ".venv" / "bin" / "python"
CODE_DIRS = ("audits/real_scans", "audits/ocr_pilot", "audits/verifier_eval", "src/document_intake")
CODE_EXT = (".py", ".txt", ".swift")
BINARIES = ("audits/real_scans/work/render_pages", "audits/ocr_pilot/work/vision_ocr")
INPUTS = (
    "docs.json",
    "ocr.json",
    "qwen.jsonl",
    "qwen_full.jsonl",
    "qwen_auth.jsonl",
    "qwen_auth7.jsonl",
    "qwen_passed.jsonl",
    "gemma_num.jsonl",
    "fulltext.jsonl",
    "adjudication.json",
    "spot_check.json",
)
ALPHA, DELTA, MIN_CERT = 0.01, 0.1, 230
CLAIM_RE = re.compile(r"Primary[^\n]*?(\d+) of (\d+) accepted[^\n]*?(\d+) wrong")


# ---------- statistics, written here so the recount does not reuse the frozen code ----------


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    """One-sided Clopper-Pearson upper bound, by bisection on the binomial tail."""
    if n == 0 or k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > 1 - conf:
            lo = mid
        else:
            hi = mid
    return hi


def binom_cdf(k: int, n: int, p: float) -> float:
    if n == 0:
        return 1.0
    if p <= 0:
        return 1.0
    if p >= 1:
        return 1.0 if k >= n else 0.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(
        1.0,
        sum(
            math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
            for i in range(k + 1)
        ),
    )


def verdicts(accepted: int, wrong: int, n: int) -> dict:
    ub = cp_upper(wrong, accepted) if accepted else 1.0
    p = binom_cdf(wrong, accepted, ALPHA) if accepted else 1.0
    return {
        "accepted": accepted,
        "n": n,
        "wrong": wrong,
        "coverage": accepted / n if n else 0.0,
        "upper": ub,
        "p": p,
        "certified": accepted >= MIN_CERT and p <= DELTA,
    }


# ---------- manifest ----------


def git(*args: str, binary: bool = False):
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True)
    return out.stdout if binary else out.stdout.decode().strip()


def code_blobs(commit: str) -> dict[str, str]:
    """path -> blob sha of every code file of the two audit folders at a commit."""
    blobs = {}
    for line in git("ls-tree", "-r", commit, "--", *CODE_DIRS).splitlines():
        meta, path = line.split("\t", 1)
        if path.endswith(CODE_EXT):
            blobs[path] = meta.split()[2]
    return blobs


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def entry_for(manifest: dict, batch: int, as_version: int | None) -> dict:
    by_batch = {e["batch"]: e for e in manifest["batches"]}
    if batch not in by_batch:
        raise SystemExit(f"batch {batch} is not in frozen.json")
    e = dict(by_batch[batch])
    if as_version is not None:  # another version's frozen code on this batch: in-sample, report only
        src = next((x for x in manifest["batches"] if x["version"] == as_version), None)
        if src is None:
            raise SystemExit(f"no frozen v{as_version} in frozen.json")
        e.update(version=as_version, commit=src["commit"], blobs=src["blobs"], results=None, in_sample=True)
    return e


def commit_problems(manifest: dict, head: str = "HEAD") -> list[str]:
    """Every frozen commit must exist and be an ancestor of ``head``.

    A history rewrite (rebase, squash, force-push) would leave frozen.json pointing at commits that
    are gone or off the branch; rescore would then fail late or score code nobody can find in the
    history. This makes that loud. Needs full history (CI checks out with fetch-depth: 0).
    """
    problems = []
    if git("rev-parse", "--is-shallow-repository") == "true":
        problems.append("shallow clone: frozen commits cannot be checked (fetch the full history)")
        return problems
    for e in manifest["batches"]:
        c = e["commit"]
        where = f"batch {e['batch']} (v{e['version']} @ {c})"
        if subprocess.run(["git", "cat-file", "-e", f"{c}^{{commit}}"], cwd=ROOT, capture_output=True).returncode:
            problems.append(f"{where}: commit not in this repository")
        elif subprocess.run(["git", "merge-base", "--is-ancestor", c, head], cwd=ROOT, capture_output=True).returncode:
            problems.append(f"{where}: commit is not an ancestor of {head}")
    return problems


def verify(manifest: dict) -> list[str]:
    problems = commit_problems(manifest)
    if problems:
        return problems
    for e in manifest["batches"]:
        now = code_blobs(e["commit"])
        if now != e["blobs"]:
            diff = sorted(set(now.items()) ^ set(e["blobs"].items()))
            problems.append(f"batch {e['batch']} (v{e['version']} @ {e['commit']}): {diff[:3]}")
    return problems


# ---------- sandbox ----------


def sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def batch_dir(batch: int) -> str:
    return "data/private/vbcp" if batch == 1 else f"data/private/vbcp{batch}"


def build_sandbox(e: dict, tag: str) -> Path:
    box = SANDBOX / tag
    if box.exists():
        shutil.rmtree(box)
    box.mkdir(parents=True)
    tar = git("archive", e["commit"], "--", *CODE_DIRS, binary=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(box, filter="data")
    for path, blob in e["blobs"].items():  # the extracted code is the frozen code, file by file
        got = git("hash-object", "--no-filters", str(box / path))
        if got != blob:
            raise SystemExit(f"{path} in the sandbox is {got}, frozen.json says {blob}")
    for b in BINARIES:  # compiled helpers are not in git; prep() needs the page renderer
        (box / b).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(ROOT / b, box / b)
    src = ROOT / batch_dir(e["batch"])
    dst = box / batch_dir(e["batch"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-cR", str(src), str(dst)], check=True)  # copy-on-write clone
    return box


# ---------- records ----------


def removed_by(v: dict) -> str:
    for key, name in (("rveto", "R"), ("dveto", "H"), ("veto", "G"), ("register", "B")):
        if v.get(key):
            return name
    return ""


def records(rows: list[dict], version: int) -> list[dict]:
    """One row per document: accepted or not, right or wrong against the page. No read values."""
    out = []
    for x in rows:
        v = x[f"v{version}"]
        if version == 3:  # v3 accepts when the rules pass and Qwen agrees; truth is the listing
            acc = bool(v["rules"] and v["agree"])
            ok_listing = ok_page = bool(v["num_ok"] and v["date_ok"])
            adjudicated = False
        elif version == 4:  # primary is stage 1; stage 2 (full-resolution re-read of rejections) is report only
            acc = v["stage"] == 1
            ok_listing, ok_page, adjudicated = bool(v["ok_listing"]), bool(v["ok_page"]), bool(v["adjudicated"])
        else:
            acc = bool(v["num"])
            ok_listing, ok_page, adjudicated = bool(v["ok_listing"]), bool(v["ok_page"]), bool(v["adjudicated"])
        out.append(
            {
                "id": x["id"],
                "scan": bool(x["scan"]),
                "kind": x["kind"],
                "where": v.get("where", ""),
                "accepted": acc,
                "ok_listing": ok_listing if acc else "",
                "ok_page": ok_page if acc else "",
                "adjudicated": adjudicated,
                "removed_by": removed_by(v),
            }
        )
    return out


def recount(recs: list[dict]) -> dict:
    acc = [r for r in recs if r["accepted"]]
    return verdicts(len(acc), sum(not r["ok_page"] for r in acc), len(recs))


def parse_claim(text: str) -> dict | None:
    m = CLAIM_RE.search(text)
    if not m:
        return None
    a, n, w = map(int, m.groups())
    return {"accepted": a, "n": n, "wrong": w}


def same(a: dict | None, b: dict | None) -> bool | None:
    if a is None or b is None:
        return None
    return all(a[k] == b[k] for k in ("accepted", "n", "wrong"))


def run_one(e: dict, keep: bool = False) -> dict:
    tag = f"b{e['batch']}_v{e['version']}"
    box = build_sandbox(e, tag)
    pdir = box / batch_dir(e["batch"])
    (pdir / "scan_rows.json").unlink(missing_ok=True)  # only this run's rows count
    cmd = [str(PY), "audits/real_scans/run_scans.py", "--skip-ocr"]
    if e.get("flag") and not e.get("in_sample"):
        cmd.append(e["flag"])
    # PYTHONPATH puts the frozen package ahead of the editable install of today's src/
    env = {**os.environ, "VBCP_DIR": batch_dir(e["batch"]), "HF_HUB_OFFLINE": "1", "PYTHONPATH": str(box / "src")}
    where = subprocess.run(
        [str(PY), "-c", "import document_intake; print(document_intake.__file__)"],
        cwd=box, env=env, capture_output=True, text=True, check=True,
    ).stdout.strip()
    if not where.startswith(str(box)):
        raise SystemExit(f"document_intake resolves to {where}, not the frozen copy in {box}")
    proc = subprocess.run(cmd, cwd=box, env=env, capture_output=True, text=True)
    meta = {
        "batch": e["batch"],
        "version": e["version"],
        "commit": e["commit"],
        "in_sample": bool(e.get("in_sample")),
        "returncode": proc.returncode,
        "inputs": {f: sha256(ROOT / batch_dir(e["batch"]) / f) for f in INPUTS},
    }
    if proc.returncode != 0:
        meta["error"] = (proc.stderr or proc.stdout).strip().splitlines()[-5:]
    else:
        rows = json.loads((pdir / "scan_rows.json").read_text(encoding="utf-8"))
        recs = records(rows, e["version"])
        RECORDS.mkdir(exist_ok=True)
        with open(RECORDS / f"{tag}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(recs[0]))
            w.writeheader()
            w.writerows(sorted(recs, key=lambda r: r["id"]))
        meta["records_sha256"] = sha256(RECORDS / f"{tag}.csv")
        meta["recount"] = recount(recs)
        meta["frozen_code"] = parse_claim(proc.stdout) if not e.get("in_sample") else None
        meta["claim"] = parse_claim((HERE / e["results"]).read_text(encoding="utf-8")) if e.get("results") else None
        meta["reproduces"] = same(meta["claim"], meta["recount"])
    RECORDS.mkdir(exist_ok=True)
    (RECORDS / f"{tag}.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    if not keep:
        shutil.rmtree(box)
    return meta


# ---------- summary ----------


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def fmt(c: dict | None) -> str:
    return f"{c['accepted']}/{c['n']}, {c['wrong']} wrong" if c else "—"


def render_summary() -> str:
    """SUMMARY.md as it follows from the records on disk."""
    metas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RECORDS.glob("b*_v*.json"))]
    metas.sort(key=lambda m: (m["in_sample"], m["batch"], m["version"]))
    out = [
        "# Rescore from disk",
        "",
        "Written by `rescore.py summary`. Each row runs the version's frozen code (its pre-registration",
        "commit, `frozen.json`) on the batch's cached reads, in a copy-on-write sandbox. Claim = the",
        "Primary line of the RESULTS file; frozen code = what that code prints today; recount = this",
        "script's own count of `records/b<N>_v<K>.csv`. Truth is the page as adjudicated on disk today.",
        "",
        "| Batch | Version | Claim | Frozen code today | Recount | Coverage | Upper bound | p | Certified | Reproduces |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for m in metas:
        ver = f"v{m['version']}" + (" (in-sample)" if m["in_sample"] else "")
        if m["returncode"] != 0:
            out.append(f"| {m['batch']} | {ver} | — | **failed**: {' / '.join(m['error'])[:120]} | — | — | — | — | — | — |")
            continue
        r = m["recount"]
        rep = {True: "yes", False: "**no**", None: "—"}[m["reproduces"]]
        out.append(
            f"| {m['batch']} | {ver} | {fmt(m['claim'])} | {fmt(m['frozen_code'])} | {fmt(r)} | {pct(r['coverage'])} | "
            f"{pct(r['upper'])} | {r['p']:.3f} | {'yes' if r['certified'] else 'no'} | {rep} |"
        )
    return "\n".join(out) + "\n"


def summary() -> str:
    text = render_summary()
    (RECORDS / "SUMMARY.md").write_text(text, encoding="utf-8")
    return text


def parse_batches(tokens: list[str], manifest: dict) -> list[int]:
    if tokens == ["all"]:
        return [e["batch"] for e in manifest["batches"]]
    bad = [t for t in tokens if not t.isdigit()]
    if bad:
        raise SystemExit(f"batches must be numbers or 'all', got: {' '.join(bad)}")
    return [int(t) for t in tokens]


def preflight(batches: list[int], platform: str = sys.platform) -> list[str]:
    """What `run` needs on this machine, checked before any sandbox is built."""
    problems = []
    if platform != "darwin":
        problems.append("rescore.py run needs macOS: it clones batch data with APFS `cp -c` and uses the "
                        "compiled macOS page renderer")
    if not PY.exists():
        problems.append(f"{PY.relative_to(ROOT)} not found: create the project venv the frozen code runs in")
    for b in BINARIES:
        if not (ROOT / b).exists():
            source = b.replace("/work/", "/") + ".swift"
            problems.append(f"{b} not found: compile it with `swiftc -O {source} -o {b}` "
                            "(the .swift source is at commit fd9e934, see audits/real_scans/README.md)")
    for b in batches:
        if not (ROOT / batch_dir(b)).is_dir():
            problems.append(f"batch {b}: {batch_dir(b)} not found (private batch data, not in the repository)")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify")
    r = sub.add_parser("run")
    r.add_argument("batches", nargs="+")
    r.add_argument("--as", dest="as_version", type=int, help="run this version's frozen code instead (in-sample)")
    r.add_argument("--keep", action="store_true", help="keep the sandbox")
    sub.add_parser("summary")
    args = ap.parse_args(argv)
    manifest = load_manifest()
    if args.cmd == "verify":
        problems = verify(manifest)
        print("\n".join(problems) or f"frozen.json matches git for {len(manifest['batches'])} batches")
        return 1 if problems else 0
    if args.cmd == "run":
        if problems := verify(manifest):
            raise SystemExit("frozen.json does not match git:\n" + "\n".join(problems))
        batches = parse_batches(args.batches, manifest)
        for b in batches:
            entry_for(manifest, b, args.as_version)  # unknown batch or version fails before any work
        if problems := preflight(batches):
            raise SystemExit("cannot run:\n" + "\n".join(problems))
        for b in batches:
            m = run_one(entry_for(manifest, b, args.as_version), keep=args.keep)
            state = "FAILED" if m["returncode"] else fmt(m["recount"]) + f" (claim {fmt(m['claim'])})"
            print(f"batch {b} v{m['version']}: {state}", flush=True)
    print(summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
