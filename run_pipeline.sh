#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: bash run_pipeline.sh [--analysis-only]\n'
}

case "${1:-}" in
    '') ;;
    --analysis-only) ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac
if (( $# > 1 )); then
    usage >&2
    exit 2
fi

if [[ -n "${CBAM_SOURCE_DIR:-}" ]]; then
    CBAM_SOURCE_DIR=$(cd -- "$CBAM_SOURCE_DIR" && pwd)
    export CBAM_SOURCE_DIR
fi
cd -- "$(dirname -- "$0")"

if ! command -v latexmk >/dev/null || ! command -v pdflatex >/dev/null || ! command -v bibtex >/dev/null; then
    printf 'Install latexmk, pdflatex, and BibTeX before running the pipeline.\n' >&2
    exit 1
fi
if ! python -c 'import duckdb, lifelines, linearmodels, matplotlib, numpy, openpyxl, pandas, scipy, statsmodels'; then
    printf 'Activate your virtual environment and run python -m pip install -r requirements.txt.\n' >&2
    exit 1
fi

run() {
    printf '\nRunning %s\n' "$1"
    python -u "src/$1.py"
}

if [[ "${1:-}" != --analysis-only ]]; then
    run build_cbam_exposure
    run build_cpi_panel
    run build_controls
    run build_bruegel_exposure
fi

run analyse_layer_a_bruegel_benchmark
run analyse_layer_b_pipeline
run analyse_layer_c_sectoral
run analyse_layer_d_price
run analyse_layer_e_robustness
run replicate_bruegel
run generate_paper
bash paper/compile.sh
