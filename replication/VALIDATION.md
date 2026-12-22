# Replication checks for 22 December 2026

The release preserves the 12 December documentary cutoff for the 17 cases. The paper is dated 22 December. Testing used Linux, CPython 3.12.3, the pinned Python environment, Latexmk and pdfTeX.

## Checks after either build

Run `python replication/check_results.py` from the project root. This verifies the proposal coefficients and bootstrap results, event counts and audit keys, functional forms, pre-period placebo and approximate detectable change. It checks the product discrepancies, three published exposure anchors, A3 coefficients, common sample sizes and clustered intervals.

| Quantity | Reference result |
| --- | --- |
| Combined registry change | −0.292 percentage points, clustered 95% interval [−0.968, 0.384], Webb p = 0.6824 |
| Without Montenegro | +0.120 [−0.177, 0.417] |
| Legal authority and application | 8/2 and 7/3 events before/after 2021, respectively |
| A3 enacted natural logs excluding countries | 0.00341, 0.00481, 0.00429 |
| A3 enacted natural logs excluding candidate-years | 0.00252, 0.00399, 0.00354 |

## Full rebuild

The 18 source hashes in [source-inputs.sha256](source-inputs.sha256) matched both the original files and a local copy. The raw test runs `bash run_pipeline.sh` with `CBAM_SOURCE_DIR` pointing to that copy, starting from an empty output directory. Input sources stay outside the archive. The concordance builder reads the original comparison list separately from the enacted product flags used in both historical trade builders. No update to either audited tariff mapping was needed.

## Portable rebuild

Verify the companion SHA-256 in the archive directory. Extract into a fresh directory and verify `sha256sum -c MANIFEST.sha256` inside it before running `env -u CBAM_SOURCE_DIR bash run_pipeline.sh --analysis-only`. The manifest covers 104 files. Of 62 CSVs under `data/output/`, this mode reads or preserves 12 prepared inputs, dictionaries or auxiliary trade files and writes 50 analysis tables. Compare regenerated files with the manifest and compare the PDF with `pdftotext -layout`. PDF metadata can change binary hashes.

The 12-page paper uses country-clustered intervals, the null-imposed Webb bootstrap, both A3 covariance estimators and the Cox fits at penalty 0.01. The unpenalized Cox diagnostic uses a smaller initial optimizer step to prevent overflow. Auxiliary entrant logit and rank-deficient cloglog fits can issue warnings. Their estimates do not enter the manuscript. Floating-point summation in raw BACI aggregation can change final digits, and auxiliary fit warnings and unstable diagnostic standard errors may differ between raw runs.

## Observed results

Both wrappers exited successfully and the numerical checks passed in the working tree, clean raw build and portable extraction. The raw build reproduced the TeX, bibliography and layout-preserving PDF text exactly. All 104 initial manifest checks passed. The portable run rewrote 50 CSVs and all 62 output CSVs matched byte for byte. After compilation, 103 manifest entries matched. Only the PDF binary changed, with identical text and layout on all 12 pages.
