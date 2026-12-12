# Replication checks

The reference paper and prepared data use the 12 December 2026 research cutoff. Validation ran on Linux x86-64 with CPython 3.12.3, the versions pinned in `requirements.txt`, Latexmk 4.83, and pdfTeX from TeX Live 2023/Debian.

## Prepared-input rebuild

The package was extracted into a directory whose path contains spaces. A fresh Python environment installed the pinned packages and passed `pip check`. The prepared-data rebuild used the eight bundled CSVs, with no source workbooks, Drive links or cached model results. The CPI timing extract retained all 162 rows and matched the six input columns from the registry workbook. After the rebuild, all 55 packaged data CSVs, six generated figures and the Bruegel comparison report matched byte for byte. The LaTeX, bibliography and 20-page PDF text and layout also matched. References start on page 14 and Appendix A starts on page 16.

Checks of the outputs included the July 2021 full-sample estimate of −0.292 percentage points per percentage point of exposure, with a wild bootstrap p-value of 0.6824. Appendix A's corrected non-OECD regression uses 1,187 observations and gives 0.5717. The saved Cox and Bruegel sensitivities match the manuscript. The title page date is fixed to the release date. PDF binary hashes can differ with document metadata. The serialized Layer A fit cache is generated during each run.

## Concordance rebuild

Both auditable HS2012 concordances were regenerated using the four pinned CN and UNSD files and the product dictionary configured through `CBAM_SOURCE_DIR`. Both CSVs matched the packaged versions byte for byte.

## Full raw-input rebuild

The full pipeline ran in a separate directory that contained the code and audited concordances, with an empty output directory. It read regular copies of the 11 BACI trade files and the upstream lookups and workbooks through a relative `CBAM_SOURCE_DIR` containing spaces. All 18 files in [source-inputs.sha256](source-inputs.sha256) passed their checks.

- The raw rebuild produced identical LaTeX, bibliography, PDF text and layout, six figures, and the Bruegel comparison report. The frozen proposal exposure differed by at most \(6.1 \times 10^{-14}\) percentage points.
- Of the 55 CSVs, 20 matched byte for byte and 31 matched in content when numbers were compared with relative tolerance \(10^{-8}\) and absolute tolerance \(10^{-10}\). The cumulative-incidence CSV also matched at that tolerance after excluding the warning column. The raw run emitted an additional square-root warning for the supplementary year-by-year event study without Montenegro. The reported pooled estimates and their intervals matched.
- The three legacy Layer B cloglog diagnostic CSVs had slightly different standard errors, confidence intervals or p-values in the raw rebuild. Their hazard ratios matched to within \(5 \times 10^{-15}\). The rank-deficient diagnostic fits are sensitive to rounding in the rebuilt trade shares. The published results use the stable outputs identified in the README.
