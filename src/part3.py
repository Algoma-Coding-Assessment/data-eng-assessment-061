"""Part 3: history.

    python -m src.part3 [release_dir] [--replace]

Builds one release and stores it as a snapshot, in one transaction. Loading the same release
again changes nothing. An upload that fails a content check is rejected; --replace overrides
the checks, after a person has looked at why.
"""

import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from src.content_checks import KEY, ReleaseRejected, against_neighbour, differences, impossible_dates
from src.part1 import COLUMNS, write_outputs
from src.part2 import build_full_table
from src.sources import read_hpi

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
SQL_DIR = REPO_ROOT / "sql"
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://takehome:takehome@localhost:5432/takehome")


def release_date_of(release_dir: Path) -> date:
    """The release folder is named by the date it was retrieved."""
    name = Path(release_dir).resolve().name
    try:
        return date.fromisoformat(name)
    except ValueError:
        raise ValueError(f"release folder must be named YYYY-MM-DD, got {name!r}") from None


def _insert(cursor, table: str, frame: pd.DataFrame) -> None:
    # Plain Python values, with None for missing, so Postgres stores NULL rather than NaN.
    rows = frame.astype(object).where(frame.notna(), None).values.tolist()
    execute_values(cursor, f"INSERT INTO {table} ({', '.join(frame.columns)}) VALUES %s", rows, page_size=1000)


def _fetch(cursor, sql: str, *params) -> pd.DataFrame:
    cursor.execute(sql, params)
    return pd.DataFrame(cursor.fetchall(), columns=[column.name for column in cursor.description])


def _stored_quarters(cursor, release_date: date) -> pd.DataFrame:
    return _fetch(cursor, "SELECT state_abbr, year, quarter, index_sa FROM hpi WHERE release_date = %s", release_date)


def _check(cursor, release_date: date, quarterly: pd.DataFrame, table: pd.DataFrame) -> bool:
    """Raise ReleaseRejected if the upload is implausible. True if it is already stored as is."""
    cursor.execute("SELECT 1 FROM releases WHERE release_date = %s", (release_date,))
    if cursor.fetchone():
        stored_table = _fetch(cursor, f"SELECT {', '.join(COLUMNS)} FROM state_year WHERE release_date = %s", release_date)
        values = differences(_stored_quarters(cursor, release_date), quarterly, KEY)
        rows = differences(stored_table, table[COLUMNS], ["state_abbr", "year"])
        if values or rows:
            raise ReleaseRejected(
                f"{release_date} is already stored and this upload differs: "
                f"{values} quarterly values, {rows} state-year rows"
            )
        return True

    problems = impossible_dates(release_date, quarterly)
    # Compare with the stored releases on either side, so that load order does not matter.
    for sql, upload_is_later in (
        ("SELECT max(release_date) FROM releases WHERE release_date < %s", True),
        ("SELECT min(release_date) FROM releases WHERE release_date > %s", False),
    ):
        cursor.execute(sql, (release_date,))
        other = cursor.fetchone()[0]
        if other is None:
            continue
        stored = _stored_quarters(cursor, other)
        pair = (stored, quarterly) if upload_is_later else (quarterly, stored)
        problems += against_neighbour(*pair, other)
    if problems:
        raise ReleaseRejected(f"{release_date} rejected:\n  " + "\n  ".join(problems))
    return False


def load(connection, release_date: date, quarterly: pd.DataFrame, table: pd.DataFrame, replace: bool = False) -> bool:
    """Store one release. Commits on success and rolls back on any error.

    Returns False if the release was already stored unchanged.
    """
    with connection, connection.cursor() as cursor:
        # Stops two loads running at the same time.
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('hpi_release_load'))")
        cursor.execute((SQL_DIR / "schema.sql").read_text())
        cursor.execute((SQL_DIR / "revisions.sql").read_text())
        if not replace and _check(cursor, release_date, quarterly, table):
            return False
        cursor.execute("DELETE FROM releases WHERE release_date = %s", (release_date,))
        cursor.execute("INSERT INTO releases (release_date) VALUES (%s)", (release_date,))
        _insert(cursor, "hpi", quarterly.assign(release_date=release_date))
        _insert(cursor, "state_year", table.assign(release_date=release_date))
    return True


def main(release_dir: Path, replace: bool = False) -> None:
    release_date = release_date_of(release_dir)
    quarterly = read_hpi(release_dir)
    table, flags = build_full_table(release_dir)
    write_outputs(table, flags)

    connection = psycopg2.connect(DATABASE_URL)
    try:
        stored = load(connection, release_date, quarterly, table, replace)
    except ReleaseRejected as error:
        sys.exit(f"{error}\nNothing was written. Use --replace only after checking why.")
    finally:
        connection.close()
    if stored:
        print(f"Loaded release {release_date}: {len(quarterly)} quarterly values, {len(table)} state-year rows")
    else:
        print(f"Release {release_date} is already stored unchanged")


if __name__ == "__main__":
    arguments = [a for a in sys.argv[1:] if a != "--replace"]
    main(Path(arguments[0]) if arguments else DATA_DIR / "fhfa" / "2026-02-04", "--replace" in sys.argv)
