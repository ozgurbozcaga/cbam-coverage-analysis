"""Bundle the frozen replication inputs and reference outputs."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = "cbam-replication"

REQUIRED = (
    "README.md", "requirements.txt", "run_pipeline.sh",
    "paper/compile.sh", "paper/cbam_spillovers.tex", "paper/cbam_spillovers.pdf", "paper/references.bib",
    "replication/VALIDATION.md", "replication/source-inputs.sha256", "replication/make_archive.py",
    "replication/check_results.py",
    "data/audit/cbam_timing/README.md", "data/audit/cbam_timing/build_concordances.py",
    "data/audit/cbam_timing/proposal_2021_cn_to_hs2012.csv",
    "data/audit/cbam_timing/enacted_2023_cn_to_hs2012.csv",
    "data/audit/cbam_timing/event_date_register_2016_2024.csv",
    "data/audit/cbam_timing/stage_dates.csv",
    "data/output/cpi_panel.csv", "data/output/cpi_registry_timing.csv", "data/output/controls_panel.csv",
    "data/output/cpi_panel_data_dictionary.csv", "data/output/controls_panel_data_dictionary.csv",
    "data/output/cbam_exposure_avg.csv", "data/output/cbam_exposure_annual.csv",
    "data/output/cbam_exposure_pre_policy.csv",
    "data/output/bruegel_replication/bruegel_exposure_annual.csv",
    "data/output/bruegel_replication/bruegel_exposure_avg.csv",
    "data/output/timing/table_main.csv", "data/output/timing/cumulative.csv",
    "data/output/layer_b/cox_montenegro_sensitivity.csv",
    "data/output/bruegel_replication/table_a2_country_clustered.csv",
)
OUTPUT_GROUPS = ("layer_a", "layer_b", "layer_c", "layer_d", "layer_e", "timing", "bruegel_replication")
ARCHIVED_OUTPUTS = {"replication_report.md", "table_a1_comparison.csv", "table_rc7_income_groups.csv"}


def archive_files():
    files = {ROOT / filename for filename in REQUIRED}
    files.update((ROOT / "src").glob("*.py"))
    files.update((ROOT / "paper/figures").glob("km_*.png"))
    for group in OUTPUT_GROUPS:
        files.update(
            path for path in (ROOT / "data/output" / group).iterdir()
            if path.suffix in {".csv", ".png", ".md"} and path.name not in ARCHIVED_OUTPUTS
        )
    for path in sorted(files):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular package file at {path.relative_to(ROOT)}.")
        yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    files = list(archive_files())
    args.archive.parent.mkdir(parents=True, exist_ok=True)
    checksums = []
    with ZipFile(args.archive, "x", compression=ZIP_DEFLATED) as archive:
        for path in files:
            name = path.relative_to(ROOT).as_posix()
            content = path.read_bytes()
            archive.writestr(f"{ARCHIVE_ROOT}/{name}", content)
            checksums.append(f"{sha256(content).hexdigest()}  {name}")
        archive.writestr(f"{ARCHIVE_ROOT}/MANIFEST.sha256", "\n".join(checksums) + "\n")
    print(f"Created {args.archive} with {len(checksums)} files and a SHA-256 manifest.")


if __name__ == "__main__":
    main()
