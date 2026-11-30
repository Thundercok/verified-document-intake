"""Rule H of v12 and the Gemma input check (audits/real_scans/run_scans.py, third_reader.py)."""

import importlib.util
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "audits" / "real_scans"
sys.path.insert(0, str(DIR))
spec = importlib.util.spec_from_file_location("run_scans", DIR / "run_scans.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
import third_reader as G  # noqa: E402


def test_h1_gemma_writes_the_stroke():
    assert not G.dstroke_ok("11/2024/TT-BGDDT", "11/2024/TT-BGDĐT")  # batch 11, id 203
    assert not G.dstroke_ok("11/2024/TT-BGDDT", "Số: 11/2024/TT-BGDĐT")
    assert G.dstroke_ok("84/QĐ-BCĐ", "84/QĐ-BCD")  # Gemma drops a stroke: no veto
    assert G.dstroke_ok("126/QĐ-BCĐ", "Số: 126/ QĐ-BCD")
    assert G.dstroke_ok("11/2024/TT-BGDĐT", "11/2024/TT-BGDĐT")
    assert G.dstroke_ok("11/2024/TT-BGDDT", "11/2024/TT-BGDĐT-X")  # other differences: H1 cannot align
    assert G.dstroke_ok("11/2024/TT-BGDDT", None)


def test_h2_one_d_from_a_known_code():
    assert not R.lexicon_d_ok("11/2024/TT-BGDDT")
    assert R.lexicon_d_ok("11/2024/TT-BGDĐT")
    assert R.lexicon_d_ok("884/TTg-CN")
    assert R.lexicon_d_ok("189/QĐ-BCĐ")


def test_apply_h_block_reads_skip_gemma():
    assert not R.apply_h("auth", "11/2024/TT-BGDDT", None)  # H2 still applies
    assert R.apply_h("auth", "5/VBHN-BTC", "5/VBHN-BTĐ")  # H1 is for page-1 reads only
    assert not R.apply_h("page1", "11/2024/TT-BGDDT", "11/2024/TT-BGDĐT")


def test_gemma_missing_before_rule_g():
    def row(num, where, crop, read):
        v = {"num": num, "where": where}
        return {"id": 1, "v10": {**v, "crop": crop, "gemma_read": read}, "v11": dict(v)}

    assert R.gemma_missing([row("1229/QĐ-TTg", "page1", True, False)]) == [1]
    assert R.gemma_missing([row("1229/QĐ-TTg", "auth", True, False)]) == []
    assert R.gemma_missing([row("1229/QĐ-TTg", "page1", False, False)]) == []  # no crop: G abstains
    assert R.gemma_missing([row(None, "", True, False)]) == []
