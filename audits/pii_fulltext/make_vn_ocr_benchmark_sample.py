"""Create a private, document-disjoint 600-page benchmark sampling manifest."""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path


DEFAULT_ROOT = Path("data/private/fulltext")
SOURCES = ("layer", "ocr", "tesseract")


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def stable(seed: int, *parts: str) -> str:
    payload = "\0".join([str(seed), *parts]).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_inputs(root: Path) -> tuple[dict[tuple[str, int], dict], dict[str, Path], dict[int, str], dict[int, tuple[str, int]]]:
    jobs: dict[str, Path] = {}
    with (root / "jobs.tsv").open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            row = line.rstrip("\n").split("\t")
            if len(row) != 2:
                raise SystemExit(f"invalid jobs.tsv row {line_number}")
            if row[0] in jobs:
                raise SystemExit("duplicate source document in jobs.tsv")
            jobs[row[0]] = Path(row[1])

    pages: dict[tuple[str, int], dict] = {}
    with (root / "pages_final_reviewed.jsonl").open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            key = (str(row["doc_id"]), int(row["page"]))
            if key in pages:
                raise SystemExit(f"duplicate fulltext page at line {line_number}")
            pages[key] = row

    pilot_map = {int(r["sample_index"]): (r["doc_id"], int(r["page"]))
                 for r in read_tsv(root / "independent_audit_300" / "sample.tsv")}
    image_files: dict[int, str] = {}
    with (root / "independent_audit_300" / "manifest.tsv").open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            row = line.rstrip("\n").split("\t")
            if len(row) != 2:
                raise SystemExit(f"invalid pilot image manifest row {line_number}")
            index = int(row[0])
            if index in image_files:
                raise SystemExit("duplicate pilot image index")
            image_files[index] = row[1]
    if set(pilot_map) != set(image_files):
        raise SystemExit("pilot image manifest and sample map differ")
    return pages, jobs, image_files, pilot_map


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_ROOT / "vn_gov_ocr_benchmark_v1")
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--test-pages", type=int, default=300)
    args = ap.parse_args()

    pages, jobs, image_files, pilot_map = load_inputs(args.root)
    pilot_keys = set(pilot_map.values())
    pilot_doc_ids = {doc_id for doc_id, _ in pilot_keys}
    excluded_audit_docs = {
        row["doc_id"] for row in read_tsv(args.root / "unflagged_sample_review.tsv") if row.get("doc_id")
    }
    manually_reviewed_docs = {
        doc_id for (doc_id, _), page in pages.items() if page.get("source") == "manual_review"
    }
    reserved_docs = pilot_doc_ids | excluded_audit_docs | manually_reviewed_docs

    for key in pilot_keys:
        if key not in pages:
            raise SystemExit("pilot page is absent from the full page inventory")
    for doc_id in pilot_doc_ids:
        if doc_id not in jobs or not jobs[doc_id].is_file():
            raise SystemExit("pilot source PDF is missing")

    pdf_hashes: dict[str, str] = {}
    for doc_id in pilot_doc_ids:
        pdf_hashes[doc_id] = digest_file(jobs[doc_id])

    # The 300-page OCR pilot becomes development/validation only. Identical PDF files
    # are assigned together so no exact source duplicate crosses the split.
    pilot_hash_to_docs: dict[str, set[str]] = collections.defaultdict(set)
    for doc_id, sha in pdf_hashes.items():
        pilot_hash_to_docs[sha].add(doc_id)
    pilot_hashes = sorted(pilot_hash_to_docs)
    split_for_hash = {
        sha: "development" if int(stable(args.seed, "pilot", sha)[:8], 16) % 2 == 0 else "validation"
        for sha in pilot_hashes
    }
    pilot_split_pages: dict[str, list[tuple[str, int, int | None]]] = {
        "development": [], "validation": []
    }
    seen_pilot_pages: set[tuple[str, int]] = set()
    for sample_index, key in pilot_map.items():
        doc_id, page_number = key
        split = split_for_hash[pdf_hashes[doc_id]]
        unique_page = (pdf_hashes[doc_id], page_number)
        if unique_page in seen_pilot_pages:
            continue
        seen_pilot_pages.add(unique_page)
        pilot_split_pages[split].append((doc_id, page_number, sample_index))
    if min(map(len, pilot_split_pages.values())) < 100:
        raise SystemExit("pilot document split produced fewer than 100 pages in a split")

    audit_hashes = set()
    for doc_id in excluded_audit_docs:
        source = jobs.get(doc_id)
        if source and source.is_file():
            audit_hashes.add(digest_file(source))
    blocked_hashes = set(pilot_hashes) | audit_hashes

    docs_by_source: dict[str, dict[str, list[tuple[str, int]]]] = {
        source: collections.defaultdict(list) for source in SOURCES
    }
    for (doc_id, page_number), row in pages.items():
        source = row.get("source")
        if source not in SOURCES or doc_id in reserved_docs or doc_id not in jobs:
            continue
        docs_by_source[source][doc_id].append((doc_id, page_number))

    pilot_source_counts = collections.Counter(pages[key].get("source", "unknown") for key in pilot_keys)
    quotas = {source: pilot_source_counts[source] for source in SOURCES}
    if sum(quotas.values()) != args.test_pages:
        # For a custom test size, apportion the pilot proportions by largest remainder.
        total = sum(pilot_source_counts[source] for source in SOURCES)
        if total == 0:
            raise SystemExit("pilot has no eligible source strata")
        raw = {source: args.test_pages * pilot_source_counts[source] / total for source in SOURCES}
        quotas = {source: int(raw[source]) for source in SOURCES}
        for source in sorted(SOURCES, key=lambda x: raw[x] - quotas[x], reverse=True)[:args.test_pages - sum(quotas.values())]:
            quotas[source] += 1

    chosen_test: list[tuple[str, int, str]] = []
    chosen_docs: set[str] = set()
    chosen_hashes: set[str] = set()
    for source in sorted(SOURCES, key=lambda x: (quotas[x], x)):
        candidates = list(docs_by_source[source])
        candidates.sort(key=lambda doc: stable(args.seed, "test", source, doc))
        selected = 0
        for doc_id in candidates:
            if doc_id in chosen_docs:
                continue
            source_pdf = jobs[doc_id]
            if not source_pdf.is_file():
                continue
            sha = digest_file(source_pdf)
            if sha in blocked_hashes or sha in chosen_hashes:
                continue
            source_pages = sorted(docs_by_source[source][doc_id])
            pick = int(stable(args.seed, "page", source, sha)[:8], 16) % len(source_pages)
            _, page_number = source_pages[pick]
            chosen_test.append((doc_id, page_number, source))
            chosen_docs.add(doc_id)
            chosen_hashes.add(sha)
            pdf_hashes[doc_id] = sha
            selected += 1
            if selected == quotas[source]:
                break
        if selected != quotas[source]:
            raise SystemExit(f"could not fill locked_test stratum {source}: {selected}/{quotas[source]}")

    records = []
    pilot_images_dir = args.root / "independent_audit_300" / "images"
    for split, rows in pilot_split_pages.items():
        for doc_id, page_number, sample_index in rows:
            sha = pdf_hashes[doc_id]
            image = pilot_images_dir / f"{sample_index:03d}.png"
            if not image.is_file():
                raise SystemExit("pilot page image is missing")
            records.append({
                "document_id": f"doc_{sha[:16]}",
                "page_id": f"doc_{sha[:16]}_p{page_number}",
                "page_number": page_number,
                "split": split,
                "ocr_provenance": pages[(doc_id, page_number)].get("source", "unknown"),
                "pdf_path": str(jobs[doc_id]),
                "pdf_sha256": sha,
                "image_path": str(image),
                "image_sha256": digest_file(image),
                "needs_render": False,
            })
    for doc_id, page_number, source in chosen_test:
        sha = pdf_hashes[doc_id]
        page_id = f"doc_{sha[:16]}_p{page_number}"
        records.append({
            "document_id": f"doc_{sha[:16]}",
            "page_id": page_id,
            "page_number": page_number,
            "split": "locked_test",
            "ocr_provenance": source,
            "pdf_path": str(jobs[doc_id]),
            "pdf_sha256": sha,
            "image_path": str(args.out_dir / "images" / f"{page_id}.png"),
            "image_sha256": "",
            "needs_render": True,
        })

    doc_splits: dict[str, set[str]] = collections.defaultdict(set)
    pdf_split: dict[str, set[str]] = collections.defaultdict(set)
    for row in records:
        doc_splits[row["document_id"]].add(row["split"])
        pdf_split[row["pdf_sha256"]].add(row["split"])
    if any(len(splits) > 1 for splits in doc_splits.values()) or any(len(splits) > 1 for splits in pdf_split.values()):
        raise SystemExit("source document or exact duplicate crosses benchmark splits")
    if len({row["page_id"] for row in records}) != len(records):
        raise SystemExit("duplicate page ID in sample")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = args.out_dir / "manifest.tsv"
    fields = ["document_id", "page_id", "page_number", "split", "ocr_provenance", "pdf_path", "pdf_sha256", "image_path", "image_sha256", "needs_render"]
    with manifest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

    counts = collections.Counter(row["split"] for row in records)
    strata = {split: dict(collections.Counter(row["ocr_provenance"] for row in records if row["split"] == split))
              for split in ("development", "validation", "locked_test")}
    metadata = {
        "benchmark": "vn-gov-ocr-v1-private-sample",
        "seed": args.seed,
        "manifest_sha256": digest_file(manifest),
        "source_page_inventory_sha256": digest_file(args.root / "pages_final_reviewed.jsonl"),
        "pilot_sample_map_sha256": digest_file(args.root / "independent_audit_300" / "sample.tsv"),
        "pilot_document_count": len(pilot_doc_ids),
        "excluded_prior_audit_document_count": len(excluded_audit_docs),
        "excluded_manual_review_document_count": len(manually_reviewed_docs),
        "pilot_exact_duplicate_pdf_hash_groups": sum(len(ids) > 1 for ids in pilot_hash_to_docs.values()),
        "unique_documents_per_split": {split: len({r["document_id"] for r in records if r["split"] == split})
                                        for split in ("development", "validation", "locked_test")},
        "pages_per_split": dict(counts),
        "ocr_provenance_per_split": strata,
        "locked_test_pages_selected_from_nonpilot_documents": len(chosen_test),
        "locked_test_unique_documents": len(chosen_docs),
        "locked_test_images_to_render": sum(row["needs_render"] for row in records),
        "data_privacy": "Manifest contains private source paths and stays under data/private; do not publish or commit.",
    }
    (args.out_dir / "selection_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "pages_per_split": metadata["pages_per_split"],
        "documents_per_split": metadata["unique_documents_per_split"],
        "locked_test_images_to_render": metadata["locked_test_images_to_render"],
        "ocr_provenance_per_split": metadata["ocr_provenance_per_split"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
