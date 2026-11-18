#!/usr/bin/env bash
# Run olmOCR 2 on every PDF in data/pdfs/.
#
# Needs an NVIDIA GPU with at least 12 GB of memory and the olmocr[gpu]
# package (see README.md). The first run downloads the model weights.
#
# Usage:  bash scripts/run_olmocr.sh [workspace_dir]
set -euo pipefail

WORKSPACE="${1:-workspace}"

olmocr "$WORKSPACE" \
    --markdown \
    --model allenai/olmOCR-2-7B-1025-FP8 \
    --pdfs data/pdfs/*.pdf

echo "Done. Raw results are in $WORKSPACE/results/, markdown in $WORKSPACE/markdown/."
