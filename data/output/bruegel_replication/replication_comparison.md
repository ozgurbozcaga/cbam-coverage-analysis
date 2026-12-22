# Bruegel (2026) Replication Comparison

Comparing our replication against Bruegel's published results.

## Key differences from Bruegel

| Dimension | Bruegel | Our replication |
|-----------|--------|-----------------|
| Panel window | 2014–2025 (12 years) | 2016–2024 (9 years) |
| Countries | 163 | ~196 |
| Max N (no controls) | 1,956 | 1,764 |
| Max N (with controls) | 1,593 | 1,299 |
| Exposure perimeter | EU + EFTA (static, no Brexit adj) | Same |
| CPI data | Hand-collected from WB S&T series | Earliest Table A1 year |
| Post indicator | year > 2019 | year > 2019 (same) |

## Table A2 estimates

| Column | Bruegel coeff | Our coeff | Difference | Bruegel N | Our N |
|--------|-------------|----------|-----------|----------|------|
| col1 | 0.0380 (0.0040) | 0.0157** (0.0061) | -0.0223 | 1,956 | 1,764 |
| col2 | 0.0160 (0.0040) | 0.0157*** (0.0043) | -0.0003 | 1,956 | 1,764 |
| col3 | 0.0150 (0.0040) | 0.0148*** (0.0046) | -0.0002 | 1,593 | 1,299 |
| col4 | 0.0100 (0.0040) | 0.0115*** (0.0037) | +0.0015 | 1,793 | 1,764 |
| col5 | 0.0090 (0.0040) | 0.0098** (0.0046) | +0.0008 | 1,593 | 1,299 |
| col6 | 0.0100 (0.0050) | 0.0086* (0.0046) | -0.0014 | 1,433 | 1,299 |

On this balanced panel, pooled OLS with both main effects and the static interaction gives the same interaction as the uncontrolled fixed effects fit. The gap from published column 1 remains unexplained.

## Table A3 reconstruction

The outcome switches on at the earliest Table A1 year. Products include all partial HS codes in the enacted concordance. Logs require positive exposure. Exclusions start in the year candidacy was granted. See table_a3_steps.csv for the alternatives and exact observation counts.

| Column | Estimate | Robust 95% interval | Country-clustered 95% interval |
|---|---:|---:|---:|
| col1 | 0.01683 | [0.00798, 0.02568] | [-0.00716, 0.04083] |
| col2 | 0.00890 | [0.00149, 0.01632] | [-0.00770, 0.02550] |
| col3 | 0.00252 | [-0.00378, 0.00882] | [-0.00918, 0.01422] |
| col4 | 0.01166 | [0.00253, 0.02080] | [-0.00910, 0.03243] |
| col5 | 0.00884 | [0.00299, 0.01469] | [-0.00404, 0.02172] |
| col6 | 0.00399 | [-0.00093, 0.00892] | [-0.00488, 0.01287] |
| col7 | 0.01086 | [0.00183, 0.01990] | [-0.00900, 0.03073] |
| col8 | 0.00843 | [0.00256, 0.01431] | [-0.00427, 0.02114] |
| col9 | 0.00354 | [-0.00139, 0.00846] | [-0.00508, 0.01216] |
