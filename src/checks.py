"""Data checks run on every build.

Flags are warnings for a person to review. Published numbers are never changed.
"""

import pandas as pd

from src.states import STATES

# Thousands of dollars per unit. State figures in these files sit well inside this range.
VALUE_PER_UNIT_RANGE = (70, 600)
SIZE_LABELS = {"units_1u": "1-unit", "units_2u": "2-unit", "units_3_4u": "3-4 unit", "units_5u": "5+ unit"}


def permit_flags(annual: pd.DataFrame, ytd: pd.DataFrame) -> pd.DataFrame:
    """Compare each annual file with the January-August file of the same year."""
    both = annual.merge(ytd, on=["state_fips", "year"], suffixes=("", "_ytd"))
    flags = []

    def add(check, row, detail):
        flags.append({"check": check, "state_fips": row.state_fips, "year": row.year, "detail": detail})

    for row in both.itertuples():
        if row.units_total_ytd > row.units_total:
            add("ytd_exceeds_annual", row, f"Jan-Aug {row.units_total_ytd} units, full year {row.units_total}")
        for column, label in SIZE_LABELS.items():
            part, full = getattr(row, f"{column}_ytd"), getattr(row, column)
            # Small gaps are common; report only large ones.
            if part - full > 500 and part > 1.1 * full:
                add("ytd_exceeds_annual_by_size", row, f"{label}: Jan-Aug {part} units, full year {full}")
        per_unit = row.permit_value_thousands / row.units_total
        if not VALUE_PER_UNIT_RANGE[0] <= per_unit <= VALUE_PER_UNIT_RANGE[1]:
            add("value_per_unit_out_of_range", row, f"{per_unit:.0f} thousand dollars per unit")

    out = pd.DataFrame(flags, columns=["check", "state_fips", "year", "detail"])
    out = out.merge(STATES[["state_fips", "state_abbr"]], on="state_fips", how="left")
    return out[["check", "state_abbr", "year", "detail"]].sort_values(["year", "state_abbr"])
