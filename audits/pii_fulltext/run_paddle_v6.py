"""Run the optional local PP-OCRv6 engine against a TSV of image paths."""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

from document_intake.paddle_ocr import PaddleOCRV6Engine


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True, help="TSV with sample_index and image filename")
    ap.add_argument("--image-dir", type=Path, required=True)
    ap.add_argument("--detection-model", type=Path, required=True)
    ap.add_argument("--recognition-model", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="Private JSONL output path")
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()

    engine = PaddleOCRV6Engine(
        args.detection_model, args.recognition_model, language="vi", device=args.device
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with args.manifest.open(encoding="utf-8", newline="") as source, args.out.open("w", encoding="utf-8") as dest:
        for row in csv.reader(source, delimiter="\t"):
            if not row:
                continue
            sample_index, filename = row[0], row[1]
            image_path = args.image_dir / filename
            started = time.perf_counter()
            try:
                result = engine.run_ocr(image_path)
                record = {
                    "sample_index": int(sample_index),
                    "engine": "paddleocr-pp-ocrv6-vi",
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                    **result,
                    "error": None,
                }
            except Exception as exc:
                record = {
                    "sample_index": int(sample_index),
                    "engine": "paddleocr-pp-ocrv6-vi",
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                    "full_text": "",
                    "lines": [],
                    "tokens": [],
                    "error": type(exc).__name__,
                }
            dest.write(json.dumps(record, ensure_ascii=False) + "\n")
            dest.flush()
            count += 1
            if count % 25 == 0:
                print(f"processed {count} pages", flush=True)
    print(f"wrote {count} private page candidates to {args.out}")


if __name__ == "__main__":
    main()
