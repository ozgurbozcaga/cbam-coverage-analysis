#!/usr/bin/env python3
"""
Generate LaTeX paper: CBAM Spillovers and the Industrial Design of Carbon Pricing Instruments.

Reads results and panel inputs from data/output/ and generates
paper/cbam_spillovers.tex, paper/references.bib, and paper/compile.sh.

Run from project root:
    python3 src/generate_paper.py
"""

import os
import shutil
import pandas as pd
import re
import textwrap

from linearmodels.panel import PanelOLS

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "output")
PAPER = os.path.join(ROOT, "paper")
TABLES = os.path.join(PAPER, "tables")
FIGURES = os.path.join(PAPER, "figures")

for d in [PAPER, TABLES, FIGURES]:
    os.makedirs(d, exist_ok=True)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def stars(p):
    """Return significance stars from p-value."""
    if pd.isna(p):
        return ""
    if p < 0.01:
        return "***"
    elif p < 0.05:
        return "**"
    elif p < 0.1:
        return "*"
    return ""


def fmt_num(x, decimals=4):
    """Format a number for LaTeX."""
    if pd.isna(x):
        return ""
    return f"{x:.{decimals}f}"


def fmt_pct(x, decimals=2):
    """Format as percentage string."""
    if pd.isna(x):
        return ""
    return f"{x*100:.{decimals}f}\\%"


def escape_latex(s):
    """Escape special LaTeX characters in a string."""
    if not isinstance(s, str):
        return str(s)
    s = s.replace("&", "\\&")
    s = s.replace("%", "\\%")
    s = s.replace("#", "\\#")
    s = s.replace("_", "\\_")
    return s


def parse_coef_se(cell):
    """Parse coefficient and SE from strings like '+5.0512** (2.0718)' or '1.2561'."""
    if pd.isna(cell) or str(cell).strip() == "":
        return None, None, ""
    s = str(cell).strip()
    # Remove leading +
    s = s.lstrip("+")
    # Check for stars at end of number before parenthesis
    star_match = re.search(r"(\*{1,3})", s)
    star_str = star_match.group(1) if star_match else ""
    # Remove stars for parsing
    s_clean = re.sub(r"\*+", "", s)
    # Try to find (SE)
    m = re.match(r"([\-\d.]+)\s*\(([\d.]+)\)", s_clean)
    if m:
        return float(m.group(1)), float(m.group(2)), star_str
    # Just a number
    try:
        return float(s_clean.strip()), None, star_str
    except ValueError:
        return None, None, ""


def copy_figures():
    """Copy PNG figures to paper/figures/."""
    fig_sources = [
        ("layer_b", "km_consideration.png"),
        ("layer_b", "km_development.png"),
        ("layer_b", "km_implementation.png"),
    ]
    for layer, fname in fig_sources:
        src = os.path.join(DATA, layer, fname)
        dst = os.path.join(FIGURES, fname)
        if os.path.exists(src):
            shutil.copy2(src, dst)
            print(f"  Copied {fname}")
        else:
            print(f"  WARNING: {src} not found")


# ---------------------------------------------------------------------------
# Load all data
# ---------------------------------------------------------------------------

def load_data():
    """Load all CSV files into a dictionary."""
    d = {}

    # Root
    d["exposure_avg"] = pd.read_csv(os.path.join(DATA, "cbam_exposure_avg.csv"))
    d["cpi_panel"] = pd.read_csv(os.path.join(DATA, "cpi_panel.csv"))

    # Layer A
    d["a_main"] = pd.read_csv(os.path.join(DATA, "layer_a", "table1_main_results.csv"))
    d["a_sectoral"] = pd.read_csv(os.path.join(DATA, "layer_a", "table2_sectoral_extension.csv"))
    d["a_desc"] = pd.read_csv(os.path.join(DATA, "layer_a", "table3_descriptive.csv"))

    # Layer B
    d["b_twfe"] = pd.read_csv(os.path.join(DATA, "layer_b", "table1_twfe_exposure_comparison.csv"))
    d["b_cox"] = pd.read_csv(os.path.join(DATA, "layer_b", "cox_robustness_comparison.csv"))
    d["b_cox_montenegro"] = pd.read_csv(os.path.join(DATA, "layer_b", "cox_montenegro_sensitivity.csv"))
    d["timing_main"] = pd.read_csv(os.path.join(DATA, "timing", "table_main.csv"))
    d["timing_sensitivities"] = pd.read_csv(os.path.join(DATA, "timing", "table_sensitivities.csv"))
    d["timing_hazards"] = pd.read_csv(os.path.join(DATA, "timing", "annual_hazards.csv"))
    d["timing_horizon"] = pd.read_csv(os.path.join(DATA, "timing", "horizon_checks.csv"))
    d["timing_loo"] = pd.read_csv(os.path.join(DATA, "timing", "leave_one_event_out.csv"))
    d["timing_cumulative"] = pd.read_csv(os.path.join(DATA, "timing", "cumulative.csv"))

    # Layer C
    d["c_entrants"] = pd.read_csv(os.path.join(DATA, "layer_c", "entrant_sample.csv"))
    d["controls_panel"] = pd.read_csv(os.path.join(DATA, "controls_panel.csv"))

    # Layer D
    d["d_nominal"] = pd.read_csv(os.path.join(DATA, "layer_d", "table2_price_nominal.csv"))
    d["d_real"] = pd.read_csv(os.path.join(DATA, "layer_d", "table3_price_real_robustness.csv"))

    # Layer E
    d["e_master"] = pd.read_csv(os.path.join(DATA, "layer_e", "table_robustness_master.csv"))
    d["e_rc13"] = pd.read_csv(os.path.join(DATA, "layer_e", "table_rc13_leave_one_out.csv"))
    d["bruegel_a2"] = pd.read_csv(os.path.join(DATA, "bruegel_replication", "table_a2_replication.csv"))
    d["bruegel_a2_clustered"] = pd.read_csv(
        os.path.join(DATA, "bruegel_replication", "table_a2_country_clustered.csv")
    )

    return d


# ---------------------------------------------------------------------------
# Table generators — return LaTeX strings
# ---------------------------------------------------------------------------

def table_open(column_padding=4):
    """Keep table spacing compact without changing the surrounding text."""
    return [
        r"\begin{table}[!htbp]",
        r"\centering",
        rf"\setstretch{{1.03}}\small\setlength{{\tabcolsep}}{{{column_padding}pt}}",
    ]


def cell_text(value):
    return str(value).strip() if pd.notna(value) else ""


def make_table1_descriptive(data):
    """Table 1: Sector coverage counts by year (from cpi_panel)."""
    cp = data["cpi_panel"]
    sectors = ["covers_power", "covers_industry", "covers_road_transport",
               "covers_aviation", "covers_shipping", "covers_buildings",
               "covers_waste", "covers_agriculture", "covers_forestry"]
    sector_labels = ["Power", "Industry", "Road transport", "Aviation",
                     "Shipping", "Buildings", "Waste", "Agriculture", "Forestry"]
    years = sorted(cp["year"].unique())

    # Count CPIs covering each sector per year (only where coverage_active == 1)
    active = cp[cp["coverage_active"] == 1]

    rows = []
    for sec, label in zip(sectors, sector_labels):
        row = [label]
        for y in years:
            count = active.loc[active["year"] == y, sec].sum()
            row.append(str(int(count)))
        rows.append(row)

    col_spec = "l" + "r" * len(years)
    header = " & ".join(["Sector"] + [str(y) for y in years])

    lines = table_open()
    lines.append("\\begin{threeparttable}")
    lines.append(f"\\caption{{Sector Coverage Counts by Year}}\\label{{tab:descriptive}}")
    lines.append(f"\\begin{{tabular}}{{{col_spec}}}")
    lines.append("\\toprule")
    lines.append(header + " \\\\")
    lines.append("\\midrule")
    for row in rows:
        lines.append(" & ".join(row) + " \\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\begin{tablenotes}\\small")
    lines.append("\\item \\textit{Note:} Count of CPIs with active sector coverage in each year. Source: World Bank State \\& Trends of Carbon Pricing panel, 2016--2026.")
    lines.append("\\end{tablenotes}")
    lines.append("\\end{threeparttable}")
    lines.append("\\end{table}")
    return "\n".join(lines)


def make_table2_exposure(data):
    """Table 2: Top 20 economies by historical CBAM exposure."""
    rows = []
    for rank, row in enumerate(data["exposure_avg"].head(20).itertuples(), start=1):
        name = "Türkiye" if row.iso3 == "TUR" else row.country_name
        rows.append(f"{rank} & {escape_latex(name)} & {row.iso3} & {row.cbam_exposure_avg*100:.2f}")

    lines = table_open(column_padding=2)
    lines.append("\\begin{threeparttable}")
    lines.append("\\caption{Top 20 Economies by Historical CBAM Trade Exposure}\\label{tab:exposure}")
    lines.append(r"\begin{tabular}{@{}rlcr@{\hspace{0.8em}}rlcr@{}}")
    lines.append("\\toprule")
    header = r"Rank & Economy & ISO3 & \shortstack{Exposure\\(\%)}"
    lines.append(f"{header} & {header} \\\\")
    lines.append("\\midrule")
    split = (len(rows) + 1) // 2
    for i, left in enumerate(rows[:split]):
        right = rows[split + i] if split + i < len(rows) else " & & & "
        lines.append(f"{left} & {right} \\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\begin{tablenotes}\\small")
    lines.append("\\item \\textit{Note:} Historical exposure measure described above, averaged over 2014--2024. The July 2021 timing analysis uses a separate, fixed pre-policy measure.")
    lines.append("\\end{tablenotes}")
    lines.append("\\end{threeparttable}")
    lines.append("\\end{table}")
    return "\n".join(lines)


def _format_results_table(df, caption, label, note, specifications=("No controls", "Controls")):
    """Group paired estimates under each milestone."""
    outcomes = {
        "any_cpi_announced": "Announced",
        "any_cpi_active": "Active",
        "any_cpi_implemented": "Implemented",
        "any_industry_cpi_observed": "Observed",
        "any_industry_cpi_active": "Active",
        "ever_considered": "Ever considered",
        "ever_developing": "Ever developing",
        "ever_implemented": "Ever implemented",
    }
    result_cols = df.columns[1:]
    milestones = []
    for first, second in zip(result_cols[::2], result_cols[1::2], strict=True):
        milestone = re.search(r"Post-\d{4}", first)
        if milestone is None or milestone.group() not in second:
            raise ValueError(f"Expected a pair of columns for the same milestone: {first}, {second}")
        milestones.append(milestone.group())

    # After the title, each result occupies three rows. The final CSV note is
    # represented by the formatted table note below.
    rows = df.iloc[1:].values.tolist()
    estimates = []
    for i in range(0, len(rows) - 2, 3):
        coef_row, se_row, n_row = rows[i:i + 3]
        counts = [cell_text(value) for value in n_row[1:]]
        estimates.append((
            outcomes.get(coef_row[0], coef_row[0]),
            [cell_text(c) for c in coef_row[1:]],
            [cell_text(c) for c in se_row[1:]],
            [rf"\textit{{{count}}}" if count else "" for count in counts],
        ))
    shared_counts = bool(estimates) and all(row[3] == estimates[0][3] for row in estimates)
    col_spec = "l" + "c" * len(result_cols)
    padding = 2.7 if specifications == ("Static", "Annual") else 4
    lines = table_open(column_padding=padding)
    lines.append("\\begin{threeparttable}")
    lines.append(f"\\caption{{{caption}}}\\label{{{label}}}")
    lines.append(f"\\begin{{tabular}}{{{col_spec}}}")
    lines.append("\\toprule")
    headings = [rf"\multicolumn{{2}}{{c}}{{{milestone}}}" for milestone in milestones]
    lines.append(" & ".join(["Outcome", *headings]) + r" \\")
    lines.append("".join(rf"\cmidrule(lr){{{i}-{i + 1}}}" for i in range(2, len(result_cols) + 1, 2)))
    lines.append(" & " + " & ".join(specifications * len(milestones)) + r" \\")
    lines.append("\\midrule")

    for outcome_name, coefs, errors, counts in estimates:
        lines.append(" & ".join([escape_latex(outcome_name), *coefs]) + r" \\")
        lines.append(" & ".join(["", *errors]) + r" \\")
        if not shared_counts:
            lines.append(" & ".join(["", *counts]) + r" \\")
        lines.append("\\addlinespace")
    if shared_counts:
        lines.append(" & ".join(["Observations", *estimates[0][3]]) + r" \\")

    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    lines.append("\\begin{tablenotes}\\small")
    lines.append(f"\\item \\textit{{Note:}} {note}")
    lines.append("\\end{tablenotes}")
    lines.append("\\end{threeparttable}")
    lines.append("\\end{table}")
    return "\n".join(lines)


def make_timing_table(data):
    """Report the July 2021 comparison and two sample exclusions."""
    labels = {
        "all": "Full sample",
        "without_montenegro": "Excluding Montenegro",
        "without_candidates": "Excluding accession group",
    }
    lines = table_open(column_padding=2.5)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Change in the Exposure Gradient after the July 2021 Proposal}"
        r"\label{tab:timing_main}",
        r"\begin{tabular}{@{}lrrrcr@{}}",
        r"\toprule",
        r"Sample & Economies & \shortstack{Events\\before/after}"
        r" & Estimate & 95\% CI & \shortstack{Bootstrap\\$p$-value} \\",
        r"\midrule",
    ])
    for row in data["timing_main"].itertuples(index=False):
        interval = f"$[{row.lo_pp:.3f},\\ {row.hi_pp:.3f}]$"
        cells = [
            labels[row.sample], str(row.countries), f"{row.pre_events}/{row.post_events}",
            "$" + fmt_num(row.coef_pp, 3) + "$", interval, f"{row.p_wild_webb:.2f}",
        ]
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note:} The estimate is the change in the annual first-event probability "
        r"gradient, in percentage points per percentage point of 2014--2018 EU27 export exposure "
        r"under the July 2021 proposal scope (248 HS2012 codes). Events are first recorded national "
        r"development or implementation. The comparison omits 2021 and economies with a 2021 event "
        r"exit the subsequent risk set. Confidence intervals are clustered by economy. Bootstrap "
        r"$p$-values use 4,999 null-imposed Webb-weight draws clustered by economy.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


def make_timing_results(data):
    """Render the approved Section 4.1 text and its main results table."""
    full_sample = data["timing_main"].set_index("sample").loc["all"]
    paragraph = (
        "We find no detectable change in the annual first-event probability gradient after the July 2021 proposal. "
        rf"Under the 248-code proposal scope, the full-sample estimate is ${full_sample.coef_pp:.2f}$ "
        r"percentage points per percentage point of exposure "
        rf"(95\% CI $[{full_sample.lo_pp:.2f},\ {full_sample.hi_pp:.2f}]$). "
        "The estimate changes sign when Montenegro is excluded, and identifying variation is concentrated in "
        "a few economies. The implementation-only comparison contains three post-proposal events. These estimates "
        "leave the magnitude and direction of any timing response uncertain."
    )
    return paragraph + "\n\n" + make_timing_table(data)


def make_table3_main(data):
    """Table 3: Main benchmark results (Layer A)."""
    return _format_results_table(
        data["a_main"],
        "Benchmark Results: CBAM Exposure and Carbon Pricing Adoption",
        "tab:benchmark",
        "Dependent variable: binary indicator at country-year level. Sample: 196 non-EU/EFTA countries, 2016--2024 ($N=1{,}764$; $N=1{,}304$ with controls). Exposure measured as proportion (0--1); divide coefficients by 100 for per-percentage-point interpretation consistent with \\citet{Bahi2026}. Standard errors clustered at country level in parentheses. *** $p<0.01$ ** $p<0.05$ * $p<0.1$."
    )


def make_table4_sectoral(data):
    """Table 4: Sectoral extension (Layer A)."""
    return _format_results_table(
        data["a_sectoral"],
        "Sectoral Extension: Industry-Specific Adoption Outcomes",
        "tab:sectoral",
        "Dependent variable: binary indicator for whether the country has at least one CPI covering industry. Same sample and specification as Table~\\ref{tab:benchmark}. Standard errors clustered at country level in parentheses. *** $p<0.01$ ** $p<0.05$ * $p<0.1$."
    )


def make_cox_appendix_table(data):
    """Report both variance estimates for the same penalized Cox fits."""
    fits = data["b_cox"].loc[lambda rows: rows["Penalizer"].eq(0.01)]
    fits = fits.set_index(["Transition", "Robust"])
    lines = table_open()
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Legacy Cox Models by Recorded Milestone}\label{tab:cox}",
        r"\begin{tabular}{lrrcc}",
        r"\toprule",
        r"Milestone & Events & Hazard ratio & Model-based 95\% CI & Robust 95\% CI \\",
        r"\midrule",
    ])
    for milestone in ("consideration", "development", "implementation"):
        model_based = fits.loc[(milestone, False), :]
        robust = fits.loc[(milestone, True), :]
        intervals = [f"[{fit['CI_lower']:.3f}, {fit['CI_upper']:.3f}]"
                     for fit in (model_based, robust)]
        cells = [milestone.title(), str(int(model_based["N_events"])),
                 f"{model_based['HR']:.3f}", *intervals]
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note:} Hazard ratios per percentage point of historical exposure. "
        r"Each model uses a separate risk set, a ridge penalty of 0.01, and GDP per capita "
        r"and governance controls. The two intervals use the same coefficient estimates. "
        r"Event counts are small and many events share the same recorded year.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


def make_table6_twfe_comparison(data):
    """Table 6: TWFE benchmark vs preferred exposure (Layer B)."""
    return _format_results_table(
        data["b_twfe"],
        "Recorded Milestones by Historical Exposure Measure",
        "tab:twfe_comparison",
        "Static exposure averages annual exposure over 2014--2024. Annual exposure uses the "
        "historical EU27 and EEA-EFTA destination set, with UK trade included through 2019. "
        "All regressions include country and year fixed effects and lagged GDP per capita, "
        "exports, and governance controls. Country-clustered standard errors in parentheses. "
        "*** $p<0.01$ ** $p<0.05$ * $p<0.1$.",
        specifications=("Static", "Annual"),
    )


def make_entrant_coverage_results(data):
    """Summarize observed industry coverage and bound the full-cohort shares."""
    entrants = data["c_entrants"]
    cohorts = {}
    for label, start, end in (("2016--2020", 2016, 2020), ("2021", 2021, 2021), ("2022--2024", 2022, 2024)):
        coverage = entrants.loc[entrants["entry_year"].between(start, end), "industry_at_entry"]
        cohorts[label] = (len(coverage), int(coverage.count()), int(coverage.eq(1).sum()))

    def missing_records(cohort):
        total, observed, _ = cohorts[cohort]
        return f"{total - observed} of {total}"

    def coverage_bounds(cohort):
        total, observed, industry = cohorts[cohort]
        lower = 100 * industry / total
        upper = 100 * (industry + total - observed) / total
        return rf"{lower:.0f}--{upper:.0f}\%"

    paragraph = (
        r"Industry coverage was common among entrants with coverage records before and after the "
        r"European Commission's July 2021 CBAM proposal (Table~\ref{tab:entrant_desc}). Coverage "
        rf"records were missing for {missing_records('2016--2020')} entrants in 2016--2020, "
        rf"{missing_records('2021')} in 2021, and {missing_records('2022--2024')} in 2022--2024. "
        r"If all entrants with missing records are assumed to exclude industry, or all are assumed "
        rf"to cover it, the resulting bounds are {coverage_bounds('2016--2020')} for the earlier "
        rf"cohorts and {coverage_bounds('2022--2024')} for the later cohorts. The cohort comparison "
        r"therefore leaves open whether industry coverage became more common after the proposal."
    )

    lines = table_open(column_padding=8)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Industry Coverage by Instrument Entry Cohort}\label{tab:entrant_desc}",
        r"\begin{tabular}{lrrr}",
        r"\toprule",
        r"Entry cohort & Total entrants & \shortstack[r]{With coverage\\records} & "
        r"\shortstack[r]{Cover industry in\\first active record} \\",
        r"\midrule",
    ])
    for cohort, (total, observed, industry) in cohorts.items():
        lines.append(rf"{cohort} & {total} & {observed} & {industry} of {observed} \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} The sample includes national and subnational emissions trading "
        r"systems and carbon taxes. Entry year is the master-list development start year where "
        r"available and the instrument start year otherwise. Coverage is measured in the first "
        r"active record at or after entry, using editions through 2026. The proposal year is "
        r"shown separately because the entry dates are annual.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return paragraph + "\n\n" + "\n".join(lines)


def make_panel_coverage_appendix(data):
    """Reproduce the legacy Layer C fits and show how they change without Montenegro."""
    outcome = "covers_industry"
    exposure = "cbam_exposure_avg"
    controls = ["log_gdp_pc_constant2015_lag1", "wgi_composite_estimate_lag1"]
    cpi = data["cpi_panel"]
    panel = cpi.loc[
        cpi["instrument_type"].isin(["ETS", "Carbon tax"])
        & cpi["is_eea_ets_extension"].eq(0)
        & cpi["year"].between(2016, 2024),
        ["cpi_id", "year", "iso3", outcome],
    ]
    panel = panel.merge(data["exposure_avg"][["iso3", exposure]], on="iso3", validate="many_to_one")
    panel = panel.merge(
        data["controls_panel"][["iso3", "year", *controls]],
        on=["iso3", "year"],
        how="left",
        validate="many_to_one",
    ).dropna(subset=[outcome, exposure, *controls]).set_index(["cpi_id", "year"])
    samples = (panel, panel.loc[panel["iso3"].ne("MNE")])

    lines = table_open(column_padding=8)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Historical Exposure and Recorded Industry Coverage}\label{tab:panel_did}",
        r"\begin{tabular*}{0.82\linewidth}{@{\extracolsep{\fill}}lrr@{}}",
        r"\toprule",
        r"Exposure interaction & Full sample & Excluding Montenegro \\",
        r"\midrule",
    ])
    for cutoff in (2019, 2021, 2023):
        estimates = []
        for sample in samples:
            exposure_post = sample[exposure] * (sample.index.get_level_values("year") >= cutoff)
            regressors = sample[controls].assign(exposure_post=exposure_post)
            fit = PanelOLS(
                sample[outcome], regressors, entity_effects=True, time_effects=True, drop_absorbed=True,
            ).fit(cov_type="clustered", clusters=sample[["iso3"]])
            estimates.append("$" + f"{fit.params['exposure_post']:+.3f}$ ({fit.std_errors['exposure_post']:.3f})")
        lines.append(rf"{cutoff} onward & " + " & ".join(estimates) + r" \\")
    lines.append(r"\addlinespace")
    for label, counts in [
        ("Instrument-years", [len(sample) for sample in samples]),
        ("Instruments", [sample.index.get_level_values("cpi_id").nunique() for sample in samples]),
        ("Countries", [sample["iso3"].nunique() for sample in samples]),
    ]:
        lines.append(rf"{label} & {counts[0]:,} & {counts[1]:,} \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} Separate regressions interact average 2014--2024 historical exposure "
        r"(a share from zero to one) with an indicator for the stated year onward. "
        r"The 2016--2024 sample includes national and subnational instruments. The outcome is "
        r"one if the record shows industry coverage and zero otherwise, including years without "
        r"an active coverage record. All fits include instrument and year fixed effects and "
        r"lagged log GDP per capita and governance. Country-clustered standard errors are in parentheses.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


def make_price_results(data):
    """Summarize the influence check for the post-2021 nominal price regression."""
    post = data["d_nominal"].loc[lambda rows: rows["spec"].eq("Spec 2: exposure × Post-2021")].set_index("sample")
    pooled = post.loc["National all", :]
    excluded = post.loc["National all, excluding Ukraine", :]
    pooled_coef, pooled_se, _ = parse_coef_se(pooled["coefficient"])
    excluded_coef, excluded_se, _ = parse_coef_se(excluded["coefficient"])
    return (
        r"In the national model for log nominal USD prices, the post-2021 exposure interaction "
        r"reverses sign when Ukraine is excluded. The estimate is $" + f"{pooled_coef:+.2f}" + r"$ "
        rf"(SE {pooled_se:.2f}, {int(pooled.N)} instrument-years in {int(pooled.countries)} countries) "
        r"with Ukraine and $" + f"{excluded_coef:+.2f}" + r"$ "
        rf"(SE {excluded_se:.2f}, {int(excluded.N)} instrument-years in {int(excluded.countries)} countries) "
        r"without it. Appendix~\ref{app:prices} reports the descriptive price regressions."
    )


def make_nominal_price_table(data):
    """Report the nominal estimates and the post-2021 Ukraine exclusion."""
    specifications = {
        "Spec 1: exposure level": "Exposure level",
        "Spec 2: exposure × Post-2019": r"Exposure $\times$ 2020--2024",
        "Spec 2: exposure × Post-2021": r"Exposure $\times$ 2022--2024",
        "Spec 2: exposure × Post-2023": r"Exposure $\times$ 2024",
    }
    samples = {
        "National all": "All national instruments",
        "National ETS": "National ETS",
        "National tax": "National carbon taxes",
        "National all, excluding Ukraine": "Excluding Ukraine",
    }
    rows = data["d_nominal"].loc[lambda rows: rows["spec"].isin(specifications)]
    lines = table_open()
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Reported Carbon Prices in Nominal USD}\label{tab:price_nominal}",
        r"\begin{tabular}{@{}llrrr@{}}",
        r"\toprule",
        r"Specification & Sample & Coefficient & $N$ & Countries \\",
        r"\midrule",
    ])
    for row in rows.itertuples(index=False):
        cells = [
            specifications[row.spec], samples[row.sample], cell_text(row.coefficient).replace("*", ""),
            fmt_num(row.N, 0), fmt_num(row.countries, 0),
        ]
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} The outcome is log nominal USD price. The exposure-level specification "
        r"uses year fixed effects. The interaction specifications use instrument and year fixed "
        r"effects. All specifications control for lagged log GDP per capita and governance. "
        r"Exposure is the average 2014--2024 historical export share, measured from zero to one. "
        r"Dividing the exposure-level coefficient by 100 gives the log-price difference per "
        r"percentage point of exposure. For the interaction, it gives the additional post-period "
        r"change in log price per percentage point of exposure. "
        r"$N$ counts instrument-years. Country-clustered standard errors are in parentheses.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


def make_deflated_price_table(data):
    """Compare the nominal and GDP-deflator-adjusted price estimates."""
    periods = {"Post-2021": "2022--2024", "Post-2023": "2024"}
    rows = data["d_real"].loc[lambda rows: rows["post"].isin(periods)]
    lines = table_open(column_padding=4)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Nominal and GDP-Deflator-Adjusted USD Price Estimates}\label{tab:price_real}",
        r"\begin{tabular}{@{}llrrrr@{}}",
        r"\toprule",
        r"Post period & Sample & Nominal & $N$ & Deflator-adjusted & $N$ \\",
        r"\midrule",
    ])
    for row in rows.itertuples(index=False):
        cells = [
            periods[row.post], escape_latex(row.sample), cell_text(row.nominal_coef).replace("*", ""),
            fmt_num(row.nominal_N, 0), cell_text(row.real_coef).replace("*", ""), fmt_num(row.real_N, 0),
        ]
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} The deflator-adjusted outcome is $\log[P/(D/100)]$, where $P$ is "
        r"the nominal USD price and $D$ is the domestic GDP deflator (WDI series NY.GDP.DEFL.ZS.AD). "
        r"Both outcomes retain exchange-rate movements. The regressions follow the interaction "
        r"specification in Table~\ref{tab:price_nominal}. Country-clustered standard errors are in parentheses.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


def make_timing_robustness(data):
    """Report the saved sensitivity checks for the primary first-event comparison."""
    sensitivities = data["timing_sensitivities"].query("sample == 'all'").set_index(
        ["endpoint", "measure", "timing", "event_coding"]
    )
    hazards = data["timing_hazards"].query(
        "endpoint == 'activation' and timing == 'omit_2021' and event_coding == 'registry'"
    )
    linear = hazards.query("sample == 'all' and model == 'linear_risk'").set_index(["measure", "adjustment"])
    linear = linear.assign(coef_pp=100 * linear.coef, lo_pp=100 * linear.lo, hi_pp=100 * linear.hi)
    horizon = data["timing_horizon"].query(
        "end_year == 2025 and endpoint == 'activation' and sample == 'all' "
        "and timing == 'omit_2021' and term == 'exposure_post'"
    ).iloc[0]
    reference = data["timing_main"].set_index("sample").loc["all"]
    through_2025 = {
        "pre_events": reference.pre_events, "post_events": horizon.post_events,
        "coef_pp": 100 * horizon.coef, "lo_pp": 100 * horizon.lo, "hi_pp": 100 * horizon.hi,
    }
    rows = [
        ("Enacted 2023 scope, fully covered codes",
         sensitivities.loc[("activation", "eu27_enacted_strict_pre", "omit_2021", "registry"), :]),
        ("Enacted 2023 scope, including partial codes",
         sensitivities.loc[("activation", "eu27_enacted_inclusive_pre", "omit_2021", "registry"), :]),
        ("Use 2016--2018 exposure", linear.loc[("eu27_2016_18", "none"), :]),
        ("Omit electricity from exposure", linear.loc[("eu27_pre_no_power", "none"), :]),
        ("Account for non-CBAM exports to EU27", linear.loc[("eu27_pre", "non_cbam_trade"), :]),
        ("Treat 2021 as pre-proposal",
         sensitivities.loc[("activation", "eu27_pre", "include_2021_as_pre", "registry"), :]),
        ("Treat 2021 as post-proposal",
         sensitivities.loc[("activation", "eu27_pre", "include_2021_as_post", "registry"), :]),
        ("Add pre-policy income and governance controls", linear.loc[("eu27_pre", "frozen_controls"), :]),
        ("First implementation only",
         sensitivities.loc[("implementation", "eu27_pre", "omit_2021", "registry"), :]),
        ("Extend through 2025", through_2025),
    ]
    same_sample = linear.loc[("eu27_pre", "controls_sample_only"), :]
    with_controls = linear.loc[("eu27_pre", "frozen_controls"), :]
    lines = table_open(column_padding=4)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Sensitivity of the July 2021 First-Event Comparison}\label{tab:timing_sensitivities}",
        r"\begin{tabular}{@{}lcrc@{}}",
        r"\toprule",
        r"Change from main specification & \shortstack{Events\\before/after} & Estimate & 95\% CI \\",
        r"\midrule",
    ])
    for label, row in rows:
        events = f"{int(row['pre_events'])}/{int(row['post_events'])}"
        estimate = f"{row['coef_pp']:.3f}"
        interval = rf"[{row['lo_pp']:.3f},\ {row['hi_pp']:.3f}]"
        lines.append(rf"{label} & {events} & $" + estimate + "$ & $" + interval + r"$ \\")
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} Estimates report the post-proposal change in the annual first-event "
        r"probability gradient, in percentage points per percentage point of exposure. "
        r"Confidence intervals are clustered by economy. All rows "
        rf"use the full eligible sample of {int(reference.countries)} economies except the controls row "
        rf"({int(with_controls.countries)} economies). Using that same sample without controls gives "
        r"$" + f"{same_sample.coef_pp:.3f}" + r"$. The comparison otherwise follows "
        r"Table~\ref{tab:timing_main}.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])

    nigeria = sensitivities.loc[("activation", "eu27_pre", "omit_2021", "nigeria_no_event"), :]
    andorra = sensitivities.loc[("activation", "eu27_pre", "omit_2021", "andorra_2021"), :]
    omissions = data["timing_loo"].query(
        "endpoint == 'activation' and measure == 'eu27_pre' and sample == 'all' "
        "and timing == 'omit_2021' and event_coding == 'registry'"
    ).set_index("country_excluded")["coef"].mul(100)
    other_omissions = omissions.drop("MNE")
    cloglog = hazards.query("measure == 'eu27_pre' and adjustment == 'none' and model == 'cloglog'").set_index("sample")
    full = cloglog.loc["all", :]
    without_mne = cloglog.loc["without_montenegro", :]

    exposure_text = (
        r"The ten checks in Table~\ref{tab:timing_sensitivities} all yield negative estimates "
        r"with confidence intervals that include zero. Using the original 2023 Annex~I gives "
        r"274 fully covered HS2012 codes, or 284 including partial coverage \citep{CBAM2023}. "
        r"Both enacted-scope measures retain the EU27 destinations and the 2014--2018 trade window. "
        r"Extending the sample through 2025 adds three post-proposal events."
    )
    coding_text = (
        r"Keeping Nigeria at risk after 2021 gives an estimate of $"
        + f"{nigeria.coef_pp:.3f}" + r"$. Dating Andorra's first milestone to its 2021 law "
        r"places it in the omitted proposal year and yields $" + f"{andorra.coef_pp:.3f}" + r"$."
        r"\footnote{Nigeria's \href{https://faolex.fao.org/docs/pdf/NIG208055.pdf}"
        r"{Climate Change Act, section 4(i)}, directs development of a carbon tax. "
        r"Andorra's \href{https://portaljuridicandorra.ad/L2021019}{Law 19/2021} "
        r"sets positive carbon tax rates from 2022.}"
    )
    influence_text = (
        f"Of the {len(omissions)} economies with events in the main comparison, Montenegro is the "
        r"only one whose exclusion reverses the sign. Omitting each other event economy in turn "
        r"gives estimates between $" + f"{other_omissions.min():.3f}" + r"$ and $"
        + f"{other_omissions.max():.3f}" + r"$. In the complementary log-log model, the ratio of "
        r"the post- to pre-proposal hazard ratios per percentage point of exposure is "
        rf"{full.hr_change:.2f} (95\% CI $[{full.hr_lo:.2f},\ {full.hr_hi:.2f}]$) in the full sample "
        rf"and {without_mne.hr_change:.2f} ($[{without_mne.hr_lo:.2f},\ {without_mne.hr_hi:.2f}]$) "
        r"without Montenegro. The accession-group check in Table~\ref{tab:timing_main} "
        r"removes seven at-risk economies. The group also includes Albania and Ukraine, which "
        r"implemented national instruments before 2016, and Kosovo, a potential candidate "
        r"absent from the exposure data."
    )
    cumulative = data["timing_cumulative"].query(
        "endpoint == 'activation' and measure == 'eu27_pre' and timing == 'omit_2021' "
        "and adjustment == 'none' and term == 'exposure_post'"
    ).set_index("sample")["coef"].mul(100)
    cumulative_text = (
        r"In the fixed-cohort cumulative-incidence model, the change in the exposure gradient is "
        rf"\({cumulative['all']:.3f}\) in the full sample, "
        rf"\({cumulative['without_montenegro']:.3f}\) without Montenegro, and "
        rf"\({cumulative['without_candidates']:.3f}\) without the accession group, "
        r"in percentage points per percentage point of exposure. The signs reverse relative to "
        r"the annual first-event estimates, and all three 95\% confidence intervals include zero."
    )
    legacy_text = (
        r"Appendix~\ref{app:robustness} reports checks on the separate Layer~A benchmark, which follows "
        r"country-year pricing status and starts its post period in 2022. The replication files "
        r"report the full timing checks."
    )
    return "\n\n".join([exposure_text, "\n".join(lines), coding_text, influence_text, cumulative_text, legacy_text])


def make_legacy_robustness_table(data):
    """Render distinct Layer E checks against the harmonized Layer A benchmark."""
    fits = data["e_master"].set_index("RC")
    omitted = data["e_rc13"].set_index("excluded")
    montenegro = omitted.loc["MNE", :].rename({"coef": "Coefficient", "se": "SE", "p": "p-value"})
    rows = [
        ("Layer A reference with controls", fits.loc["RC1", :]),
        ("Include subnational instruments", fits.loc["RC2", :]),
        ("Exclude EU accession group", fits.loc["RC4", :]),
        ("Exclude Montenegro", montenegro),
        ("Use annual historical exposure", fits.loc["RC6b", :]),
        ("Use separate governance indicators", fits.loc["RC8", :]),
        ("Omit controls", fits.loc["RC9", :]),
        ("Non-OECD economies only", fits.loc["RC11", :]),
        ("Use log exposure", fits.loc["RC12", :]),
    ]
    lines = table_open(column_padding=5)
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Sensitivity of the Legacy Active-Instrument Benchmark}\label{tab:robustness}",
        r"\begin{tabular*}{0.94\linewidth}{@{\extracolsep{\fill}}lrrrr@{}}",
        r"\toprule",
        r"Specification & Country-years & Coefficient & SE & $p$-value \\",
        r"\midrule",
    ])
    for label, row in rows:
        estimate = fmt_num(row["Coefficient"])
        lines.append(
            rf"{label} & {int(row['N']):,} & $" + estimate
            + rf"$ & {fmt_num(row['SE'])} & {fmt_num(row['p-value'], 3)} \\"
        )
    zero_exposure = int(fits.at["RC1", "N"] - fits.at["RC12", "N"])
    lines.extend([
        r"\bottomrule",
        r"\end{tabular*}",
        r"\begin{tablenotes}\small",
        r"\item \textit{Note.} The outcome records whether any national instrument is under "
        r"development or implemented, with subnational instruments included in the indicated row. "
        r"The reference interacts historical exposure, a share from zero to one, with an indicator "
        r"for 2022--2024. Regressions have country and year fixed effects. Standard errors are "
        r"clustered by country. The log-exposure row uses a different scale and drops "
        rf"{zero_exposure} observations with zero exposure.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Compute inline statistics from data
# ---------------------------------------------------------------------------

def compute_stats(data):
    """Compute inline statistics referenced in the paper text."""
    s = {}
    cp = data["cpi_panel"]

    # Industry coverage counts
    active = cp[cp["coverage_active"] == 1]
    s["ind_2016"] = int(active.loc[active["year"] == 2016, "covers_industry"].sum())
    s["ind_2026"] = int(active.loc[active["year"] == 2026, "covers_industry"].sum()) if 2026 in active["year"].values else "N/A"

    benchmark = data["a_main"].set_index("Outcome")
    active_post2019, _, _ = parse_coef_se(benchmark.at["any_cpi_active", "Post-2019 (with ctrl)"])
    if active_post2019 is None:
        raise ValueError("The controlled Post-2019 any_cpi_active benchmark is missing.")
    s["active_post2019"] = fmt_num(active_post2019)
    s["active_post2019_per_point"] = fmt_num(active_post2019 / 100, 5)

    a2_fe = data["bruegel_a2"].loc[lambda rows: rows["country_fe"] == "Yes"]
    s["bruegel_fe_max_difference"] = fmt_num((a2_fe["coefficient"] - a2_fe["bruegel_coeff"]).abs().max())

    cox = data["b_cox_montenegro"].set_index(["milestone", "sample"])["hazard_ratio"]
    for milestone in ("development", "implementation"):
        s[f"cox_{milestone}_change"] = (
            f"from {cox.loc[(milestone, 'all')]:.2f} to {cox.loc[(milestone, 'without_montenegro')]:.2f}"
        )

    gaps = data["c_entrants"]["gap_years"].dropna()
    s["entrants_with_coverage"] = len(gaps)
    s["median_gap"] = fmt_num(gaps.median(), 0)

    # Exposure stats
    exp = data["exposure_avg"]
    s["mne_exp"] = f"{exp.iloc[0]['cbam_exposure_avg']*100:.2f}"
    s["tur_exp"] = f"{exp[exp['iso3']=='TUR']['cbam_exposure_avg'].values[0]*100:.2f}"

    return s


# ---------------------------------------------------------------------------
# Main LaTeX document
# ---------------------------------------------------------------------------

def make_bruegel_a2_rows(data):
    labels = {
        "col1": "Pooled OLS, no FE",
        "col2": "Country + Year FE",
        "col3": "FE + controls",
        "col4": "Annual exposure, FE",
        "col5": "Annual + controls",
        "col6": "Lagged + controls",
    }
    lines = []
    for row in data["bruegel_a2"].itertuples(index=False):
        column = row.column.removeprefix("col")
        published = fmt_num(row.bruegel_coeff)
        estimate = fmt_num(row.coefficient) + stars(row.pvalue)
        difference = row.coefficient - row.bruegel_coeff
        lines.append(f"({column}) & {labels[row.column]} & {published} & {estimate} & ${difference:+.4f}$ " + r"\\")
    return "\n".join(lines)


def generate_tex(data):
    """Generate the full LaTeX document string."""

    stats = compute_stats(data)

    # Generate all tables
    table1 = make_table1_descriptive(data)
    table2 = make_table2_exposure(data)
    timing_results = make_timing_results(data)
    table3 = make_table3_main(data)
    table4 = make_table4_sectoral(data)
    cox_appendix = make_cox_appendix_table(data)
    table6 = make_table6_twfe_comparison(data)
    entrant_coverage = make_entrant_coverage_results(data)
    panel_coverage_appendix = make_panel_coverage_appendix(data)
    price_results = make_price_results(data)
    nominal_prices = make_nominal_price_table(data)
    deflated_prices = make_deflated_price_table(data)
    timing_robustness = make_timing_robustness(data)
    legacy_robustness = make_legacy_robustness_table(data)
    bruegel_clustered = data["bruegel_a2_clustered"].set_index("column")
    bruegel_intervals = [
        rf"\([{row.ci_lower:.3f},\,{row.ci_upper:.3f}]\)"
        for row in bruegel_clustered.loc[["col2", "col3"]].itertuples()
    ]

    tex = r"""
\documentclass[12pt,a4paper]{article}

% ---------------------------------------------------------------------------
% Packages
% ---------------------------------------------------------------------------
\usepackage[top=2.5cm, bottom=2.5cm, left=3cm, right=3cm]{geometry}
\usepackage{setspace}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{threeparttable}
\usepackage{amsmath}
\usepackage{natbib}
\usepackage[hidelinks]{hyperref}
\usepackage{graphicx}
\usepackage{float}
\usepackage{placeins}
\usepackage{caption}
\usepackage[table]{xcolor}
\usepackage{microtype}
\usepackage{siunitx}
\usepackage{footnote}

\setstretch{1.20}
\raggedbottom
\clubpenalty=10000
\widowpenalty=10000
\setlength{\floatsep}{9pt plus 3pt minus 2pt}
\setlength{\textfloatsep}{11pt plus 4pt minus 3pt}
\setlength{\intextsep}{9pt plus 3pt minus 2pt}
\renewcommand{\topfraction}{.90}
\renewcommand{\bottomfraction}{.85}
\renewcommand{\textfraction}{.10}
\renewcommand{\floatpagefraction}{.75}
\setcounter{topnumber}{3}
\setcounter{bottomnumber}{2}
\setcounter{totalnumber}{5}
\captionsetup[table]{font=small,skip=4pt}
\bibliographystyle{apalike}

% ---------------------------------------------------------------------------
\begin{document}

\title{CBAM Spillovers and the Industrial Design of Carbon Pricing Instruments}
\author{M. Ozgur Bozcaga}
\date{December 12, 2026}
\maketitle

\begin{abstract}
\noindent
We examine whether economies more exposed to the European Commission's July 2021 Carbon Border Adjustment Mechanism (CBAM) proposal moved faster toward national carbon pricing. We measure exposure as the average 2014--2018 share of each economy's worldwide merchandise exports that went to the EU27 in products covered by the proposal. Among 187 economies at risk, we observe seven first recorded national development or implementation events on each side of the proposal through 2024, omitting 2021. The estimated change in the annual first-event probability gradient is $-0.29$ percentage points per percentage point of exposure (95\% CI $[-0.97,\ 0.38]$). Excluding Montenegro reverses the sign, leaving the direction of the timing response uncertain. In a separate replication of Bruegel's post-2019 benchmark, excluding EU candidate countries also reverses the sign of the exposure coefficient. Of the 52 instruments that first show industry coverage after 2016, 51 already cover industry in their first active coverage record.

\medskip
\noindent \textbf{JEL codes:} Q54, Q58, F18, H23
\end{abstract}

\newpage

% ============================================================================
% SECTION 1 — INTRODUCTION
% ============================================================================
\section{Introduction}\label{sec:intro}

The European Union's Carbon Border Adjustment Mechanism (CBAM) links the carbon cost of covered imports to the EU emissions trading system. Article~9 allows an authorised declarant to reduce the number of certificates it must surrender to account for an eligible carbon price paid abroad, after taking relevant rebates and compensation into account \citep[Article~9]{CBAM2023}. The Commission's July 2021 proposal included a version of this provision \citep[Article~9]{CBAMProposal2021}. The deduction gives trading partners a potential incentive to introduce or extend domestic carbon pricing where it would reduce the border obligation. We examine whether economies more exposed to the proposal moved sooner toward national carbon pricing, and how industry coverage appears in the records of those instruments.

We measure exposure as the average 2014--2018 share of each economy's worldwide merchandise exports that went to the EU27 in products within the proposal's scope. We map that scope to 248 HS2012 codes and hold exposure fixed throughout the analysis. We follow 187 economies at risk of first recorded national development or implementation from 2016 through 2024, omitting 2021. The post-proposal period includes the start of transitional reporting in October 2023 and ends before the definitive phase began in January 2026 \citep[Articles~32 and 36]{CBAM2023}.\footnote{Certificate sales begin in February 2027, and the first declaration and surrender for 2026 imports are due on 30 September 2027 \citep{CBAMOmnibus2025}. As of 12 December 2026, the agreement to extend coverage to selected downstream goods from 2028 was provisional and awaited formal adoption \citep{CBAMDownstreamDeal2026}.}

With seven recorded first events on each side of the proposal, the estimated change in the annual first-event probability gradient is $-0.29$ percentage points per percentage point of exposure (95\% CI $[-0.97,\ 0.38]$). It becomes $+0.12$ when Montenegro is excluded (Table~\ref{tab:timing_main}). Montenegro recorded its first milestone in 2019 in the context of EU accession \citep[p.~30 of the PDF]{MontenegroBUR3}, while Mozambique, the most exposed economy under this measure, records no event and contributes substantially to identifying variation. The direction of the timing response remains uncertain. The comparison period already includes the early CBAM announcements of 2019, and exposure is correlated with other developments, including accession-related reforms.

The closest benchmark is the post-2019 analysis of \citet{Bahi2026}, which relates exposure averaged over 2014--2024 to whether a country had announced national carbon pricing. Our replication gives similar point estimates for its fixed-effects specifications (Appendix~\ref{app:bruegel_replication}). In the two static specifications for which we compute country-clustered standard errors, both confidence intervals span zero. The exposure coefficient also changes sign when EU candidates are excluded from our replication. The two comparisons use different milestones, exposure measures and outcomes. Both are sensitive to the inclusion of economies closely tied to the EU.

Prior work distinguishes several ways the EU measure might affect its trading partners. \citet{Linsenmeier2023} document geographic patterns in adoption that predate CBAM. \citet{Mehling2025} examine the incentives CBAM creates for policy diffusion. \citet[Figure~2]{Clausing2024} report rising media attention in selected regions, and \citet{Otto2025} maps political responses across trading partners. These studies motivate distinguishing policy attention and alignment from recorded development and implementation.

Exporters can also adjust before their governments change policy. After the July 2021 proposal, more exposed Turkish firms had relatively lower EU-bound exports of covered goods and relatively higher exports of those goods elsewhere \citep[Table~2]{Aytun2026}. Evidence from Thailand shows some reallocation toward uncovered goods sold outside the EU \citep[Table~5]{Tontiwachwutthikul2025}. During transitional reporting, high-emission Indian steel exporters reduced EU-bound quantities and revenues relative to lower-emission firms \citep{Vriz2026}. Equilibrium simulations address a complementary question by tracing leakage and trade effects under alternative border-adjustment designs \citep{BelloraFontagne2022}. Our analysis examines whether differences in product-level trade exposure are associated with earlier national policy milestones and uses the World Bank instrument panel through 2026 to describe industry coverage \citep{WorldBank2025,WorldBank2026}. Of the 52 instruments first recorded as covering industry after 2016, 51 already did so in their first active coverage record.


% ============================================================================
% SECTION 2 — DATA AND MEASUREMENT
% ============================================================================
\section{Data and Measurement}\label{sec:data}

\subsection{Carbon Pricing Instrument Panel}\label{sec:cpi_panel}

Our primary data source is the World Bank \textit{State and Trends of Carbon Pricing} data series \citep{WorldBank2025,WorldBank2026}. We construct a panel of 161 carbon pricing instruments (CPIs) across 11 annual editions from 2016 to 2026. For each instrument-year, we derive indicators for power, industry, road transport, aviation, shipping, buildings, waste, agriculture, and forestry from the coverage workbook. The master list gives the start years for consideration, development, and implementation. Among the """ + str(stats["entrants_with_coverage"]) + r""" entrants with coverage records, the median gap between the master-list entry year defined in Section~\ref{sec:entrant_spec} and the first active coverage record is """ + stats["median_gap"] + r""" years. Japan's national ETS has a 2023 development start and a first coverage record in 2026. The workbook records nominal USD prices at April~1 exchange rates.

Industry coverage grew from """ + str(stats["ind_2016"]) + r""" CPIs in 2016 to """ + str(stats["ind_2026"]) + r""" in 2026---the largest absolute gain of any sector. Of the 52 CPIs whose records first show industry coverage after 2016, 51 already show industry coverage in their first active coverage record.

We use the workbook flags to describe recorded coverage and official dates to discuss formal sectoral expansion. Section~\ref{sec:sectoral_results} illustrates this distinction for China's national ETS.

""" + table1 + r"""

\subsection{CBAM Trade Exposure}\label{sec:exposure}

For the July 2021 analysis, exposure is the average 2014--2018 share of each economy's worldwide merchandise exports that went to EU27 destinations in products covered by the July 2021 proposal. We map Annex~I of the proposal to 248 fully covered HS2012 codes in the BACI bilateral trade data and hold the product scope and destination set fixed \citep{CBAMProposal2021,Gaulier2010}. Section~\ref{sec:robustness} reports sensitivity to the product scope of the original 2023 regulation \citep{CBAM2023}.

Table~\ref{tab:exposure} ranks economies by the historical exposure measure used in the legacy specifications. It uses the project's legacy product list and counts exports to the EU27 and EEA-EFTA economies, plus the UK through 2019. The static measure averages the 2014--2024 annual shares. The separate Bruegel replication follows that study's fixed EU+EFTA destination set and exposure definition \citep{Bahi2026}.

""" + table2 + r"""

\subsection{Control Variables}\label{sec:controls}

We include GDP per capita (constant 2015 USD) and total exports from the World Development Indicators \citep{WDI2025}, and government effectiveness, regulatory quality, rule of law, and control of corruption from the Worldwide Governance Indicators \citep{WGI2025}. We construct a composite WGI index as the simple mean of the four governance indicators. All controls are lagged one year to avoid simultaneity. Coverage spans 273 countries over 2015--2024.


% ============================================================================
% SECTION 3 — EMPIRICAL STRATEGY
% ============================================================================
\section{Empirical Strategy}\label{sec:strategy}

We first examine whether the relationship between pre-policy EU trade exposure and entry into national carbon pricing changed after the Commission's July 2021 CBAM proposal. We then compare our evidence with the post-2019 Bruegel benchmark, describe the timing of recorded milestones, and examine industry coverage and prices among observed instruments.

\subsection{Timing of First National Development or Implementation}\label{sec:timing_spec}

The main comparison uses country-years from 2016 to 2024. An economy enters the risk set in 2016 if it has yet to record a national instrument under development or in force. The outcome is one in the first year in which either milestone occurs, and zero in earlier years at risk. Observation ends at that first event or at the end of 2024. Combining the two milestones allows an instrument to enter implementation without a separately recorded development date. We omit 2021 from the estimation because the master list records calendar years and the legislative proposal came on 14 July \citep{CBAMProposal2021}. Economies that reached either milestone in 2021 leave the risk set before 2022.

\begin{equation}
Y_{ct} = \lambda_t + \beta E_c^{\mathrm{pre}}
  + \delta \bigl(E_c^{\mathrm{pre}} \times \mathbf{1}[t \geq 2022]\bigr)
  + \varepsilon_{ct}.
\label{eq:cbam_timing}
\end{equation}

\noindent We estimate Equation~\ref{eq:cbam_timing} as a linear probability model with calendar-year fixed effects $\lambda_t$. Exposure $E_c^{\mathrm{pre}}$ is the frozen 2014--2018 EU27 export share in percentage points, as defined in Section~\ref{sec:exposure}. We report $100\delta$, the post-proposal change in the annual first-event probability gradient in percentage points per percentage-point increase in exposure. The main specification uses no additional covariates. Calendar-year effects absorb shocks common to all economies. Interpreting the change as a response to CBAM would also require that other developments did not change the gradient with respect to exposure, and that changes in the composition of the risk set do not drive it. Accession-related reforms and disruptions to trade and energy markets may violate these conditions. We interpret the estimate as a change in the observed exposure gradient among economies still at risk \citep{CallawayContinuous2026}. The post-proposal window includes the start of transitional reporting in 2023 and ends before the definitive regime \citep{CBAM2023}.

We report country-clustered confidence intervals, a null-imposed country-level wild bootstrap with 4,999 Webb-weight draws, and leave-one-event-country-out estimates. With few events, these checks assess how sensitive inference is to influential economies \citep{MacKinnonWebb2018}. We report the full sample, the sample excluding Montenegro, and the sample excluding the accession group used in the robustness section. Further checks vary the treatment of 2021 and the exposure window, omit electricity from the exposure measure, and account for broader EU27 trade using the pre-policy share of non-CBAM exports to EU27 destinations. We also assess the 2025 endpoint and add pre-policy income and governance controls as sensitivity checks.

An annual complementary log-log model with the same exposure interaction checks sensitivity to the link function \citep{PrenticeGloeckler1978}. Its year-specific intercepts leave years with no events uninformative about the exposure slope, so those years are omitted from this fit. A country and year fixed-effects linear model uses the same exposure interaction and omits 2021. Its outcome records whether an economy has reached either milestone by each year, and its sample retains the full cohort of initially at-risk economies. The replication files also report year-by-year exposure interactions.

\subsection{Post-2019 Bruegel Comparison and Adoption Benchmarks}\label{sec:benchmark_spec}

We replicate the specifications of \citet{Bahi2026} for the post-2019 period. The replication uses the study's EU+EFTA destination set and the announcement-stage outcome coded from its Table~A1. Our analysis window is 2016--2024. In the appendix, we report the replication with heteroskedasticity-robust standard errors, following the published Table~A2.

The separate country-year benchmarks in Layer~A use the historical exposure measure described in Section~\ref{sec:exposure} and several adoption outcomes. The estimating equation is

\begin{equation}
Y_{c,t} = \alpha_c + \lambda_t + \beta \left( \overline{E}_c \times \mathbf{1}[t > \tau] \right) + \gamma' \mathbf{X}_{c,t-1} + \varepsilon_{c,t}
\label{eq:benchmark}
\end{equation}

\noindent where $Y_{c,t}$ is a binary outcome for country $c$ in year $t$, $\alpha_c$ are country fixed effects, $\lambda_t$ are year fixed effects, $\overline{E}_c$ is the historical static exposure share, and $\mathbf{X}_{c,t-1}$ are lagged controls in the controlled specifications. Post years begin strictly after each milestone $\tau \in \{2019, 2021, 2023\}$. Standard errors are clustered at the country level. The panel covers 196 non-EU/EFTA exporting economies over 2016--2024 before conditioning on controls. Since $\overline{E}_c$ is a proportion, dividing $\hat{\beta}$ by 100 gives the change in the outcome probability per percentage-point increase in exposure.

\subsection{Descriptive Models of Recorded Milestones (Layer B)}\label{sec:pipeline_spec}

The country-year fixed-effects models compare indicators of whether an economy has recorded consideration, development, or implementation using static and annual historical exposure. The Cox models in Appendix~\ref{app:km} use a separate risk set for each milestone. Economies with the corresponding milestone recorded before 2016 are excluded. Remaining economies are followed from 2016 to their first recorded year for that milestone or to the end of 2024.

\begin{equation}
h_c(t) = h_0(t) \exp\left( \beta_1 E_c^{\text{pct}} + \beta_2 \log \text{GDP}_{c} + \beta_3 \text{WGI}_{c} \right)
\label{eq:cox}
\end{equation}

\noindent where $h_c(t)$ is the hazard of the first record of the specified milestone, $E_c^{\text{pct}}$ is average 2014--2024 exposure in percentage points, and GDP per capita and governance use lagged values from the 2018 panel rows. The Cox fits use a ridge penalty of 0.01 and Efron's method for tied event years. The legacy discrete-time complementary log-log specification uses annual exposure, lagged covariates, and duration indicators. Including all duration indicators alongside the intercept makes that design rank deficient. Both models estimate exposure associations across the observation window, with no exposure interaction at the July 2021 proposal.

\subsection{Entrant-Level Sectoral Design (Layer C)}\label{sec:entrant_spec}

We group national and subnational carbon taxes and emissions trading systems by their master-list entry year from 2016 through 2024. Entry is the recorded start of development where available and the instrument start year otherwise. We exclude instruments already recorded as under development or implemented before their assigned entry year. For each entrant we use the first active coverage record at or after that year, drawing on editions through 2026. We report the number with coverage records in each cohort and show how the comparison depends on the missing records. Appendix~\ref{app:panel_coverage} reports the legacy instrument-level regression as a descriptive check.

\subsection{Descriptive Price Comparisons (Layer D)}\label{sec:price_spec}

We relate prices for national instruments in force in 2016--2024 to the historical exposure share. The sample includes instrument-years with a positive reported price and the data required for estimation. The workbook reports headline prices converted to nominal USD at April~1 exchange rates. Article~9 deductions are based on an eligible carbon price for the embedded emissions, taking relevant rebates and compensation into account \citep{CBAMArt9Reg2026}.


% ============================================================================
% SECTION 4 — RESULTS
% ============================================================================
\section{Results}\label{sec:results}

\subsection{Timing Evidence around the July 2021 Proposal}\label{sec:timing_results}

""" + timing_results + r"""

\subsection{Benchmark Results (Layer A)}\label{sec:benchmark_results}

Table~\ref{tab:benchmark} presents the Bruegel-comparable benchmark. With controls, the Post-2019 exposure$\times$post estimate for \texttt{any\_cpi\_active} is """ + stats["active_post2019"] + r""", or """ + stats["active_post2019_per_point"] + r""" per percentage point of exposure. The table reports standard errors for each outcome and milestone.

We replicate the core specifications of \citet{Bahi2026} using their exposure definition and our 2016--2024 panel. Table~\ref{tab:bruegel_replication} reports the comparison. The largest absolute difference from the published fixed-effects estimates (columns 2--6 of their Table~A2) is """ + stats["bruegel_fe_max_difference"] + r""". In the two-group comparison in their Table~A4, the replicated exposure coefficients are larger for the pooled high- and upper-middle-income group. Eight of the 15 economies with the highest historical exposure in Table~\ref{tab:exposure} are EU candidates. Excluding the candidates reverses the sign of the exposure coefficient in our replication of Table~A3 (columns 3, 6, and 9), while the published estimates for those specifications are small and positive. Accession-related reforms therefore remain a competing explanation for the benchmark association.

""" + table3 + r"""

Table~\ref{tab:sectoral} extends the benchmark to industry-specific outcomes. The coefficients are larger than those for \texttt{any\_cpi\_active}, with wide confidence intervals. The recorded-coverage outcome and the outcome that also requires recorded development or implementation yield identical estimates in this sample. Section~\ref{sec:sectoral_results} examines industry coverage directly in the instrument records.

""" + table4 + r"""

\subsection{Timing of Recorded Milestones (Layer B)}\label{sec:pipeline_results}

The legacy event-history models describe the timing of first recorded consideration, development, and implementation over 2016--2024. Each milestone uses a separate risk set, and four economies record development after implementation. Eight of the 12 development events occur in 2024. In the penalized Cox models, excluding Montenegro changes the development hazard ratio """ + stats["cox_development_change"] + r""" and the implementation hazard ratio """ + stats["cox_implementation_change"] + r""" per percentage point of historical export exposure. The models use trade averaged over 2014--2024 and describe differences across the full window. Section~\ref{sec:timing_results} estimates the change around the July 2021 proposal.

Table~\ref{tab:twfe_comparison} reports the corresponding cumulative milestone outcomes under annual and static historical exposure. The development estimates are larger relative to their standard errors with annual exposure. The annual destination set changes in 2020, the first year after the 2019 cutoff, which complicates interpretation of that comparison.

""" + table6 + r"""

\FloatBarrier
\subsection{Sectoral Design Results (Layer C)}\label{sec:sectoral_results}

""" + entrant_coverage + r"""

In the broader 2016--2026 instrument panel, 51 of the 52 instruments whose records first show industry coverage after 2016 already cover industry in their first active coverage record. That record can postdate legal inception. China's national ETS is the only instrument whose records show it adding industry after an earlier active record without industry. The workbook first flags industry in its 2023 edition. China's Ministry of Ecology and Environment publicly released the formal expansion to steel, cement and aluminium smelting on 26 March 2025 and designated 2024 as the first emissions year subject to compliance \citep{ChinaMEE2025,ChinaMEE2026}. The observed coverage histories leave little scope to estimate changes in sectoral design within existing instruments.

\subsection{Price Results (Layer D)}\label{sec:price_results}

""" + price_results + r"""


% ============================================================================
% SECTION 5 — ROBUSTNESS
% ============================================================================
\section{Robustness}\label{sec:robustness}

""" + timing_robustness + r"""


% ============================================================================
% SECTION 6 — CONCLUSION
% ============================================================================
\begin{samepage}
\section{Conclusion}\label{sec:conclusion}

Through 2024, we detect no change after the July 2021 proposal in the relationship between export exposure and first recorded national carbon pricing milestones. The full-sample estimate is negative and becomes positive when Montenegro is excluded. With seven events on each side of the proposal and identifying variation concentrated in a few economies, the data leave the direction and magnitude of any response uncertain. The implementation-only comparison has three post-proposal events. The separate post-2019 replication also depends on country composition, with a sign reversal when EU candidates are excluded. These sensitivities make accession-related reforms an important competing explanation.

The recorded milestones span different stages of policy development. Five of the seven post-proposal first events record development, compared with two of seven before the proposal. In the broader instrument panel, nearly all instruments that first record industry coverage after 2016 already cover industry at their first active coverage observation. This pattern leaves little within-instrument variation for studying sectoral expansion.

Observations from the definitive phase would extend the comparison to the period when financial obligations apply. Assessing how those obligations affect national policy will require consistent dates for legal commitments and operational measures, product-level coverage, and evidence of the effective carbon price paid after rebates and compensation \citep{CBAMArt9Reg2026}. These data would help distinguish a new pricing commitment from changes in the stringency of existing instruments.
\end{samepage}


% ============================================================================
% BIBLIOGRAPHY
% ============================================================================
\clearpage
\begin{singlespace}
\bibliography{references}
\end{singlespace}

% ============================================================================
% APPENDIX
% ============================================================================
\clearpage
\appendix
\setstretch{1.15}

\section*{Appendix}
\section{Full Robustness Table}\label{app:robustness}

Table~\ref{tab:robustness} reports variants of the Layer~A reference specification in Table~\ref{tab:benchmark}. Its coefficient reverses sign when Montenegro or the EU accession group is excluded. Among the five most exposed economies, Montenegro is the only one whose individual omission reverses the sign.

""" + legacy_robustness + r"""

\clearpage
\section{Legacy Event-History Models}\label{app:km}

Table~\ref{tab:cox} compares model-based and robust intervals for the penalized Cox estimates. Figure~\ref{fig:km_all} plots survival by historical exposure tercile for the same milestone-specific risk sets.

""" + cox_appendix + r"""

\begin{figure}[!htbp]
\centering
\includegraphics[width=0.66\textwidth]{figures/km_development.png}\par\smallskip
\begin{minipage}[t]{0.47\textwidth}
\centering
\includegraphics[width=\textwidth]{figures/km_consideration.png}
\end{minipage}
\hfill
\begin{minipage}[t]{0.47\textwidth}
\centering
\includegraphics[width=\textwidth]{figures/km_implementation.png}
\end{minipage}
\caption{Kaplan--Meier curves by historical exposure tercile for development (top), consideration (bottom left), and implementation (bottom right). Survival is the share of economies yet to record a given milestone. The log-rank tests compare the highest and lowest terciles without adjustment.}
\label{fig:km_all}
\end{figure}


\clearpage
\section{Data Notes}\label{app:data_notes}

""" + "\n".join(table_open()) + r"""
\caption{CPIs with Known Data Quality Issues}
\label{tab:data_notes}
\begin{tabular}{>{\raggedright\arraybackslash}p{4.1cm}>{\raggedright\arraybackslash}p{10cm}}
\toprule
CPI & Issue \\
\midrule
Tax\_NG & The registry codes implementation in 2021. The \href{https://carbonpricingdashboard.worldbank.org/compliance-factsheet/Tax_NG}{World Bank dashboard narrative} describes a carbon tax framework still under development. Sectoral coverage is unrecorded through 2026. Section~\ref{sec:robustness} reports the alternative timing check. \\
ETS\_EU\_IS / ETS\_EU\_LI / ETS\_EU\_NO & Sector coverage captured under ETS\_EU; separate coverage records absent \\
2024 cohort & Seven of the eleven entrants lack an active sectoral coverage record through the 2026 edition. \\
\bottomrule
\end{tabular}
\end{table}


\section{Bruegel Replication}\label{app:bruegel_replication}

""" + "\n".join(table_open()) + r"""
\caption{Replication of Bahí et al.\ (2026)}
\label{tab:bruegel_replication}
\begin{tabular}{clccc}
\toprule
Column & Specification & Paper coef. & Repl.\ coef. & Diff \\
\midrule
""" + make_bruegel_a2_rows(data) + r"""
\bottomrule
\end{tabular}
\begin{minipage}{\linewidth}
\vspace{0.3em}
\footnotesize
\textit{Notes:} Replication of Bahí et al.\ (2026) Table~A2 using our 2016--2024 panel and their EU + EFTA exposure definition. Bahí et al.'s panel covers 2014--2025 (163 countries, 1,956 obs without controls) and ours covers 2016--2024 (196 countries, 1,764 obs without controls). Stars on the replication estimates use heteroskedasticity-robust standard errors. $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.1$. With country clustering, the 95\% confidence intervals are """ + bruegel_intervals[0] + r""" for column (2) and """ + bruegel_intervals[1] + r""" for column (3).
\end{minipage}
\end{table}

\clearpage
\section{Descriptive Industry Coverage Regression}\label{app:panel_coverage}

Table~\ref{tab:panel_did} reports the legacy instrument-level estimates with and without Montenegro. The outcome combines changes in whether an instrument has a coverage record with changes in which sectors it covers. All three interaction estimates reverse sign when Montenegro is excluded. Among active coverage records, China's national ETS supplies the only within-instrument change in the industry indicator. Excluding it leaves no within-instrument variation in that outcome.

""" + panel_coverage_appendix + r"""

\clearpage
\section{Descriptive Price Regressions}\label{app:prices}

The regressions in Table~\ref{tab:price_nominal} describe differences in reported prices across instruments and changes in those prices after the selected milestones. The post-2021 exclusion of Ukraine applies to the pooled national sample. The nominal and deflator-adjusted coefficients have the same sign in all six comparisons in Table~\ref{tab:price_real}.

""" + nominal_prices + r"""

""" + deflated_prices + r"""

\end{document}
"""

    return tex


# ---------------------------------------------------------------------------
# Bibliography
# ---------------------------------------------------------------------------

REFERENCES_BIB = r"""@techreport{Bahi2026,
  author  = {Bah\'{i}, Anna and Fuchs, Maximilian and Reverdy, Camille},
  title   = {Carbon pricing beyond borders: assessing climate policy
             spillovers from the {EU} carbon border adjustment mechanism},
  institution = {Bruegel},
  year    = {2026},
  type    = {Working Paper},
  number  = {05/2026},
  doi     = {10.64153/QIJX8741}
}

@article{CallawayS2021,
  author  = {Callaway, Brantly and Sant'Anna, Pedro H. C.},
  title   = {Difference-in-differences with multiple time periods},
  journal = {Journal of Econometrics},
  year    = {2021},
  volume  = {225},
  number  = {2},
  pages   = {200--230},
  doi     = {10.1016/j.jeconom.2020.12.001}
}

@article{CallawayContinuous2026,
  author  = {Callaway, Brantly and Goodman-Bacon, Andrew and Sant'Anna, Pedro H. C.},
  title   = {Difference-in-Differences with a Continuous Treatment},
  journal = {American Economic Review},
  year    = {2026},
  volume  = {116},
  number  = {12},
  pages   = {4437--4483},
  doi     = {10.1257/aer.20240137}
}

@article{MacKinnonWebb2018,
  author  = {MacKinnon, James G. and Webb, Matthew D.},
  title   = {The wild bootstrap for few (treated) clusters},
  journal = {The Econometrics Journal},
  year    = {2018},
  volume  = {21},
  number  = {2},
  pages   = {114--135},
  doi     = {10.1111/ectj.12107}
}

@article{PrenticeGloeckler1978,
  author  = {Prentice, Ross L. and Gloeckler, Lynn A.},
  title   = {Regression analysis of grouped survival data with application to breast cancer data},
  journal = {Biometrics},
  year    = {1978},
  volume  = {34},
  number  = {1},
  pages   = {57--67},
  doi     = {10.2307/2529588}
}

@techreport{Gaulier2010,
  author  = {Gaulier, Guillaume and Zignago, Soledad},
  title   = {{BACI}: International Trade Database at the Product-Level.
             The 1994--2007 Version},
  institution = {CEPII},
  type    = {Working Paper},
  year    = {2010},
  number  = {2010-23}
}

@techreport{WorldBank2025,
  author      = {{World Bank}},
  title       = {State and Trends of Carbon Pricing 2025},
  institution = {World Bank},
  year        = {2025},
  address     = {Washington, DC},
  doi         = {10.1596/978-1-4648-2255-1}
}

@misc{CBAM2023,
  author = {{European Parliament and Council}},
  title  = {Regulation ({EU}) 2023/956 establishing a carbon border
            adjustment mechanism},
  year   = {2023},
  note   = {Official Journal of the European Union, L 130/52}
}

@misc{CBAMProposal2021,
  author = {{European Commission}},
  title  = {Proposal for a regulation of the {European Parliament} and of the {Council}
            establishing a carbon border adjustment mechanism},
  year   = {2021},
  note   = {\href{https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:52021PC0564}{COM(2021) 564 final}, 14 July}
}

@misc{ChinaMEE2025,
  author = {{Ministry of Ecology and Environment of China}},
  title  = {Work plan for expanding the national carbon emissions trading
            market to steel, cement and aluminium smelting},
  year   = {2025},
  note   = {26 March. \url{https://www.mee.gov.cn/xxgk2018/xxgk/xxgk03/202503/t20250326_1104736.html}}
}

@techreport{ChinaMEE2026,
  author      = {{Ministry of Ecology and Environment of China}},
  title       = {2025 Annual Report on Ecological and Environmental Statistics in China},
  institution = {Ministry of Ecology and Environment of China},
  year        = {2026},
  note        = {7 December, \href{https://www.mee.gov.cn/hjzl/sthjzk/sthjtjnb/202612/W020261207651421556375.pdf#page=49}{section 8.1}}
}

@techreport{WDI2025,
  author      = {{World Bank}},
  title       = {World Development Indicators},
  institution = {World Bank},
  year        = {2025},
  note        = {Available at: \url{https://databank.worldbank.org/source/world-development-indicators}}
}

@techreport{WGI2025,
  author      = {Kaufmann, Daniel and Kraay, Aart and Mastruzzi, Massimo},
  title       = {Worldwide Governance Indicators},
  institution = {World Bank},
  year        = {2025},
  note        = {Available at: \url{https://www.worldbank.org/en/publication/worldwide-governance-indicators}}
}

@article{Mehling2025,
  author  = {Mehling, Michael A. and Dolphin, Geoffroy and Ritz, Robert A.},
  title   = {The {European Union}'s {CBAM}: averting emissions leakage
             or promoting the diffusion of carbon pricing?},
  journal = {Journal of Environmental Policy \& Planning},
  year    = {2025},
  volume  = {27},
  number  = {6},
  pages   = {687--705},
  doi     = {10.1080/1523908X.2025.2591794}
}

@article{AicheleFelbermayr2015,
  author  = {Aichele, Rahel and Felbermayr, Gabriel},
  title   = {Kyoto and Carbon Leakage: An Empirical Analysis of the
             Carbon Content of Bilateral Trade},
  journal = {Review of Economics and Statistics},
  year    = {2015},
  volume  = {97},
  number  = {1},
  pages   = {104--115},
  doi     = {10.1162/REST_a_00438}
}

@article{Goulder2013,
  author  = {Goulder, Lawrence H. and Schein, Andrew R.},
  title   = {Carbon taxes versus cap and trade: a critical review},
  journal = {Climate Change Economics},
  year    = {2013},
  volume  = {4},
  number  = {3},
  pages   = {1350010},
  doi     = {10.1142/S2010007813500103}
}

@article{Stavins2019,
  author  = {Stavins, Robert N.},
  title   = {Carbon taxes vs. cap and trade: theory and practice},
  journal = {Harvard Environmental Economics Program Discussion Paper},
  year    = {2019},
  number  = {19-9}
}

@misc{UKCBAM2023,
  author = {{HM Government}},
  title  = {UK Carbon Border Adjustment Mechanism},
  year   = {2023},
  note   = {Policy paper, December 2023}
}

@article{Simmons2006,
  author  = {Simmons, Beth A. and Dobbin, Frank and Garrett, Geoffrey},
  title   = {Introduction: The International Diffusion of Liberalism},
  journal = {International Organization},
  year    = {2006},
  volume  = {60},
  number  = {4},
  pages   = {781--810},
  doi     = {10.1017/S0020818306060267}
}

@techreport{Clausing2024,
  author      = {Clausing, Kimberly and Elkerbout, Milan and Nehrkorn, Katarina
                 and Wolfram, Catherine},
  title       = {How Carbon Border Adjustments Might Drive Global Climate
                 Policy Momentum},
  institution = {Resources for the Future},
  type        = {Report},
  number      = {24-20},
  year        = {2024}
}

@article{Smith2024,
  author  = {Smith, Ida Dokk and Overland, Indra and Szulecki, Kacper},
  title   = {The {EU}'s {CBAM} and Its ``Significant Others'': Three
             Perspectives on the Political Fallout from {Europe}'s
             Unilateral Climate Policy Initiative},
  journal = {Journal of Common Market Studies},
  year    = {2024},
  volume  = {62},
  number  = {2},
  pages   = {603--618},
  doi     = {10.1111/jcms.13512}
}

@article{Otto2025,
  author  = {Otto, Simon},
  title   = {The External Impact of {EU} Climate Policy: Political
             Responses to the {EU}'s Carbon Border Adjustment Mechanism},
  journal = {International Environmental Agreements: Politics, Law and
             Economics},
  year    = {2025},
  volume  = {25},
  number  = {2},
  pages   = {177--194},
  doi     = {10.1007/s10784-025-09667-z}
}

@misc{CBAMOmnibus2025,
  author = {{European Parliament and Council}},
  title  = {Regulation ({EU}) 2025/2083 amending Regulation ({EU}) 2023/956
            as regards simplifying and strengthening the carbon border
            adjustment mechanism},
  year   = {2025},
  note   = {Official Journal of the European Union, L, 17 October.
            \href{https://eur-lex.europa.eu/eli/reg/2025/2083/oj/eng}{Regulation text}}
}

@misc{CBAMDownstreamDeal2026,
  author = {{Council of the European Union}},
  title  = {Carbon border adjustment mechanism: {Council} and {Parliament}
            strike deal on stronger rules},
  year   = {2026},
  note   = {1 December. \href{https://www.consilium.europa.eu/en/press/press-releases/2026/12/01/carbon-border-adjustment-mechanism-council-and-parliament-strike-deal-on-stronger-rules/}{Council press release}}
}

@misc{CBAMArt9Reg2026,
  author = {{European Commission}},
  title  = {Commission Implementing Regulation ({EU}) 2026/2498 on the
            treatment of carbon prices paid in third countries under the
            carbon border adjustment mechanism},
  year   = {2026},
  note   = {Official Journal of the European Union, L, 16 November.
            \href{https://eur-lex.europa.eu/eli/reg_impl/2026/2498/oj/eng}{Regulation text}}
}

@techreport{MontenegroBUR3,
  author      = {{Government of Montenegro}},
  title       = {Third Biennial Update Report of {Montenegro} to the
                 {United Nations Framework Convention on Climate Change}},
  institution = {Government of Montenegro},
  year        = {2022},
  note        = {\href{https://unfccc.int/documents/453020}{Report submitted to the UNFCCC}}
}

@article{Linsenmeier2023,
  author  = {Linsenmeier, Manuel and Mohommad, Adil and Schwerhoff, Gregor},
  title   = {Global benefits of the international diffusion of carbon pricing policies},
  journal = {Nature Climate Change},
  year    = {2023},
  volume  = {13},
  pages   = {679--684},
  doi     = {10.1038/s41558-023-01710-8},
  note    = {\href{https://eprints.lse.ac.uk/118695/1/manuscript_002_.pdf}{Author's accepted manuscript}}
}

@techreport{Aytun2026,
  author      = {Aytun, U\u{g}ur and Berg, Gunhild and Cilasun, Seyit M\"{u}min and Ozen, Etkin},
  title       = {Even the Announcement Matters? {The} Effect of the Carbon
                 Border Adjustment Mechanism on Exporter Behavior},
  institution = {World Bank},
  year        = {2026},
  type        = {Policy Research Working Paper},
  number      = {11366},
  doi         = {10.1596/1813-9450-11366},
  note        = {\href{https://documents1.worldbank.org/curated/en/099409204282641680/pdf/IDU-06686735-ad76-48dc-814b-4cedf14c24b0.pdf}{Full text}}
}

@techreport{Tontiwachwutthikul2025,
  author      = {Tontiwachwutthikul, Talatchanant and Thampanishvong, Kannika and
                 Saengchote, Kanis and Samphantharak, Krislert and Chandrasakha, Jirayu},
  title       = {The Impact of the {EU CBAM} on {Thai} Exporting Firms:
                 Analysis of Firm-level Data},
  institution = {Puey Ungphakorn Institute for Economic Research},
  year        = {2025},
  type        = {Discussion Paper},
  number      = {243},
  note        = {\href{https://www.pier.or.th/en/dp/243/}{Full text and publication details}}
}

@article{Vriz2026,
  author  = {Vriz, Gian Luca and Cojoianu, Theodor and Fischer, Carolyn and Taschini, Luca},
  title   = {Early signs that the {EU} carbon border adjustment mechanism
             is reshaping {EU}--{India} steel trade},
  journal = {Nature Climate Change},
  year    = {2026},
  volume  = {16},
  pages   = {737--741},
  doi     = {10.1038/s41558-026-02607-y},
  note    = {\href{https://www.pure.ed.ac.uk/ws/portalfiles/portal/664982576/VrizEtalNCC2026EarlySigns.pdf}{Full text}}
}

@techreport{BelloraFontagne2022,
  author      = {Bellora, Cecilia and Fontagn\'{e}, Lionel},
  title       = {{EU} in Search of a {WTO}-Compatible Carbon Border Adjustment Mechanism},
  institution = {CEPII},
  year        = {2022},
  type        = {Working Paper},
  number      = {2022-01},
  note        = {\href{https://www.cepii.fr/PDF_PUB/wp/2022/wp2022-01.pdf}{Full text}}
}

@techreport{WorldBank2026,
  author      = {{World Bank}},
  title       = {State and Trends of Carbon Pricing 2026},
  institution = {World Bank},
  year        = {2026},
  address     = {Washington, DC},
  doi         = {10.1596/978-1-4648-2348-0}
}
"""

# ---------------------------------------------------------------------------
# Compile script
# ---------------------------------------------------------------------------

COMPILE_SH = r"""#!/bin/bash
# Compile the CBAM spillovers paper
# Run from project root: bash paper/compile.sh
set -euo pipefail

cd -- "$(dirname -- "$0")"
latexmk -pdf -interaction=nonstopmode -halt-on-error cbam_spillovers.tex
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print("Generating CBAM Spillovers Paper")
    print("=" * 60)

    print("\n1. Loading data...")
    data = load_data()
    print(f"   Loaded {len(data)} data sources")

    print("\n2. Copying figures...")
    copy_figures()

    print("\n3. Generating LaTeX...")
    tex = generate_tex(data)
    tex_path = os.path.join(PAPER, "cbam_spillovers.tex")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write(tex)
    print(f"   Wrote {tex_path} ({len(tex):,} chars)")

    print("\n4. Writing bibliography...")
    bib_path = os.path.join(PAPER, "references.bib")
    with open(bib_path, "w", encoding="utf-8") as f:
        f.write(REFERENCES_BIB)
    print(f"   Wrote {bib_path}")

    print("\n5. Writing compile script...")
    sh_path = os.path.join(PAPER, "compile.sh")
    with open(sh_path, "w", encoding="utf-8") as f:
        f.write(COMPILE_SH)
    os.chmod(sh_path, 0o755)
    print(f"   Wrote {sh_path}")

    print("\n" + "=" * 60)
    print("DONE. To compile:")
    print("  bash paper/compile.sh")
    print("=" * 60)


if __name__ == "__main__":
    main()
