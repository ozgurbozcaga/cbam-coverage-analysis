"""Resolve upstream data and validate the BACI vintage used by the builds."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACI_FIRST_YEAR = 2014
BACI_LAST_YEAR = 2024


def source_path(repo_path: str, upstream_path: str) -> Path:
    source_dir = os.environ.get("CBAM_SOURCE_DIR")
    if source_dir:
        return Path(source_dir).expanduser() / upstream_path
    return PROJECT_ROOT / "data" / repo_path


def baci_files(*, last_year: int = BACI_LAST_YEAR) -> list[str]:
    directory = source_path("baci_hs12_src", "BACI_HS12")
    paths = [
        directory / f"BACI_HS12_Y{year}_V202601.csv"
        for year in range(BACI_FIRST_YEAR, last_year + 1)
    ]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing required BACI files:\n  " + "\n  ".join(missing))
    return [str(path) for path in paths]
