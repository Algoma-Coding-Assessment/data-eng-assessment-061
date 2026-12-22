"""Readers for the three public sources. Each returns a tidy DataFrame."""

import csv
from pathlib import Path

import pandas as pd

from src.states import STATES

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
STATE_FIPS = set(STATES["state_fips"])

# Position of "Bldgs" for 1, 2, 3-4 and 5+ unit structures; each is followed by Units, Value.
# These are the totals including Census estimates, not the later "rep" (reported only) columns.
_SIZE_COLUMNS = {"1u": 5, "2u": 8, "3_4u": 11, "5u": 14}


def read_hpi(release_dir: Path) -> pd.DataFrame:
    """Quarterly purchase-only, seasonally adjusted state index for one release."""
    # Columns differ between releases, so select by name.
    raw = pd.read_csv(Path(release_dir) / "hpi_master.csv", low_memory=False)
    keep = (
        (raw["hpi_type"] == "traditional")
        & (raw["hpi_flavor"] == "purchase-only")
        & (raw["level"] == "State")
        & (raw["frequency"] == "quarterly")
        & raw["place_id"].isin(STATES["state_abbr"])
    )
    hpi = raw.loc[keep, ["place_id", "yr", "period", "index_sa"]]
    hpi.columns = ["state_abbr", "year", "quarter", "index_sa"]
    # Reject rather than drop or deduplicate: either would hide a problem in the upload.
    if hpi.isna().any().any():
        raise ValueError(f"{release_dir}: blank year, quarter or index value in the state index")
    if hpi.duplicated(["state_abbr", "year", "quarter"]).any():
        raise ValueError(f"{release_dir}: more than one index value for a state and quarter")
    if hpi["state_abbr"].nunique() != len(STATES):
        raise ValueError(f"{release_dir}: expected {len(STATES)} states in the price index")
    return hpi.sort_values(["state_abbr", "year", "quarter"]).reset_index(drop=True)


def read_permits(path: Path) -> tuple[pd.DataFrame, int]:
    """One Building Permits Survey state file.

    Returns a row per state, and the units summed over the file's Census division
    totals, which the state rows must add up to.
    """
    with open(path, newline="", encoding="latin-1") as handle:
        rows = [r for r in csv.reader(handle) if len(r) > 16]

    states, division_units = [], 0
    for row in rows:
        year, code = row[0][:4], row[1].strip()
        if code in STATE_FIPS:
            record = {"state_fips": code, "year": int(year)}
            for size, start in _SIZE_COLUMNS.items():
                record[f"units_{size}"] = int(row[start + 1])
                record[f"value_{size}"] = int(row[start + 2])
            states.append(record)
        elif code.startswith("D"):
            division_units += sum(int(row[start + 1]) for start in _SIZE_COLUMNS.values())

    out = pd.DataFrame(states)
    if len(out) != len(STATES) or out["state_fips"].duplicated().any():
        raise ValueError(f"{path}: expected one row for each of the {len(STATES)} states")

    out["units_single_family"] = out["units_1u"]
    out["units_multi_family"] = out["units_2u"] + out["units_3_4u"] + out["units_5u"]
    out["units_total"] = out["units_single_family"] + out["units_multi_family"]
    out["permit_value_thousands"] = sum(out[f"value_{size}"] for size in _SIZE_COLUMNS)
    return out, division_units


def read_population() -> pd.DataFrame:
    """July 1 population: Vintage 2020 for 2010-2019, Vintage 2025 from 2020 on.

    The two vintages disagree about 2020 (DC by 5.9%); see NOTES.md.
    """
    popest = DATA_DIR / "census" / "popest"
    parts = []
    for filename, years in (
        ("nst-est2020-alldata.csv", range(2015, 2020)),
        ("NST-EST2025-ALLDATA.csv", range(2020, 2026)),
    ):
        raw = pd.read_csv(popest / filename, encoding="latin-1", dtype={"STATE": str, "SUMLEV": str})
        states = raw[(raw["SUMLEV"].str.zfill(3) == "040") & raw["STATE"].str.zfill(2).isin(STATE_FIPS)]
        for year in years:
            parts.append(
                pd.DataFrame(
                    {
                        "state_fips": states["STATE"].str.zfill(2),
                        "year": year,
                        "population": states[f"POPESTIMATE{year}"],
                    }
                )
            )
    return pd.concat(parts, ignore_index=True)
