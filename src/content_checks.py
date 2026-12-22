"""Content checks: is this upload plausible next to what is already stored?

Structural checks cannot see a correct-looking value attached to the wrong date. Comparing
each state and quarter with stored releases can, for a whole file, though not for every value.
"""

from datetime import date

import pandas as pd

KEY = ["state_abbr", "year", "quarter"]
# Real releases move a value by at most 1.8% from one to the next, and 2.2% when one is skipped.
MAX_REVISION_PCT = 3.0


class ReleaseRejected(ValueError):
    """The upload failed a content check. Nothing was written."""


def _examples(frame: pd.DataFrame, columns: list[str]) -> str:
    return "; ".join(" ".join(str(v) for v in row) for row in frame[columns].head(5).itertuples(index=False))


def impossible_dates(release_date: date, quarterly: pd.DataFrame) -> list[str]:
    """A file cannot hold a quarter that had not ended when it was retrieved."""
    last_month = quarterly["quarter"] * 3
    ends = pd.to_datetime({"year": quarterly["year"], "month": last_month, "day": 1}) + pd.offsets.MonthEnd(0)
    late = quarterly[ends > pd.Timestamp(release_date)]
    if late.empty:
        return []
    return [f"{len(late)} values for quarters ending after {release_date}, e.g. {_examples(late, KEY)}"]


def against_neighbour(earlier: pd.DataFrame, later: pd.DataFrame, other: date) -> list[str]:
    """Compare two releases, the earlier one first. `other` names the stored one."""
    both = earlier.merge(later, on=KEY, how="outer", suffixes=("_earlier", "_later"), indicator=True)
    problems = []

    # A later release must keep every quarter of an earlier one. This also covers a file
    # whose latest quarter has gone backwards.
    missing = both[both["_merge"] == "left_only"]
    if not missing.empty:
        problems.append(f"{len(missing)} quarters disappear compared with {other}, e.g. {_examples(missing, KEY)}")

    change = (both["index_sa_later"] / both["index_sa_earlier"] - 1).abs() * 100
    large = both[change > MAX_REVISION_PCT]
    if not large.empty:
        columns = KEY + ["index_sa_earlier", "index_sa_later"]
        problems.append(
            f"{len(large)} values differ from {other} by more than {MAX_REVISION_PCT}%, "
            f"e.g. {_examples(large, columns)}"
        )
    return problems


def differences(stored: pd.DataFrame, new: pd.DataFrame, key: list[str]) -> int:
    """Number of rows that are missing on either side or hold a different value."""
    both = stored.merge(new, on=key, how="outer", suffixes=("_stored", "_new"), indicator=True)
    differs = both["_merge"] != "both"
    for column in (c for c in new.columns if c not in key):
        old, fresh = both[f"{column}_stored"], both[f"{column}_new"]
        if pd.api.types.is_numeric_dtype(new[column]):
            old, fresh = old.astype("float64"), fresh.astype("float64")
            same = ((old - fresh).abs() <= 1e-9 * old.abs().clip(lower=1)) | (old.isna() & fresh.isna())
        else:
            same = old == fresh
        differs |= ~same.fillna(False).astype(bool)
    return int(differs.sum())
