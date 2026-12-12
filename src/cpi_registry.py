"""Read the CPI workbook or its frozen timing extract."""

import os

import pandas as pd

from project_inputs import PROJECT_ROOT, source_path


REGISTRY_TIMING_PATH = PROJECT_ROOT / "data/output/cpi_registry_timing.csv"
REGISTRY_TIMING_COLUMNS = [
    "Unique identifier",
    "Type",
    "Start date",
    "End date",
    "Under consideration start",
    "Under development start",
]


def read_cpi_workbook():
    return pd.read_excel(
        source_path("lookup/cpi_list.xlsx", "cpi_list.xlsx"),
        engine="openpyxl",
        sheet_name="Sheet1",
    )


def load_registry_timing():
    if not os.environ.get("CBAM_SOURCE_DIR") and REGISTRY_TIMING_PATH.is_file():
        return pd.read_csv(REGISTRY_TIMING_PATH, usecols=REGISTRY_TIMING_COLUMNS)
    return read_cpi_workbook()[REGISTRY_TIMING_COLUMNS]
