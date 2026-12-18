"""Helpers for the Smithsonian annual reports (notebook 02).

The volumes come from the Internet Archive, which mirrors the BHL scans.
For each volume we use two things:

  * the PDF, which olmOCR reads from the page images;
  * the text layer of that PDF (Tesseract OCR made by the Internet Archive),
    which is a free page-by-page baseline and helps us find the
    publication lists.

Nothing here needs a GPU. Only the olmOCR step does.
"""

from __future__ import annotations

import difflib
import json
import re
import subprocess
import urllib.request
from collections import Counter
from pathlib import Path

from hco_text.clean import FIGURE_TAG, html_tables_to_text, strip_markdown

ARCHIVE_URL = "https://archive.org/download/{id}/{id}.pdf"


# ---------------------------------------------------------------------------
# Getting the volumes
# ---------------------------------------------------------------------------


def download_volume(identifier: str, dest_dir: str | Path) -> Path:
    """Download <identifier>.pdf from the Internet Archive, unless it is already there."""
    dest = Path(dest_dir) / f"{identifier}.pdf"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    url = ARCHIVE_URL.format(id=identifier)
    req = urllib.request.Request(url, headers={"User-Agent": "hco-ocr-annotation (research use)"})
    with urllib.request.urlopen(req) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.rename(dest)
    return dest


def pdf_page_texts(pdf: str | Path) -> list[str]:
    """Text layer of every page, in order (index 0 is page 1).

    pdftotext separates pages with a form feed character.
    """
    out = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = out.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


# ---------------------------------------------------------------------------
# Finding the publication lists
# ---------------------------------------------------------------------------

# Things that show up again and again in a list of publications.
ENTRY_MARKERS = [
    r"\bpp\.",  # "pp. 1-24"
    r"\b(8vo|4to|12mo|octavo|quarto)\b",  # format
    r"\bpls?\.\s*\d",  # "pl. 3", "pls. 4"
    r"\bfigs?\.\s*\d",
    r"\b(Publication|No\.)\s*\d{3,5}\b",  # "Publication 2456", "No. 1234"
    r"\bvol\.\s*[\dIVXL]+",
    r"\bPrice\b",
]
HEADINGS = [
    r"LIST OF PUBLICATIONS",
    r"PUBLICATIONS OF THE YEAR",
    r"REPORT ON THE PUBLICATIONS",
    r"PUBLICATIONS ISSUED",
]


def score_page(text: str) -> float:
    """How much a page looks like part of a publication list.

    Counts bibliographic markers (pp., 8vo, pl., Publication 1234...) and
    adds a bonus for a list heading. Pages of ordinary prose score close to 0.
    """
    n = sum(len(re.findall(p, text, flags=re.IGNORECASE)) for p in ENTRY_MARKERS)
    bonus = 10 * sum(bool(re.search(h, text)) for h in HEADINGS)
    return n + bonus


def candidate_runs(scores: list[float], threshold: float = 8, max_gap: int = 1, min_pages: int = 1) -> list[tuple[int, int]]:
    """Group high-scoring pages into runs of consecutive pages.

    `scores[i]` is the score of page i+1. A gap of up to `max_gap` low pages
    inside a run is allowed (a page with a heading or a plate). Returns
    (first_page, last_page), 1-based, inclusive.
    """
    runs, start, last_hit = [], None, None
    for i, s in enumerate(scores, start=1):
        if s >= threshold:
            if start is None:
                start = i
            elif i - last_hit - 1 > max_gap:
                runs.append((start, last_hit))
                start = i
            last_hit = i
    if start is not None:
        runs.append((start, last_hit))
    return [r for r in runs if r[1] - r[0] + 1 >= min_pages]


def extract_pages(pdf: str | Path, pages: list[int], out_dir: str | Path, name: str | None = None) -> Path:
    """Copy some pages of a PDF into a new, smaller PDF.

    Next to it, a .pages.json file records which page of the original volume
    each page comes from, so the page numbers survive the OCR.
    """
    from pypdf import PdfReader, PdfWriter

    pdf = Path(pdf)
    name = name or f"{pdf.stem}__selection"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    reader, writer = PdfReader(str(pdf)), PdfWriter()
    for p in pages:
        writer.add_page(reader.pages[p - 1])
    out = out_dir / f"{name}.pdf"
    with open(out, "wb") as f:
        writer.write(f)
    (out_dir / f"{name}.pages.json").write_text(json.dumps({"source": pdf.stem, "pages": list(pages)}))
    return out


def page_range(first: int, last: int) -> list[int]:
    return list(range(first, last + 1))


# ---------------------------------------------------------------------------
# From olmOCR results to one text file per selection
# ---------------------------------------------------------------------------


def olmocr_pages(workspace: str | Path, extracts_dir: str | Path) -> dict[str, list[tuple[int, str]]]:
    """Read olmOCR results and return, for each extract, [(original_page, text), ...].

    The page numbers are those of the original volume (from the .pages.json
    file), not those of the small extracted PDF.
    """
    result = {}
    for path in sorted(Path(workspace, "results").glob("*.jsonl")):
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            doc = json.loads(line)
            name = Path(doc["metadata"]["Source-File"]).stem
            sidecar = Path(extracts_dir) / f"{name}.pages.json"
            mapping = json.loads(sidecar.read_text())["pages"] if sidecar.exists() else None
            pages = []
            for start, end, page_no in doc["attributes"]["pdf_page_numbers"]:
                original = mapping[page_no - 1] if mapping else page_no
                pages.append((original, doc["text"][start:end]))
            result[name] = pages
    return result


def light_clean(text: str) -> str:
    """Remove olmOCR's formatting, keep every line where it is.

    Figure tags go, HTML tables become one line per row, markdown markers
    (#, **, *) go. Line breaks are kept: each entry of a list usually starts
    on its own line, and that is what a parser needs.
    """
    text = FIGURE_TAG.sub("", text)
    text = html_tables_to_text(text, sep=" | ").replace("[TABLE]\n", "").replace("\n[/TABLE]", "")
    text = strip_markdown(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def write_per_page(pages: list[tuple[int, str]], path: str | Path, clean: bool = True) -> Path:
    """Write one text file: every page under its [p. N] marker, in order."""
    blocks = [f"[p. {n}]\n{light_clean(t) if clean else t.strip()}" for n, t in pages]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Comparing OCR outputs
# ---------------------------------------------------------------------------


def normalize(text: str) -> str:
    """Make two OCR outputs comparable: same quotes and dashes, one space between words."""
    text = text.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    text = text.replace("—", "-").replace("–", "-")
    text = re.sub(r"[|#*_]", " ", text)
    return " ".join(text.split())


def word_agreement(a: str, b: str) -> float:
    """Share of words two texts have in common, in the same order (0 to 1)."""
    wa, wb = normalize(a).split(), normalize(b).split()
    if not wa and not wb:
        return 1.0
    return difflib.SequenceMatcher(None, wa, wb, autojunk=False).ratio()


def edit_distance(a, b) -> int:
    """Levenshtein distance between two sequences (characters or words)."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def error_rates(reference: str, hypothesis: str) -> dict[str, float]:
    """Character and word error rates of `hypothesis` against a hand-checked `reference`."""
    ref, hyp = normalize(reference), normalize(hypothesis)
    return {
        "CER": edit_distance(ref, hyp) / max(len(ref), 1),
        "WER": edit_distance(ref.split(), hyp.split()) / max(len(ref.split()), 1),
    }


def find_in_long_text(page_text: str, long_text: str) -> str:
    """Find the passage of `long_text` that best matches `page_text`.

    Used for OCR files that are not split into pages (one file per volume):
    we slide a window the size of the page over the long text, keep the
    windows that share the most words, and return the best one.
    """
    page_words = normalize(page_text).split()
    words = normalize(long_text).split()
    n = len(page_words)
    if n == 0 or not words:
        return ""
    target = Counter(page_words)
    step = max(n // 4, 1)
    scored = []
    for start in range(0, max(len(words) - n, 0) + 1, step):
        window = Counter(words[start : start + n])
        scored.append((sum((target & window).values()), start))
    best = sorted(scored, reverse=True)[:5]
    refined = []
    for _, start in best:
        for s in range(max(start - step, 0), start + step + 1, max(step // 4, 1)):
            cand = words[s : s + n]
            refined.append((difflib.SequenceMatcher(None, page_words, cand, autojunk=False).ratio(), s))
    _, s = max(refined)
    return " ".join(words[s : s + n])


def diff_html(a: str, b: str, label_a: str, label_b: str, width: int = 70) -> str:
    """Side-by-side diff of two texts, line by line, as an HTML table."""
    import textwrap

    def lines(t):
        out = []
        for ln in t.splitlines():
            out += textwrap.wrap(ln, width) or [""]
        return out

    return difflib.HtmlDiff(wrapcolumn=width).make_table(lines(a), lines(b), label_a, label_b, context=False)
