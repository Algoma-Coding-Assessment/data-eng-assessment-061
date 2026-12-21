"""Public format checks for the table. Run `python -m src.part1` (and `src.part2`) first.

Passing these is necessary but not sufficient. Reviewers run additional checks.
"""

from pathlib import Path

import pandas as pd
import pytest

OUTPUT = Path(__file__).resolve().parent.parent / "output"
EXPECTED_COLUMNS = [
    "state_abbr",
    "state_fips",
    "state_name",
    "year",
    "hpi_annual_avg",
    "hpi_yoy_pct",
    "units_total",
    "units_single_family",
    "units_multi_family",
    "permit_value_thousands",
    "permits_status",
    "population",
    "units_per_1k_pop",
]


@pytest.fixture(scope="module")
def result() -> pd.DataFrame:
    return pd.read_csv(OUTPUT / "state_year.csv", dtype={"state_fips": str})


def test_columns(result):
    assert list(result.columns) == EXPECTED_COLUMNS


def test_one_row_per_state_year(result):
    assert not result.duplicated(["state_abbr", "year"]).any()
    assert result["state_abbr"].nunique() == 51
    assert sorted(result["year"].unique()) in (list(range(2015, 2026)), list(range(2015, 2027)))


def test_state_fips_is_two_char_string(result):
    assert result["state_fips"].str.fullmatch(r"\d{2}").all()


def test_unit_mix_adds_up(result):
    assert (result["units_single_family"] + result["units_multi_family"] == result["units_total"]).all()


def test_permits_status_values(result):
    assert set(result["permits_status"]) <= {"reported", "estimated"}


def test_spot_check_alabama_2025(result):
    row = result.set_index(["state_abbr", "year"]).loc[("AL", 2025)]
    assert row["units_total"] == 19061
    assert row["units_single_family"] == 15402
