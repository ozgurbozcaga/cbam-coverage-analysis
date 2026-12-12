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

if [[ "${1:-}" == --analysis-only ]]; then
    for input in cpi_panel.csv controls_panel.csv cbam_exposure_avg.csv cbam_exposure_annual.csv \
        cbam_exposure_pre_policy.csv bruegel_replication/bruegel_exposure_avg.csv \
        bruegel_replication/bruegel_exposure_annual.csv; do
        if [[ ! -r "data/output/$input" ]]; then
            printf 'Missing prepared input data/output/%s. Use the replication package or run the full pipeline.\n' "$input" >&2
            exit 1
        fi
    done
    if [[ -n "${CBAM_SOURCE_DIR:-}" ]]; then
        registry="$CBAM_SOURCE_DIR/cpi_list.xlsx"
    elif [[ -r data/output/cpi_registry_timing.csv ]]; then
        registry=data/output/cpi_registry_timing.csv
    else
        registry=data/lookup/cpi_list.xlsx
    fi
    if [[ ! -r "$registry" ]]; then
        printf 'Missing CPI registry input %s. Use the frozen timing CSV or set CBAM_SOURCE_DIR to the workbook directory.\n' "$registry" >&2
        exit 1
    fi
else
    run build_cbam_exposure
    run build_cpi_panel
    run build_controls
    run build_bruegel_exposure
    run build_pre_policy_exposure
fi

run analyse_layer_a_bruegel_benchmark
run analyse_layer_b_pipeline
run analyse_cbam_timing
run analyse_layer_c_sectoral
run analyse_layer_d_price
run analyse_layer_e_robustness
run replicate_bruegel
run generate_paper
bash paper/compile.sh
