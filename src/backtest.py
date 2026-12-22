"""How accurate would each estimation method have been for 2018-2025?

    python -m src.backtest
"""

import pandas as pd

from src.part2 import estimate_year
from src.sources import DATA_DIR, read_permits

YEARS = range(2018, 2026)


def units(kind: str, year: int) -> pd.DataFrame:
    name = f"st{year}a.txt" if kind == "annual" else f"st{year % 100:02d}08y.txt"
    return read_permits(DATA_DIR / "census" / "bps" / kind / name)[0]


def total(frame: pd.DataFrame) -> pd.Series:
    return frame.set_index("state_fips")["units_total"].sort_index()


def main() -> None:
    errors: dict[str, list[pd.Series]] = {}
    for year in YEARS:
        actual, ytd = total(units("annual", year)), total(units("ytd", year))
        history = range(year - 3, year)
        share = sum(total(units("ytd", y)) for y in history) / sum(total(units("annual", y)) for y in history)
        predictions = {
            "add prior Sep-Dec (used)": total(
                estimate_year(units("ytd", year), units("annual", year - 1), units("ytd", year - 1))
            ),
            "Jan-Aug x 12/8": ytd * 1.5,
            "divide by 3-year Jan-Aug share": ytd / share,
        }
        for name, predicted in predictions.items():
            errors.setdefault(name, []).append((predicted / actual - 1).abs())

    print(f"Absolute error in total units by state, {YEARS[0]}-{YEARS[-1]}")
    for name, parts in errors.items():
        all_errors = pd.concat(parts)
        print(f"  {name:32s} median {all_errors.median():.1%}  90th pct {all_errors.quantile(0.9):.1%}  worst {all_errors.max():.0%}")


if __name__ == "__main__":
    main()
