"""Part 2: the current year.

    python -m src.part2 [release_dir]

2026 permits are estimated as January-August 2026 plus what September-December added in 2025.
"""

import sys
from pathlib import Path

import pandas as pd

from src.part1 import COLUMNS, DEFAULT_RELEASE, annual_hpi, build_table, write_outputs
from src.sources import DATA_DIR, read_hpi, read_permits
from src.states import STATES

ESTIMATE_YEAR = 2026
# units_total is derived from the two parts, so the unit mix always adds up.
ESTIMATED = ["units_single_family", "units_multi_family", "permit_value_thousands"]


def estimate_year(ytd: pd.DataFrame, prior_annual: pd.DataFrame, prior_ytd: pd.DataFrame) -> pd.DataFrame:
    """This year's January-August plus last year's September-December, per state.

    A negative remainder (full year below January-August, as in Alaska 2022) counts as zero.
    """
    ytd, prior_annual, prior_ytd = (
        frame.set_index("state_fips")[ESTIMATED].sort_index() for frame in (ytd, prior_annual, prior_ytd)
    )
    out = ytd + (prior_annual - prior_ytd).clip(lower=0)
    out["units_total"] = out["units_single_family"] + out["units_multi_family"]
    return out.astype("int64").reset_index()


def estimate_permits() -> pd.DataFrame:
    bps = DATA_DIR / "census" / "bps"
    prior = ESTIMATE_YEAR - 1
    return estimate_year(
        read_permits(bps / "ytd" / f"st{ESTIMATE_YEAR % 100:02d}08y.txt")[0],
        read_permits(bps / "annual" / f"st{prior}a.txt")[0],
        read_permits(bps / "ytd" / f"st{prior % 100:02d}08y.txt")[0],
    )


def build_full_table(release_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Part 1's table with the estimated year appended."""
    table, flags = build_table(release_dir)

    rows = STATES.merge(estimate_permits(), on="state_fips", validate="one_to_one")
    rows["year"] = ESTIMATE_YEAR
    rows["permits_status"] = "estimated"
    # Same rule as other years: an annual price only if the release has all four quarters.
    rows = rows.merge(annual_hpi(read_hpi(release_dir)), on=["state_abbr", "year"], how="left")
    # Census has published no 2026 population, so these stay empty.
    rows["population"] = pd.NA
    rows["units_per_1k_pop"] = float("nan")

    table["population"] = table["population"].astype("Int64")
    rows["population"] = rows["population"].astype("Int64")
    full = pd.concat([table, rows[COLUMNS]], ignore_index=True)
    return full.sort_values(["state_abbr", "year"]).reset_index(drop=True), flags


def main(release_dir: Path) -> None:
    table, flags = build_full_table(release_dir)
    write_outputs(table, flags)
    print(f"Wrote {len(table)} rows, including estimates for {ESTIMATE_YEAR}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RELEASE)
