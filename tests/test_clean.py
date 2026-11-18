from pathlib import Path

import pytest

from hco_text.clean import (
    build_document,
    candidate_names,
    drop_boilerplate_lines,
    html_tables_to_text,
    load_results,
    remove_figure_tags,
    split_paragraphs,
    strip_markdown,
    suspicious_tokens,
    write_outputs,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def docs():
    return {build_document(d).doc_id: build_document(d) for d in load_results(FIXTURES)}


def test_figure_tags_are_removed():
    text, n = remove_figure_tags("before ![a photo](page_1_2_3_4.png) after")
    assert n == 1
    assert "![" not in text


def test_table_becomes_one_line_per_row():
    out = html_tables_to_text("<table><tr><th>J.D.</th><th>Mag</th></tr><tr><td>2414950</td><td> 9.5 </td></tr></table>")
    assert "J.D. | Mag" in out
    assert "2414950 | 9.5" in out


def test_boilerplate_lines():
    text = "BULLETIN 896\nReal text.\n4\n1934BHarO.896....3S\n2 • C. A. Chant\n© The Royal Astronomical Society of Canada"
    kept, removed = drop_boilerplate_lines(text)
    assert kept.strip() == "Real text."
    assert len(removed) == 5


def test_numbered_paragraph_is_not_boilerplate():
    kept, removed = drop_boilerplate_lines("2. The Mount Wilson magnitudes were determined")
    assert removed == []


def test_markdown_is_stripped_but_math_is_kept():
    assert strip_markdown("# Title") == "Title"
    assert strip_markdown("*RU Leonis.* is **faint**") == "RU Leonis. is faint"
    assert strip_markdown("63<sup>d</sup>") == "63d"
    assert strip_markdown("$a_1 + b_2$") == "$a_1 + b_2$"


def test_heading_stays_its_own_paragraph():
    assert split_paragraphs(strip_markdown("Line one\n\n# Heading\n\nText")) == ["Line one", "Heading", "Text"]


def test_hyphen_at_end_of_line_is_undone():
    assert split_paragraphs("the large scale re-\nflectors by") == ["the large scale reflectors by"]
    # a real hyphenated name survives when the next line starts with a capital
    assert split_paragraphs("Mrs. Payne-\nGaposchkin") == ["Mrs. Payne-Gaposchkin"]


def test_paragraph_cut_by_page_break_is_joined(docs):
    text = docs["1934BHarO.896....3S"].text
    assert "photographic magnitudes for the individual members" in text
    # the page marker comes after the joined paragraph, never inside it
    joined_end = text.index("(H. Repr. 92, 1933).")
    assert text.index("[p. 2]") > joined_end


def test_paragraph_joined_across_a_plate(docs):
    text = docs["1923JRASC..17....1C"].text
    # page 1 ends "shells were found", page 10 starts "quite like those", plates in between
    assert "shells were found quite like those on the shore of the ocean." in text
    assert text.index("[p. 10]") > text.index("on the shore of the ocean.")


def test_plate_pages_become_captions(docs):
    doc = docs["1923JRASC..17....1C"]
    assert "[CAPTION Plate I]\nSolar Corona, September 21, 1923." in doc.text
    assert "[CAPTION Plate IV]\nUpper: Placing the Einstein Camera" in doc.text
    assert [p.number for p in doc.pages if p.is_plate] == [2, 5]
    # the plate credit line and the footer are gone
    assert "Journal of the Royal Astronomical Society of Canada, 1923" not in doc.text
    assert "Provided by the NASA" not in doc.text


def test_running_headers_are_removed(docs):
    assert "BULLETIN 896" not in docs["1934BHarO.896....3S"].text
    assert "2 • C. A. Chant" not in docs["1923JRASC..17....1C"].text


def test_quality_helpers(docs):
    assert suspicious_tokens(docs["1923JRASC..17....1C"].text) == ["excel~ent"]
    names = candidate_names(docs["1934BHarO.896....3S"].text)
    assert "C. H. F. Peters" in names
    assert "SERGEI I. GAPOSCHKIN" in names


def test_write_outputs(tmp_path, docs):
    manifest = write_outputs(list(docs.values()), tmp_path)
    assert (tmp_path / "1934BHarO.896....3S.txt").exists()
    lines = manifest.read_text().splitlines()
    assert lines[0].startswith("doc_id,pages,plate_pages")
    assert len(lines) == 3
