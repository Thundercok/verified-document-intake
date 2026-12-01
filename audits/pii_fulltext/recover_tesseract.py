"""Run local Tesseract Vietnamese OCR on unreadable pages or every page for cross-checking.

All OCR and rendered images remain under data/private/. Output is a private JSONL
overlay keyed by document and page; merge it only after checking the page inventory.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PAGES = ROOT / "data/private/fulltext/pages.jsonl"
DEFAULT_JOBS = ROOT / "data/private/fulltext/jobs.tsv"
DEFAULT_FALLBACK = ROOT / "data/private/fulltext/tesseract_fallback.jsonl"
DEFAULT_VERIFICATION = ROOT / "data/private/fulltext/tesseract_verification.jsonl"
DEFAULT_WORK = ROOT / "data/private/fulltext/tesseract_work"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", type=Path, default=DEFAULT_PAGES)
    ap.add_argument("--jobs", type=Path, default=DEFAULT_JOBS)
    ap.add_argument("--fallback", type=Path, default=DEFAULT_FALLBACK)
    ap.add_argument("--work", type=Path, default=DEFAULT_WORK)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--batch-pages", type=int, default=20)
    ap.add_argument("--psm", type=int, default=3)
    ap.add_argument(
        "--all-pages", action="store_true",
        help="OCR every page as an independent second read; defaults output to tesseract_verification.jsonl",
    )
    args = ap.parse_args()
    if args.all_pages and args.fallback == DEFAULT_FALLBACK:
        args.fallback = DEFAULT_VERIFICATION

    pdftoppm, tesseract = shutil.which("pdftoppm"), shutil.which("tesseract")
    if not pdftoppm or not tesseract:
        raise SystemExit("pdftoppm and tesseract are required")
    jobs = {line.split("\t", 1)[0]: ROOT / line.rstrip("\n").split("\t", 1)[1]
            for line in args.jobs.read_text(encoding="utf-8").splitlines()}
    pages_by_doc: dict[str, set[int]] = {}
    with args.pages.open(encoding="utf-8") as fh:
        for line in fh:
            page = json.loads(line)
            if args.all_pages or page["source"] == "error":
                pages_by_doc.setdefault(page["doc_id"], set()).add(page["page"])

    args.fallback.parent.mkdir(parents=True, exist_ok=True)
    args.work.mkdir(parents=True, exist_ok=True)
    recovered: set[tuple[str, int]] = set()
    if args.fallback.exists():
        with args.fallback.open(encoding="utf-8") as fh:
            for line in fh:
                page = json.loads(line)
                recovered.add((page["doc_id"], page["page"]))
    todo = {doc_id: sorted(pages - {p for d, p in recovered if d == doc_id})
            for doc_id, pages in pages_by_doc.items()}
    todo = {doc_id: pages for doc_id, pages in todo.items() if pages}
    tessdata = ROOT / "data/tessdata"

    def process(item: tuple[str, list[int]]) -> list[dict]:
        doc_id, page_numbers = item
        pdf = jobs.get(doc_id)
        if pdf is None:
            return [{"doc_id": doc_id, "page": p, "source": "error", "text": "",
                     "error": "missing_job"} for p in page_numbers]
        stem = args.work / doc_id
        out = []
        for offset in range(0, len(page_numbers), args.batch_pages):
            batch = page_numbers[offset:offset + args.batch_pages]
            first, last = min(batch), max(batch)
            try:
                render = subprocess.run(
                    [pdftoppm, "-f", str(first), "-l", str(last), "-tiff", "-r", str(args.dpi),
                     str(pdf), str(stem)],
                    capture_output=True, timeout=180,
                )
                images = {}
                for image in args.work.glob(f"{doc_id}-*.tif"):
                    try:
                        images[int(image.stem.rsplit("-", 1)[-1])] = image
                    except ValueError:
                        continue
                if render.returncode or any(p not in images for p in batch):
                    out.extend({"doc_id": doc_id, "page": p, "source": "error", "text": "",
                                "error": "render_failed"} for p in batch)
                    continue
                listing = stem.with_suffix(".txt")
                listing.write_text("".join(f"{images[p]}\n" for p in batch), encoding="utf-8")
                ocr = subprocess.run(
                    [tesseract, str(listing), "stdout", "--tessdata-dir", str(tessdata), "-l", "vie",
                     "--psm", str(args.psm)],
                    capture_output=True, text=True, timeout=300,
                )
                chunks = ocr.stdout.split("\f")
                if chunks and not chunks[-1].strip():
                    chunks.pop()
                if ocr.returncode or len(chunks) != len(batch):
                    out.extend({"doc_id": doc_id, "page": p, "source": "error", "text": "",
                                "error": "tesseract_failed"} for p in batch)
                    continue
                for page_no, raw in zip(batch, chunks, strict=True):
                    text = raw.strip()
                    if len(text) < 20:
                        out.append({"doc_id": doc_id, "page": page_no, "source": "error", "text": text,
                                    "error": "tesseract_too_little_text"})
                    else:
                        out.append({"doc_id": doc_id, "page": page_no, "source": "tesseract", "text": text,
                                    "error": None})
            except (OSError, subprocess.TimeoutExpired):
                out.extend({"doc_id": doc_id, "page": p, "source": "error", "text": "",
                            "error": "fallback_exception"} for p in batch)
            finally:
                for image in args.work.glob(f"{doc_id}-*.tif"):
                    image.unlink(missing_ok=True)
                stem.with_suffix(".txt").unlink(missing_ok=True)
        return out

    done = 0
    with args.fallback.open("a", encoding="utf-8") as out:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            for results in pool.map(process, sorted(todo.items())):
                for result in results:
                    out.write(json.dumps(result, ensure_ascii=False) + "\n")
                out.flush()
                done += 1
                if done % 25 == 0:
                    print(f"retried {done}/{len(todo)} documents", flush=True)

    mode = "all-page verification" if args.all_pages else "error-page fallback"
    print(f"{mode}: {sum(map(len, pages_by_doc.values()))} input pages in {len(pages_by_doc)} documents; "
          f"already processed: {len(recovered)} pages; new documents: {done}")


if __name__ == "__main__":
    main()
