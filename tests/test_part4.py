import pandas as pd

from src.part4 import score


def test_score_is_growth_per_unit_built():
    rows = []
    for state, end_price, units in (("AA", 150.0, 10), ("BB", 150.0, 20)):
        for year in range(2015, 2025):
            rows.append((state, state, year, end_price if year == 2024 else 100.0, units, 1000))
    table = pd.DataFrame(rows, columns=["state_abbr", "state_name", "year", "hpi_annual_avg", "units_total", "population"])
    out = score(table)
    # Same growth, half the building: AA ranks first. 9 years x 10 units per 1,000 residents = 90.
    assert list(out["state_abbr"]) == ["AA", "BB"]
    assert out.loc[0, "units_per_1k_residents"] == 90
    assert round(out.loc[0, "score"], 4) == round(50 / 90, 4)
