from datetime import date

import pandas as pd

from src.content_checks import against_neighbour, impossible_dates


def quarters(*values):
    return pd.DataFrame([("AL", 2025, q, v) for q, v in enumerate(values, 1)], columns=["state_abbr", "year", "quarter", "index_sa"])


def test_small_revisions_and_new_quarters_pass():
    assert against_neighbour(quarters(100, 101), quarters(100.5, 101, 102), date(2026, 1, 1)) == []


def test_large_change_and_lost_quarter_are_reported():
    problems = against_neighbour(quarters(100, 101, 102), quarters(100, 110), date(2026, 1, 1))
    assert any("disappear" in p for p in problems) and any("more than 3.0%" in p for p in problems)


def test_quarter_that_had_not_ended_is_reported():
    assert impossible_dates(date(2025, 6, 30), quarters(100, 101)) == []
    assert impossible_dates(date(2025, 6, 29), quarters(100, 101)) != []
