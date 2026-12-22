"""Freeze EU27 trade exposure before the 2019 CBAM policy announcements."""

from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import numpy as np
import pandas as pd

from build_cbam_exposure import (
    ORIGINAL_HS6_CODES,
    EU27_ISO3,
    get_cbam_zone_numeric_codes,
    load_country_codes,
)
from project_inputs import BACI_FIRST_YEAR, PROJECT_ROOT, baci_files


OUTPUT = PROJECT_ROOT / "data/output"
AUDIT = PROJECT_ROOT / "data/audit/cbam_timing"
PRE_POLICY_LAST_YEAR = 2018
BACI_COLUMNS = {
    "t": "INTEGER", "i": "INTEGER", "j": "INTEGER",
    "k": "INTEGER", "v": "DOUBLE", "q": "DOUBLE",
}
EXPOSURE_COLUMNS = [
    "eu27_pre", "eu27_pre_no_power", "wider_pre", "eu27_non_cbam_pre",
    "eu27_legacy_pre", "eu27_enacted_strict_pre", "eu27_enacted_inclusive_pre",
]


def load_product_scopes():
    proposal = pd.read_csv(AUDIT / "proposal_2021_cn_to_hs2012.csv")
    enacted = pd.read_csv(AUDIT / "enacted_2023_cn_to_hs2012.csv")
    for concordance in (proposal, enacted):
        if concordance["hs2012"].duplicated().any() or not (
            concordance[["strict_include", "inclusive_include"]].isin([0, 1]).all().all()
        ):
            raise ValueError("Each audited HS2012 code must have unique binary scope flags.")
    scopes = {
        "proposal": set(proposal.loc[proposal["strict_include"].eq(1), "hs2012"]),
        "enacted_strict": set(enacted.loc[enacted["strict_include"].eq(1), "hs2012"]),
        "enacted_inclusive": set(enacted.loc[enacted["inclusive_include"].eq(1), "hs2012"]),
    }
    if not scopes["proposal"] < scopes["enacted_strict"] < scopes["enacted_inclusive"]:
        raise ValueError("The three audited CBAM product scopes must be nested and nonempty.")
    if not proposal["strict_include"].eq(proposal["inclusive_include"]).all():
        raise ValueError("The proposal concordance should have no partial codes.")
    return {name: sorted(products) for name, products in scopes.items()}


def query_pre_policy_trade():
    lookup = load_country_codes()
    eu27 = lookup.set_index("country_iso3").loc[EU27_ISO3, "country_code"].tolist()
    _, wider_perimeter = get_cbam_zone_numeric_codes(lookup)
    files = baci_files(last_year=PRE_POLICY_LAST_YEAR)
    scopes = load_product_scopes()
    query = """
        SELECT t, i, SUM(v) AS world_exports,
            SUM(CASE WHEN j IN $eu27 THEN v ELSE 0 END) AS eu27_exports,
            SUM(CASE WHEN j IN $eu27 AND k IN $proposal THEN v ELSE 0 END) AS eu27_proposal,
            SUM(CASE WHEN j IN $eu27 AND k IN $proposal AND k <> 271600
                     THEN v ELSE 0 END) AS eu27_proposal_no_power,
            SUM(CASE WHEN j IN $wider AND k IN $proposal THEN v ELSE 0 END) AS wider_proposal,
            SUM(CASE WHEN j IN $eu27 AND k IN $legacy THEN v ELSE 0 END) AS eu27_legacy,
            SUM(CASE WHEN j IN $wider AND k IN $enacted_inclusive THEN v ELSE 0 END) AS wider_enacted,
            SUM(CASE WHEN j IN $eu27 AND k IN $enacted_strict THEN v ELSE 0 END) AS eu27_enacted_strict,
            SUM(CASE WHEN j IN $eu27 AND k IN $enacted_inclusive THEN v ELSE 0 END) AS eu27_enacted_inclusive
        FROM read_csv($file, header=true, columns=$columns, delim=',')
        GROUP BY t, i
    """
    frames = []
    with duckdb.connect(config={"threads": 4}) as con:
        for path in files:
            frames.append(con.execute(query, {
                "file": path,
                "columns": BACI_COLUMNS,
                "eu27": eu27,
                "wider": wider_perimeter,
                "legacy": ORIGINAL_HS6_CODES,
                **scopes,
            }).fetchdf())
            print(f"  Aggregated {Path(path).name}")
    return pd.concat(frames, ignore_index=True)


def build_pre_policy_exposure(trade, reference):
    """Use the existing exporter universe, with all five annual doses present."""
    reference = reference.loc[reference["t"].between(BACI_FIRST_YEAR, PRE_POLICY_LAST_YEAR)]
    annual = reference.merge(trade, on=["t", "i"], how="left", validate="one_to_one")
    expected_years = PRE_POLICY_LAST_YEAR - BACI_FIRST_YEAR + 1
    years_by_economy = annual.groupby("iso3")["t"].agg(["size", "nunique"])
    if annual.empty or not years_by_economy.eq(expected_years).all().all():
        raise ValueError("Expected a complete 2014–2018 trade panel for each exporter.")
    world = annual["world_exports"]
    if not world.gt(0).all() or not np.allclose(
        world, annual["total_exports_thousand_usd"], rtol=1e-9,
    ):
        raise ValueError("Pre-policy BACI denominators disagree with cbam_exposure_annual.csv.")
    if not np.allclose(annual["wider_enacted"] / world, annual["cbam_exposure_annual"], atol=1e-12):
        raise ValueError("Pre-policy trade for the historical perimeter disagrees with the baseline.")

    annual["eu27_pre"] = 100 * annual["eu27_proposal"] / world
    annual["eu27_pre_no_power"] = 100 * annual["eu27_proposal_no_power"] / world
    annual["wider_pre"] = 100 * annual["wider_proposal"] / world
    annual["eu27_non_cbam_pre"] = 100 * (annual["eu27_exports"] - annual["eu27_proposal"]) / world
    for scope in ("legacy", "enacted_strict", "enacted_inclusive"):
        annual[f"eu27_{scope}_pre"] = 100 * annual[f"eu27_{scope}"] / world
    doses = annual.groupby("iso3")[EXPOSURE_COLUMNS].mean()
    doses["eu27_2016_18"] = annual.loc[annual["t"].ge(2016)].groupby("iso3")["eu27_pre"].mean()
    return doses.reset_index()


def main():
    reference = pd.read_csv(OUTPUT / "cbam_exposure_annual.csv")
    doses = build_pre_policy_exposure(query_pre_policy_trade(), reference)
    target = OUTPUT / "cbam_exposure_pre_policy.csv"
    with TemporaryDirectory(dir=OUTPUT) as temp_dir:
        temporary = Path(temp_dir) / target.name
        doses.to_csv(temporary, index=False)
        temporary.replace(target)
    print(f"  Saved frozen exposure in percentage points for {len(doses)} economies: {target}")


if __name__ == "__main__":
    main()
