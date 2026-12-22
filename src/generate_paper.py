#!/usr/bin/env python3
"""Generate the manuscript and bibliography from the replication tables."""

import re
import shutil
from pathlib import Path

import pandas as pd

from project_inputs import PROJECT_ROOT


DATA = PROJECT_ROOT / "data/output"
PAPER = PROJECT_ROOT / "paper"


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


def table(title, key, layout, header, rows, note, size="small"):
    body = "\n".join(" & ".join(row) + r" \\" for row in rows)
    return rf"""\begin{{table}}[!htbp]
\centering\setstretch{{1.04}}\{size}\setlength{{\tabcolsep}}{{4pt}}
\caption{{{title}}}\label{{tab:{key}}}
\begin{{tabular}}{{{layout}}}
\toprule
{header} \\
\midrule
{body}
\bottomrule
\end{{tabular}}
\par\smallskip
\begin{{minipage}}{{.96\linewidth}}\footnotesize {note}\end{{minipage}}
\end{{table}}"""


def interval(lo, hi, digits=2):
    return rf"$[{lo:.{digits}f},\ {hi:.{digits}f}]$"


def timing_table(main, stages):
    rows = []
    for label, r in [
        ("Combined registry", main.loc["all"]),
        (r"\quad Without Montenegro", main.loc["without_montenegro"]),
        (r"\quad Without accession group", main.loc["without_candidates"]),
    ]:
        rows.append([label, str(int(r.countries)), str(int(r.risk_rows)),
                     f"{r.pre_events:.0f}/{r.post_events:.0f}", f"${r.coef_pp:+.3f}$",
                     interval(r.lo_pp, r.hi_pp, 3), f"{r.p_wild_webb:.3f}"])
    for key, label in [("consideration", "Consideration"), ("recorded_development", "Development"),
                       ("implementation", "Implementation"), ("authority", "Legal authority"),
                       ("application", "First application")]:
        r = stages.loc[key, "all"]
        rows.append([label, str(int(r.countries)), str(int(r.risk_rows)),
                     f"{r.pre_events:.0f}/{r.post_events:.0f}", f"${100*r.coef:+.3f}$",
                     interval(100*r.lo, 100*r.hi, 3), f"{r.p_wild_webb:.3f}"])
    return table("Changes in the annual probability of a first national milestone", "timing",
                 "lrrrrcr", r"Outcome & Economies & Years & Events & Change & Clustered 95\% CI & Webb $p$",
                 rows, r"Years count economy-years at risk. Events are counts before and after 2021. "
                 r"Changes are percentage points of annual probability per percentage point of exposure. "
                 r"Each row uses a separate risk set. The first six rows use registry fields. "
                 r"The last two use the dates in Table~\ref{tab:audit}.", "footnotesize")


def audit_table(audit):
    def date(s):
        return str(s)[:4] if pd.notna(s) else "--"

    rows = []
    for r in audit.itertuples():
        label = "Dev." if r.registry_trigger == "development" else "Impl."
        rows.append([r.economy, f"{r.eu27_pre:.2f}", f"{r.registry_activation_year} {label}",
                     date(r.authority_date), date(r.application_date)])
    return table("From registry entries to national legal milestones", "audit", "lrrrr",
                 r"Economy & Exposure (\%) & First record & Authority & Application", rows,
                 r"Dev. and Impl. identify the field triggering entry. A dash means no qualifying "
                 r"date documented through 2024. The audit includes dates outside the estimation window. "
                 r"The replication file \texttt{stage\_audit.csv} gives each legal instrument, "
                 r"date at source precision, pinpoint reference and URL.")


def bruegel_table(a3):
    rows = []
    steps = [
        ("original", "Original list, levels"),
        ("products", "Enacted list, levels"),
        ("positive", "Positive only, levels"),
        ("log", "Natural log"),
        ("years", "Omit candidate-years"),
        ("all", "Keep all years"),
    ]
    for period, label in [("avg", "Static"), ("annual", "Annual"), ("lag1", "Lagged")]:
        for step, name in steps:
            r = a3.loc[step, period]
            rows.append([label if step == "original" else "", name, str(int(r.n_obs)),
                         f"${r.coefficient:+.4f}$", interval(r.lo_robust, r.hi_robust, 4),
                         interval(r.lo_clustered, r.hi_clustered, 4)])
    return table("Reconstructing Bruegel Table A3, columns 3, 6 and 9", "steps", "llrrcc",
                 r"Exposure & Change & $N$ & Estimate & Robust 95\% CI & Clustered 95\% CI", rows,
                 r"Changes accumulate within each block. Rows 1 to 4 exclude all years of nine candidates. "
                 r"Row 5 excludes years from formal candidacy onward. Row 6 restores those years. "
                 r"All rows include the same controls and fixed effects. Estimates are probability units "
                 r"per exposure point in levels or per log unit. The last column clusters by economy.",
                 "footnotesize")


def checks_table(checks):
    rows = []
    for key, label in [("linear", "Linear"), ("log1p", r"$\ln(1+E)$"),
                       ("top_quarter", "Top quarter"), ("placebo", "2018 placebo")]:
        row = [label]
        for sample in ("all", "without_montenegro"):
            r = checks.loc[sample, key]
            row.extend([f"${r.coef*100:+.3f}$", interval(100*r.lo, 100*r.hi, 3)])
        rows.append(row)
    return table("Exposure form and a pre-proposal placebo", "checks", "lrcrc",
                 r"Measure & Full & Clustered 95\% CI & No Montenegro & Clustered 95\% CI", rows,
                 r"Annual probability in percentage points per unit of the stated measure. "
                 r"The binary estimate compares the top quarter with the rest. The placebo uses linear "
                 r"exposure and compares 2019--2020 with 2016--2017, omitting 2018.", "footnotesize")


def historical_table():
    annual = read("layer_b/annual_slopes").query("outcome == 'ever_developing'")
    rows = []
    for r in annual.itertuples():
        rows.append([r.post[-4:], r.perimeter, str(r.n), f"${r.pre:+.3f}$", f"${r.change:+.3f}$",
                     interval(r.lo, r.hi, 3)])
    return table("Annual exposure and the stock of recorded development", "historical", "rlrrrc",
                 r"Cutoff & Destinations & $N$ & Pre slope & Change & Clustered 95\% CI", rows,
                 r"The historical perimeter includes the EU27 and EEA-EFTA, plus the UK through 2019. "
                 r"EU+EFTA includes Switzerland and excludes the UK throughout. Both use the inclusive "
                 r"2023 list. Exposure is a fraction, so the coefficients also give percentage points "
                 r"of probability per percentage point of exposure.")


def coverage_text():
    panel = read("cpi_panel")
    first = panel.loc[panel.coverage_active.eq(1)].sort_values("year").drop_duplicates("cpi_id")

    def share(new, national=False):
        ids = first.loc[first.year.gt(2016).eq(new)]
        if national:
            ids = ids.loc[ids.scope.eq("National")]
        return f"{ids.covers_industry.eq(1).sum()} of {len(ids)}"

    entrants = read("layer_c/entrant_sample")

    def bounds(start, end):
        x = entrants.loc[entrants.entry_year.between(start, end), "industry_at_entry"]
        low = 100*x.eq(1).mean()
        high = 100*(x.eq(1) | x.isna()).mean()
        return rf"{low:.0f}--{high:.0f}\%"

    return rf"""Of the instruments with a first active coverage record after 2016, {share(True)} include industry in that record. Among those already active in 2016, {share(False)} include industry. The national comparisons are {share(True, True)} and {share(False, True)}, respectively. Both denominators include instruments that never cover industry.

A separate comparison groups instruments by registry development year or, if missing, start year. It uses the first active coverage record at or after that date. Assigning all missing records first to exclusion and then to inclusion gives bounds of {bounds(2016, 2020)} for 2016--2020 entrants and {bounds(2022, 2024)} for 2022--2024 entrants. These bounds leave the direction of any change open."""


def table_open(column_padding=4):
    """Keep table spacing compact without changing the surrounding text."""
    return [
        r"\begin{table}[!htbp]",
        r"\centering",
        rf"\setstretch{{1.03}}\small\setlength{{\tabcolsep}}{{{column_padding}pt}}",
    ]


def make_cox_appendix_table(data):
    """Report both variance estimates for the same penalized Cox fits."""
    fits = data["b_cox"].loc[lambda rows: rows["Penalizer"].eq(0.01)]
    fits = fits.set_index(["Transition", "Robust"])
    lines = table_open()
    lines.extend([
        r"\begin{threeparttable}",
        r"\caption{Cox models by recorded milestone}\label{tab:cox}",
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
        r"\item Hazard ratios per percentage point of historical exposure. "
        r"Each model uses a separate risk set, a ridge penalty of 0.01, and GDP per capita "
        r"and governance controls. The two intervals use the same coefficient estimates. "
        r"Event counts are small and many events share the same recorded year.",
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
        r"Table~\ref{tab:timing}.",
        r"\end{tablenotes}",
        r"\end{threeparttable}",
        r"\end{table}",
    ])

    return "\n".join(lines)


def generate_tex():
    main = read("timing/table_main").set_index("sample")
    stages = read("timing/table_stages").set_index(["endpoint", "sample"]).sort_index()
    audit = read("timing/stage_audit")
    checks = read("timing/design_checks").set_index(["sample", "form"]).sort_index()
    shares = read("timing/cluster_shares").query("sample == 'all'").set_index("iso3")
    cells = read("timing/risk_cells").query("sample == 'all' and post and at_least_one").iloc[0]
    a3 = read("bruegel_replication/table_a3_steps").set_index(["step", "period"]).sort_index()
    a2 = read("bruegel_replication/table_a2_country_clustered").set_index("column").loc["col3"]
    anchors = read("bruegel_replication/bruegel_exposure_avg").set_index("iso3").bruegel_exposure_avg
    rank = read("timing/exposure_rank_changes").set_index("iso3").proposal_exposure_pp
    stock = read("timing/cumulative").query(
        "endpoint == 'activation' and sample == 'all' and measure == 'eu27_pre' "
        "and timing == 'omit_2021' and adjustment == 'none' and term == 'exposure_post'"
    ).iloc[0]
    extra = {"timing_" + name: read("timing/" + file) for name, file in [
        ("main", "table_main"), ("hazards", "annual_hazards"), ("sensitivities", "table_sensitivities"),
        ("horizon", "horizon_checks")]}
    cox = read("layer_b/cox_robustness_comparison")
    cox_drop = read("layer_b/cox_montenegro_sensitivity").query(
        "milestone == 'development' and sample == 'without_montenegro'").iloc[0]
    law_drop = stages.loc["authority", "without_montenegro"]
    linear = checks.loc["all", "linear"]
    full = main.loc["all"]
    omitted = main.loc["without_montenegro"]
    if not (a3.loc[["original", "products", "positive", "log", "years", "all"]].p_clustered > .05).all():
        raise ValueError("Review clustered inference in the A3 discussion.")
    if not (a3.loc["old_common"].coefficient.lt(0).all() and a3.loc["new_common"].coefficient.gt(0).all()):
        raise ValueError("Review the common-sample comparison.")
    if (full.pre_events, full.post_events, len(audit)) != (7, 7, 17):
        raise ValueError("Review the event narrative.")
    values = {
        "main": f"${full.coef_pp:+.2f}$", "ci": interval(full.lo_pp, full.hi_pp),
        "excluded": f"${omitted.coef_pp:+.2f}$", "n": int(full.countries),
        "before": f"${linear.pre_slope*100:+.3f}$", "after": f"${linear.post_slope*100:+.3f}$",
        "webb": f"{full.p_wild_webb:.3f}", "stock": f"${100*stock.coef:+.2f}$",
        "mde": f"{linear.mde80*100:.2f}", "mde_drop": f"{checks.loc['without_montenegro','linear'].mde80*100:.2f}",
        "cut": f"{checks.loc['all','top_quarter'].threshold:.3f}",
        "risk": cells.risk_years, "events": cells.events,
        "score": f"{100*shares.loc['MNE','score_share']:.0f}",
        "variation": f"{100*shares.loc['MOZ','variation_share']:.0f}",
        "effective": f"{1/(shares.variation_share**2).sum():.1f}",
        "moz": f"{rank.MOZ:.2f}", "mne": f"{rank.MNE:.2f}",
        "anchors": ", ".join(rf"{100*anchors[iso]:.2f}\%" for iso in ("MNE", "MOZ", "BIH")),
        "a2": f"{a2.coefficient:.4f}", "a2ci": interval(a2.ci_lower, a2.ci_upper, 4),
        "all_level": f"${a3.loc['all_level','avg'].coefficient:+.4f}$",
        "ex_level": f"${a3.loc['products','avg'].coefficient:+.4f}$",
        "law_drop": f"${law_drop.coef*100:+.3f}$",
        "law_t": f"{law_drop.p:.3f}", "law_webb": f"{law_drop.p_wild_webb:.3f}",
        "timing": timing_table(main, stages), "audit": audit_table(audit), "steps": bruegel_table(a3),
        "checks": checks_table(checks), "coverage": coverage_text(), "annual": historical_table(),
        "extra": make_timing_robustness(extra), "cox": make_cox_appendix_table({"b_cox": cox}),
        "cox_drop": f"{cox_drop.hazard_ratio:.3f}",
    }
    return re.sub(r"@@(\w+)@@", lambda m: str(values[m[1]]), MANUSCRIPT)


MANUSCRIPT = r"""\documentclass[12pt,a4paper]{article}

% ---------------------------------------------------------------------------
% Packages
% ---------------------------------------------------------------------------
\usepackage[top=2.5cm, bottom=2.5cm, left=3cm, right=3cm]{geometry}
\usepackage{setspace}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{threeparttable}
\usepackage{amsmath}
\usepackage[round,comma]{natbib}
\usepackage[hidelinks]{hyperref}
\usepackage{graphicx}
\usepackage{float}
\usepackage{placeins}
\usepackage{caption}
\usepackage[table]{xcolor}
\usepackage{microtype}
\usepackage{xurl}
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
\date{December 22, 2026}
\maketitle

\begin{abstract}
\noindent
Can early cross-country data tell us whether the European Union's Carbon Border Adjustment Mechanism (CBAM) hastened carbon pricing abroad? I reconstruct a published comparison and audit the dates used to measure policy adoption. Only seven economies first recorded development or implementation of a national instrument before the July 2021 proposal and seven after it in the 2016--2024 comparison, which omits 2021. Per percentage point of pre-policy exposure, the estimated change in annual event probability is @@main@@ percentage points (country-clustered 95\% interval @@ci@@). It is @@excluded@@ without Montenegro. The small number of events and concentration of exposure leave even the direction uncertain. In the post-2019 reconstruction, results depend on which products count, how exposure enters the model and whether EU candidates enter the sample. With the enacted product list, the reconstructed log estimates are positive and their country-clustered intervals include zero. Distinguishing legal authority from implementation leaves only two new authorizations and three applications after 2021.
\end{abstract}

\smallskip
\noindent\textbf{Acknowledgements.} [To be completed by the author.]

\noindent The views expressed here are the author's own.

\noindent\textbf{Data availability.} Carbon pricing data come from the public \href{https://carbonpricingdashboard.worldbank.org/}{World Bank Carbon Pricing Dashboard}. Trade data come from CEPII's BACI database. The replication package includes prepared inputs, code and the event audit.

\newpage
\section{Introduction}

Consider a steel producer selling to the European Union. If the producer pays an eligible carbon price at home, the importer can claim a reduction in the CBAM certificates due on those emissions, taking rebates and compensation into account \citep[Article~9]{CBAM2023}. The exporting government may therefore have an incentive to collect revenue at home. If it extends the price to plants serving domestic markets, the policy can reach emissions well beyond the goods that cross the border. Did governments with more at stake move sooner?

The distinction between preventing leakage and encouraging other governments to price carbon matters for the global reach of the policy \citep{Mehling2025}. \citet{ClausingWolfram2023} compare the incentives under border adjustments, climate clubs and subsidy competition. In the coalition model of \citet{Beaufils2026}, additional countries adopt carbon pricing and the emissions savings from cooperation exceed the direct reduction in leakage. The timing of legislation is an empirical question even when the gains from cooperation are large.

A firm can redirect sales while a government is still drafting legislation. Evidence from Turkish and Thai exporters points to changes in destinations and product mix after the proposal \citep{Aytun2026,Tontiwachwutthikul2025}. To collect a carbon tax or operate a trading system, a government must resolve who pays, establish a way to measure emissions and secure political support. The July 2021 proposal already contemplated credit for carbon prices paid abroad \citep{CBAMProposal2021}. An early response might appear in consideration of a proposal years before the first payment.

I examine two ways to look for that response. \citet{Bahi2026} ask whether countries more exposed to CBAM were more likely to have announced a policy after 2019. I reconstruct their comparison and document how product definitions, logarithms and EU candidacy affect the answer. I then ask when each economy first reached a milestone, using trade measured before 2019. The difference matters because a policy adopted in 2019 counts as an existing policy in every later year but can supply only one first event.

The evidence through 2024 is too thin to establish acceleration or rule out a material response. Sections 2 and 3 describe the event audit and the timing test. Section 4 reports the results alongside the reconstruction and examines what an industry flag measures. Section 5 assesses precision and sensitivity. Section 6 sets out a follow-up for 2026--2028.

\section{What exposure and policy dates measure}

\subsection{Exposure before the proposal}

For each exporter I divide exports of covered products to the EU27 by merchandise exports to the world in each year from 2014 to 2018. The exposure measure $E_i$ is the arithmetic mean of those five shares in percentage points. Both destinations and products are fixed. The years precede the July 2019 Political Guidelines and the December European Green Deal communication. I use BACI HS2012, vintage V202601 \citep{Gaulier2010}. The proposal's Annex I maps to 248 fully covered six-digit codes. The replication files trace each product through the EU tariff nomenclature and UN correlations.

Mozambique ranks first at @@moz@@\% and Montenegro second at @@mne@@\%. The measure gives equal weight to a dollar of exports from a low-emissions plant and a dollar from a high-emissions plant. Actual exposure to border costs also depends on emissions intensity, free allocation and eligible prices paid. The emissions and cost measures of \citet{SchulzAntipa2026} address that distinction. A high export share alone need not imply a large fiscal incentive.

\subsection{Which date counts?}

I use the World Bank Carbon Pricing Dashboard registry for timing and annual coverage records through the 2026 edition for sector descriptions \citep{WorldBank2026}. The timing sample covers national taxes and trading systems with a defined instrument type and excludes extensions of the EU system to EEA countries. For each economy the combined endpoint is the earlier of first recorded development and implementation. Of the seven events before 2021, five are implementations. After 2021 five of seven are development records, all dated 2024.

@@audit@@

I checked all 17 first entries from 2016 through 2024 against the sources listed in the audit. Legal authority is the first adopted law or national rule authorizing a specific pricing instrument. I use the year of that act, including the enabling laws in India and Viet Nam. A budget speech in Malaysia and a direction to design a tax in Nigeria fall short of that rule. Chile's 2014 law precedes the risk window. Andorra approved its law six days before the Commission proposal, while Uruguay legislated in November of the same year. Both leave the risk set during the omitted year.

Application starts with the first positive tax schedule, taxable emissions year or launch of mandatory trading. For Montenegro, the effective decree and registry start in 2020 proxy for application. The date of first payment remains uncertain. Indonesia's 2021 law authorized a tax, while the first system to operate was a power trading scheme in 2023. Nigeria's registry implementation lacks corroboration and I retain Nigeria at risk in the documentary series.

These two series correct dates among the reviewed entries. They can miss an earlier law in an economy with only a consideration record, a later entry or no registry entry. I keep the original combined measure as the reference for replication and show both documentary series alongside it. The separate registry fields also have distinct histories. In Canada and Colombia development appears after implementation, sometimes for a different instrument.

\section{A first-event comparison around July 2021}

Let $T_i$ be an economy's first year at the specified milestone. I estimate the annual probability of reaching it conditional on remaining at risk,
\begin{equation}
  \Pr(T_i=t\mid T_i\geq t,E_i)
  = \lambda_t + \beta E_i + \delta E_i\,\mathbf{1}\{t>2021\}.
\end{equation}
The year effects $\lambda_t$ allow common changes in the event rate. The pre-proposal slope is $\beta$ and the change is $\delta$. I report $100\delta$ in percentage points of annual probability. All economies face the same proposal date. Interpreting the slope change causally would require that, absent the proposal, the gradient among survivors would have remained stable. Selection across exposure levels complicates causal comparisons even under parallel trends \citep{CallawayContinuous2026}.

Of 196 exporters outside the EU27 and EFTA, nine had already reached the combined milestone before 2016. An economy contributes its event year and exits. I then omit 2021 because annual records cannot distinguish events around 14 July. Thus China, Indonesia and Nigeria leave the combined sample before 2022. Missing registry histories count as no recorded event. The trade universe includes territories and a residual category, so the @@n@@ remaining exporters do not all have equal scope to make national policy.

Each registry stage uses its own first date and risk set. Both documentary series start from the combined cohort and apply their own eligibility and exit dates. I stop in 2024 to match the audited window. A separate registry check adds 2025. The main contrast covers the start of transitional reporting in October 2023 and ends before the definitive phase in January 2026 \citep[Articles~32 and 36]{CBAM2023}.

The comparison years already include the 2019 policy debate. Accession reforms can affect the same economies as CBAM. The war in Ukraine also changed trading conditions unevenly. Year effects absorb common shocks but cannot separate these channels. As a sensitivity check I remove Albania, Bosnia and Herzegovina, Georgia, Kosovo, Moldova, Montenegro, North Macedonia, Serbia, T\"urkiye and Ukraine where present. This broad group includes economies granted candidacy after 2021. Removing them also removes some of the most exposed exporters.

\section{Results}

\subsection{What the timing test can tell us}

@@timing@@

The combined probability slope falls from @@before@@ to @@after@@ percentage points per point of exposure. The change of @@main@@ has a nominal 95\% interval of @@ci@@. Excluding Montenegro gives @@excluded@@. Its December 2019 climate law preceded the proposal and its implementing decree formed part of EU accession work \citep{MontenegroBUR3}. With only two post-proposal authorizations, India and Brazil, the audit provides little independent information on the direction of change.

The choice of inference matters even within one sample. Without Montenegro the authority estimate is @@law_drop@@. The clustered test gives $p=@@law_t@@$ and the wild bootstrap gives $p=@@law_webb@@$. With only two later events I would put little weight on crossing a conventional significance threshold in this subsample.

The way an event enters the outcome also matters. In a fixed cohort, replacing the annual event with an indicator that stays on after entry and adding economy fixed effects gives @@stock@@. Montenegro contributes zeros in 2016--2018 and ones in every year after 2021. Its 2019 law therefore raises the post-period average relative to the pre-period average. In the first-event model that same law raises the pre-period slope and Montenegro then exits. The two estimates answer different questions.

\subsection{Reconstructing Bruegel's post-2019 comparison}

I reconstruct Tables A2 and A3 of \citet{Bahi2026} on 2016--2024 data. Their panel runs from 2014 through 2025 and covers 163 economies. I use the earliest year in their Table A1 for each economy and keep the announcement indicator on thereafter. The exposure numerator uses EU27 and EFTA destinations throughout. I express the share in percentage points before taking logs. Static exposure averages 2014--2024 shares, so it includes trade after the announcement. Annual and lagged fits include the corresponding exposure main effect. The post indicator starts in 2020.

The original reconstruction used 271 codes. Seventeen were absent from the BACI dictionary and 44 fully covered codes were missing. The enacted 2023 concordance includes 274 fully covered codes and ten partly covered ones. Counting all ten gives shares of @@anchors@@ for Montenegro, Mozambique and Bosnia and Herzegovina, respectively. These agree with the published rounded values. Three matches cannot establish identical product choices or samples.

In A2 column 3 the published static interaction is 0.015. I obtain @@a2@@ with a country-clustered interval of @@a2ci@@. Table~\ref{tab:steps} then holds the announcement series, country and year effects and controls fixed. Controls are lagged log income per capita, log exports and four governance indicators covering corruption, government effectiveness, regulatory quality and rule of law \citep{WDI2025,WGI2025}.

@@steps@@

Published A3 columns 3, 6 and 9 use log exposure and report $+0.005$, $+0.007$ and $+0.005$. With the enacted list I also obtain positive estimates whether I exclude candidates throughout or only from the year they gain status. In levels the static estimate moves from @@all_level@@ with all economies to @@ex_level@@ without candidates. Restricting the log comparison to observations with positive trade under both lists gives negative estimates with the original products and positive estimates with the enacted products. Product coverage and functional form both matter.

The nine candidates are the group in Section 3 apart from Kosovo. For Bosnia and Herzegovina, Moldova and Ukraine I remove years from 2022, and for Georgia from 2023. The other five were candidates before the panel starts. I cannot verify the authors' exact zero or exclusion rule. The files also compare logs of one plus the historical percentage share with and without zeros. None of the country-clustered intervals in Table~\ref{tab:steps} excludes zero. This inference applies to the reconstructed panel.

\subsection{Can an industry flag identify a change in design?}

@@coverage@@

A broad industry flag can include fuel use while leaving the treatment of process emissions unresolved. China first shows industry in 2023 in the coverage panel. The formal extension to steel, cement and aluminium smelting was announced in March 2025 for a first emissions year of 2024 \citep{ChinaMEE2025}. The harmonized sector histories in \citet{DolphinXiahou2022} offer a way to compare coverage. Testing the Article~9 incentive also requires product-level emissions, allocations and evidence of actual payment.

\section{Precision and sensitivity}

The high-exposure group, defined here as at least one percentage point, contributes @@events@@ event in @@risk@@ risk-years after 2021. At the observed rate, doubling the hazard would mean about two expected events over the same risk-years. A rough minimum detectable slope change for 80\% power at a two-sided 5\% level is $(1.96+0.84)$ times the estimated clustered standard error. That gives @@mde@@ percentage points per exposure point in the full sample and @@mde_drop@@ without Montenegro. This normal approximation holds the observed standard error fixed. It illustrates scale and cannot guarantee power in a sample this sparse.

Montenegro accounts for @@score@@\% of the sum of squared country scores for the interaction. Mozambique records no event but supplies @@variation@@\% of the interaction's variation after removing year effects and exposure. The inverse sum of squared country shares of that variation is only @@effective@@. This concentration makes nominal interval coverage doubtful. A country-level wild bootstrap imposing the null with 4,999 Webb draws gives $p=@@webb@@$ for the combined estimate. Even a wild bootstrap can be unreliable when very few clusters drive the result \citep{MacKinnonWebb2018}.

@@checks@@

Taking logs after adding one reduces the influence of the largest shares. The indicator uses a fixed 75th percentile of @@cut@@ points across all exporters. Both estimates are positive with Montenegro included. Their units differ from the linear estimate. A fictitious proposal in 2018 places Montenegro's law in the later period. The contrast changes sharply when Montenegro leaves the sample. With so few events and actual policy discussion starting in 2019, this exercise cannot establish a stable pre-trend.

@@extra@@

\FloatBarrier
\section{Conclusion}

A positive association between exposure and the stock of announced policies can coexist with little information about when a government first acts. The reconstructed post-2019 estimates depend on product scope, functional form and candidate inclusion. Allowing outcomes within countries to be correlated leaves wide intervals. The proposal comparison has too few events to distinguish a meaningful acceleration from no response. The coverage data also leave open whether governments redesigned instruments to price emissions from the products facing CBAM.

For a follow-up I would freeze the same proposal exposure and track all eligible economies through 2028. Before inspecting outcomes I would specify separate dates for legal authority, first application and first verified payment, search official sources even where the registry is blank and archive the evidence. I would compare the 2026--2028 gradients with 2022--2025, rebuilding the risk set through 2025 for each stage. I would report linear and log specifications, country influence and accession sensitivity together. A separate sector comparison would record covered processes, free allocation and rebates to test whether the price paid could reduce a border obligation.

\clearpage
\bibliography{references}

\clearpage
\appendix
\section{Annual trade and recorded development}

I estimate the probability that a country has ever recorded development with country and year effects, lagged log GDP per capita, lagged log exports and a lagged governance index. For each cutoff, the annual trade share enters both on its own and interacted with an indicator for years strictly after that cutoff. Omitting the share would force the earlier slope to zero because annual trade varies within countries. The replication package applies the same correction to consideration, implementation and the annual active-policy check. Implementation remains on after the first start even if an instrument expires.

@@annual@@

\section{Timing across economies}

The Cox models below compare economies over the whole 2016--2024 window, including 2021. They use the historical average export share and make no before-and-after comparison. Without Montenegro the development hazard ratio is @@cox_drop@@. The estimates describe how recorded dates covary with trade and cannot isolate a response to the proposal.

@@cox@@
\end{document}
"""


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

@techreport{Gaulier2010,
  author  = {Gaulier, Guillaume and Zignago, Soledad},
  title   = {{BACI}: International Trade Database at the Product-Level.
             The 1994--2007 Version},
  institution = {CEPII},
  type    = {Working Paper},
  year    = {2010},
  number  = {2010-23}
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

@techreport{WDI2025,
  author      = {{World Bank}},
  title       = {World Development Indicators},
  institution = {World Bank},
  year        = {2025},
  note        = {\url{https://databank.worldbank.org/source/world-development-indicators}}
}

@techreport{WGI2025,
  author      = {Kaufmann, Daniel and Kraay, Aart and Mastruzzi, Massimo},
  title       = {Worldwide Governance Indicators},
  institution = {World Bank},
  year        = {2025},
  note        = {\url{https://www.worldbank.org/en/publication/worldwide-governance-indicators}}
}

@techreport{MontenegroBUR3,
  author      = {{Government of Montenegro}},
  title       = {Third Biennial Update Report of {Montenegro} to the
                 {United Nations Framework Convention on Climate Change}},
  institution = {Government of Montenegro},
  year        = {2022},
  note        = {\href{https://unfccc.int/documents/453020}{Report submitted to the UNFCCC}}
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

@techreport{WorldBank2026,
  author      = {{World Bank}},
  title       = {State and Trends of Carbon Pricing 2026},
  institution = {World Bank},
  year        = {2026},
  address     = {Washington, DC},
  doi         = {10.1596/978-1-4648-2348-0}
}

@article{Beaufils2026,
  author = {Beaufils, Timoth\'{e} and Wanner, Joschka and Wenz, Leonie},
  title = {{The Potential of Carbon Border Adjustments to Foster Climate Cooperation}},
  year = {2026},
  journal = {Journal of the Association of Environmental and Resource Economists},
  volume = {13},
  number = {6},
  pages = {1575--1613},
  doi = {10.1086/742163}
}

@techreport{SchulzAntipa2026,
  author = {Schulz Antipa, Paulina and Aakerfeldt, Susanne and Campmas, Alexandra and Celniak, Weronika and Fischer, Carolyn and Jung, Euijin and Maliszewska, Maryla and Pryor, Joseph},
  title = {{Priced at the Border: Quantifying EU CBAM Exposure, Costs, and Opportunities}},
  year = {2026},
  institution = {World Bank},
  type = {Policy Research Working Paper},
  number = {11523},
  address = {Washington, DC},
  doi = {10.1596/1813-9450-11523}
}

@article{ClausingWolfram2023,
  author = {Clausing, Kimberly A. and Wolfram, Catherine},
  title = {{Carbon Border Adjustments, Climate Clubs, and Subsidy Races When Climate Policies Vary}},
  year = {2023},
  journal = {Journal of Economic Perspectives},
  volume = {37},
  number = {3},
  pages = {137--162},
  doi = {10.1257/jep.37.3.137}
}

@article{Mehling2025,
  author = {Mehling, Michael A. and Dolphin, Geoffroy and Ritz, Robert A.},
  title = {{The European Union's CBAM: averting emissions leakage or promoting the diffusion of carbon pricing?}},
  year = {2025},
  journal = {Journal of Environmental Policy \& Planning},
  volume = {27},
  number = {6},
  pages = {687--705},
  doi = {10.1080/1523908x.2025.2591794}
}

@article{MacKinnonWebb2018,
  author = {MacKinnon, James G. and Webb, Matthew D.},
  title = {{The wild bootstrap for few (treated) clusters}},
  year = {2018},
  journal = {The Econometrics Journal},
  volume = {21},
  number = {2},
  pages = {114--135},
  doi = {10.1111/ectj.12107}
}

@article{CallawayContinuous2026,
  author = {Callaway, Brantly and Goodman-Bacon, Andrew and Sant'Anna, Pedro H. C.},
  title = {{Difference-in-Differences with a Continuous Treatment}},
  year = {2026},
  journal = {American Economic Review},
  volume = {116},
  number = {12},
  pages = {4437--4483},
  doi = {10.1257/aer.20240137}
}

@article{DolphinXiahou2022,
  author = {Dolphin, Geoffroy and Xiahou, Qinrui},
  title = {{World carbon pricing database: sources and methods}},
  year = {2022},
  journal = {Scientific Data},
  volume = {9},
  number = {1},
  pages = {573},
  doi = {10.1038/s41597-022-01659-x}
}
"""


def main():
    PAPER.mkdir(exist_ok=True)
    figures = PAPER / "figures"
    figures.mkdir(exist_ok=True)
    for figure in (DATA / "layer_b").glob("km_*.png"):
        shutil.copy2(figure, figures / figure.name)
    (PAPER / "cbam_spillovers.tex").write_text(generate_tex(), encoding="utf-8")
    (PAPER / "references.bib").write_text(REFERENCES_BIB, encoding="utf-8")


if __name__ == "__main__":
    main()
