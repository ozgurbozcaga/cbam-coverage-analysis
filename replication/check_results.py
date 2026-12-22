"""Check the released estimates, event audit and comparison samples after a build."""

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/output"


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


def check_timing():
    main = read("timing/table_main").set_index("sample")
    np.testing.assert_allclose(
        main.loc[["all", "without_montenegro"], ["coef_pp", "lo_pp", "hi_pp", "p_wild_webb"]],
        [[-.291872, -.967599, .383856, .6824], [.120206, -.176870, .417282, .4472]], atol=1e-6,
    )
    stage = read("timing/table_stages").query("sample == 'all'").set_index("endpoint")
    audit = read("timing/stage_audit")
    assert len(audit) == audit.iso3.nunique() == 17 and audit.source_urls.notna().all()
    for name, expected in {"authority": (8, 2), "application": (7, 3),
                           "recorded_development": (2, 9), "implementation": (7, 3)}.items():
        assert tuple(stage.loc[name, ["pre_events", "post_events"]]) == expected
    for name in ("authority", "application"):
        assert audit[name].between(2016, 2020).sum() == stage.at[name, "pre_events"]
        assert audit[name].between(2022, 2024).sum() == stage.at[name, "post_events"]
    checks = read("timing/design_checks").query("sample == 'all'").set_index("form")
    np.testing.assert_allclose(100 * checks.loc[["log1p", "top_quarter", "placebo"], "coef"],
                               [.198943, 1.826095, 1.096186], atol=1e-6)
    assert checks.at["placebo", "risk_rows"] == 737
    assert checks.at["linear", "risk_rows"] == main.at["all", "risk_rows"] == 1449
    assert np.isclose(checks.at["linear", "mde80"] * 100, .959605)
    assert read("layer_b/annual_slopes").pre.notna().all()


def check_reconstruction():
    scope = pd.read_csv(ROOT / "data/audit/cbam_timing/enacted_2023_cn_to_hs2012.csv")
    assert scope.legacy_mask.sum() == 271 and scope.inclusive_include.sum() == 284
    assert len(scope.query("legacy_mask == 1 and coverage == 'invalid_hs2012'")) == 17
    assert len(scope.query("legacy_mask == 0 and strict_include == 1")) == 44
    prefix = "bruegel_replication/"
    avg = read(prefix + "bruegel_exposure_avg").set_index("iso3")
    np.testing.assert_allclose(100 * avg.loc[["MNE", "MOZ", "BIH"], "bruegel_exposure_avg"],
                               [24.20, 15.01, 13.44], atol=.005)
    steps = read(prefix + "table_a3_steps").set_index(["step", "period"]).sort_index()
    for step, expected in {"original": [-.007456, -.005671, -.006180],
                           "log": [.003413, .004814, .004288],
                           "years": [.002518, .003995, .003536]}.items():
        row = steps.loc[step].loc[["avg", "annual", "lag1"]]
        np.testing.assert_allclose(row.coefficient, expected, atol=1e-6)
        assert (row.lo_clustered.lt(0) & row.hi_clustered.gt(0)).all()
    for a, b in [("original", "products"), ("positive", "log"), ("old_common", "new_common")]:
        pd.testing.assert_series_equal(steps.loc[a].n_obs, steps.loc[b].n_obs)
    assert len(read(prefix + "table_a3_replication")) == 9


if __name__ == "__main__":
    check_timing()
    check_reconstruction()
    print("Timing and Bruegel checks passed.")
