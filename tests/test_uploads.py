"""A bad release is rejected while reading, before anything in the database is touched."""

import pandas as pd
import pytest

from src.sources import DATA_DIR, read_hpi


@pytest.fixture(scope="module")
def good():
    raw = pd.read_csv(DATA_DIR / "fhfa" / "2026-02-04" / "hpi_master.csv", low_memory=False)
    return raw[(raw.hpi_type == "traditional") & (raw.hpi_flavor == "purchase-only") & (raw.level == "State")]


def rejected(tmp_path, frame, message):
    frame.to_csv(tmp_path / "hpi_master.csv", index=False)
    with pytest.raises(ValueError, match=message):
        read_hpi(tmp_path)


def test_blank_value_is_rejected(tmp_path, good):
    bad = good.copy()
    bad.iloc[0, bad.columns.get_loc("index_sa")] = None
    rejected(tmp_path, bad, "blank")


def test_duplicate_row_is_rejected(tmp_path, good):
    rejected(tmp_path, pd.concat([good, good.head(1)]), "more than one")


def test_missing_state_is_rejected(tmp_path, good):
    rejected(tmp_path, good[good.place_id != "WY"], "expected 51 states")
