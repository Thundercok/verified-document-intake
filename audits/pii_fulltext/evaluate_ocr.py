"""Score local OCR candidate JSONL files against a completed human-reviewed transcript.

The report contains aggregate metrics only; it never prints recognized or corrected text.
Candidate rows must have doc_id, page, and text. Gold rows must be emitted by
finalize_ocr_review.py and explicitly identify a human reviewer.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Sequence


def normalized(text: str, *, strip_marks: bool = False) -> str:
    text = unicodedata.normalize("NFC", text)
    text = " ".join(text.split())
    if strip_marks:
        text = "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        )
        text = unicodedata.normalize("NFC", text)
    return text


def edit_distance(left: Sequence[Any], right: Sequence[Any]) -> int:
    """Exact Levenshtein distance with an expanding diagonal band for near matches."""
    if len(left) > len(right):
        left, right = right, left
    prefix = 0
    limit = len(left)
    while prefix < limit and left[prefix] == right[prefix]:
        prefix += 1
    left, right = left[prefix:], right[prefix:]
    suffix = 0
    while suffix < len(left) and left[-suffix - 1] == right[-suffix - 1]:
        suffix += 1
    if suffix:
        left, right = left[:-suffix], right[:-suffix]
    n, m = len(left), len(right)
    if n == 0:
        return m
    if m == 0:
        return n

    band = max(8, m - n)
    while True:
        inf = band + 1
        previous = {j: j for j in range(0, min(m, band) + 1)}
        for i, a in enumerate(left, 1):
            lo, hi = max(0, i - band), min(m, i + band)
            current: dict[int, int] = {}
            for j in range(lo, hi + 1):
                if j == 0:
                    current[0] = i
                    continue
                current[j] = min(
                    previous.get(j, inf) + 1,
                    current.get(j - 1, inf) + 1,
                    previous.get(j - 1, inf) + (a != right[j - 1]),
                )
            previous = current
        else:
            distance = previous.get(m, inf)
            if distance <= band:
                return distance
        if band >= m:
            # The full band must contain the exact answer; this is a defensive fallback.
            previous = list(range(m + 1))
            for a in left:
                current = [previous[0] + 1]
                for j, b in enumerate(right, 1):
                    current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a != b)))
                previous = current
            return previous[m]
        band = min(m, band * 2)


def nist_word_tokens(text: str) -> list[str]:
    """TRAIT-style case-insensitive tokens with edge punctuation removed."""
    tokens = []
    for token in normalized(text).casefold().split():
        token = "".join(
            char for index, char in enumerate(token)
            if char.isalnum() or (
                char == "-" and index > 0 and index + 1 < len(token)
                and token[index - 1].isalnum() and token[index + 1].isalnum()
            )
        )
        if token:
            tokens.append(token)
    return tokens


def unordered_word_matches(reference: str, hypothesis: str, thresholds=(0.0, 0.1, 0.2, 0.3)) -> dict:
    """NIST TRAIT-style unordered word recall, with one-to-one approximate matching."""
    ref_words, hyp_words = nist_word_tokens(reference), nist_word_tokens(hypothesis)
    pair_similarity = {}
    max_threshold = max(thresholds, default=0.0)
    for ref_index, word in enumerate(ref_words):
        for hyp_index, other in enumerate(hyp_words):
            longest = max(len(word), len(other), 1)
            max_edits = int(max_threshold * longest + 1e-9)
            if abs(len(word) - len(other)) > max_edits:
                continue
            pair_similarity[(ref_index, hyp_index)] = 1 - edit_distance(word, other) / longest
    result = {}
    for threshold in thresholds:
        edges = []
        for ref_index, _ in enumerate(ref_words):
            edges.append([
                hyp_index for hyp_index in range(len(hyp_words))
                if pair_similarity.get((ref_index, hyp_index), -1.0) >= 1 - threshold
            ])
        hyp_to_ref = {}

        def assign(ref_index: int, visited: set[int]) -> bool:
            for hyp_index in edges[ref_index]:
                if hyp_index in visited:
                    continue
                visited.add(hyp_index)
                if hyp_index not in hyp_to_ref or assign(hyp_to_ref[hyp_index], visited):
                    hyp_to_ref[hyp_index] = ref_index
                    return True
            return False

        matched = sum(assign(index, set()) for index in range(len(ref_words)))
        predicted = len(hyp_words)
        precision = matched / predicted if predicted else float(not ref_words)
        recall = matched / len(ref_words) if ref_words else float(not hyp_words)
        result[f"{threshold:.1f}"] = {
            "matched": matched,
            "reference_words": len(ref_words),
            "predicted_words": predicted,
            "accuracy_recall": recall,
            "precision": precision,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        }
    return result


def read_jsonl(path: Path, *, human_gold: bool = False) -> dict[tuple[str, int], dict]:
    records: dict[tuple[str, int], dict] = {}
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            key = (str(row["doc_id"]), int(row["page"]))
            if key in records:
                raise SystemExit(f"duplicate page key in {path}:{line_number}")
            if not isinstance(row.get("text"), str):
                raise SystemExit(f"missing string text in {path}:{line_number}")
            if human_gold and (
                row.get("reviewer_type") != "human"
                or not isinstance(row.get("reviewer"), str)
                or not row["reviewer"].strip()
                or row.get("source") not in {
                    "human_corrected", "human_approved_primary", "human_approved_tesseract",
                    "human_approved_paddleocr_v6", "human_approved_indra_v1",
                }
            ):
                raise SystemExit(f"gold row is not explicitly human-reviewed in {path}:{line_number}")
            records[key] = row
    return records


def bootstrap_ci(pages: list[dict], *, seed: int, rounds: int = 2000) -> dict:
    if not pages:
        return {"cer95": None, "exact95": None, "bootstrap_unit": "document"}
    rng = random.Random(seed)
    clusters: dict[str, list[dict]] = defaultdict(list)
    for index, page in enumerate(pages):
        clusters[str(page.get("doc_id", f"__page_{index}"))].append(page)
    documents = list(clusters)
    n_documents = len(documents)
    cer_values, exact_values = [], []
    for _ in range(rounds):
        sampled_documents = [documents[rng.randrange(n_documents)] for _ in range(n_documents)]
        sample = [page for document in sampled_documents for page in clusters[document]]
        chars = sum(x["gold_chars"] for x in sample)
        cer_values.append(sum(x["errors"] for x in sample) / max(chars, 1))
        exact_values.append(sum(x["exact"] for x in sample) / len(sample))
    cer_values.sort()
    exact_values.sort()
    low, high = int(rounds * 0.025), min(rounds - 1, int(rounds * 0.975))
    return {
        "cer95": [cer_values[low], cer_values[high]],
        "exact95": [exact_values[low], exact_values[high]],
        "bootstrap_unit": "document",
        "n_documents": n_documents,
        "rounds": rounds,
    }


def summarize(pages: list[dict], *, seed: int) -> dict:
    chars = sum(x["gold_chars"] for x in pages)
    words = sum(x["gold_words"] for x in pages)
    no_mark_chars = sum(x["gold_no_mark_chars"] for x in pages)
    latencies = sorted(x["elapsed_ms"] for x in pages if x.get("elapsed_ms") is not None)
    latency = None
    if latencies:
        latency = {
            "n": len(latencies),
            "mean": sum(latencies) / len(latencies),
            "median": (latencies[(len(latencies) - 1) // 2] + latencies[len(latencies) // 2]) / 2,
            "p95": latencies[min(len(latencies) - 1, math.ceil(0.95 * len(latencies)) - 1)],
        }
    cer = sum(x["errors"] for x in pages) / max(chars, 1)
    wer = sum(x["word_errors"] for x in pages) / max(words, 1)
    thresholds = sorted({key for row in pages for key in row.get("unordered_word_matches", {})})
    unordered = {}
    for threshold in thresholds:
        matched = sum(row["unordered_word_matches"][threshold]["matched"] for row in pages)
        ref_words = sum(row["unordered_word_matches"][threshold]["reference_words"] for row in pages)
        hyp_words = sum(row["unordered_word_matches"][threshold]["predicted_words"] for row in pages)
        precision = matched / hyp_words if hyp_words else float(ref_words == 0)
        recall = matched / ref_words if ref_words else float(hyp_words == 0)
        unordered[threshold] = {
            "matched_words": matched,
            "reference_words": ref_words,
            "predicted_words": hyp_words,
            "accuracy_recall": recall,
            "precision": precision,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        }
    return {
        "pages": len(pages),
        "cer": cer,
        "character_accuracy_1_minus_cer": 1 - cer,
        "cer_without_whitespace": sum(x["errors_no_ws"] for x in pages) / max(sum(x["gold_no_ws_chars"] for x in pages), 1),
        "cer_without_diacritics": sum(x["errors_no_marks"] for x in pages) / max(no_mark_chars, 1),
        "wer": wer,
        "ordered_word_accuracy_1_minus_wer": 1 - wer,
        "normalized_edit_similarity_macro": sum(x.get("normalized_edit_similarity", 0.0) for x in pages) / max(len(pages), 1),
        "nist_trait_unordered_word": unordered,
        "page_exact_match": sum(x["exact"] for x in pages) / max(len(pages), 1),
        "latency_ms": latency,
        "bootstrap_95_ci": bootstrap_ci(pages, seed=seed),
    }


def field_exact_metrics(
    gold: dict[tuple[str, int], dict],
    candidate: dict[tuple[str, int], dict],
    *, seed: int,
    rounds: int = 2000,
) -> dict:
    """Check whether each human-labelled field appears exactly in the OCR page text.

    Values are NFC-normalized and whitespace-collapsed. Empty gold values are treated as
    not applicable; this is exact transcription presence, not semantic field extraction.
    Confidence intervals resample source documents so fields and pages stay clustered.
    """
    by_page: dict[tuple[str, int], list[tuple[str, bool]]] = defaultdict(list)
    for key, reviewed in gold.items():
        if reviewed.get("fields_reviewed") is not True:
            continue
        fields = reviewed.get("fields")
        if not isinstance(fields, dict):
            raise SystemExit(f"human field annotations are invalid for {key[0]}:{key[1]}")
        predicted_text = normalized(candidate.get(key, {}).get("text", ""))
        for name, expected in fields.items():
            if not isinstance(expected, str):
                raise SystemExit(f"human field value is not text for {key[0]}:{key[1]}")
            expected = normalized(expected)
            if expected:
                by_page[key].append((str(name), expected in predicted_text))

    by_field: dict[str, list[bool]] = defaultdict(list)
    for rows in by_page.values():
        for name, exact in rows:
            by_field[name].append(exact)
    total = sum(len(rows) for rows in by_page.values())
    correct = sum(sum(int(exact) for _, exact in rows) for rows in by_page.values())
    ci = None
    if by_page:
        by_document: dict[str, list[list[tuple[str, bool]]]] = defaultdict(list)
        for key, rows in by_page.items():
            by_document[key[0]].append(rows)
        documents = list(by_document)
        rng = random.Random(seed)
        estimates = []
        for _ in range(rounds):
            sampled = [documents[rng.randrange(len(documents))] for _ in documents]
            rows = [page_rows for document in sampled for page_rows in by_document[document]]
            n = sum(len(page_rows) for page_rows in rows)
            hit = sum(sum(int(exact) for _, exact in page_rows) for page_rows in rows)
            if n:
                estimates.append(hit / n)
        estimates.sort()
        if estimates:
            ci = [estimates[int(rounds * 0.025)], estimates[min(rounds - 1, int(rounds * 0.975))]]
    return {
        "pages_with_field_review": len(by_page),
        "field_instances": total,
        "exact_match": correct / total if total else None,
        "document_cluster_bootstrap_95_ci": ci,
        "bootstrap_unit": "document",
        "by_field": {
            name: {
                "n": len(values),
                "exact": sum(values),
                "exact_match": sum(values) / len(values),
            }
            for name, values in sorted(by_field.items())
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gold", type=Path, required=True, help="Completed pages_human_verified.jsonl")
    ap.add_argument("--candidate", action="append", required=True, metavar="NAME=JSONL")
    ap.add_argument("--strata-tsv", type=Path, help="Optional TSV keyed by doc_id and page")
    ap.add_argument("--out", type=Path, required=True, help="Aggregate-only JSON report, stored privately")
    ap.add_argument("--seed", type=int, default=20261129)
    args = ap.parse_args()

    gold = read_jsonl(args.gold, human_gold=True)
    if not gold:
        raise SystemExit("gold transcript is empty")
    strata: dict[tuple[str, int], dict[str, str]] = {}
    if args.strata_tsv:
        with args.strata_tsv.open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source, delimiter="\t"):
                key = (row["doc_id"], int(row["page"]))
                if key in strata:
                    raise SystemExit(f"duplicate stratum key: {key[0]}:{key[1]}")
                strata[key] = {k: v for k, v in row.items() if k not in {"doc_id", "page"}}

    report = {
        "gold_pages": len(gold),
        "seed": args.seed,
        "metric_protocol": {
            "strict_text": "NFC; collapse whitespace; preserve case, Vietnamese diacritics and punctuation; code-point CER and whitespace-token WER",
            "nist_trait_unordered_word": "casefold; strip punctuation except internal hyphens; one-to-one token matching by normalized edit distance at 0/.1/.2/.3; accuracy is reference-token recall",
            "confidence_interval": "document-cluster bootstrap; resample each source document with all its pages",
        },
        "candidates": {},
    }
    names: set[str] = set()
    for item in args.candidate:
        if "=" not in item:
            raise SystemExit("each --candidate must be NAME=JSONL")
        name, file = item.split("=", 1)
        if not name or name in names:
            raise SystemExit(f"empty or duplicate candidate name: {name!r}")
        names.add(name)
        candidate = read_jsonl(Path(file))
        if not candidate:
            raise SystemExit(f"candidate is empty: {name}")
        unknown = set(candidate) - set(gold)
        if unknown:
            raise SystemExit(f"{name} has {len(unknown)} page(s) absent from human gold")

        page_rows = []
        grouped: dict[str, dict[tuple[str, int], list[dict]]] = defaultdict(lambda: defaultdict(list))
        for key, expected_row in gold.items():
            actual = candidate.get(key, {"text": "", "error": "missing_output"})
            expected = expected_row["text"]
            raw_expected, raw_actual = normalized(expected), normalized(actual["text"])
            no_ws_expected = raw_expected.replace(" ", "")
            no_ws_actual = raw_actual.replace(" ", "")
            folded_expected, folded_actual = normalized(expected, strip_marks=True), normalized(actual["text"], strip_marks=True)
            folded_expected = folded_expected.replace(" ", "")
            folded_actual = folded_actual.replace(" ", "")
            expected_words, actual_words = raw_expected.split(), raw_actual.split()
            character_errors = edit_distance(raw_expected, raw_actual)
            row = {
                "doc_id": key[0],
                "errors": character_errors,
                "gold_chars": len(raw_expected),
                "errors_no_ws": edit_distance(no_ws_expected, no_ws_actual),
                "gold_no_ws_chars": len(no_ws_expected),
                "errors_no_marks": edit_distance(folded_expected, folded_actual),
                "gold_no_mark_chars": len(folded_expected),
                "word_errors": edit_distance(expected_words, actual_words),
                "gold_words": len(expected_words),
                "exact": int(raw_expected == raw_actual),
                "normalized_edit_similarity": 1 - character_errors / max(len(raw_expected), len(raw_actual), 1),
                "unordered_word_matches": unordered_word_matches(expected, actual["text"]),
                "elapsed_ms": actual.get("elapsed_ms")
                if isinstance(actual.get("elapsed_ms"), (int, float))
                and math.isfinite(actual["elapsed_ms"])
                and actual["elapsed_ms"] >= 0
                else None,
            }
            page_rows.append(row)
            for key_name, value in strata.get(key, {}).items():
                grouped[key_name + "=" + value][key].append(row)

        by_stratum = {}
        for group, pages in grouped.items():
            by_stratum[group] = summarize(
                [page for group_rows in pages.values() for page in group_rows],
                seed=args.seed + sum(map(ord, group)),
            )
        report["candidates"][name] = {
            "candidate_pages": len(candidate),
            "coverage": len(candidate) / len(gold),
            "missing_candidate_pages": len(set(gold) - set(candidate)),
            "overall": summarize(page_rows, seed=args.seed),
            "strata": by_stratum,
            "field_exact_match": field_exact_metrics(gold, candidate, seed=args.seed + sum(map(ord, name))),
        }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, result in report["candidates"].items():
        m = result["overall"]
        print(
            f"{name}: pages={m['pages']} coverage={result['coverage']:.3f} "
            f"CER={m['cer']:.5f} CER(no marks)={m['cer_without_diacritics']:.5f} "
            f"WER={m['wer']:.5f} exact={m['page_exact_match']:.3f}"
        )
    print(f"aggregate-only report written to {args.out}")


if __name__ == "__main__":
    main()
