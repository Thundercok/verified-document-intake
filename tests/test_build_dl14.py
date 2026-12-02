"""audits/real_scans/build_dl14.py: only unseen entries after batch 13 are kept, in order."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "build_dl14", Path(__file__).resolve().parents[1] / "audits" / "real_scans" / "build_dl14.py"
)
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def test_eligible_keeps_order_and_drops_used_numbers():
    docs = [{"number": n} for n in ("1/A", "2/A", "3/A", "4/A")]
    lines = ["0\tu0", "1\tu1", "2\tu2", "3\tu3"]
    assert B.eligible(lines, docs, {"3/A"}, 0) == ["1\tu1", "3\tu3"]
