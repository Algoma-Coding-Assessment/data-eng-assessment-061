"""Part 4: the answer.

    python -m src.part4

Question: which states have seen the most house price growth relative to how much
housing they have built, and does the answer depend on the release?

Score = price growth, 2015 to 2024 (%) / units permitted 2016-2024 per 1,000 residents.
2024 is the last year that every release has in full.
"""

from pathlib import Path

import pandas as pd

from src.part1 import build_table
from src.sources import DATA_DIR

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "output"
START_YEAR, END_YEAR = 2015, 2024


def score(table: pd.DataFrame, end_year: int = END_YEAR) -> pd.DataFrame:
    """One row per state, best first."""
    by_year = table.set_index(["state_abbr", "year"]).sort_index()
    first = by_year.xs(START_YEAR, level="year")
    last = by_year.xs(end_year, level="year")
    window = table[table["year"].between(START_YEAR + 1, end_year)]

    out = pd.DataFrame({"state_name": first["state_name"]})
    out["price_growth_pct"] = (last["hpi_annual_avg"] / first["hpi_annual_avg"] - 1) * 100
    # One starting population, so the 2020 change of population series has no effect.
    out["units_per_1k_residents"] = window.groupby("state_abbr")["units_total"].sum() / first["population"] * 1000
    out["score"] = out["price_growth_pct"] / out["units_per_1k_residents"]
    if out["score"].isna().any():
        raise ValueError(f"missing prices for {START_YEAR} or {end_year}")
    return out.sort_values(["score", "price_growth_pct"], ascending=False).reset_index()


def residual_order(ranked: pd.DataFrame) -> pd.Series:
    """Alternative measure: growth above the straight-line trend for that much building."""
    x, y = ranked["units_per_1k_residents"], ranked["price_growth_pct"]
    slope = x.cov(y) / x.var()
    residual = y - (y.mean() + slope * (x - x.mean()))
    return residual.rank(ascending=False).astype(int)


def ranks(ranked: pd.DataFrame) -> pd.Series:
    return pd.Series(range(1, len(ranked) + 1), index=ranked["state_abbr"])


def build_rankings() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rankings from the newest release, and how they differ under each release."""
    releases = sorted(p for p in (DATA_DIR / "fhfa").iterdir() if (p / "hpi_master.csv").exists())
    builds = {p.name: build_table(p) for p in releases}
    newest = releases[-1].name
    table, flags = builds[newest]

    out = score(table)
    out.insert(0, "rank", range(1, len(out) + 1))
    for name, (release_table, _) in builds.items():
        out[f"rank_{name}"] = out["state_abbr"].map(ranks(score(release_table)))
    out["rank_trend_residual"] = residual_order(out)
    flagged = flags.groupby("state_abbr")["year"].apply(lambda years: " ".join(map(str, sorted(set(years)))))
    out["suspect_permit_years"] = out["state_abbr"].map(flagged)

    comparison = []
    for name, (release_table, _) in builds.items():
        for end_year in (END_YEAR, END_YEAR + 1):
            if release_table.loc[release_table["year"] == end_year, "hpi_annual_avg"].isna().any():
                continue
            here, base = ranks(score(release_table, end_year)), ranks(score(table, end_year))
            moved = (here - base.reindex(here.index)).abs()
            comparison.append(
                {
                    "release": name,
                    "end_year": end_year,
                    "top_10": " ".join(here.index[:10]),
                    "states_in_a_different_place": int((moved > 0).sum()),
                    "largest_move": int(moved.max()),
                }
            )
    return out, pd.DataFrame(comparison)


def main() -> None:
    rankings, comparison = build_rankings()
    OUTPUT_DIR.mkdir(exist_ok=True)
    rankings.to_csv(OUTPUT_DIR / "rankings.csv", index=False, float_format="%.4f")
    print(rankings.head(10)[["rank", "state_abbr", "price_growth_pct", "units_per_1k_residents", "score"]].to_string(index=False))
    print(f"\nCompared with the newest release:\n{comparison.to_string(index=False)}")


if __name__ == "__main__":
    main()
