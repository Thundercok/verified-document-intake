"""Rule R of v13 and the full-text input check (audits/real_scans/run_scans.py)."""

import importlib.util
import sys
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "audits" / "real_scans"
sys.path.insert(0, str(DIR))
spec = importlib.util.spec_from_file_location("run_scans", DIR / "run_scans.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

APPENDIX = "PHỤ LỤC\nKèm theo Quyết định số 337/QĐ-BTC ngày 27 tháng 02 năm 2024 của Bộ Tài chính"


def ms(text, page=2):
    return R.mentions13([{"page": page, "text": text}])


def test_mentions_read_number_tail_and_date():
    assert ms(APPENDIX) == [(337, "QDBTC", (27, 2, 2024))]
    assert ms("kèm theo Thông tư số 06 /2026/TT-VKSTC ngày 09 /02/2026") == [(6, "2026/TTVKSTC", (9, 2, 2026))]
    assert ms("Kèm theo Nghị quyết số1741 /NQ-UBTVQH15, ngày25/6/2025") == [(1741, "NQUBTVQH15", (25, 6, 2025))]
    assert ms("Kèm theo Quyết định số /QĐ-BTP ngày tháng năm 2024") == []  # number left blank
    assert ms("Kèm theo Quyết định số 337/QĐ-BTC của Bộ Tài chính") == []  # no date: not compared
    assert ms("kèm theo Thông tư này. Điểm của mỗi chỉ số 5/2") == []
    assert ms(APPENDIX, page=1) == []  # page 1 holds the accept itself
    # batch 12, id 1042, as Vision read it: "(Kèm theo" and the slash lost at the margin
    assert ms("ơ:Ouyết định số 337QĐ-BTC ngày 27 tháng 02 năm 2024 của Bộ Tài chính)") == [
        (337, "QDBTC", (27, 2, 2024))
    ]


def test_r_another_number_in_the_self_mention():
    assert not R.apply_r("357/QĐ-BTC", (27, 2, 2024), ms(APPENDIX))  # batch 12, id 1042
    assert R.apply_r("337/QĐ-BTC", (27, 2, 2024), ms(APPENDIX))
    assert R.apply_r("337/QD-BTC", [27, 2, 2024], ms(APPENDIX))  # Đ folded, date as a JSON list
    assert R.apply_r("357/QĐ-BTC", (28, 2, 2024), ms(APPENDIX))  # another date: a cited document
    assert R.apply_r("337/QĐ-BTC", (21, 2, 2024), ms(APPENDIX))  # no date arm
    assert R.apply_r("357/QĐ-BTC", (27, 2, 2024), [])  # nothing to compare: kept


def test_r_cited_documents_are_ignored():
    cited = ms("kèm theo Thông tư số 32/2018/TT-BYT ngày 12 tháng 11 năm 2018")
    assert R.apply_r("5/2026/TT-BYT", (3, 3, 2026), cited)
    both = ms(APPENDIX + "\nkèm theo Quyết định số 101/QĐ-BTC ngày 27 tháng 02 năm 2024")
    assert R.apply_r("337/QĐ-BTC", (27, 2, 2024), both)  # one mention has the accept's number
    sibling = ms("Quyết định số 336/QĐ-BTC ngày 27 tháng 02 năm 2024")  # same issuer, same day
    assert not R.apply_r("337/QĐ-BTC", (27, 2, 2024), sibling)  # the known cost: coverage, never an error


def test_fulltext_missing():
    def row(i, num, pages):
        return {"id": i, "v12": {"num": num}, "r": {"pages": pages}}

    rows = [row(1, "337/QĐ-BTC", 3), row(2, "1/QĐ-TTg", 1), row(3, None, 5), row(4, "2/QĐ-TTg", 2)]
    assert R.fulltext_missing(rows, {4: []}) == [1]
