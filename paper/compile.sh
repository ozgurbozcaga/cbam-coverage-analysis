#!/bin/bash
# Compile the CBAM spillovers paper
# Run from project root: bash paper/compile.sh
set -euo pipefail

cd -- "$(dirname -- "$0")"
latexmk -pdf -interaction=nonstopmode -halt-on-error cbam_spillovers.tex
