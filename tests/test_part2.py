import pandas as pd
import pytest

from src.part2 import build_full_table, estimate_year
from src.sources import DATA_DIR


def permits(single, multi, value):
    return pd.DataFrame(
        {"state_fips": ["01"], "units_single_family": [single], "units_multi_family": [multi], "permit_value_thousands": [value]}
    )


def test_estimate_adds_last_years_remainder():
    out = estimate_year(permits(100, 10, 1000), permits(150, 30, 1800), permits(90, 20, 1100)).iloc[0]
    assert (out.units_single_family, out.units_multi_family, out.units_total) == (160, 20, 180)


def test_negative_remainder_counts_as_zero():
    out = estimate_year(permits(100, 10, 1000), permits(50, 5, 500), permits(90, 20, 1100)).iloc[0]
    assert (out.units_total, out.permit_value_thousands) == (110, 1000)


@pytest.fixture(scope="module")
def table():
    return build_full_table(DATA_DIR / "fhfa" / "2026-10-20")[0]


def test_2026_rows(table):
    rows = table[table["year"] == 2026]
    assert len(table) == 612 and len(rows) == 51
    assert (rows["permits_status"] == "estimated").all()
    assert rows[["hpi_annual_avg", "population", "units_per_1k_pop"]].isna().all().all()
    assert (rows["units_total"] == rows["units_single_family"] + rows["units_multi_family"]).all()
