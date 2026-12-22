"""Estimate changes in the exposure gradient after the July 2021 proposal."""

from pathlib import Path
from tempfile import TemporaryDirectory
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from linearmodels.panel import PanelOLS
from scipy.stats import norm

from project_inputs import BACI_FIRST_YEAR, PROJECT_ROOT


DATA = PROJECT_ROOT / "data/output"
FIRST_YEAR = 2016
LAST_YEAR = 2024
PROPOSAL_YEAR = 2021
ACCESSION_GROUP = frozenset("ALB BIH GEO XKX MDA MNE MKD SRB TUR UKR".split())
SAMPLES = {
    "all": frozenset(),
    "without_montenegro": frozenset({"MNE"}),
    "without_candidates": ACCESSION_GROUP,
}
ENDPOINTS = ("activation", "implementation")
STAGE_YEARS = {
    "first_ever_considered_year": "consideration",
    "first_ever_developing_year": "recorded_development",
    "first_ever_implemented_year": "implementation",
}
CONTROLS = ("log_gdp_pc_constant2015_lag1", "wgi_composite_estimate_lag1")
FROZEN_CONTROLS = tuple(f"frozen_{column}" for column in CONTROLS)
PRIMARY_EXPOSURE = "eu27_pre"
SCOPE_EXPOSURES = (
    PRIMARY_EXPOSURE, "eu27_legacy_pre", "eu27_enacted_strict_pre", "eu27_enacted_inclusive_pre",
)
EXPOSURES = (
    *SCOPE_EXPOSURES, "wider_pre", "bruegel_pre", "wider_retrospective",
    "eu27_2016_18", "eu27_pre_no_power",
)
OMIT_PROPOSAL_YEAR = "omit_2021"
EVENT_OVERRIDES = {
    "nigeria_no_event": ("NGA", 2021, np.nan),
    "andorra_2021": ("AND", 2022, 2021),
}
CASE_COLUMNS = ["endpoint", "measure", "sample", "timing", "event_coding"]
BOOTSTRAP_DRAWS = 4999


def load_inputs():
    panel = pd.read_csv(DATA / "layer_b/country_year_panel_b.csv", usecols=[
        "iso3", "year", "cbam_exposure_avg", *STAGE_YEARS, *CONTROLS,
    ]).rename(columns=STAGE_YEARS)
    years = set(range(FIRST_YEAR, LAST_YEAR + 1))
    if panel.duplicated(["iso3", "year"]).any() or not (
        panel.groupby("iso3")["year"].agg(set).map(lambda actual: actual == years).all()
    ):
        raise ValueError("Timing analysis requires a unique, balanced 2016–2024 country panel.")

    doses = pd.read_csv(DATA / "cbam_exposure_pre_policy.csv")
    if set(SCOPE_EXPOSURES) - set(doses.columns):
        raise ValueError("Rebuild frozen exposure with src/build_pre_policy_exposure.py before estimating timing models.")
    bruegel = pd.read_csv(DATA / "bruegel_replication/bruegel_exposure_annual.csv")
    pre = bruegel.loc[bruegel["t"].between(BACI_FIRST_YEAR, 2018)]
    bruegel_pre = pre.groupby("iso3")["bruegel_exposure_annual"].mean() * 100
    panel = panel.merge(doses, on="iso3", how="left", validate="many_to_one")
    panel = panel.join(bruegel_pre.rename("bruegel_pre"), on="iso3")
    panel["wider_retrospective"] = panel["cbam_exposure_avg"] * 100
    if not np.isfinite(panel[[*EXPOSURES, "eu27_non_cbam_pre"]]).all().all():
        raise ValueError("Every economy in the timing panel must have valid frozen exposure.")

    panel["activation"] = panel[["recorded_development", "implementation"]].min(axis=1)
    frozen = panel.loc[panel["year"].eq(2018), ["iso3", *CONTROLS]]
    panel = panel.join(frozen.set_index("iso3").add_prefix("frozen_"), on="iso3")
    events = panel.drop_duplicates("iso3")[["iso3", *ENDPOINTS, *EXPOSURES]]
    return panel, events


def with_event_coding(panel, endpoint, event_coding):
    if event_coding == "registry":
        return panel
    iso3, registry_year, alternate_year = EVENT_OVERRIDES[event_coding]
    affected = panel["iso3"].eq(iso3)
    if not affected.any() or not panel.loc[affected, endpoint].eq(registry_year).all():
        raise ValueError(f"The {event_coding} comparison no longer matches the audited registry year.")
    return panel.assign(**{endpoint: panel[endpoint].mask(affected, alternate_year)})


def eligible(panel, endpoint, sample):
    return panel.loc[~panel["iso3"].isin(SAMPLES[sample]) & ~panel[endpoint].lt(FIRST_YEAR)]


def at_risk(panel, endpoint):
    risk = panel.loc[panel[endpoint].isna() | panel["year"].le(panel[endpoint])].copy()
    risk["event"] = risk["year"].eq(risk[endpoint]).astype(int)
    return risk


def policy_periods(panel, timing):
    if timing == OMIT_PROPOSAL_YEAR:
        panel = panel.loc[panel["year"].ne(PROPOSAL_YEAR)]
    first_post = PROPOSAL_YEAR if timing == "include_2021_as_post" else PROPOSAL_YEAR + 1
    return panel.assign(post=panel["year"].ge(first_post))


def linear_fit(panel, variables):
    year_effects = pd.get_dummies(panel["year"], prefix="year", dtype=float)
    design = pd.concat([year_effects, panel[variables].astype(float)], axis=1)
    fit = sm.OLS(panel["event"], design).fit(
        cov_type="cluster", cov_kwds={"groups": panel["iso3"]}, use_t=True,
    )
    return fit


def coefficient(fit, term):
    interval = fit.conf_int().loc[term]
    return {
        "coef": fit.params[term], "se": fit.bse[term],
        "lo": interval.iloc[0], "hi": interval.iloc[1], "p": fit.pvalues[term],
    }


def annual_hazards(panel, endpoint, sample, exposure, timing, adjustment, event_coding="registry"):
    risk = policy_periods(at_risk(panel, endpoint), timing)
    if adjustment in ("frozen_controls", "controls_sample_only"):
        risk = risk.dropna(subset=FROZEN_CONTROLS).copy()
    risk["exposure"] = risk[exposure]
    risk["exposure_post"] = risk["exposure"] * risk["post"]
    variables = ["exposure", "exposure_post"]
    if adjustment == "frozen_controls":
        variables.extend(FROZEN_CONTROLS)
    if adjustment == "non_cbam_trade":
        risk["non_cbam_post"] = risk["eu27_non_cbam_pre"] * risk["post"]
        variables.extend(["eu27_non_cbam_pre", "non_cbam_post"])

    events_by_year = risk.groupby("year")["event"].sum()
    no_events = events_by_year.index[events_by_year.eq(0)]
    for model in ("linear_risk", "cloglog"):
        # With unrestricted year intercepts, zero-event years have no finite
        # intercept or exposure slope contribution in the cloglog likelihood.
        reg = risk if model == "linear_risk" else risk.loc[~risk["year"].isin(no_events)]
        row = {
            "endpoint": endpoint, "measure": exposure, "sample": sample, "timing": timing,
            "event_coding": event_coding,
            "adjustment": adjustment, "model": model, "risk_rows": len(risk),
            "model_rows": len(reg), "countries": reg["iso3"].nunique(),
            "pre_events": int(risk.loc[~risk["post"], "event"].sum()),
            "post_events": int(risk.loc[risk["post"], "event"].sum()),
            "zero_event_years": ",".join(map(str, no_events)),
        }
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            try:
                if not row["pre_events"] or not row["post_events"]:
                    raise ValueError("The comparison has no events in one of the periods.")
                if model == "linear_risk":
                    fit = linear_fit(reg, variables)
                    row.update(coefficient(fit, "exposure_post"), converged=True)
                else:
                    year_effects = pd.get_dummies(reg["year"], prefix="year", dtype=float)
                    design = pd.concat([year_effects, reg[variables].astype(float)], axis=1)
                    if np.linalg.matrix_rank(design) != design.shape[1]:
                        raise ValueError("The cloglog design is rank deficient.")
                    fit = sm.GLM(reg["event"], design, family=sm.families.Binomial(
                        link=sm.families.links.CLogLog(),
                    )).fit(maxiter=200, cov_type="cluster", cov_kwds={"groups": reg["iso3"]})
                    row["converged"] = fit.converged
                    if fit.converged:
                        row.update(coefficient(fit, "exposure_post"))
                        if max(abs(row["lo"]), abs(row["hi"])) < 700:
                            row.update(
                                hr_change=np.exp(row["coef"]), hr_lo=np.exp(row["lo"]), hr_hi=np.exp(row["hi"]),
                            )
            except (ValueError, np.linalg.LinAlgError) as exc:
                row.update(converged=False, error=str(exc))
        row["warnings"] = " | ".join(sorted({str(w.message) for w in captured}))
        yield row


def cumulative(panel, endpoint, sample, exposure, timing, adjustment, dynamic=False):
    reg = panel.assign(outcome=panel["year"].ge(panel[endpoint]).astype(float))
    identical_years = set()
    if dynamic:
        reference = 2020
        years = sorted(set(reg["year"]) - {reference})
        outcomes = reg.pivot(index="iso3", columns="year", values="outcome")
        identical_years = {
            f"exposure_{year}" for year in years if outcomes[year].equals(outcomes[reference])
        }
        variables = []
        for year in years:
            name = f"exposure_{year}"
            reg[name] = reg["year"].eq(year) * reg[exposure]
            variables.append(name)
    else:
        reg = policy_periods(reg, timing)
        reg["exposure_post"] = reg[exposure] * reg["post"]
        variables = ["exposure_post"]
        if adjustment in ("frozen_controls", "controls_sample_only"):
            reg = reg.dropna(subset=FROZEN_CONTROLS).copy()
        if adjustment == "frozen_controls":
            for name in FROZEN_CONTROLS:
                interaction = f"{name}_post"
                reg[interaction] = reg[name] * reg["post"]
                variables.append(interaction)
        if adjustment == "non_cbam_trade":
            reg["non_cbam_post"] = reg["eu27_non_cbam_pre"] * reg["post"]
            variables.append("non_cbam_post")

    reg = reg.set_index(["iso3", "year"])
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        fit = PanelOLS(reg["outcome"], reg[variables], entity_effects=True, time_effects=True).fit(
            cov_type="clustered", cluster_entity=True,
        )
        terms = variables if dynamic else ["exposure_post"]
        results = {}
        for term in terms:
            if term in identical_years:
                results[term] = {"coef": 0.0, "note": "Outcome identical to the reference year."}
            else:
                interval = fit.conf_int().loc[term]
                results[term] = {
                    "coef": fit.params[term], "se": fit.std_errors[term],
                    "lo": interval["lower"], "hi": interval["upper"], "p": fit.pvalues[term],
                }

    for term, result in results.items():
        yield {
            "endpoint": endpoint, "measure": exposure, "sample": sample,
            "timing": "event_study_base_2020" if dynamic else timing,
            "adjustment": adjustment, "term": term, "model_rows": int(fit.nobs),
            "countries": reg.index.get_level_values("iso3").nunique(),
            **result, "warnings": " | ".join(sorted({str(w.message) for w in captured})),
        }


def wild_cluster_bootstrap(risk, fit, rng):
    """Impose the null on the exposure interaction and reweight country residuals."""
    design = fit.model.exog
    outcome = fit.model.endog
    restricted_basis, _ = np.linalg.qr(design[:, :-1])
    basis, _ = np.linalg.qr(design)
    residual_under_null = outcome - restricted_basis @ (restricted_basis.T @ outcome)
    interaction = design[:, -1]
    partial_interaction = interaction - restricted_basis @ (restricted_basis.T @ interaction)
    sum_squares = partial_interaction @ partial_interaction

    # The risk set is sorted by economy. Reduce to country-level cross-products
    # before drawing weights, avoiding a full person-year regression for each draw.
    _, sizes = np.unique(risk["iso3"], return_counts=True)
    starts = np.r_[0, sizes.cumsum()[:-1]]
    initial_score = np.add.reduceat(partial_interaction * residual_under_null, starts)
    projection = np.add.reduceat(basis * partial_interaction[:, None], starts, axis=0)
    projected_residual = np.add.reduceat(basis * residual_under_null[:, None], starts, axis=0)
    clusters = len(sizes)
    correction = clusters / (clusters - 1) * (len(risk) - 1) / (len(risk) - design.shape[1])
    weights = np.sqrt([0.5, 1, 1.5, 0.5, 1, 1.5]) * np.array([-1, -1, -1, 1, 1, 1])
    observed_stat = abs(fit.tvalues["exposure_post"])
    exceedances = 0
    for start in range(0, BOOTSTRAP_DRAWS, 250):
        count = min(250, BOOTSTRAP_DRAWS - start)
        draws = rng.choice(weights, size=(clusters, count))
        scores = initial_score[:, None] * draws - projection @ (projected_residual.T @ draws)
        denominator = np.sqrt(correction * (scores ** 2).sum(axis=0))
        if not np.isfinite(denominator).all() or (denominator <= 0).any():
            raise ValueError("Degenerate country-cluster variance in a bootstrap draw.")
        bootstrap_stat = (initial_score @ draws) / denominator
        exceedances += np.count_nonzero(np.abs(bootstrap_stat) >= observed_stat)
    return (exceedances + 1) / (BOOTSTRAP_DRAWS + 1)


def inference_checks(panel, cases):
    bootstrap_rows, leave_one_out = [], []
    rng = np.random.default_rng(20261212)
    for case in cases[CASE_COLUMNS].to_dict(orient="records"):
        endpoint, exposure, sample, timing, event_coding = (case[key] for key in CASE_COLUMNS)
        cohort = eligible(with_event_coding(panel, endpoint, event_coding), endpoint, sample)
        risk = policy_periods(at_risk(cohort, endpoint), timing).sort_values(["iso3", "year"])
        risk["exposure_post"] = risk[exposure] * risk["post"]
        variables = [exposure, "exposure_post"]
        fit = linear_fit(risk, variables)
        bootstrap_rows.append({
            **case, "coef": fit.params["exposure_post"],
            "p_cluster_t": fit.pvalues["exposure_post"], "p_wild_webb": wild_cluster_bootstrap(risk, fit, rng),
        })
        if exposure == PRIMARY_EXPOSURE and timing == OMIT_PROPOSAL_YEAR and event_coding == "registry":
            for iso3 in risk.loc[risk["event"].eq(1), "iso3"].unique():
                reduced = linear_fit(risk.loc[risk["iso3"].ne(iso3)], variables)
                leave_one_out.append({
                    **case, "country_excluded": iso3,
                    "coef": reduced.params["exposure_post"],
                })
    return pd.DataFrame(bootstrap_rows), pd.DataFrame(leave_one_out)


def horizon_checks(events):
    rows = []
    for endpoint in ENDPOINTS:
        for last_year in (LAST_YEAR, LAST_YEAR + 1):
            years = pd.DataFrame({"year": range(FIRST_YEAR, last_year + 1)})
            for sample in SAMPLES:
                risk = at_risk(eligible(events, endpoint, sample).merge(years, how="cross"), endpoint)
                risk["exposure_post"] = risk[PRIMARY_EXPOSURE] * risk["year"].gt(PROPOSAL_YEAR)
                risk["exposure_after_2019"] = risk[PRIMARY_EXPOSURE] * risk["year"].between(2020, 2021)
                for timing in (OMIT_PROPOSAL_YEAR, "three_period"):
                    variables = [PRIMARY_EXPOSURE, "exposure_post"]
                    if timing == "three_period":
                        variables.append("exposure_after_2019")
                    reg = policy_periods(risk, timing)
                    fit = linear_fit(reg, variables)
                    for term in variables[1:]:
                        rows.append({
                            "end_year": last_year, "endpoint": endpoint, "sample": sample,
                            "timing": timing, "term": term,
                            "post_events": int(reg.loc[reg["post"], "event"].sum()),
                            **coefficient(fit, term),
                        })
    return pd.DataFrame(rows)


def exposure_rank_changes(events):
    columns = {
        "eu27_legacy_pre": "legacy",
        PRIMARY_EXPOSURE: "proposal",
        "eu27_enacted_strict_pre": "enacted_strict",
        "eu27_enacted_inclusive_pre": "enacted_inclusive",
    }
    ranks = events[["iso3"]].copy()
    ranks["activation_eligible_2016"] = ~events["activation"].lt(FIRST_YEAR)
    for exposure, scope in columns.items():
        ranks[f"{scope}_exposure_pp"] = events[exposure]
        ranks[f"{scope}_rank"] = events[exposure].rank(method="min", ascending=False).astype(int)
    ranks["proposal_rank_gain"] = ranks["legacy_rank"] - ranks["proposal_rank"]
    ranks["proposal_exposure_change_pp"] = ranks["proposal_exposure_pp"] - ranks["legacy_exposure_pp"]
    return ranks.sort_values(["proposal_rank", "iso3"])


def stage_comparisons(panel):
    """Rebuild risk sets separately for recorded fields and audited milestones."""
    audit_dir = PROJECT_ROOT / "data/audit/cbam_timing"
    register = pd.read_csv(audit_dir / "event_date_register_2016_2024.csv")
    dates = pd.read_csv(audit_dir / "stage_dates.csv", dtype=str)
    entries = panel.drop_duplicates("iso3")
    entries = entries.loc[entries.activation.between(FIRST_YEAR, LAST_YEAR)]
    if set(entries.iso3) != set(register.iso3) or set(register.iso3) != set(dates.iso3):
        raise ValueError("Review all and only first registry entries in the study window.")
    audit = register.merge(dates, on="iso3", validate="1:1").merge(
        entries[["iso3", "activation", PRIMARY_EXPOSURE]], on="iso3", validate="1:1",
    )
    if not audit.activation.eq(audit.registry_activation_year).all() or audit.source_urls.isna().any():
        raise ValueError("Registry dates or documentary references need review.")
    for stage in ("authority", "application"):
        audit[stage] = audit[f"{stage}_date"].str[:4].astype(float)
    if (audit.application.notna() & (audit.authority.isna() | audit.application.lt(audit.authority))).any():
        raise ValueError("Application requires prior or same-year authority.")
    panel = panel.join(audit.set_index("iso3")[["authority", "application"]], on="iso3")
    rows = []
    rng = np.random.default_rng(20261222)
    for endpoint in ("consideration", "recorded_development", "implementation", "authority", "application"):
        cohort = panel
        if endpoint in ("authority", "application"):
            cohort = eligible(panel, "activation", "all")
        for sample in SAMPLES:
            risk = at_risk(eligible(cohort, endpoint, sample), endpoint)
            risk = policy_periods(risk, OMIT_PROPOSAL_YEAR).sort_values(["iso3", "year"])
            risk["exposure_post"] = risk[PRIMARY_EXPOSURE] * risk.post
            fit = linear_fit(risk, [PRIMARY_EXPOSURE, "exposure_post"])
            rows.append({
                "endpoint": endpoint, "sample": sample, "countries": risk.iso3.nunique(),
                "risk_rows": len(risk), "pre_events": risk.loc[~risk.post, "event"].sum(),
                "post_events": risk.loc[risk.post, "event"].sum(),
                **coefficient(fit, "exposure_post"),
                "p_wild_webb": wild_cluster_bootstrap(risk, fit, rng),
            })
    return audit, pd.DataFrame(rows)


def design_checks(panel):
    """Keep the threshold fixed across samples and the placebo strictly pre-2021."""
    checks, shares, cells = [], [], []
    threshold = panel.drop_duplicates("iso3")[PRIMARY_EXPOSURE].quantile(.75)
    for sample in SAMPLES:
        risk = at_risk(eligible(panel, "activation", sample), "activation")
        for name, date in [("linear", 2021), ("log1p", 2021), ("top_quarter", 2021), ("placebo", 2018)]:
            reg = risk.loc[risk.year.ne(date)].copy()
            if name == "placebo":
                reg = reg.loc[reg.year.lt(PROPOSAL_YEAR)].copy()
            reg["post"] = reg.year.gt(date)
            dose = reg[PRIMARY_EXPOSURE]
            if name == "log1p":
                dose = np.log1p(dose)
            elif name == "top_quarter":
                dose = dose.ge(threshold).astype(float)
            reg["dose"] = dose
            reg["interaction"] = dose * reg.post
            fit = linear_fit(reg, ["dose", "interaction"])
            result = coefficient(fit, "interaction")
            checks.append(dict(
                sample=sample, form=name, risk_rows=len(reg), pre_events=reg.loc[~reg.post, "event"].sum(),
                post_events=reg.loc[reg.post, "event"].sum(), pre_slope=fit.params.dose,
                post_slope=fit.params.dose + result["coef"], **result,
                threshold=threshold if name == "top_quarter" else np.nan,
                mde80=(norm.ppf(.975) + norm.ppf(.80)) * result["se"],
            ))
            if name != "linear":
                continue
            design = fit.model.exog
            z = design[:, :-1]
            x = design[:, -1]
            partial = x - z @ np.linalg.lstsq(z, x, rcond=None)[0]
            scores = (partial * fit.resid).groupby(reg.iso3).sum() ** 2
            variation = pd.Series(partial**2, index=reg.index).groupby(reg.iso3).sum()
            shares.append(pd.DataFrame(dict(sample=sample, score_share=scores / scores.sum(),
                                             variation_share=variation / variation.sum())).reset_index())
            cells.append(reg.groupby(["post", dose.ge(1).rename("at_least_one")]).event.agg(
                events="sum", risk_years="size").reset_index().assign(sample=sample))
    return {"design_checks.csv": pd.DataFrame(checks), "cluster_shares.csv": pd.concat(shares),
            "risk_cells.csv": pd.concat(cells)}


def main():
    panel, events = load_inputs()
    hazards, cumulative_rows, counts = [], [], []
    scenarios = [(dose, OMIT_PROPOSAL_YEAR, "none") for dose in EXPOSURES]
    scenarios.extend((PRIMARY_EXPOSURE, timing, "none") for timing in (
        "include_2021_as_pre", "include_2021_as_post",
    ))
    scenarios.extend((PRIMARY_EXPOSURE, OMIT_PROPOSAL_YEAR, adjustment) for adjustment in (
        "frozen_controls", "controls_sample_only", "non_cbam_trade",
    ))

    for endpoint in ENDPOINTS:
        for sample in SAMPLES:
            subset = eligible(panel, endpoint, sample)
            milestones = eligible(events, endpoint, sample)
            for year in range(FIRST_YEAR, LAST_YEAR + 2):
                economies = milestones.loc[milestones[endpoint].eq(year), "iso3"]
                counts.append((sample, endpoint, year, len(economies), " ".join(economies)))
            endpoint_scenarios = scenarios if endpoint == "activation" else [(PRIMARY_EXPOSURE, OMIT_PROPOSAL_YEAR, "none")]
            for dose, timing, adjustment in endpoint_scenarios:
                hazards.extend(annual_hazards(subset, endpoint, sample, dose, timing, adjustment))
                if endpoint == "activation":
                    cumulative_rows.extend(cumulative(subset, endpoint, sample, dose, timing, adjustment))
            if endpoint == "activation":
                cumulative_rows.extend(cumulative(
                    subset, endpoint, sample, PRIMARY_EXPOSURE, OMIT_PROPOSAL_YEAR, "none", dynamic=True,
                ))

    for event_coding in EVENT_OVERRIDES:
        # Andorra's 2021 statute is a development milestone. Its positive tax rate began in 2022.
        endpoints = ENDPOINTS if event_coding == "nigeria_no_event" else ("activation",)
        for endpoint in endpoints:
            subset = eligible(with_event_coding(panel, endpoint, event_coding), endpoint, "all")
            timings = (OMIT_PROPOSAL_YEAR,)
            if event_coding == "nigeria_no_event" and endpoint == "activation":
                timings += ("include_2021_as_pre", "include_2021_as_post")
            for timing in timings:
                hazards.extend(annual_hazards(
                    subset, endpoint, "all", PRIMARY_EXPOSURE, timing, "none", event_coding,
                ))

    hazards = pd.DataFrame(hazards)
    comparisons = hazards.loc[
        hazards["measure"].isin(SCOPE_EXPOSURES) & hazards["adjustment"].eq("none")
        & hazards["model"].eq("linear_risk"),
        [*CASE_COLUMNS, "converged", "countries", "risk_rows", "pre_events", "post_events", "coef", "lo", "hi", "p"],
    ].copy()
    if not comparisons.pop("converged").all():
        raise RuntimeError("An approved linear-risk comparison failed to converge.")
    bootstrap, leave_one_out = inference_checks(panel, comparisons)
    comparisons = comparisons.merge(bootstrap[[*CASE_COLUMNS, "p_wild_webb"]], on=CASE_COLUMNS, validate="one_to_one")
    for field in ("coef", "lo", "hi"):
        comparisons[f"{field}_pp"] = comparisons.pop(field) * 100
    main_results = comparisons.loc[
        comparisons["endpoint"].eq("activation") & comparisons["measure"].eq(PRIMARY_EXPOSURE)
        & comparisons["timing"].eq(OMIT_PROPOSAL_YEAR) & comparisons["event_coding"].eq("registry")
    ].drop(columns=["endpoint", "measure", "timing", "event_coding"])
    if len(main_results) != len(SAMPLES):
        raise RuntimeError("The primary timing model did not produce all three sample comparisons.")
    audit, stages = stage_comparisons(panel)
    outputs = {
        **design_checks(panel),
        "stage_audit.csv": audit,
        "table_stages.csv": stages,
        "event_counts.csv": pd.DataFrame(
            counts, columns=["sample", "endpoint", "year", "events", "economies"],
        ),
        "annual_hazards.csv": hazards,
        "cumulative.csv": pd.DataFrame(cumulative_rows),
        "horizon_checks.csv": horizon_checks(events),
        "wild_bootstrap.csv": bootstrap,
        "leave_one_event_out.csv": leave_one_out,
        "table_main.csv": main_results,
        "table_sensitivities.csv": comparisons,
        "exposure_rank_changes.csv": exposure_rank_changes(events),
    }
    output = DATA / "timing"
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as temp_dir:
        temporary = Path(temp_dir)
        for filename, frame in outputs.items():
            frame.to_csv(temporary / filename, index=False)
        for filename in outputs:
            (temporary / filename).replace(output / filename)
    print(f"  Saved {len(outputs)} timing tables and diagnostics in {output}")


if __name__ == "__main__":
    main()
