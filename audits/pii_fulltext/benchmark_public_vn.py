"""Run and score OCR engines on the CC0 real-government subset of vn-ocr-documents-eval.

This is separate from the private 300-page pilot. It stores images and candidate text only in the
chosen work directory, prints aggregate metrics only, and uses the benchmark's human-verified text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
import statistics
import subprocess
import time
from pathlib import Path

from evaluate_ocr import bootstrap_ci, edit_distance, normalized, unordered_word_matches


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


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


def make_candidates(args: argparse.Namespace, gold: list[dict]) -> dict[str, Path]:
    outputs: dict[str, Path] = {}
    if not (args.run_indra_model or args.run_tesseract):
        return outputs
    if not args.work_dir:
        raise SystemExit("--work-dir is required when running engines")
    args.work_dir.mkdir(parents=True, exist_ok=True)
    image_root = args.dataset_dir / "real"

    if args.run_indra_model:
        try:
            import cv2
            import indra_ocr
        except ImportError as exc:
            raise SystemExit(f"Indra OCR runtime unavailable: {type(exc).__name__}") from exc
        if not args.run_indra_model.is_dir():
            raise SystemExit("--run-indra-model must point to an existing local model directory")
        engine = indra_ocr.load(path=str(args.run_indra_model))
        output = args.work_dir / "indra_v1.jsonl"
        with output.open("w", encoding="utf-8") as destination:
            for row in gold:
                image_path = image_root / row["file_name"]
                started = time.perf_counter()
                try:
                    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
                    if image is None:
                        raise ValueError("image_decode_failed")
                    result = engine.ocr(preprocess(image, args.indra_preprocess, cv2))
                    text = "\n".join(
                        line.text for line in getattr(result, "lines", [])
                        if getattr(line, "text", "").strip()
                    )
                    error = None
                except Exception as exc:
                    text, error = "", type(exc).__name__
                destination.write(json.dumps({
                    "doc_id": row["doc_id"], "page": 1, "text": text,
                    "engine": f"indra_v1_{args.indra_preprocess}",
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1), "error": error,
                }, ensure_ascii=False) + "\n")
        outputs["indra_v1"] = output

    if args.run_tesseract:
        tessdata = args.tessdata_dir
        if not tessdata or not (tessdata / "vie.traineddata").is_file() or not (tessdata / "eng.traineddata").is_file():
            raise SystemExit("--tessdata-dir must contain both vie.traineddata and eng.traineddata")
        tesseract = shutil.which("tesseract")
        if not tesseract:
            raise SystemExit("tesseract executable not found")
        output = args.work_dir / "tesseract_vie_eng.jsonl"
        with output.open("w", encoding="utf-8") as destination:
            for row in gold:
                image_path = image_root / row["file_name"]
                started = time.perf_counter()
                try:
                    result = subprocess.run(
                        [tesseract, str(image_path), "stdout", "--tessdata-dir", str(tessdata),
                         "-l", "vie+eng", "--psm", "3"],
                        check=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                    )
                    text, error = result.stdout.strip(), None
                except (OSError, subprocess.SubprocessError) as exc:
                    text, error = "", type(exc).__name__
                destination.write(json.dumps({
                    "doc_id": row["doc_id"], "page": 1, "text": text,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000, 1), "error": error,
                }, ensure_ascii=False) + "\n")
        outputs["tesseract_vie_eng"] = output
    return outputs


def score(name: str, candidate_path: Path, gold: list[dict], *, seed: int) -> tuple[dict, dict]:
    candidate_rows = read_jsonl(candidate_path)
    candidate: dict[tuple[str, int], dict] = {}
    for row in candidate_rows:
        key = (str(row["doc_id"]), int(row["page"]))
        if key in candidate:
            raise SystemExit(f"duplicate {name} page: {key[0]}:{key[1]}")
        candidate[key] = row
    gold_by_key = {(row["doc_id"], 1): row for row in gold}
    unknown = set(candidate) - set(gold_by_key)
    if unknown:
        raise SystemExit(f"{name} has {len(unknown)} page(s) absent from public gold")

    pages = []
    paired_pages = {}
    per_document = {}
    latencies = []
    for key, expected in gold_by_key.items():
        actual = candidate.get(key, {"text": "", "error": "missing_output"})
        gold_text = normalized(expected["text"])
        predicted = normalized(actual.get("text", ""))
        gold_no_ws, predicted_no_ws = gold_text.replace(" ", ""), predicted.replace(" ", "")
        gold_folded = normalized(gold_text, strip_marks=True).replace(" ", "")
        predicted_folded = normalized(predicted, strip_marks=True).replace(" ", "")
        gold_words, predicted_words = gold_text.split(), predicted.split()
        character_errors = edit_distance(gold_text, predicted)
        metrics = {
            "doc_id": key[0],
            "errors": character_errors, "gold_chars": len(gold_text),
            "errors_no_ws": edit_distance(gold_no_ws, predicted_no_ws), "gold_no_ws_chars": len(gold_no_ws),
            "errors_no_marks": edit_distance(gold_folded, predicted_folded), "gold_no_mark_chars": len(gold_folded),
            "word_errors": edit_distance(gold_words, predicted_words), "gold_words": len(gold_words),
            "exact": int(gold_text == predicted),
            "normalized_edit_similarity": 1 - character_errors / max(len(gold_text), len(predicted), 1),
            "unordered_word_matches": unordered_word_matches(expected["text"], actual.get("text", "")),
        }
        pages.append(metrics)
        paired_pages[key] = metrics
        per_document[key[0]] = {
            "cer_whitespace_normalized": metrics["errors"] / max(metrics["gold_chars"], 1),
            "page_exact_match": bool(metrics["exact"]),
            "runtime_error": bool(actual.get("error")),
            "empty_output": not predicted,
        }
        elapsed = actual.get("elapsed_ms")
        if isinstance(elapsed, (int, float)) and math.isfinite(elapsed) and elapsed >= 0:
            latencies.append(float(elapsed))

    total_chars = sum(page["gold_chars"] for page in pages)
    total_no_ws = sum(page["gold_no_ws_chars"] for page in pages)
    total_folded = sum(page["gold_no_mark_chars"] for page in pages)
    total_words = sum(page["gold_words"] for page in pages)
    cer = sum(p["errors"] for p in pages) / max(total_chars, 1)
    wer = sum(p["word_errors"] for p in pages) / max(total_words, 1)
    unordered = {}
    for threshold in ("0.0", "0.1", "0.2", "0.3"):
        matched = sum(p["unordered_word_matches"][threshold]["matched"] for p in pages)
        reference_words = sum(p["unordered_word_matches"][threshold]["reference_words"] for p in pages)
        predicted_words = sum(p["unordered_word_matches"][threshold]["predicted_words"] for p in pages)
        precision = matched / predicted_words if predicted_words else float(reference_words == 0)
        recall = matched / reference_words if reference_words else float(predicted_words == 0)
        unordered[threshold] = {
            "matched_words": matched,
            "reference_words": reference_words,
            "predicted_words": predicted_words,
            "accuracy_recall": recall,
            "precision": precision,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        }
    result = {
        "name": name,
        "candidate_pages": len(candidate),
        "gold_pages": len(gold),
        "coverage": len(candidate) / max(len(gold), 1),
        "missing_candidate_pages": len(gold) - len(candidate),
        "runtime_errors": sum(p["runtime_error"] for p in per_document.values()),
        "empty_outputs": sum(p["empty_output"] for p in per_document.values()),
        "cer_whitespace_normalized": cer,
        "character_accuracy_1_minus_cer": 1 - cer,
        "cer_without_whitespace": sum(p["errors_no_ws"] for p in pages) / max(total_no_ws, 1),
        "cer_without_diacritics": sum(p["errors_no_marks"] for p in pages) / max(total_folded, 1),
        "wer": wer,
        "ordered_word_accuracy_1_minus_wer": 1 - wer,
        "normalized_edit_similarity_macro": statistics.mean(p["normalized_edit_similarity"] for p in pages) if pages else None,
        "nist_trait_unordered_word": unordered,
        "page_exact_match": sum(p["exact"] for p in pages) / max(len(pages), 1),
        "macro_document_cer": statistics.mean(v["cer_whitespace_normalized"] for v in per_document.values()) if per_document else None,
        "latency_ms_median": statistics.median(latencies) if latencies else None,
        "latency_ms_p95": sorted(latencies)[min(len(latencies) - 1, math.ceil(0.95 * len(latencies)) - 1)] if latencies else None,
        "bootstrap_95_ci": bootstrap_ci(pages, seed=seed),
        "per_document": per_document,
    }
    return result, paired_pages


def paired_bootstrap(candidate: dict, reference: dict, *, seed: int, rounds: int = 5000) -> dict:
    common = sorted(set(candidate) & set(reference))
    if not common:
        return {"n_pages": 0, "n_documents": 0, "candidate_minus_reference_cer": None, "ci95": None}
    pages_by_document: dict[str, list[tuple[str, int]]] = {}
    for key in common:
        pages_by_document.setdefault(key[0], []).append(key)
    documents = sorted(pages_by_document)
    denominator = sum(candidate[key]["gold_chars"] for key in common)
    point = (
        sum(candidate[key]["errors"] - reference[key]["errors"] for key in common)
        / max(denominator, 1)
    )
    rng = random.Random(seed)
    diffs = []
    for _ in range(rounds):
        sampled_documents = [documents[rng.randrange(len(documents))] for _ in documents]
        sample = [key for document in sampled_documents for key in pages_by_document[document]]
        chars = sum(candidate[key]["gold_chars"] for key in sample)
        errors = sum(candidate[key]["errors"] - reference[key]["errors"] for key in sample)
        diffs.append(errors / max(chars, 1))
    diffs.sort()
    return {
        "n_pages": len(common),
        "n_documents": len(documents),
        "bootstrap_unit": "document",
        "candidate_minus_reference_cer": point,
        "ci95": [diffs[int(rounds * 0.025)], diffs[min(rounds - 1, int(rounds * 0.975))]],
        "rounds": rounds,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dataset-dir", type=Path, required=True, help="Local vn-ocr-documents-eval snapshot")
    ap.add_argument("--candidate", action="append", default=[], metavar="NAME=JSONL")
    ap.add_argument("--run-indra-model", type=Path, help="Run local Indra OCR v1 and score it")
    ap.add_argument("--indra-preprocess", choices=("gray", "otsu", "adaptive", "clahe_up", "otsu_deskew"), default="gray")
    ap.add_argument("--run-tesseract", action="store_true")
    ap.add_argument("--tessdata-dir", type=Path)
    ap.add_argument("--work-dir", type=Path, help="Private output directory for candidate text")
    ap.add_argument("--out", type=Path, required=True, help="Aggregate-only score JSON")
    ap.add_argument("--seed", type=int, default=20261129)
    args = ap.parse_args()
    gold_path = args.dataset_dir / "real" / "metadata.jsonl"
    if not gold_path.is_file():
        raise SystemExit("dataset is missing real/metadata.jsonl; use the real subset only")
    gold = read_jsonl(gold_path)
    if len(gold) != 9 or any(not row.get("text") for row in gold):
        raise SystemExit("expected all 9 public-domain real pages with ground-truth text")
    candidates = make_candidates(args, gold)
    for item in args.candidate:
        if "=" not in item:
            raise SystemExit("each --candidate must be NAME=JSONL")
        name, file = item.split("=", 1)
        if not name or name in candidates:
            raise SystemExit(f"empty or duplicate candidate name: {name!r}")
        candidates[name] = Path(file)
    if not candidates:
        raise SystemExit("provide --candidate or request a local engine run")

    summaries, page_scores = {}, {}
    for name, path in candidates.items():
        summaries[name], page_scores[name] = score(
            name, path, gold, seed=args.seed + sum(map(ord, name))
        )
        summaries[name]["candidate_sha256"] = sha256(path)
    comparisons = {}
    if "tesseract_vie_eng" in page_scores:
        for name, scores in page_scores.items():
            if name != "tesseract_vie_eng":
                comparisons[f"{name}_vs_tesseract_vie_eng"] = paired_bootstrap(
                    scores, page_scores["tesseract_vie_eng"], seed=args.seed + 41
                )

    report = {
        "benchmark": "nrl-ai/vn-ocr-documents-eval",
        "subset": "real",
        "snapshot_revision": "36f3060fd7628937c77c1b1e2a95892f24f562e0",
        "gold_metadata_sha256": sha256(gold_path),
        "scoring_code_sha256": {
            "benchmark_public_vn.py": sha256(Path(__file__)),
            "evaluate_ocr.py": sha256(Path(__file__).with_name("evaluate_ocr.py")),
        },
        "gold_pages": len(gold),
        "seed": args.seed,
        "scoring_policy": "Strict CER/WER: NFC, collapse whitespace, preserve case/diacritics/punctuation; NIST TRAIT-style unordered tokens: casefold, strip punctuation except internal hyphen, one-to-one token matching at NED thresholds 0/.1/.2/.3; document-cluster bootstrap, 2000 resamples",
        "candidates": summaries,
        "paired_comparisons": comparisons,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, result in report["candidates"].items():
        print(
            f"{name}: n={result['candidate_pages']}/9 CER={result['cer_whitespace_normalized']:.5f} "
            f"WER={result['wer']:.5f} exact={result['page_exact_match']:.3f} "
            f"errors={result['runtime_errors']} empty={result['empty_outputs']}"
        )
    for name, result in report["paired_comparisons"].items():
        delta = result["candidate_minus_reference_cer"]
        interval = result["ci95"]
        print(
            f"{name}: paired ΔCER={delta:.5f} 95%CI=[{interval[0]:.5f},{interval[1]:.5f}] "
            f"documents={result['n_documents']} pages={result['n_pages']}"
        )
    print(f"aggregate-only report written to {args.out}")


if __name__ == "__main__":
    main()
