# CBAM spillovers replication package

This package reproduces *CBAM Spillovers and the Industrial Design of Carbon Pricing Instruments*. The paper's primary timing analysis uses the July 2021 proposal and pre-policy export exposure. The sector and price results are descriptive. The manuscript date and the legal and documentary cutoff are fixed at 12 December 2026.

## Reproduce the paper from prepared inputs

Use Python 3.12, Bash and a TeX installation with `latexmk`, `pdflatex`, BibTeX and the packages imported by the manuscript. The tested Python version is 3.12.3. The dependency pins include transitive Python packages. On Ubuntu, the TeX packages are available through `latexmk`, `texlive-latex-extra` and `texlive-science`.

From the extracted directory or project root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
env -u CBAM_SOURCE_DIR bash run_pipeline.sh --analysis-only
```

The archive includes all eight prepared CSVs required by this mode. It can run without access to a Drive mount, a CPI workbook or the bilateral trade files. The analysis rebuild writes in place under `data/output/` and `paper/`, so use a fresh extraction for comparisons. The packaged paper is [paper/cbam_spillovers.pdf](paper/cbam_spillovers.pdf). Verify the original archive contents before the rebuild with `sha256sum -c MANIFEST.sha256` on GNU/Linux or `shasum -a 256 -c MANIFEST.sha256` on macOS. The manifest is included in the extracted archive.

| Prepared file under `data/output/` | Role |
| --- | --- |
| `cpi_panel.csv` | Instrument-year panel for the 2016–2026 annual editions |
| `cpi_registry_timing.csv` | Six workbook columns used by Layers B and C, preserving row order and missing values |
| `controls_panel.csv` | WDI and WGI controls, including the GDP deflator used in Appendix F |
| `cbam_exposure_avg.csv`, `cbam_exposure_annual.csv` | Historical 2014–2024 exposure using the legacy product list and EU27 plus EEA-EFTA destinations, with the UK included through 2019 |
| `cbam_exposure_pre_policy.csv` | Fixed 2014–2018 proposal exposure and alternative measures. Exposure is in percentage points |
| `bruegel_replication/bruegel_exposure_avg.csv`, `bruegel_replication/bruegel_exposure_annual.csv` | Separate replication measures using a fixed EU + EFTA destination perimeter |

`cpi_registry_timing.csv` is extracted from the `Sheet1` tab of the pinned CPI master list during the full rebuild. If `CBAM_SOURCE_DIR` is set, Layers B and C read `cpi_list.xlsx` from that directory. Older local checkouts without the extract can still use `data/lookup/cpi_list.xlsx`.

## Rebuild the prepared inputs and paper

Obtain the pinned inputs and put them in one source directory using the names below. The upstream workbooks and BACI microdata are supplied separately from this archive. Use the source file checksums in [replication/source-inputs.sha256](replication/source-inputs.sha256) to identify the same vintage. The hash of the product dictionary also identifies the file for the optional concordance rebuild.

| Path relative to the source directory | Source and use |
| --- | --- |
| `BACI_HS12/BACI_HS12_Y{year}_V202601.csv`, for each year 2014–2024 | HS2012 bilateral goods trade, CEPII BACI V202601. Download or obtain that vintage and extract the required CSVs. [CEPII BACI](https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37) |
| `country_codes_V202601.csv` | BACI country lookup for exposure construction and ISO matching |
| `product_codes_HS12_V202601.csv` | BACI product lookup for the optional concordance rebuild |
| `cpi_list.xlsx`, `cpi_price_USD.xlsx`, `sectoral_coverage_sectors.xlsx` | Project snapshots of the World Bank's CPI registry, headline price and coverage workbooks. Obtain the exact snapshots from the research team. The public dashboard documents the series. [World Bank Carbon Pricing Dashboard](https://carbonpricingdashboard.worldbank.org/about-us) |
| `P_Data_Extract_From_World_Development_Indicators.xlsx` | Project WDI extract. [World Development Indicators](https://databank.worldbank.org/source/world-development-indicators) |
| `wgidataset_with_sourcedata-2025.xlsx` | WGI 2025 data with source data. [Worldwide Governance Indicators](https://www.worldbank.org/en/publication/worldwide-governance-indicators) |

With the Python environment activated, run the following from the project root. The raw inputs occupy approximately 3.8 GiB uncompressed.

```bash
package_dir="$PWD"
export CBAM_SOURCE_DIR="/path/to/source directory"
(cd "$CBAM_SOURCE_DIR" && sha256sum -c "$package_dir/replication/source-inputs.sha256")
bash run_pipeline.sh
```

For a clean full test, remove the prepared `data/output/` directory from a fresh extraction or move it aside before running. The wrapper builds the historical trade exposure, CPI and controls panels, Bruegel exposures and frozen proposal exposure in that order. Both rebuild modes then run Layers A and B, the primary timing analysis, Layers C through E, and the separate Bruegel replication before generating LaTeX and compiling the PDF.

The full rebuild uses the included audited concordances. The event-date register documents the workbook dates and the Nigeria and Andorra sensitivity scenarios. To regenerate the concordances from the four original CN/UNSD files, follow the [product and event audit](data/audit/cbam_timing/README.md). The audit includes the public source URLs, checksums, coding conventions and documentary evidence behind the dates.

## Trace the results

| Manuscript location | Analysis outputs under `data/output/` |
| --- | --- |
| Section 4.1 and Section 5, July 2021 timing | `timing/table_main.csv`, `table_sensitivities.csv`, `annual_hazards.csv`, `cumulative.csv`, `horizon_checks.csv`, `wild_bootstrap.csv`, and `leave_one_event_out.csv` within `timing/` |
| Section 4.2, historical benchmark and industry outcomes | `layer_a/table1_main_results.csv`, `table2_sectoral_extension.csv` |
| Section 4.3 and Appendix B, recorded milestones | `layer_b/table1_twfe_exposure_comparison.csv`, `cox_robustness_comparison.csv`, `cox_montenegro_sensitivity.csv`, and `km_*.png` |
| Section 4.4 and Appendix E, sector coverage | `layer_c/entrant_sample.csv` for cohort counts and `table2b_c1b_panel_did.csv` for the descriptive panel regression |
| Section 4.5 and Appendix F, reported prices | `layer_d/table2_price_nominal.csv`, `table3_price_real_robustness.csv` |
| Appendix A, historical benchmark sensitivity | `layer_e/table_robustness_master.csv`, `table_rc11_nonoecd.csv`, `table_rc13_leave_one_out.csv` |
| Appendix D and the introduction, Bruegel comparison | `bruegel_replication/table_a2_replication.csv`, `table_a2_country_clustered.csv`, `table_a3_replication.csv`, `table_a4_replication.csv` |

Short filenames within a row share the directory of the first file. The recipe in `src/generate_paper.py` reads the paper's tables from these outputs. The rebuild also generates exploratory diagnostics, including the legacy entrant logit and legacy cloglog checks. The former can issue a convergence warning and the latter use a rank-deficient specification. The paper uses the cohort counts, the reported descriptive panel model, and the penalized Cox and primary timing results. The archive omits the retired RC7 output, the older standalone Bruegel and historical rebuild reports, and the transient Layer A pickle. The wrapper regenerates the pickle for downstream use.

The World Bank registry and coverage records identify recorded milestones and coverage dates. First observed coverage can follow legal inception. The [audit](data/audit/cbam_timing/README.md) gives the case-specific dates for Nigeria, Andorra and China's national ETS. Appendix F reports headline instrument prices in nominal USD and a GDP-deflator adjustment. Article 9 concerns eligible carbon prices actually paid for embedded emissions.

See [replication/VALIDATION.md](replication/VALIDATION.md) for the checks on the portable release.

To create an archive from a verified working tree, run `python replication/make_archive.py dist/cbam-replication.zip` and choose a new filename for each release.
