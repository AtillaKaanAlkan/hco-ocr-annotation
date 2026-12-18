import json
import shutil
from pathlib import Path

import pytest

from hco_text import reports

LIST_PAGE = """LIST OF PUBLICATIONS
Smithsonian Miscellaneous Collections, vol. 42. 8vo. pp. 1-372, pls. 1-12.
No. 1259. Catalogue of scientific periodicals. 8vo. pp. 618. Price, $1.
No. 1260. Bibliography of aceto-acetic ester. By Paul H. Seymour. 8vo. pp. 148.
Publication 1262. Index to the literature of thorium. By Carl Joseph. 8vo. pp. 32, figs. 4.
"""
PROSE_PAGE = """The Secretary reports that the work of the Institution has gone on as usual during
the year. The buildings were kept in good repair and the collections continued to grow."""

PDF = Path(__file__).resolve().parents[1] / "data" / "pdfs" / "1923JRASC..17....1C.pdf"


def test_list_pages_score_higher_than_prose():
    assert reports.score_page(LIST_PAGE) > 15
    assert reports.score_page(PROSE_PAGE) == 0


def test_candidate_runs_allow_one_gap():
    scores = [0, 0, 20, 12, 0, 15, 0, 0, 0, 9, 0]
    assert reports.candidate_runs(scores, threshold=8) == [(3, 6), (10, 10)]
    assert reports.candidate_runs(scores, threshold=8, min_pages=2) == [(3, 6)]


def test_light_clean_keeps_lines():
    raw = "# LIST OF PUBLICATIONS\n\n**No. 1259.** Catalogue. *8vo.* pp. 618.\nNo. 1260. Bibliography.\n\n![a figure](page_1_2_3_4.png)"
    out = reports.light_clean(raw)
    assert out.splitlines() == ["LIST OF PUBLICATIONS", "", "No. 1259. Catalogue. 8vo. pp. 618.", "No. 1260. Bibliography."]


def test_light_clean_turns_tables_into_rows():
    out = reports.light_clean("<table><tr><td>No. 1259</td><td>Catalogue</td></tr></table>")
    assert out == "No. 1259 | Catalogue"


def test_error_rates():
    assert reports.error_rates("No. 1259. Catalogue", "No. 1259. Catalogue") == {"CER": 0.0, "WER": 0.0}
    r = reports.error_rates("No. 1259. Catalogue", "No. 1250. Catalogue")
    assert 0 < r["CER"] < 0.1 and r["WER"] == pytest.approx(1 / 3)


def test_word_agreement():
    assert reports.word_agreement("a b c d", "a b c d") == 1.0
    assert reports.word_agreement("a b c d", "a b x d") == 0.75


def test_find_in_long_text():
    long_text = PROSE_PAGE * 30 + "\n" + LIST_PAGE.replace("1259", "1269") + "\n" + PROSE_PAGE * 30
    found = reports.find_in_long_text(LIST_PAGE, long_text)
    assert "Catalogue of scientific periodicals" in found
    assert "Secretary reports" not in found


@pytest.mark.skipif(not PDF.exists() or not shutil.which("pdftotext"), reason="sample PDF or poppler missing")
def test_pdf_page_texts_and_extract(tmp_path):
    pages = reports.pdf_page_texts(PDF)
    assert len(pages) == 17
    out = reports.extract_pages(PDF, [2, 5, 10], tmp_path, name="sample")
    assert out.exists()
    assert json.loads((tmp_path / "sample.pages.json").read_text()) == {"source": PDF.stem, "pages": [2, 5, 10]}
    assert len(reports.pdf_page_texts(out)) == 3


def test_olmocr_pages_maps_back_to_original_pages(tmp_path):
    (tmp_path / "results").mkdir()
    extracts = tmp_path / "extracts"
    extracts.mkdir()
    (extracts / "vol__lists.pages.json").write_text(json.dumps({"source": "vol", "pages": [345, 346]}))
    text = "page one\npage two"
    doc = {
        "text": text,
        "metadata": {"Source-File": "extracts/vol__lists.pdf"},
        "attributes": {"pdf_page_numbers": [[0, 9, 1], [9, len(text), 2]]},
    }
    (tmp_path / "results" / "output_x.jsonl").write_text(json.dumps(doc) + "\n")
    pages = reports.olmocr_pages(tmp_path, extracts)
    assert pages == {"vol__lists": [(345, "page one\n"), (346, "page two")]}
    out = reports.write_per_page(pages["vol__lists"], tmp_path / "out.txt")
    assert out.read_text() == "[p. 345]\npage one\n\n[p. 346]\npage two\n"
