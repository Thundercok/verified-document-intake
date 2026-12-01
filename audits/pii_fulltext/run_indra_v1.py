"""Run the local Indra OCR Vietnamese v1 model on the private 300-page pilot.

No model or image is downloaded. Install the engine separately, then pass a local model folder.
Output is a private candidate JSONL and recognized content is never printed to the console.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import time
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_inventory(manifest: Path, sample_map: Path, image_dir: Path) -> list[dict]:
    samples: dict[int, dict] = {}
    with sample_map.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            index = int(row["sample_index"])
            if index in samples:
                raise SystemExit(f"duplicate sample index in map: {index}")
            samples[index] = {"doc_id": row["doc_id"], "page": int(row["page"])}

    inventory = []
    seen: set[int] = set()
    with manifest.open(encoding="utf-8", newline="") as source:
        for row in csv.reader(source, delimiter="\t"):
            if not row:
                continue
            if len(row) != 2:
                raise SystemExit("manifest rows must contain sample_index and image filename")
            index, filename = int(row[0]), row[1]
            if index in seen:
                raise SystemExit(f"duplicate sample index in manifest: {index}")
            if index not in samples:
                raise SystemExit(f"sample index missing from page map: {index}")
            image = image_dir / filename
            if not image.is_file():
                raise SystemExit(f"manifest image is missing for sample {index}")
            inventory.append({"sample_index": index, **samples[index], "image": image})
            seen.add(index)
    if seen != set(samples):
        raise SystemExit(f"manifest/page map inventory mismatch: {len(set(samples) - seen)} unmapped image(s)")
    return inventory


def preprocess(image, variant: str, cv2):
    if variant == "otsu_deskew":
        import math

        binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        lines = cv2.HoughLinesP(
            binary, 1, math.pi / 1800, threshold=100,
            minLineLength=max(80, image.shape[1] // 12), maxLineGap=20,
        )
        angles = []
        if lines is not None:
            for x1, y1, x2, y2 in lines.reshape(-1, 4):
                angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
                if -5 <= angle <= 5 and abs(x2 - x1) > abs(y2 - y1) * 3:
                    angles.append(angle)
        if angles:
            angles.sort()
            angle = angles[len(angles) // 2]
            if abs(angle) >= 0.15:
                height, width = image.shape
                matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
                image = cv2.warpAffine(
                    image, matrix, (width, height), flags=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REPLICATE,
                )
        return cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if variant == "otsu":
        return cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    if variant == "adaptive":
        return cv2.adaptiveThreshold(
            image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 13,
        )
    if variant == "clahe_up":
        image = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(image)
        return cv2.resize(image, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
    return image


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--sample-map", type=Path, required=True)
    ap.add_argument("--image-dir", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path, required=True, help="Local ANZ-Innovation/indra-v1 snapshot")
    ap.add_argument("--preprocess", choices=("gray", "otsu", "adaptive", "clahe_up", "otsu_deskew"), default="gray")
    ap.add_argument("--out", type=Path, required=True, help="Private JSONL output; resumes by doc_id/page")
    args = ap.parse_args()
    if not args.model_dir.is_dir():
        raise SystemExit("--model-dir must be an existing local directory; no runtime downloads are allowed")

    try:
        import cv2
        import indra_ocr
    except ImportError as exc:
        raise SystemExit(f"optional Indra OCR runtime is unavailable: {type(exc).__name__}") from exc

    inventory = load_inventory(args.manifest, args.sample_map, args.image_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done: set[tuple[str, int]] = set()
    if args.out.exists():
        with args.out.open(encoding="utf-8") as source:
            for line in source:
                if line.strip():
                    row = json.loads(line)
                    done.add((str(row["doc_id"]), int(row["page"])))

    model = indra_ocr.load(path=str(args.model_dir))
    started = time.perf_counter()
    processed = 0
    with args.out.open("a", encoding="utf-8") as destination:
        for item in inventory:
            key = (item["doc_id"], item["page"])
            if key in done:
                continue
            page_started = time.perf_counter()
            try:
                image = cv2.imread(str(item["image"]), cv2.IMREAD_GRAYSCALE)
                if image is None:
                    raise ValueError("image_decode_failed")
                result = model.ocr(preprocess(image, args.preprocess, cv2))
                lines = [line.text for line in getattr(result, "lines", []) if getattr(line, "text", "").strip()]
                record = {
                    "sample_index": item["sample_index"],
                    "doc_id": item["doc_id"],
                    "page": item["page"],
                    "engine": f"indra-ocr-v1-vi-{args.preprocess}",
                    "text": "\n".join(lines),
                    "elapsed_ms": round((time.perf_counter() - page_started) * 1000, 1),
                    "error": None,
                }
            except Exception as exc:
                record = {
                    "sample_index": item["sample_index"],
                    "doc_id": item["doc_id"],
                    "page": item["page"],
                    "engine": "indra-ocr-v1-vi",
                    "text": "",
                    "elapsed_ms": round((time.perf_counter() - page_started) * 1000, 1),
                    "error": type(exc).__name__,
                }
            destination.write(json.dumps(record, ensure_ascii=False) + "\n")
            destination.flush()
            processed += 1
            if processed % 25 == 0:
                elapsed = time.perf_counter() - started
                print(f"processed {processed} new pages in {elapsed:.1f}s", flush=True)

    output_rows = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()]
    model_hashes = {
        str(path.relative_to(args.model_dir)): sha256_file(path)
        for path in sorted(args.model_dir.rglob("*"))
        if path.is_file() and not any(part.startswith(".") for part in path.relative_to(args.model_dir).parts)
    }
    metadata = {
        "model_id": "ANZ-Innovation/indra-v1",
        "preprocess": args.preprocess,
        "model_files_sha256": model_hashes,
        "input_manifest_sha256": sha256_file(args.manifest),
        "sample_map_sha256": sha256_file(args.sample_map),
        "image_sha256": [
            {"sample_index": item["sample_index"], "sha256": sha256_file(item["image"])}
            for item in inventory
        ],
        "runtime": {
            "python": platform.python_version(),
            "indra_ocr": importlib.metadata.version("indra-ocr"),
            "onnxruntime": importlib.metadata.version("onnxruntime"),
            "opencv": cv2.__version__,
        },
        "candidate_output": {
            "records": len(output_rows),
            "errors": sum(bool(row.get("error")) for row in output_rows),
            "empty": sum(not row.get("text", "").strip() for row in output_rows),
        },
    }
    metadata_path = args.out.with_suffix(".metadata.json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {processed} new private Indra OCR page candidates to {args.out}")
    print(f"wrote model/input fingerprints to {metadata_path}")


if __name__ == "__main__":
    main()
