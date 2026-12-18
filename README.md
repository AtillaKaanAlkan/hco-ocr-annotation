# HCO texts: from scanned PDFs to annotations

Code and instructions for the Harvard College Observatory annotation project. We annotate people (and the work they did) in historical HCO publications, with named entities, relations and coreference.

The work goes in three steps:

```
PDF scans ──olmOCR 2──▶ raw text ──cleaning──▶ .txt files ──INCEpTION──▶ annotations
           (GPU server)            (laptop)                  (browser)
```

| Step | Where to look |
|---|---|
| OCR with olmOCR 2, cleaning, checking the text | [`notebooks/01_ocr_with_olmocr.ipynb`](notebooks/01_ocr_with_olmocr.ipynb) |
| Installing INCEpTION, setting up the project, annotating, exporting | [`docs/inception_guide.md`](docs/inception_guide.md) |
| Smithsonian annual reports: OCR of the publication lists, page by page, and comparison with other OCR versions | [`notebooks/02_smithsonian_reports.ipynb`](notebooks/02_smithsonian_reports.ipynb) |

**Students:** you receive the `.txt` files ready to annotate, and an INCEpTION account. Read the notebook to know where the text comes from and what errors to expect, then go to part 5 of the INCEpTION guide.

## Repository layout

```
notebooks/01_ocr_with_olmocr.ipynb   the OCR pipeline, explained step by step
notebooks/02_smithsonian_reports.ipynb  Smithsonian annual reports: publication lists, page by page
hco_text/clean.py                    cleaning functions used by the notebook and the scripts
hco_text/reports.py                  helpers for notebook 02 (download, page detection, comparison)
scripts/run_olmocr.sh                runs olmOCR on every PDF in data/pdfs/ (GPU)
scripts/prepare_for_inception.py     olmOCR results → cleaned .txt files + manifest.csv
scripts/read_inception_export.py     INCEpTION export (UIMA CAS JSON) → entities and relations
docs/inception_guide.md              INCEpTION: install, project setup, annotation, export
tests/                               tests for hco_text, with a small sample of olmOCR-style output
data/pdfs/, data/text/               input PDFs and output texts (not in git)
```

## Running the OCR (GPU server)

olmOCR needs an NVIDIA GPU with at least 12 GB of memory and about 30 GB of disk. In a fresh environment:

```bash
sudo apt-get install poppler-utils fonts-crosextra-caladea fonts-crosextra-carlito gsfonts lcdf-typetools
conda create -n olmocr python=3.11
conda activate olmocr
pip install "olmocr[gpu]" --extra-index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt
```

Then, with the PDFs in `data/pdfs/`:

```bash
bash scripts/run_olmocr.sh workspace
python scripts/prepare_for_inception.py --workspace workspace --out data/text
```

The second command prints, for each document, the number of *fallback pages* (pages the model did not read, see section 2 of the notebook) and of suspicious tokens. Check both before sharing the files.

Tested with olmocr 0.4.27 and the model `allenai/olmOCR-2-7B-1025-FP8`.

## Working without a GPU

Everything after the OCR runs on a laptop with Python 3.10 or later and `poppler-utils` (for the page images):

```bash
pip install -r requirements.txt
python -m pytest            # checks the cleaning code
jupyter notebook notebooks/01_ocr_with_olmocr.ipynb
```

Without olmOCR results in `workspace/`, the notebook uses the sample in `tests/fixtures/`.

## Conventions in the text files

* `[p. N]`: page N of the PDF starts here.
* `[CAPTION Plate IV]`: the following lines are the caption of a plate.
* `[TABLE] ... [/TABLE]`: a table, one row per line, cells separated by ` | `.
* One paragraph per line, separated by blank lines. A paragraph cut by a page break is joined back, and its page marker comes after it.

These lines are not annotated. Once a file is imported in INCEpTION, its text must not change.
