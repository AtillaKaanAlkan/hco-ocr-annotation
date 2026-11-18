"""Clean olmOCR results and write one .txt file per document for INCEpTION.

Usage:
    python scripts/prepare_for_inception.py --workspace workspace --out data/text

This does the same thing as the last section of notebooks/01_ocr_with_olmocr.ipynb.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hco_text.clean import build_document, load_results, suspicious_tokens, write_outputs  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", default="workspace", help="olmOCR workspace folder")
    parser.add_argument("--out", default="data/text", help="where to write the .txt files")
    parser.add_argument("--no-page-markers", action="store_true", help="do not insert [p. N] markers")
    args = parser.parse_args()

    docs = load_results(args.workspace)
    if not docs:
        sys.exit(f"No results found in {args.workspace}/results/. Did olmOCR finish?")

    clean = [build_document(d, page_markers=not args.no_page_markers) for d in docs]
    manifest = write_outputs(clean, args.out)

    for d in clean:
        flags = []
        if d.fallback_pages:
            flags.append(f"{d.fallback_pages} fallback page(s)")
        n_odd = len(suspicious_tokens(d.text))
        if n_odd:
            flags.append(f"{n_odd} suspicious token(s)")
        print(f"{d.doc_id:<25} {len(d.pages):>3} pages  {', '.join(flags)}")
    print(f"\nWrote {len(clean)} files and {manifest}")


if __name__ == "__main__":
    main()
