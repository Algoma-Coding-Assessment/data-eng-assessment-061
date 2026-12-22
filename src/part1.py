"""Part 1: a state-by-year table analysts can trust.

    python -m src.part1 [release_dir]
"""

import sys
from pathlib import Path

import pandas as pd

from src.checks import permit_flags
from src.sources import DATA_DIR, read_hpi, read_permits, read_population
from src.states import STATES

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "output"
DEFAULT_RELEASE = DATA_DIR / "fhfa" / "2026-02-04"
YEARS = range(2015, 2026)

COLUMNS = [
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


def annual_hpi(quarterly: pd.DataFrame) -> pd.DataFrame:
    """Annual average and yearly change. A year without all four quarters has neither.

    Uses every year in the release, so that 2015 can be compared with 2014.
    """
    by_year = quarterly.groupby(["state_abbr", "year"])["index_sa"].agg(["mean", "count"]).reset_index()
    by_year["hpi_annual_avg"] = by_year["mean"].where(by_year["count"] == 4)

    prior = by_year[["state_abbr", "year", "hpi_annual_avg"]].rename(columns={"hpi_annual_avg": "prior"})
    prior["year"] += 1
    out = by_year.merge(prior, on=["state_abbr", "year"], how="left")
    out["hpi_yoy_pct"] = (out["hpi_annual_avg"] / out["prior"] - 1) * 100
    return out[["state_abbr", "year", "hpi_annual_avg", "hpi_yoy_pct"]]


def load_annual_permits() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Annual permits for YEARS, plus the check flags for those years."""
    bps = DATA_DIR / "census" / "bps"
    annual, ytd = [], []
    for year in YEARS:
        states, division_units = read_permits(bps / "annual" / f"st{year}a.txt")
        if states["units_total"].sum() != division_units:
            raise ValueError(f"{year}: state permit units do not add up to the Census division totals")
        annual.append(states)
        ytd.append(read_permits(bps / "ytd" / f"st{year % 100:02d}08y.txt")[0])
    annual = pd.concat(annual, ignore_index=True)
    return annual, permit_flags(annual, pd.concat(ytd, ignore_index=True))


def build_table(release_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The state-by-year table for one price release, and the data quality flags."""
    permits, flags = load_annual_permits()
    permits["permits_status"] = "reported"

    table = STATES.merge(pd.DataFrame({"year": list(YEARS)}), how="cross")
    table = table.merge(permits, on=["state_fips", "year"], how="left", validate="one_to_one")
    table = table.merge(read_population(), on=["state_fips", "year"], how="left", validate="one_to_one")
    # Left join: a release that lacks a year leaves prices empty instead of dropping the row.
    table = table.merge(
        annual_hpi(read_hpi(release_dir)), on=["state_abbr", "year"], how="left", validate="one_to_one"
    )
    table["units_per_1k_pop"] = table["units_total"] / table["population"] * 1000
    return table[COLUMNS].sort_values(["state_abbr", "year"]).reset_index(drop=True), flags


def write_outputs(table: pd.DataFrame, flags: pd.DataFrame) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    table.to_csv(OUTPUT_DIR / "state_year.csv", index=False)
    flags.to_csv(OUTPUT_DIR / "data_quality_flags.csv", index=False)


def main(release_dir: Path) -> None:
    table, flags = build_table(release_dir)
    write_outputs(table, flags)
    print(f"Wrote {len(table)} rows to {OUTPUT_DIR / 'state_year.csv'}")
    for flag in flags.itertuples():
        print(f"WARNING {flag.check}: {flag.state_abbr} {flag.year}: {flag.detail}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RELEASE)
