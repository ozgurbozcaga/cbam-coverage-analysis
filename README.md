# CBAM spillovers replication package

This package reproduces *CBAM Spillovers and the Industrial Design of Carbon Pricing Instruments*. The paper's primary timing analysis uses the July 2021 proposal and pre-policy export exposure. The 22 December 2026 revision uses the 12 December legal audit and compares the combined registry endpoint with separate stages. It reconstructs Bruegel Table A3 using an inclusive mapping of the enacted product list.

## Reproduce the paper from prepared inputs

Use Python 3.12, Bash and a TeX installation with `latexmk`, `pdflatex`, BibTeX and the packages imported by the manuscript. The tested Python version is 3.12.3. The dependency pins include transitive Python packages. On Ubuntu, the TeX packages are available through `latexmk`, `texlive-latex-extra` and `texlive-science`.

From the extracted directory or project root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
env -u CBAM_SOURCE_DIR bash run_pipeline.sh --analysis-only
python replication/check_results.py
```

The archive includes all eight prepared CSVs required by this mode. It can run without access to a Drive mount, a CPI workbook or the bilateral trade files. The analysis rebuild writes in place under `data/output/` and `paper/`, so use a fresh extraction for comparisons. The packaged paper is [paper/cbam_spillovers.pdf](paper/cbam_spillovers.pdf). Verify the original archive contents before the rebuild with `sha256sum -c MANIFEST.sha256` on GNU/Linux or `shasum -a 256 -c MANIFEST.sha256` on macOS. The manifest is included in the extracted archive.

| Prepared file under `data/output/` | Role |
| --- | --- |
| `cpi_panel.csv` | Instrument-year panel for the 2016–2026 annual editions |
| `cpi_registry_timing.csv` | Six workbook columns used for timing and sector analysis, preserving row order and missing values |
| `controls_panel.csv` | WDI and WGI controls, including the GDP deflator for supplementary price fits |
| `cbam_exposure_avg.csv`, `cbam_exposure_annual.csv` | Historical 2014–2024 exposure using the inclusive enacted product list and EU27 plus EEA-EFTA destinations, with the UK included through 2019 |
| `cbam_exposure_pre_policy.csv` | Fixed 2014–2018 proposal exposure and alternative measures. Exposure is in percentage points |
| `bruegel_replication/bruegel_exposure_avg.csv`, `bruegel_replication/bruegel_exposure_annual.csv` | Separate replication measures using a fixed EU + EFTA destination perimeter |

`cpi_registry_timing.csv` is extracted from the `Sheet1` tab of the pinned CPI master list during the full rebuild. If `CBAM_SOURCE_DIR` is set, the timing and sector scripts read `cpi_list.xlsx` from that directory. Older local checkouts without the extract can still use `data/lookup/cpi_list.xlsx`.

## Rebuild the prepared inputs and paper

Obtain the pinned inputs and put them in one source directory using the names below. The upstream workbooks and BACI microdata are supplied separately from this archive. Use the source file checksums in [replication/source-inputs.sha256](replication/source-inputs.sha256) to identify the same vintage. The hash of the product dictionary also identifies the file for the optional concordance rebuild.

| Path relative to the source directory | Source and use |
| --- | --- |
| `BACI_HS12/BACI_HS12_Y{year}_V202601.csv`, for each year 2014–2024 | HS2012 bilateral goods trade, CEPII BACI V202601. Download or obtain that vintage and extract the required CSVs. [CEPII BACI](https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37) |
| `country_codes_V202601.csv` | BACI country lookup for exposure construction and ISO matching |
| `product_codes_HS12_V202601.csv` | BACI product lookup for the optional concordance rebuild |
| `cpi_list.xlsx`, `cpi_price_USD.xlsx`, `sectoral_coverage_sectors.xlsx` | Snapshots of the public World Bank Carbon Pricing Dashboard registry, price and coverage workbooks. Match the vintage using the pinned hashes. [World Bank Carbon Pricing Dashboard](https://carbonpricingdashboard.worldbank.org/about-us) |
| `P_Data_Extract_From_World_Development_Indicators.xlsx` | Project WDI extract. [World Development Indicators](https://databank.worldbank.org/source/world-development-indicators) |
| `wgidataset_with_sourcedata-2025.xlsx` | WGI 2025 data with source data. [Worldwide Governance Indicators](https://www.worldbank.org/en/publication/worldwide-governance-indicators) |

With the Python environment activated, run the following from the project root. The raw inputs occupy approximately 3.8 GiB uncompressed.

```bash
package_dir="$PWD"
export CBAM_SOURCE_DIR="/path/to/source directory"
(cd "$CBAM_SOURCE_DIR" && sha256sum -c "$package_dir/replication/source-inputs.sha256")
bash run_pipeline.sh
```

For a clean full test, remove the prepared `data/output/` directory from a fresh extraction or move it aside before running. The wrapper builds the historical trade exposure, CPI and controls panels, Bruegel exposures and frozen proposal exposure in that order. Both rebuild modes estimate the historical models, proposal timing, sector and price comparisons, and Bruegel reconstruction before generating LaTeX and compiling the PDF. The wrapper also needs the bundled [audit files](data/audit/cbam_timing/README.md), including the source register and stage dates. The audit describes how to regenerate the concordances from CN and UNSD files.

## Trace the results

All paths below are relative to `data/output/`. The manuscript generator reads the resulting tables and writes the TeX and bibliography.

| Location | Outputs |
| --- | --- |
| Section 2 | `timing/exposure_rank_changes.csv` and `timing/stage_audit.csv` with registry fields, legal dates, sources and decisions |
| Sections 3 and 4.1 | `timing/table_main.csv`, `timing/table_stages.csv`, `timing/cumulative.csv` |
| Section 4.2 | `bruegel_replication/table_a2_country_clustered.csv`, `bruegel_replication/table_a3_steps.csv`, `bruegel_replication/table_a3_replication.csv` |
| Section 4.3 | `cpi_panel.csv` for first active records and `layer_c/entrant_sample.csv` for cohort bounds |
| Section 5 | `timing/design_checks.csv`, `timing/cluster_shares.csv`, `timing/risk_cells.csv`, `timing/annual_hazards.csv`, `timing/table_sensitivities.csv`, `timing/horizon_checks.csv`, `timing/wild_bootstrap.csv` |
| Appendices A and B | `layer_b/annual_slopes.csv`, `layer_b/cox_robustness_comparison.csv`, `layer_b/cox_montenegro_sensitivity.csv` |

The proposal analysis uses percentages. Multiply annual probability coefficients and intervals by 100 to obtain percentage points. The main and sensitivity tables already supply columns ending in `_pp`. The 2018 placebo drops that year after forming the risk set and uses only 2016 to 2020. Power calculations use observed cluster standard errors and a normal approximation.

Bruegel exposure files retain the 12 December list in `original_*` columns for comparison. The A3 path changes products, positive support, natural logs and candidate timing separately. The common-sample rows require positive exposure on both lists. The nine-column reconstruction treats exclusions as candidate-years. The historical series outside this reconstruction use the EU27 and EEA-EFTA with the UK through 2019. Annual regressions include the exposure main effect. The proposal measure uses the EU27 alone.

The package retains supplementary estimates for continuity, including log headline prices, an entrant logit that can warn about convergence and rank-deficient cloglog diagnostics. These do not enter the paper. The archive excludes retired outputs, earlier standalone reports and the intermediate pickle rebuilt by the wrapper.

See [replication/VALIDATION.md](replication/VALIDATION.md) for the checks on the portable release.

To create an archive from a verified working tree, run `python replication/make_archive.py dist/cbam-replication.zip` and choose a new filename for each release.
