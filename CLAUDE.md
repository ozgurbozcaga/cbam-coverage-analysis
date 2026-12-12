# CBAM Coverage Analysis

The working paper, replication inputs and rebuild instructions are indexed in [README.md](README.md). Use `bash run_pipeline.sh --analysis-only` for the frozen inputs or set `CBAM_SOURCE_DIR` and run `bash run_pipeline.sh` to rebuild them. The wrapper defines the execution order. Run comparisons in a separate checkout or extraction because the scripts write outputs in place.

- Preserve the upstream data. Keep the source workbooks and bilateral BACI files outside commits.
- The primary timing design uses the 14 July 2021 proposal, omits 2021 from the main contrast and uses fixed 2014–2018 EU27 exposure in percentage points.
- For the historical specifications, exposure is a 0–1 share and the post indicators use strict inequality. The 2019 benchmark refers to the policy discussion period, which includes the July Political Guidelines and the December European Green Deal communication.
- The historical import perimeter includes the EU27 and EEA-EFTA, with the UK through 2019. The separate Bruegel replication uses a fixed EU + EFTA perimeter.
- Preserve the stated inference by specification. The primary timing analysis has country-clustered inference and a wild cluster bootstrap. The Bruegel replication reports its matching robust estimators with separate clustered results. Appendix B reports both model-based and robust Cox intervals at the stated penalty.
- Use log headline prices for the descriptive price regressions. The deflator-adjusted USD price still includes exchange-rate movements.
- Edit `src/generate_paper.py` for manuscript changes and regenerate `paper/cbam_spillovers.tex`.
