"""Audit: recompute every real-scan certificate verdict from the per-document records, independently of
rescore.py, and check the README headline and the workbench's summary line against them."""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "audits" / "real_scans" / "records"
ALPHA, DELTA = 0.01, 0.1  # PREREG.md "Third batch (v3)" item 3


def binom_cdf(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def count(batch: int, version: int, truth: str = "ok_page") -> tuple[int, int, int]:
    rows = list(csv.DictReader((REC / f"b{batch}_v{version}.csv").open(encoding="utf-8")))
    acc = [r for r in rows if r["accepted"] == "True"]
    return len(rows), len(acc), sum(r[truth] == "False" for r in acc)


def summary_rows() -> list[dict]:
    out = []
    for line in (REC / "SUMMARY.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (\d+) \| v(\d+) \| ([^|]+)\|.*\| ([0-9.]+) \| (yes|no) \| (yes|no|—) \|$", line)
        if m:
            out.append({"batch": int(m.group(1)), "version": int(m.group(2)), "p": float(m.group(4)),
                        "certified": m.group(5) == "yes", "claim": m.group(3).strip()})
    return out


SUMMARY = summary_rows()


def test_summary_table_parsed():
    assert len(SUMMARY) == 12 and {r["batch"] for r in SUMMARY} == set(range(3, 15))


@pytest.mark.parametrize("row", SUMMARY, ids=lambda r: f"b{r['batch']}_v{r['version']}")
def test_certificate_recomputed_from_records(row):
    n, acc, wrong = count(row["batch"], row["version"])
    p = binom_cdf(wrong, acc, ALPHA)
    assert row["claim"] == f"{acc}/{n}, {wrong} wrong"
    assert round(p, 3) == pytest.approx(row["p"], abs=0.0011)
    assert (p <= DELTA) == row["certified"]


def test_readme_headline_batch14():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "382 accepts, one wrong accept" in text and "at least 388 accepts" in text
    n, acc, wrong = count(14, 13)
    assert (acc, wrong) == (382, 1)
    assert binom_cdf(1, 388, ALPHA) <= DELTA < binom_cdf(1, 387, ALPHA)
    assert binom_cdf(1, 382, ALPHA) > DELTA


def test_workbench_certified_count_matches_records():
    """AuditBenchmarks.tsx prints a hand-typed 'Certified on X of Y tested batches' (finding VDI-02)."""
    tsx = (ROOT / "src" / "components" / "AuditBenchmarks.tsx").read_text(encoding="utf-8")
    certified = sum(r["certified"] for r in SUMMARY)
    tested = len(SUMMARY)  # every batch 3-14 had a pre-registered certificate
    m = re.search(r"Certified on (\d+) of (\d+) tested batches", tsx)
    if m is None:  # computed from auditData.ts instead of typed in: count its rows the same way
        assert "certifiedCount(REAL_SCAN_BATCH_AUDITS)" in tsx
        data = (ROOT / "src" / "data" / "auditData.ts").read_text(encoding="utf-8")
        rows = data[data.index("REAL_SCAN_BATCH_AUDITS: RealScanBatchAudit[] = ["):]
        states = re.findall(r"certified: '(certified|narrow|failed|untested)'", rows)
        shown = (sum(x in ("certified", "narrow") for x in states), sum(x != "untested" for x in states))
    else:
        shown = (int(m.group(1)), int(m.group(2)))
    assert shown == (certified, tested)


def test_batch3_marked_tested_in_workbench():
    data = (ROOT / "src" / "data" / "auditData.ts").read_text(encoding="utf-8")
    block = data[data.index("id: 'v3-b3'"):data.index("id: 'v4-b4'")]
    assert "certified: 'untested'" not in block, "PREREG.md pre-registered batch 3's certificate; it failed (p=0.728)"


@pytest.mark.parametrize("row", [r for r in SUMMARY if r["certified"]], ids=lambda r: f"b{r['batch']}_v{r['version']}")
def test_certification_does_not_hinge_on_adjudication(row):
    """A certified verdict that flips to 'not certified' when scored against the listing rests on the
    post-hoc page adjudication; the README must say so (finding VDI-03). Fails for b5, b8, b11, b13."""
    _, acc, wrong_listing = count(row["batch"], row["version"], truth="ok_listing")
    p_listing = binom_cdf(wrong_listing, acc, ALPHA)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    disclosed = re.search(r"batches [0-9, and]*\b%d\b" % row["batch"], readme) and "adjudicat" in readme
    assert p_listing <= DELTA or disclosed, (
        f"b{row['batch']}: certified against the page (p={row['p']}), not against the listing "
        f"({wrong_listing} wrong, p={p_listing:.3f}); README does not disclose it")
