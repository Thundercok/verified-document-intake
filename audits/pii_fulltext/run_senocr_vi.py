"""Run the local SenOCR-Vi checkpoint on a private image manifest in offline mode."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import time
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_inventory(manifest: Path, sample_map: Path, image_dir: Path) -> list[dict]:
    samples: dict[int, dict] = {}
    with sample_map.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            index = int(row["sample_index"])
            if index in samples:
                raise SystemExit(f"duplicate sample index in map: {index}")
            samples[index] = {"doc_id": row["doc_id"], "page": int(row["page"])}
    inventory, seen = [], set()
    with manifest.open(encoding="utf-8", newline="") as source:
        for row in csv.reader(source, delimiter="\t"):
            if not row:
                continue
            if len(row) != 2:
                raise SystemExit("manifest rows must contain sample_index and image filename")
            index, filename = int(row[0]), row[1]
            if index in seen or index not in samples:
                raise SystemExit(f"duplicate or unmapped sample index: {index}")
            image = image_dir / filename
            if not image.is_file():
                raise SystemExit(f"manifest image missing for sample {index}")
            inventory.append({"sample_index": index, **samples[index], "image": image})
            seen.add(index)
    if seen != set(samples):
        raise SystemExit(f"manifest/page map inventory mismatch: {len(set(samples) - seen)} image(s) missing")
    return inventory


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--sample-map", type=Path, required=True)
    ap.add_argument("--image-dir", type=Path, required=True)
    ap.add_argument("--model-dir", type=Path, required=True, help="Local SenOCR-Vi snapshot")
    ap.add_argument("--revision", required=True, help="Pinned model repository commit")
    ap.add_argument("--module-cache-dir", type=Path, required=True, help="Temporary Transformers custom-code cache")
    ap.add_argument("--out", type=Path, required=True, help="Private JSONL output; resumes by doc_id/page")
    ap.add_argument("--max-new-tokens", type=int, default=2048)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()
    if not args.model_dir.is_dir() or not (args.model_dir / "config.json").is_file():
        raise SystemExit("--model-dir must be a complete local checkpoint")
    if args.max_new_tokens <= 0 or args.threads <= 0:
        raise SystemExit("--max-new-tokens and --threads must be positive")

    # Model code and weights are already local and reviewed; disable Hub/network fallback.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_MODULES_CACHE"] = str(args.module_cache_dir)

    try:
        import torch
        from PIL import Image
        from transformers import AutoModelForCausalLM, AutoProcessor
    except ImportError as exc:
        raise SystemExit(f"SenOCR-Vi runtime unavailable: {type(exc).__name__}") from exc

    inventory = load_inventory(args.manifest, args.sample_map, args.image_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.module_cache_dir.mkdir(parents=True, exist_ok=True)
    done: set[tuple[str, int]] = set()
    if args.out.exists():
        with args.out.open(encoding="utf-8") as source:
            for line in source:
                if line.strip():
                    row = json.loads(line)
                    done.add((str(row["doc_id"]), int(row["page"])))

    torch.set_num_threads(args.threads)
    load_started = time.perf_counter()
    processor = AutoProcessor.from_pretrained(
        args.model_dir, trust_remote_code=True, local_files_only=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model_dir,
        trust_remote_code=True,
        local_files_only=True,
        torch_dtype=torch.float32,
        attn_implementation="eager",
    ).to("cpu").eval()
    model_load_seconds = time.perf_counter() - load_started

    started, processed = time.perf_counter(), 0
    with args.out.open("a", encoding="utf-8") as destination, torch.inference_mode():
        for item in inventory:
            key = (item["doc_id"], item["page"])
            if key in done:
                continue
            page_started = time.perf_counter()
            try:
                with Image.open(item["image"]) as source_image:
                    image = source_image.convert("RGB")
                messages = [{
                    "role": "user",
                    "content": [{"type": "image", "image": image}, {"type": "text", "text": "OCR:"}],
                }]
                inputs = processor.apply_chat_template(
                    messages,
                    add_generation_prompt=True,
                    tokenize=True,
                    return_dict=True,
                    return_tensors="pt",
                ).to("cpu")
                outputs = model.generate(
                    **inputs, max_new_tokens=args.max_new_tokens, do_sample=False,
                )
                text = processor.decode(
                    outputs[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True,
                ).strip()
                error = None
            except Exception as exc:
                # Keep enough local runtime detail to diagnose an incompatible
                # model/Transformers interface; never include page text.
                detail = " ".join(str(exc).split())[:240]
                text, error = "", f"{type(exc).__name__}: {detail}"
            destination.write(json.dumps({
                "sample_index": item["sample_index"],
                "doc_id": item["doc_id"],
                "page": item["page"],
                "engine": "senocr-vi",
                "text": text,
                "elapsed_ms": round((time.perf_counter() - page_started) * 1000, 1),
                "error": error,
            }, ensure_ascii=False) + "\n")
            destination.flush()
            processed += 1
            if processed % 2 == 0:
                print(f"processed {processed} new pages", flush=True)

    output_rows = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines() if line.strip()]
    metadata = {
        "model_id": "VietAlphaLabs/SenOCR-Vi",
        "revision": args.revision,
        "model_files_sha256": {
            str(path.relative_to(args.model_dir)): sha256(path)
            for path in sorted(args.model_dir.rglob("*"))
            if path.is_file() and not any(part.startswith(".") for part in path.relative_to(args.model_dir).parts)
        },
        "manifest_sha256": sha256(args.manifest),
        "sample_map_sha256": sha256(args.sample_map),
        "runtime": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": __import__("transformers").__version__,
            "device": "cpu",
            "model_load_seconds": round(model_load_seconds, 2),
            "max_new_tokens": args.max_new_tokens,
        },
        "candidate_output": {
            "records": len(output_rows),
            "errors": sum(bool(row.get("error")) for row in output_rows),
            "empty": sum(not row.get("text", "").strip() for row in output_rows),
        },
    }
    metadata_path = args.out.with_suffix(".metadata.json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {processed} new private SenOCR-Vi page candidates to {args.out}")
    print(f"model load: {model_load_seconds:.1f}s; metadata: {metadata_path}")


if __name__ == "__main__":
    main()
