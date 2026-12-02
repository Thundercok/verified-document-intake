"""audits/real_scans/filename_check.py: the file-name number against an accept's leading number."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "filename_check", Path(__file__).resolve().parents[1] / "audits" / "real_scans" / "filename_check.py"
)
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)


def test_file_number_first_digit_run():
    assert F.file_number("https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/3/337-btc.signed.pdf") == 337
    assert F.file_number("x/5087qhdp.signed.pdf") == 5087
    assert F.file_number("x/2026-123-phap-lenh.pdf") == 2026
    assert F.file_number("x/qd-ttg.pdf") is None


def test_check_flags_only_differences():
    docs = [{"pdfs": ["a/337-btc.signed.pdf"]}, {"pdfs": ["a/12-ttg.pdf"]}, {"pdfs": ["a/nd-cp.pdf"]}]
    rows = [
        {"id": 0, "v12": {"num": "357/QĐ-BTC", "ok_page": False}},
        {"id": 1, "v12": {"num": "12/QĐ-TTg", "ok_page": True}},
        {"id": 2, "v12": {"num": "5/NĐ-CP", "ok_page": True}},
        {"id": 1, "v12": {"num": None}},
    ]
    n, named, differ = F.check(rows, docs, "v12")
    assert (n, named) == (3, 2)
    assert [(x["id"], x["ok_page"]) for x in differ] == [(0, False)]


def test_listing_agreement_counts_only_documents_with_both_numbers():
    docs = [
        {"pdfs": ["a/337-btc.pdf"], "number": "337/QĐ-BTC"},
        {"pdfs": ["a/2696-ttg.pdf"], "number": "2629/QĐ-TTg"},
        {"pdfs": ["a/nd-cp.pdf"], "number": "5/NĐ-CP"},
    ]
    assert F.listing_agreement([{"id": 0}, {"id": 1}, {"id": 2}], docs) == (2, 1)
