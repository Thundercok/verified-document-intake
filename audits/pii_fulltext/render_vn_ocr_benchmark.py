"""Render private locked-test PDF pages into deterministic grayscale PNGs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import pymupdf as fitz


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, default=Path("data/private/fulltext/vn_gov_ocr_benchmark_v1/manifest.tsv"))
    ap.add_argument("--out-manifest", type=Path, default=Path("data/private/fulltext/vn_gov_ocr_benchmark_v1/manifest_rendered.tsv"))
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()
    if args.dpi < 72 or args.dpi > 600:
        raise SystemExit("--dpi must be between 72 and 600")

    with args.manifest.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
        fields = list(rows[0]) if rows else []
    if not rows or "image_path" not in fields or "pdf_path" not in fields:
        raise SystemExit("input manifest is empty or missing source/image fields")

    rendered = 0
    pixel_sizes = []
    for row in rows:
        image = Path(row["image_path"])
        if row["needs_render"] != "True":
            if not image.is_file():
                raise SystemExit("existing pilot image is missing")
            row["image_sha256"] = sha256(image)
            continue
        pdf = Path(row["pdf_path"])
        if not pdf.is_file():
            raise SystemExit("a locked-test source PDF is missing")
        image.parent.mkdir(parents=True, exist_ok=True)
        with fitz.open(pdf) as document:
            index = int(row["page_number"]) - 1
            if index < 0 or index >= document.page_count:
                raise SystemExit("selected PDF page number is outside the source document")
            page = document.load_page(index)
            pixmap = page.get_pixmap(dpi=args.dpi, colorspace=fitz.csGRAY, alpha=False)
            pixmap.save(image)
            pixel_sizes.append([pixmap.width, pixmap.height])
        row["image_sha256"] = sha256(image)
        row["needs_render"] = "False"
        rendered += 1

    args.out_manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.out_manifest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    manifest_sha = sha256(args.out_manifest)
    metadata = {
        "renderer": "PyMuPDF",
        "renderer_version": getattr(fitz, "VersionBind", "unknown"),
        "dpi": args.dpi,
        "colorspace": "8-bit grayscale",
        "alpha": False,
        "new_images_rendered": rendered,
        "total_images": len(rows),
        "locked_test_pages": sum(row["split"] == "locked_test" for row in rows),
        "locked_test_images_missing": sum(
            row["split"] == "locked_test" and not Path(row["image_path"]).is_file() for row in rows
        ),
        "image_width_range": [min((s[0] for s in pixel_sizes), default=0), max((s[0] for s in pixel_sizes), default=0)],
        "image_height_range": [min((s[1] for s in pixel_sizes), default=0), max((s[1] for s in pixel_sizes), default=0)],
        "rendered_manifest_sha256": manifest_sha,
    }
    metadata_path = args.out_manifest.with_name("render_metadata.json")
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: metadata[k] for k in (
        "dpi", "new_images_rendered", "total_images", "locked_test_pages",
        "locked_test_images_missing", "image_width_range", "image_height_range", "rendered_manifest_sha256",
    )}, ensure_ascii=False))


if __name__ == "__main__":
    main()
