import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "audits" / "real_scans"))
import acceptor  # noqa: E402


def test_ltt_needs_the_certificate_floor():
    s = np.linspace(1, 0, 100)
    assert acceptor.ltt(s, np.ones(100, bool)) == math.inf  # 100 < MIN_CERT accepts


def test_ltt_takes_everything_when_clean():
    s = np.linspace(1, 0, 400)
    assert acceptor.ltt(s, np.ones(400, bool)) == s[-1]


def test_ltt_stops_at_the_first_failure():
    n = 600
    s = np.linspace(1, 0, n)
    ok = np.ones(n, bool)
    ok[[10, 20, 30]] = False  # three early errors: 3 of 400 fails at alpha 1%, delta 0.1
    t = acceptor.ltt(s, ok)
    assert t == math.inf
    ok = np.ones(n, bool)
    ok[[450, 451, 452, 453]] = False  # clean until 450, then a burst
    t = acceptor.ltt(s, ok)
    acc = s >= t
    assert acc.sum() >= 450 and acceptor.score_set(s, ok, t, n)["certified"]


def test_ltt_ties_enter_together():
    s = np.r_[np.ones(300), np.zeros(300)]
    ok = np.ones(600, bool)
    ok[350:400] = False  # the tied low block is bad: only the top block may pass
    assert acceptor.ltt(s, ok) == 1.0


def test_kind_comes_from_the_read_not_the_listing():
    assert acceptor.kind_of("123/QĐ-BTC") == "QĐ"
    assert acceptor.kind_of("12/2024/TT-BTC") == "TT"
    assert acceptor.kind_of("7/VBHN-BTC") == "VBHN"
    assert acceptor.kind_of("5/XYZ") == "other"


def test_fit_separates_a_clean_signal():
    rng = np.random.default_rng(0)
    a = rng.integers(0, 2, 500)
    X = np.c_[np.ones(500), a]
    y = (a == 1).astype(float)
    y[:5] = 1 - y[:5]
    w = acceptor.fit(X, y)
    assert w[1] > 2


def test_batch_ranges_as_written_in_acceptor_md():
    import argparse

    import pytest

    assert acceptor.batch_range("3..14") == list(range(3, 15))
    assert acceptor.batch_range("7") == [7]
    for bad in ("x..y", "5..3", "3..", "-1", ""):
        with pytest.raises(argparse.ArgumentTypeError):
            acceptor.batch_range(bad)


def test_missing_private_data_is_reported_not_raised(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(acceptor, "ROOT", tmp_path)
    monkeypatch.setattr(acceptor, "HERE", tmp_path / "audits" / "real_scans")
    with pytest.raises(SystemExit, match="batch 3: data/private/vbcp3/scan_rows.json not found"):
        acceptor.build([3])
    monkeypatch.setattr(acceptor, "OUT", tmp_path / "out")
    with pytest.raises(SystemExit, match="run `acceptor.py features 3..14` first"):
        acceptor.main(["lobo"])
