"""Database behaviour, in a throwaway schema. Skipped if Postgres is not running."""

from datetime import date

import pandas as pd
import psycopg2
import pytest

from src.content_checks import ReleaseRejected
from src.part2 import build_full_table
from src.part3 import DATABASE_URL, load, release_date_of
from src.sources import DATA_DIR, read_hpi

SCHEMA = "pytest_part3"


@pytest.fixture(scope="module")
def connection():
    try:
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=3)
    except psycopg2.OperationalError:
        pytest.skip("Postgres is not available")
    with conn, conn.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE; CREATE SCHEMA {SCHEMA}; SET search_path TO {SCHEMA}")
    # Newest first, to show that load order does not matter.
    for name in ("2026-10-20", "2026-02-04", "2026-07-14"):
        folder = DATA_DIR / "fhfa" / name
        load(conn, release_date_of(folder), read_hpi(folder), build_full_table(folder)[0])
    yield conn
    with conn, conn.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA {SCHEMA} CASCADE")
    conn.close()


def query(conn, sql, *params):
    with conn, conn.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def snapshot(conn):
    return [query(conn, f"SELECT * FROM {t} ORDER BY 1, 2, 3, 4, 5") for t in ("hpi", "state_year")]


def test_loading_a_release_twice_changes_nothing(connection):
    before = snapshot(connection)
    folder = DATA_DIR / "fhfa" / "2026-07-14"
    assert load(connection, date(2026, 7, 14), read_hpi(folder), build_full_table(folder)[0]) is False
    assert snapshot(connection) == before


def test_same_date_with_a_different_value_is_rejected(connection):
    before = snapshot(connection)
    folder = DATA_DIR / "fhfa" / "2026-07-14"
    quarterly = read_hpi(folder)
    quarterly.loc[0, "index_sa"] += 0.01
    with pytest.raises(ReleaseRejected, match="1 quarterly values"):
        load(connection, date(2026, 7, 14), quarterly, build_full_table(folder)[0])
    assert snapshot(connection) == before


def test_new_release_with_values_on_wrong_dates_is_rejected(connection):
    before = snapshot(connection)
    folder = DATA_DIR / "fhfa" / "2026-10-20"
    quarterly = read_hpi(folder)
    # Every value moved one year later within its state.
    quarterly["index_sa"] = quarterly.groupby("state_abbr")["index_sa"].shift(4).fillna(quarterly["index_sa"])
    with pytest.raises(ReleaseRejected, match="differ from 2026-10-20"):
        load(connection, date(2026, 11, 1), quarterly, build_full_table(folder)[0])
    assert snapshot(connection) == before


@pytest.mark.parametrize(
    "as_of, latest_quarter",
    [
        ("2026-02-03", None),
        ("2026-02-04", (2025, 3)),
        ("2026-07-13", (2025, 3)),
        ("2026-07-14", (2026, 1)),
        ("2030-01-01", (2026, 2)),
    ],
)
def test_as_of_uses_newest_release_on_or_before(connection, as_of, latest_quarter):
    rows = query(connection, "SELECT year, quarter FROM hpi_as_of(%s) ORDER BY 1 DESC, 2 DESC LIMIT 1", as_of)
    assert (rows[0] if rows else None) == latest_quarter


def test_state_year_as_of_has_nulls_not_nans(connection):
    rows = query(connection, "SELECT hpi_annual_avg, population FROM state_year_as_of('2026-02-04') WHERE state_abbr = 'AL' AND year IN (2025, 2026) ORDER BY year")
    assert rows == [(None, 5193088), (None, None)]
    assert query(connection, "SELECT count(*) FROM state_year_as_of('2026-02-04')") == [(612,)]


def test_revisions_compare_the_two_newest_releases(connection):
    assert query(connection, "SELECT DISTINCT old_release_date, new_release_date FROM hpi_revisions") == [(date(2026, 7, 14), date(2026, 10, 20))]
    assert query(connection, "SELECT old_index_sa, new_index_sa FROM hpi_revisions WHERE state_abbr = 'AL' AND year = 2025 AND quarter = 1") == [(364.07, 363.65)]


def test_a_failed_load_leaves_the_old_snapshot(connection):
    before = snapshot(connection)
    folder = DATA_DIR / "fhfa" / "2026-07-14"
    broken = build_full_table(folder)[0]
    broken.loc[0, "units_total"] += 1
    with pytest.raises(psycopg2.errors.CheckViolation):
        load(connection, date(2026, 7, 14), read_hpi(folder), broken, replace=True)
    assert snapshot(connection) == before
