"""Build tests/fixtures/results/output_fixture.jsonl.

The fixture imitates what olmOCR writes for our two kinds of PDFs. The text
was typed by hand from the scans and shortened; it is not real model output.
Run this script again if you change the pages below.
"""

import json
from pathlib import Path

BULLETIN_PAGES = [
    (
        1,
        """BULLETIN 896

The star is difficult to observe, because of its red color, and this and its irregular behavior are probably responsible for the discrepancies that appear when visual and photographic observations for the same interval are compared.

*RU Leonis.* — This star is faint on the Harvard plates, and a good determination of period was not possible. Thirteen maxima were derived, as tabulated below.

<table><tr><th>J.D.</th><th>J.D.</th></tr><tr><td>2414950?</td><td>2421050</td></tr><tr><td>2417600</td><td>2420520</td></tr></table>

Other periods that have been derived for RU Leonis are 63<sup>d</sup>. and 165<sup>d</sup>.

*U Leonis and TU Leonis.* — A similar conclusion may be drawn from numerous visual observations, such as those of C. H. F. Peters (A.N., **80**, 271, 1873) and Parkhurst (A.J., **18**, No. 2, 1897).

SERGEI I. GAPOSCHKIN

**A Photometric Investigation of Wolf's Cluster of Nebulae in Coma.** — For twenty five groups of galaxies the Harvard photographs with the Bruce telescope have provided information on the distribution of photographic magnitudes

John G. Wolbach Library, Harvard-Smithsonian Center for Astrophysics • Provided by the NASA Astrophysics Data System""",
    ),
    (
        2,
        """4 BULLETIN 896

for the individual members, making possible preliminary general luminosity curves (H. Repr. 92, 1933).

2. The Mount Wilson magnitudes were determined with the large scale re-
flectors by comparing extrafocal images of the nebulae with extrafocal stellar images.""",
    ),
]

# Only 4 of the 17 pages. Pages 2 to 9 are plates; the paragraph at the
# bottom of page 1 continues on page 10. "excel~ent" is a classic OCR error
# added on purpose, to test suspicious_tokens.
JRASC_PAGES = [
    (
        1,
        """THE JOURNAL OF THE ROYAL ASTRONOMICAL SOCIETY OF CANADA

# THE ECLIPSE CAMP AT WALLAL

By C. A. CHANT

The site chosen for the Camp was about one and a half miles from the sea. About one quarter of a mile to the south was the Government well. It was constructed in 1875 by Alexander Forrest, one of Australia's great explorers, when he was preparing a route near the west coast for driving cattle southward on the way to market. It is only 16 feet deep, the water is excel~ent and it never fails.

Much of the country about is covered with red sand, on the surface of which, as well as at a depth of at least two feet, shells were found

1

© The Royal Astronomical Society of Canada • Provided by the NASA Astrophysics Data System""",
    ),
    (
        2,
        """PLATE I.

![A photograph of the solar corona during a total eclipse](page_60_80_380_560.png)

Solar Corona, September 21, 1923. Taken at Wallal, W.A., with 11-foot Einstein Camera. Exposure 45 sec.

*Journal of the Royal Astronomical Society of Canada, 1923.*

© The Royal Astronomical Society of Canada • Provided by the NASA Astrophysics Data System""",
    ),
    (
        5,
        """PLATE IV.

![Men placing a camera in a wooden framework](page_40_70_400_260.png)

![A camera mounted in a framework](page_40_340_400_260.png)

Upper: Placing the Einstein Camera in the Polar Axis. Lower: The Camera mounted and tube covered. Framework in place for receiving cotton duck covering.

*Journal of the Royal Astronomical Society of Canada, 1923.*""",
    ),
    (
        10,
        """2 • C. A. Chant

quite like those on the shore of the ocean. Our altitude was about 30 feet and it would thus appear that we were on a raised seabeach. The camp was in longitude 120° 41' E. and latitude 19° 46' S.

After the great State Luncheon at Perth on August 17 the scientific members of the expedition were photographed in the rear of the Parliament House (Plate III).""",
    ),
]


def make_doc(source, pages, diagram_pages=()):
    text, spans, pos = "", [], 0
    for i, (num, page_text) in enumerate(pages):
        content = page_text + ("\n" if i < len(pages) - 1 else "")
        text += content
        spans.append([pos, len(text), num])
        pos = len(text)
    return {
        "id": source,
        "text": text,
        "source": "olmocr",
        "metadata": {"Source-File": source, "pdf-total-pages": len(pages), "total-fallback-pages": 0},
        "attributes": {
            "pdf_page_numbers": spans,
            "is_diagram": [num in diagram_pages for num, _ in pages],
        },
    }


if __name__ == "__main__":
    out = Path(__file__).parent / "fixtures" / "results" / "output_fixture.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    docs = [
        make_doc("data/pdfs/1934BHarO.896....3S.pdf", BULLETIN_PAGES),
        make_doc("data/pdfs/1923JRASC..17....1C.pdf", JRASC_PAGES, diagram_pages=(2, 5)),
    ]
    with open(out, "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d) + "\n")
    print("wrote", out)
