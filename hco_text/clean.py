"""Turn olmOCR output into plain text files that are ready to annotate.

olmOCR already does most of the hard work (reading order, headers and
footers). What is left is small, mechanical cleanup:

  * split the document back into pages
  * remove figure tags and turn HTML tables into plain lines
  * drop the few headers/footers the model kept
  * join lines that belong to the same paragraph, undo end-of-line hyphens
  * mark plate pages, whose only text is a caption
  * add a [p. N] marker at each page so you can go back to the scan

Every function takes a string and returns a string, so you can try them one
by one in the notebook.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

# ---------------------------------------------------------------------------
# Reading olmOCR results
# ---------------------------------------------------------------------------


def load_results(workspace: str | Path) -> list[dict]:
    """Read every document from <workspace>/results/*.jsonl."""
    docs = []
    for path in sorted(Path(workspace, "results").glob("*.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    docs.append(json.loads(line))
    return docs


def doc_id(doc: dict) -> str:
    """Name of the source PDF without the .pdf extension (usually the bibcode)."""
    name = Path(doc["metadata"]["Source-File"]).name
    return name[:-4] if name.lower().endswith(".pdf") else name


@dataclass
class Page:
    number: int  # 1-based, as in the PDF viewer
    text: str
    is_diagram: bool = False  # olmOCR's own guess for this page
    n_figures: int = 0  # filled in by remove_figure_tags
    is_plate: bool = False  # filled in by mark_plate_pages
    plate_label: str | None = None


def split_pages(doc: dict) -> list[Page]:
    """Cut the document text back into pages.

    olmOCR stores the whole document as one string and, next to it, a list of
    [start, end, page_number] character spans in attributes["pdf_page_numbers"].
    """
    text = doc["text"]
    spans = doc["attributes"]["pdf_page_numbers"]
    diagram = doc["attributes"].get("is_diagram") or [False] * len(spans)
    return [
        Page(number=page_no, text=text[start:end], is_diagram=bool(diagram[i]))
        for i, (start, end, page_no) in enumerate(spans)
    ]


# ---------------------------------------------------------------------------
# Page-level cleanup
# ---------------------------------------------------------------------------

# olmOCR writes figures as ![description](page_x_y_w_h.png)
FIGURE_TAG = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def remove_figure_tags(text: str) -> tuple[str, int]:
    """Remove figure placeholders. Returns the new text and how many were removed."""
    new_text, n = FIGURE_TAG.subn("", text)
    return new_text, n


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append(" ".join("".join(self._cell).split()))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


TABLE_BLOCK = re.compile(r"<table\b.*?</table>", re.DOTALL | re.IGNORECASE)


def html_tables_to_text(text: str, sep: str = " | ") -> str:
    """Replace each HTML table by one line per row, cells joined by `sep`."""

    def convert(match: re.Match) -> str:
        parser = _TableParser()
        parser.feed(match.group(0))
        lines = [sep.join(row) for row in parser.rows if any(row)]
        return "\n\n[TABLE]\n" + "\n".join(lines) + "\n[/TABLE]\n\n"

    return TABLE_BLOCK.sub(convert, text)


# Lines that are never part of the article. Each pattern is matched against
# one stripped line. Add your own when you find new ones.
BOILERPLATE_PATTERNS = [
    r".*Provided by the NASA Astrophysics Data System.*",
    r".*Harvard-Smithsonian Center for Astrophysics.*",
    r"©.*",
    # ADS bibcode stamped in the margin, e.g. 1934BHarO.896....3S
    r"\d{4}[A-Za-z&.]{5}[A-Za-z0-9.]{4}[A-Za-z.][0-9.]{4}[A-Z.]",
    # running headers: "BULLETIN 896", "4 BULLETIN 896", "BULLETIN 896 3"
    r"(\d+\s+)?BULLETIN\s+\d+(\s+\d+)?",
    # running headers with a bullet: "2 • C. A. Chant"
    r"\d+\s*[•·]\s*.{1,40}",
    r".{1,40}\s*[•·]\s*\d+",
    # a page number alone on its line
    r"\d{1,4}",
    # credit line printed under the plates of the JRASC
    r"Journal of the Royal Astronomical Society of Canada,?\s*\d{4}\.?",
]


def drop_boilerplate_lines(text: str, patterns: list[str] = BOILERPLATE_PATTERNS) -> tuple[str, list[str]]:
    """Remove lines that fully match one of the patterns.

    Returns the cleaned text and the list of removed lines, so you can check
    that nothing useful was thrown away.
    """
    compiled = [re.compile(p, re.IGNORECASE) for p in patterns]
    kept, removed = [], []
    for line in text.split("\n"):
        stripped = line.strip().strip("*_ ")
        if stripped and any(c.fullmatch(stripped) for c in compiled):
            removed.append(line.strip())
        else:
            kept.append(line)
    return "\n".join(kept), removed


def strip_markdown(text: str) -> str:
    """Remove the markdown that olmOCR adds (headings, bold, italics).

    Annotators should see the words, not the asterisks. LaTeX math ($...$) is
    left alone.
    """
    text = re.sub(r"^[ \t]{0,3}#{1,6}[ \t]+", "", text, flags=re.MULTILINE)  # headings
    text = re.sub(r"</?(sup|sub|b|i|em|strong|u)\s*>", "", text, flags=re.IGNORECASE)  # 63<sup>d</sup> -> 63d
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.DOTALL)  # bold
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)  # italics
    text = re.sub(r"(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)", r"\1", text)  # italics with _
    return text


def split_paragraphs(text: str) -> list[str]:
    """Split on blank lines, then join the lines of each paragraph.

    Lines are joined with a space, except after an end-of-line hyphen (see
    join_two).
    """
    paragraphs = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        if lines[0] == "[TABLE]":  # keep table rows on separate lines
            paragraphs.append("\n".join(lines))
            continue
        merged = lines[0]
        for nxt in lines[1:]:
            merged = join_two(merged, nxt)
        paragraphs.append(merged)
    return paragraphs


def join_two(left: str, right: str) -> str:
    """Join two pieces of a paragraph, undoing an end-of-line hyphen if needed.

    "re-" + "flectors"     -> "reflectors"
    "Payne-" + "Gaposchkin" -> "Payne-Gaposchkin" (capital letter: real hyphen)
    """
    if re.search(r"[A-Za-z]-$", left):
        return left[:-1] + right if right[:1].islower() else left + right
    return left + " " + right


def clean_page(page: Page, patterns: list[str] = BOILERPLATE_PATTERNS) -> tuple[list[str], list[str]]:
    """Apply all page-level steps. Returns (paragraphs, removed_lines)."""
    text, page.n_figures = remove_figure_tags(page.text)
    text = html_tables_to_text(text)
    text, removed = drop_boilerplate_lines(text, patterns)
    text = strip_markdown(text)
    return split_paragraphs(text), removed


# ---------------------------------------------------------------------------
# Plates and captions
# ---------------------------------------------------------------------------

PLATE_LABEL = re.compile(r"^(PLATE|FIG\.?|FIGURE)\s+([IVXLC]+|\d+)\.?$", re.IGNORECASE)


def mark_plate_page(page: Page, paragraphs: list[str], max_words: int = 120) -> list[str]:
    """Detect a plate (a page that is a photo plus a caption).

    A page counts as a plate when olmOCR saw a figure on it and there is very
    little text left. The "PLATE IV." line, if present, becomes the label and
    is removed from the caption itself.
    """
    n_words = sum(len(p.split()) for p in paragraphs)
    if not ((page.n_figures or page.is_diagram) and n_words <= max_words):
        return paragraphs
    page.is_plate = True
    caption = []
    for p in paragraphs:
        m = PLATE_LABEL.match(p.strip())
        if m and page.plate_label is None:
            page.plate_label = f"{m.group(1).capitalize()} {m.group(2).upper()}"
        else:
            caption.append(p)
    return caption


# ---------------------------------------------------------------------------
# Building the final document
# ---------------------------------------------------------------------------

SENTENCE_END = re.compile(r"""[.!?:;'"”’)\]]$""")


def continues_previous(prev: str, nxt: str) -> bool:
    """True when `nxt` looks like the rest of a paragraph cut by a page break."""
    if not prev or not nxt or prev.startswith("[") or nxt.startswith("["):
        return False
    if re.search(r"[A-Za-z]-$", prev):
        return True
    return not SENTENCE_END.search(prev) and nxt[:1].islower()


@dataclass
class CleanDocument:
    doc_id: str
    text: str
    pages: list[Page]
    removed_lines: dict[int, list[str]] = field(default_factory=dict)
    fallback_pages: int = 0


def build_document(doc: dict, patterns: list[str] = BOILERPLATE_PATTERNS, page_markers: bool = True) -> CleanDocument:
    """Run every step on one olmOCR document and assemble the final text.

    Layout of the output:

        [p. 1]
        First paragraph of page 1.

        Second paragraph.

        [p. 2]
        [CAPTION Plate I]
        Solar Corona, September 21, 1923. ...

    When a paragraph runs over a page break, it is kept in one piece (so that
    no sentence is cut in two) and the [p. N] marker is placed right after it.
    This also works when a plate sits between the two halves of the paragraph.
    """
    pages = split_pages(doc)
    blocks: list[str] = []
    removed_by_page = {}
    last_body = None  # index in `blocks` of the last ordinary paragraph

    for page in pages:
        paragraphs, removed = clean_page(page, patterns)
        if removed:
            removed_by_page[page.number] = removed
        paragraphs = mark_plate_page(page, paragraphs)
        marker = [f"[p. {page.number}]"] if page_markers else []

        if page.is_plate:
            label = f"[CAPTION {page.plate_label}]" if page.plate_label else "[CAPTION]"
            blocks += marker + ["\n".join([label] + paragraphs)]
            continue

        if paragraphs and last_body is not None and continues_previous(blocks[last_body], paragraphs[0]):
            blocks[last_body] = join_two(blocks[last_body], paragraphs.pop(0))

        blocks += marker
        for p in paragraphs:
            blocks.append(p)
            last_body = len(blocks) - 1

    text = "\n\n".join(blocks)
    # a marker line is followed directly by its content, no blank line
    text = re.sub(r"(\[p\. \d+\])\n\n(?=\S)", r"\1\n", text)
    return CleanDocument(
        doc_id=doc_id(doc),
        text=text.strip() + "\n",
        pages=pages,
        removed_lines=removed_by_page,
        fallback_pages=doc["metadata"].get("total-fallback-pages", 0),
    )


# ---------------------------------------------------------------------------
# Quality checks
# ---------------------------------------------------------------------------

# characters that almost never appear in these articles but often come out of bad OCR
ODD_CHARS = set("~^|¬¦§·•{}<>\\")


def suspicious_tokens(text: str) -> list[str]:
    """Words worth a second look: odd characters, or capitals in the middle ("oCall")."""
    found = []
    for token in re.findall(r"\S+", text):
        word = token.strip(".,;:()[]\"'“”‘’")
        if not word or word == "|" or word.startswith("[") or word.startswith("$"):
            continue
        if any(ch in ODD_CHARS for ch in word):
            found.append(word)
        elif re.search(r"[a-z][A-Z]", word) and not re.match(r"^(Mc|Mac|De|Van|La)[A-Z]", word):
            found.append(word)
        elif re.search(r"[A-Za-z]\d|\d[A-Za-z]{2,}", word) and not re.search(r"\d(st|nd|rd|th)$", word):
            found.append(word)
    return found


_TITLE = r"(?:Mr|Mrs|Miss|Dr|Prof|Professor|Sir)\.?\s+"
_INITIALS = r"(?:[A-Z]\.\s*){1,3}"
_PARTICLE = r"(?:(?:de|van|von|du)\s+)?"
_SURNAME = r"[A-Z][a-zà-ÿ]+(?:-[A-Z][a-zà-ÿ]+)?"
_CAPS = r"[A-Z]{2,}(?:-[A-Z]{2,})?"

NAME_PATTERN = re.compile(
    "|".join(
        [
            rf"\b(?:{_TITLE})?{_INITIALS}{_PARTICLE}{_SURNAME}",  # C. H. F. Peters, Miss A. J. Cannon
            rf"\b{_SURNAME}\s+{_INITIALS}{_SURNAME}",  # Sergei I. Gaposchkin
            rf"\b{_TITLE}{_SURNAME}",  # Miss Leavitt
            rf"\b(?:{_CAPS}\s+)?{_INITIALS}{_CAPS}\b",  # C. A. CHANT, SERGEI I. GAPOSCHKIN
        ]
    )
)


def candidate_names(text: str) -> list[str]:
    """Strings that look like people's names ("C. H. F. Peters", "Miss Cannon").

    This is only a checklist to compare against the scan. It misses names
    written without initials or title, and it catches a few non-names.
    """
    seen, names = set(), []
    for m in NAME_PATTERN.finditer(text):
        name = " ".join(m.group(0).split())
        if name not in seen:
            seen.add(name)
            names.append(name)
    return names


# ---------------------------------------------------------------------------
# Writing files for INCEpTION
# ---------------------------------------------------------------------------


def write_outputs(clean_docs: list[CleanDocument], out_dir: str | Path) -> Path:
    """Write one <doc_id>.txt per document and a manifest.csv next to them."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = out_dir / "manifest.csv"
    with open(manifest, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["doc_id", "pages", "plate_pages", "fallback_pages", "words", "suspicious_tokens"])
        for d in clean_docs:
            (out_dir / f"{d.doc_id}.txt").write_text(d.text, encoding="utf-8")
            writer.writerow(
                [
                    d.doc_id,
                    len(d.pages),
                    sum(p.is_plate for p in d.pages),
                    d.fallback_pages,
                    len(d.text.split()),
                    len(suspicious_tokens(d.text)),
                ]
            )
    return manifest
