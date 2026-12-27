"""rescore.py: claim parsing, independent statistics, per-document records, manifest check."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rescore", ROOT / "audits" / "real_scans" / "rescore.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def test_claim_is_read_from_the_primary_line():
    text = (
        "- Report only, v12: 400 of 500 accepted, 3 wrong\n"
        "- Primary, v13: 359 of 500 accepted (71.8%, Wilson 95% 67.7%–75.6%, bar 70% → met), "
        "0 wrong against the page, 95% upper bound 0.8% → **GO**\n"
    )
    assert R.parse_claim(text) == {"accepted": 359, "n": 500, "wrong": 0}
    v3 = "1. Primary (v3, rules + agreement): 264 of 340 accepted, 3 wrong, 95% upper bound 2.9% → **GO**."
    assert R.parse_claim(v3) == {"accepted": 264, "n": 340, "wrong": 3}
    assert R.parse_claim("no primary here") is None


@pytest.mark.parametrize(
    ("w", "n", "upper", "p"),
    [(0, 359, 0.008, 0.027), (1, 382, 0.012, 0.105), (1, 395, 0.012, 0.094), (2, 350, 0.018, 0.319)],
)
def test_statistics_match_the_published_verdicts(w, n, upper, p):
    v = R.verdicts(n, w, 500)
    assert round(v["upper"], 3) == upper
    assert round(v["p"], 3) == p


def test_upper_bound_edges():
    assert R.cp_upper(0, 0) == 1.0
    assert R.cp_upper(5, 5) == 1.0
    assert math.isclose(R.cp_upper(0, 100), 1 - 0.05 ** (1 / 100), rel_tol=1e-6)


def test_certificate_needs_enough_accepts():
    assert not R.verdicts(200, 0, 500)["certified"]  # p is small, but fewer than 230 accepts
    assert R.verdicts(359, 0, 500)["certified"]


def _row(i, v, scan=True):
    return {"id": i, "scan": scan, "kind": "QĐ", "v13": v}


def test_records_hold_no_read_values_and_score_against_the_page():
    rows = [
        _row(2, {"num": "1/QĐ-TTg", "date": [1, 1, 2026], "where": "page1", "ok_listing": False, "ok_page": True, "adjudicated": True}),
        _row(1, {"num": None, "date": None, "where": "page1", "rveto": True, "ok_listing": False, "ok_page": False, "adjudicated": False}),
        _row(3, {"num": "3/QĐ-TTg", "date": [1, 1, 2026], "where": "auth", "ok_listing": False, "ok_page": False, "adjudicated": False}),
    ]
    recs = R.records(rows, 13)
    assert all("num" not in r and "date" not in r for r in recs)
    by_id = {r["id"]: r for r in recs}
    assert by_id[1] == {
        "id": 1, "scan": True, "kind": "QĐ", "where": "page1", "accepted": False,
        "ok_listing": "", "ok_page": "", "adjudicated": False, "removed_by": "R",
    }
    assert by_id[2]["accepted"] and by_id[2]["ok_page"] is True
    c = R.recount(recs)
    assert (c["accepted"], c["wrong"], c["n"]) == (2, 1, 3)


def test_v3_accepts_on_rules_and_agreement():
    rows = [
        {"id": 1, "scan": False, "kind": "TT", "v3": {"rules": True, "agree": True, "num_ok": True, "date_ok": False}},
        {"id": 2, "scan": False, "kind": "TT", "v3": {"rules": True, "agree": False, "num_ok": True, "date_ok": True}},
    ]
    c = R.recount(R.records(rows, 3))
    assert (c["accepted"], c["wrong"]) == (1, 1)


def test_v4_primary_is_stage_one_only():
    base = {"date": [1, 1, 2026], "ok_listing": True, "ok_page": True, "adjudicated": False}
    rows = [
        {"id": 1, "scan": True, "kind": "QĐ", "v4": {**base, "num": "1/QĐ-TTg", "stage": 1}},
        {"id": 2, "scan": True, "kind": "QĐ", "v4": {**base, "num": "2/QĐ-TTg", "stage": 2}},
        {"id": 3, "scan": True, "kind": "QĐ", "v4": {**base, "num": None, "stage": 0}},
    ]
    assert R.recount(R.records(rows, 4))["accepted"] == 1


def test_reproduces_compares_counts_only():
    a = {"accepted": 359, "n": 500, "wrong": 0}
    assert R.same(a, {**a, "upper": 0.008}) is True
    assert R.same(a, {**a, "accepted": 358}) is False
    assert R.same(None, a) is None


def test_in_sample_entry_swaps_in_the_other_versions_code():
    m = {"batches": [
        {"batch": 4, "version": 4, "commit": "c4", "flag": "--confirm4", "results": "RESULTS_v4.md", "blobs": {"a": "1"}},
        {"batch": 11, "version": 11, "commit": "c11", "flag": "--confirm11", "results": "RESULTS_v11.md", "blobs": {"a": "2"}},
    ]}
    e = R.entry_for(m, 4, 11)
    assert (e["batch"], e["version"], e["commit"], e["blobs"], e["results"], e["in_sample"]) == (4, 11, "c11", {"a": "2"}, None, True)
    assert R.entry_for(m, 4, None)["commit"] == "c4"
    with pytest.raises(SystemExit):
        R.entry_for(m, 2, None)


def test_frozen_manifest_matches_git():
    assert R.verify(R.load_manifest()) == []


def test_batches_must_be_numbers():
    manifest = R.load_manifest()
    assert R.parse_batches(["13", "14"], manifest) == [13, 14]
    assert R.parse_batches(["all"], manifest) == [e["batch"] for e in manifest["batches"]]
    with pytest.raises(SystemExit, match="batches must be numbers or 'all', got: abc"):
        R.parse_batches(["13", "abc"], manifest)


def test_preflight_names_every_missing_requirement(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ROOT", tmp_path)
    monkeypatch.setattr(R, "PY", tmp_path / ".venv" / "bin" / "python")
    problems = R.preflight([13], platform="linux")
    assert any("needs macOS" in p for p in problems)
    assert any(".venv/bin/python not found" in p for p in problems)
    assert any("data/private/vbcp13 not found" in p for p in problems)

    (tmp_path / "data" / "private" / "vbcp13").mkdir(parents=True)
    R.PY.parent.mkdir(parents=True)
    R.PY.touch()
    for b in R.BINARIES:
        (tmp_path / b).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / b).touch()
    assert R.preflight([13], platform="darwin") == []


def test_run_stops_before_building_a_sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "SANDBOX", tmp_path / "sandbox")
    monkeypatch.setattr(R, "preflight", lambda batches, platform=None: [f"batch {batches[0]}: missing"])
    with pytest.raises(SystemExit, match="cannot run:\nbatch 13: missing"):
        R.main(["run", "13"])
    with pytest.raises(SystemExit, match="batch 99 is not in frozen.json"):
        R.main(["run", "99"])
    assert not (tmp_path / "sandbox").exists()


def test_every_frozen_commit_exists_and_is_an_ancestor_of_head():
    """A history rewrite must fail loudly, not when someone next re-scores a batch."""
    assert R.commit_problems(R.load_manifest()) == []


def test_commit_check_names_missing_and_off_branch_commits(tmp_path, monkeypatch):
    import subprocess

    def sh(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, capture_output=True, text=True, check=True).stdout.strip()

    sh("init", "-q", "-b", "main")
    sh("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "a")
    on_main = sh("rev-parse", "HEAD")
    sh("checkout", "-q", "-b", "side")
    sh("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "b")
    off_branch = sh("rev-parse", "HEAD")
    sh("checkout", "-q", "main")
    monkeypatch.setattr(R, "ROOT", tmp_path)
    m = {"batches": [
        {"batch": 3, "version": 3, "commit": on_main},
        {"batch": 4, "version": 4, "commit": off_branch},
        {"batch": 5, "version": 5, "commit": "0" * 40},
    ]}
    problems = R.commit_problems(m)
    assert problems == [
        f"batch 4 (v4 @ {off_branch}): commit is not an ancestor of HEAD",
        f"batch 5 (v5 @ {'0' * 40}): commit not in this repository",
    ]
    assert R.verify(m) == problems  # verify reports them instead of crashing in git ls-tree


def test_committed_summary_matches_the_records():
    """records/SUMMARY.md lagged the records: b4..b11 v13 rows were added without rerunning `summary`."""
    committed = (ROOT / "audits" / "real_scans" / "records" / "SUMMARY.md").read_text(encoding="utf-8")
    assert committed == R.render_summary(), "run: python audits/real_scans/rescore.py summary"
