"""Listing parser of audits/real_scans/fetch_listing.py and batch 13's list builder (build_dl13.py)."""

import importlib.util
import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "audits" / "real_scans"


def load(name):
    spec = importlib.util.spec_from_file_location(name, DIR / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


F = load("fetch_listing")
B = load("build_dl13")

# one row of the public listing as served on 2026-12-01 (title shortened)
ROW = (
    "<tr> <td> <a href='/?pageid=27160&docid=220391'> <span class=\"code\">2317/QĐ-TTg</span> "
    '<span class="issue-v2">25/11/2026</span> </a> </td><td> <span class="issued-date">25/11/2026</span> '
    "</td><td> <a href='/?pageid=27160&docid=220391'> <span class=\"substract\">Phê duyệt Đề án</span> </a> "
    '<div class="bl-doc-files"> <div class="bl-doc-file"><a href="https://datafiles.chinhphu.vn/cpp/files/'
    'vbpq/2026/11/2317_qdttg_25112026_2-signed.signed.pdf" target="_blank" download>Tài liệu đính kèm</a>'
    '</div> <div class="bl-doc-file"><a href="https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/'
    '2317_qdttg_25112026_3-signed.pdf" target="_blank" download>Tài liệu đính kèm</a></div> </div> </td> </tr>'
)


def test_parse_row_number_date_and_pdfs():
    (d,) = F.parse("<table>" + ROW + '<tr><td>Số ký hiệu</td><td>Ngày</td></tr></table>')
    assert d["number"] == "2317/QĐ-TTg" and d["date"] == "25/11/2026"
    assert d["pdfs"][0].endswith("_2-signed.signed.pdf") and len(d["pdfs"]) == 2


def test_parse_skips_rows_without_pdf():
    assert F.parse(ROW.replace("https://datafiles", "https://elsewhere")) == []


def test_hidden_fields_unescaped():
    s = '<input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="a&amp;b" />'
    assert F.hidden(s) == {"__VIEWSTATE": "a&b"}


def test_build_keeps_indexes_and_size_bar(tmp_path, monkeypatch):
    p12, p13 = tmp_path / "vbcp12", tmp_path / "vbcp13"
    p12.mkdir()
    p13.mkdir()
    base = [{"number": f"{i}/QĐ-TTg", "date": "01/01/2024", "pdfs": [f"u{i}"], "sizes": [1]} for i in range(1090)]
    (p12 / "docs.json").write_text(json.dumps(base))
    (p12 / "dl_list.tsv").write_text("1084\tu1084\n1085\tu1085\n1089\tu1089\n")
    new = [
        {"number": "a/TT-BYT", "date": "01/01/2023", "pdfs": ["n0"], "sizes": [5_000_000]},
        {"number": "b/TT-BYT", "date": "01/01/2023", "pdfs": ["n1"], "sizes": [5_000_001]},
        {"number": "c/TT-BYT", "date": "01/01/2023", "pdfs": ["n2"], "sizes": [-1]},
        {"number": "d/TT-BYT", "date": "01/01/2023", "pdfs": ["n3"], "sizes": [10]},
    ]
    (p13 / "new_docs.json").write_text(json.dumps(new))
    monkeypatch.setattr(B, "P12", p12)
    monkeypatch.setattr(B, "P13", p13)
    B.main()
    assert (p13 / "dl_list.tsv").read_text().splitlines() == ["1085\tu1085", "1089\tu1089", "1090\tn0", "1093\tn3"]
    docs = json.loads((p13 / "docs.json").read_text())
    assert docs[1090]["number"] == "a/TT-BYT" and docs[1093]["pdfs"] == ["n3"]
