"""Rebuild the two audit tables from official CN and UNSD source files."""

import argparse
import ast
import csv
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from project_inputs import source_path


OUT = Path(__file__).resolve().parent
HTML = "{http://www.w3.org/1999/xhtml}"

# Annex I of COM(2021) 564 final, pp. 1–3.
PROPOSAL_SECTORS = {
    "cement": "25231000 25232100 25232900 25239000",
    "electricity": "27160000",
    "fertilisers": "28080000 2814 28342100 3102 3105",
    "iron_and_steel": "72 7301 7302 730300 7304 7305 7306 7307 7308 7309 7310 7311",
    "aluminium": "7601 7603 7604 7605 7606 7607 7608 76090000",
}
PROPOSAL_EXCLUSIONS = "31056000 7202 7204".split()

# Annex I of Regulation (EU) 2023/956 as published, OJ L 130/90–93.
ENACTED_SECTORS = {
    **PROPOSAL_SECTORS,
    "cement": PROPOSAL_SECTORS["cement"] + " 25070080 25233000",
    "iron_and_steel": PROPOSAL_SECTORS["iron_and_steel"] + " 26011200 7318 7326",
    "aluminium": PROPOSAL_SECTORS["aluminium"] + " 7610 76110000 7612 76130000 7614 7616",
    "chemicals": "28041000",
}
# 7202 99 is the parent label in the annex. The three children below exhaust
# that tariff subheading in CN 2023. There is no covered remainder.
ENACTED_EXCLUSIONS = (
    "31056000 72022 72023000 72025000 72027000 72028000 "
    "72029100 72029200 72029300 72029910 72029930 72029980 7204"
).split()


def tariff_codes(path):
    codes = set()
    for row in ET.parse(path).iter(HTML + "tr"):
        cell = row.find(HTML + "td")
        if cell is None:
            continue
        value = " ".join("".join(cell.itertext()).split())
        if re.fullmatch(r"[0-9]{4} [0-9]{2} [0-9]{2}", value):
            codes.add(value.replace(" ", ""))
    return codes


def correlations(path, hs_year):
    workbook = load_workbook(path, read_only=True, data_only=True)
    rows = workbook.worksheets[1].iter_rows(min_row=3, values_only=True)
    mapping = defaultdict(set)
    for row in rows:
        if hs_year == 2017:
            current, qualifier, old, relation = row
            relation = f"{relation};{qualifier}" if qualifier else relation
        else:
            current, old, relation = row
        if not re.fullmatch(r"[0-9]{6}", current) or not re.fullmatch(r"[0-9]{6}", old):
            raise ValueError(f"Invalid correlation row in {path}: {row}")
        mapping[old].add((current, relation))
    workbook.close()
    return mapping


def audit_rows(sources, cn_year, hs_year, sectors, exclusions, products):
    tariff = tariff_codes(sources / f"cn{cn_year}.html")
    mapping = correlations(sources / f"hs{hs_year}.xlsx", hs_year)
    codes_by_hs = defaultdict(set)
    for code in tariff:
        codes_by_hs[code[:6]].add(code)

    inclusion_rules = [(rule, sector) for sector, rules in sectors.items() for rule in rules.split()]
    for rule in [*(rule for rule, _ in inclusion_rules), *exclusions]:
        if not any(code.startswith(rule) for code in tariff):
            raise ValueError(f"Annex rule {rule} has no CN {cn_year} tariff code")
    matched = {
        code: (rule, sector)
        for rule, sector in inclusion_rules
        for code in tariff if code.startswith(rule)
    }
    excluded = {code for code in matched if code.startswith(tuple(exclusions))}
    covered = matched.keys() - excluded
    covered_hs = {code[:6] for code in covered}
    mapped_hs = {current for links in mapping.values() for current, _ in links}
    if covered_hs - mapped_hs:
        raise ValueError(f"Unmapped covered CN parents: {covered_hs - mapped_hs}")
    # BACI groups these petroleum codes in its 271000 aggregate, outside both annexes.
    petroleum = {"271012", "271019", "271020", "271091", "271099"}
    if mapping.keys() - products.keys() - petroleum:
        raise ValueError("UNSD contains HS2012 codes missing from the BACI lookup")
    if any(current in covered_hs for old in petroleum for current, _ in mapping[old]):
        raise ValueError("A covered product intersects the BACI petroleum aggregate")
    if products.keys() - mapping.keys() - {"271000"}:
        raise ValueError("BACI contains HS2012 codes missing from the UNSD correlation")

    result = {}
    for hs12, links in mapping.items():
        if hs12 not in products:
            continue
        linked = {cn8 for current, _ in links for cn8 in codes_by_hs[current]}
        in_scope = covered & linked
        out_of_scope = linked - in_scope
        if in_scope and out_of_scope:
            status = "partial"
        elif in_scope:
            status = "covered"
        else:
            status = "excluded"
        # For a non-exact HS correlation, a covered CN line can overlap only
        # part of the old code. These are scope flags, never allocation weights.
        result[hs12] = {
            "coverage": status,
            "strict_include": int(status == "covered"),
            "inclusive_include": int(bool(in_scope)),
            "sectors": " ".join(sorted({matched[cn8][1] for cn8 in in_scope})),
            "covered_cn8": " ".join(sorted(in_scope)),
            "other_linked_cn8": " ".join(sorted(out_of_scope)),
            "annex_inclusion_rules": " ".join(sorted({matched[cn8][0] for cn8 in in_scope})),
            "annex_exclusion_rules": " ".join(sorted({
                rule for rule in exclusions if any(cn8.startswith(rule) for cn8 in linked & excluded)
            })),
            f"hs{hs_year}_links": " ".join(f"{current}:{relation}" for current, relation in sorted(links)),
        }
    return result


def legacy_codes():
    module = ast.parse((ROOT / "src/build_cbam_exposure.py").read_text())
    for item in module.body:
        if isinstance(item, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "ORIGINAL_HS6_CODES" for target in item.targets
        ):
            return {f"{code:06d}" for code in ast.literal_eval(item.value)}
    raise ValueError("Legacy ORIGINAL_HS6_CODES constant not found")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Directory containing cn2021.html, cn2023.html and UNSD XLSX files")
    parser.add_argument(
        "--product-codes", type=Path,
        default=source_path("lookup/product_codes_hs12.csv", "product_codes_HS12_V202601.csv"),
        help="BACI HS2012 product dictionary (defaults to the configured source directory)",
    )
    args = parser.parse_args()
    with args.product_codes.open(newline="", encoding="utf-8-sig") as file:
        products = {row["code"]: row["description"] for row in csv.DictReader(file)}
    legacy = legacy_codes()
    proposal = audit_rows(args.source_dir, 2021, 2017, PROPOSAL_SECTORS, PROPOSAL_EXCLUSIONS, products)
    enacted = audit_rows(args.source_dir, 2023, 2022, ENACTED_SECTORS, ENACTED_EXCLUSIONS, products)
    universe = legacy | {
        code for result in (proposal, enacted) for code, row in result.items()
        if row["inclusive_include"] or row["annex_exclusion_rules"]
    }
    for filename, rows, year in (
        ("proposal_2021_cn_to_hs2012.csv", proposal, 2021),
        ("enacted_2023_cn_to_hs2012.csv", enacted, 2023),
    ):
        fields = ["hs2012", "hs2012_description", "cn_year", "legacy_mask", *next(iter(rows.values()))]
        with (OUT / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            for code in sorted(universe):
                writer.writerow({
                    "hs2012": code,
                    "hs2012_description": products.get(code, ""),
                    "cn_year": year,
                    "legacy_mask": int(code in legacy),
                    **rows.get(code, {
                        "coverage": "invalid_hs2012", "strict_include": 0, "inclusive_include": 0,
                    }),
                })


if __name__ == "__main__":
    main()
