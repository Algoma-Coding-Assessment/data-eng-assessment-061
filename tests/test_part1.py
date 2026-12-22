"""Tests for the decisions that most affect the numbers. They build from data/, not output/."""

import pandas as pd
import pytest

from src.part1 import annual_hpi, build_table
from src.sources import DATA_DIR


@pytest.fixture(scope="module")
def february():
    table, flags = build_table(DATA_DIR / "fhfa" / "2026-02-04")
    return table.set_index(["state_abbr", "year"]), flags


def test_incomplete_year_has_no_annual_price(february):
    table, _ = february
    assert table.xs(2025, level="year")["hpi_annual_avg"].isna().all()
    assert table.xs(2024, level="year")["hpi_annual_avg"].notna().all()


def test_first_year_change_uses_earlier_history(february):
    table, _ = february
    assert table.xs(2015, level="year")["hpi_yoy_pct"].notna().all()


def test_yoy_is_empty_next_to_an_incomplete_year():
    quarters = [(2020, q) for q in (1, 2, 3, 4)] + [(2021, q) for q in (1, 2, 3)] + [(2022, q) for q in (1, 2, 3, 4)]
    quarterly = pd.DataFrame(quarters, columns=["year", "quarter"]).assign(state_abbr="AL", index_sa=100.0)
    result = annual_hpi(quarterly).set_index("year")
    assert result.loc[[2021, 2022], "hpi_yoy_pct"].isna().all()


def test_known_anomalies_are_flagged_and_left_unchanged(february):
    table, flags = february
    assert set(zip(flags["state_abbr"], flags["year"])) == {("MI", 2016), ("AK", 2022)}
    assert table.loc[("AK", 2022), "units_total"] == 578


def test_later_release_fills_2025():
    table, _ = build_table(DATA_DIR / "fhfa" / "2026-07-14")
    assert len(table) == 561
    assert table["hpi_annual_avg"].notna().all()
