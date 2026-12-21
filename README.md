# Algoma Data Engineer Take-Home: State Housing Supply and Prices

**Expected time:** 3–4 hours, including time with AI assistants. Please don't spend much more than that. You won't finish everything, so tell us in your PR what you chose to do and what you left out.
**Allowed tools:** anything, including AI assistants.
**Deadline:** Tuesday 2026-12-29, 7am ET

## Background

Our analysts compare house price growth with housing construction, state by state. You're building their table from the public files in `data/`. `data/SOURCES.md` says where each one came from.

## Parts

**Part 1:** A state-by-year table for the 50 states and DC, 2015–2025 (columns below).

**Part 2:** 2026 permits for each state, added to the table.

**Part 3:** Release history. `data/fhfa/` holds three releases, each named by the date it was retrieved.

**Part 4:** Which states have seen the most house price growth relative to how much housing they've built? Does the answer depend on the release?

## What to hand in

- Code that rebuilds everything, matching the interfaces below.
- `NOTES.md`: the decisions that most affect the numbers (what you chose, what you rejected, and why), what the table can't tell an analyst, your Part 4 answer, how you'd run this on a schedule, and how you used AI, including one place you overruled it.
- A pull request from a `submission` branch into `main`, written for a teammate. Commit as you go.

## How we evaluate

We run hidden checks against your code, outputs and database, and read your notes and PR. In the follow-up, you'll walk us through your submission and change it live, screen-shared, without an AI assistant.

## Interfaces (our checks depend on these)

Use Python 3.11+. `docker compose up -d` starts Postgres (set `POSTGRES_PORT` if 5432 is taken). Read `DATABASE_URL`, defaulting to `postgresql://takehome:takehome@localhost:5432/takehome`.

| Command | Does |
| --- | --- |
| `python -m src.part1 [release_dir]` | Builds the table for one FHFA release folder (default `data/fhfa/2026-02-04`) and writes `output/state_year.csv` |
| `python -m src.part2 [release_dir]` | Rewrites the same file with the 2026 rows added |
| `python -m src.part3 [release_dir]` | Builds that release and loads it into Postgres. Running it twice for the same release changes nothing |
| `python -m src.part4` | Writes the Part 4 output |

A later part may run an earlier part's code.

**`output/state_year.csv`:** one row per state per year.

| Column | Meaning |
| --- | --- |
| `state_abbr`, `state_fips`, `state_name` | USPS code, two-digit FIPS (`01`), name |
| `year` | Calendar year |
| `hpi_annual_avg` | The year's average of FHFA's purchase-only, seasonally adjusted state index |
| `hpi_yoy_pct` | Percent change in `hpi_annual_avg` from the prior year (`5.2` means 5.2%) |
| `units_total`, `units_single_family`, `units_multi_family` | Housing units authorized by building permits: total, in 1-unit structures, in 2+ unit structures |
| `permit_value_thousands` | Valuation of that construction, in thousands of dollars |
| `permits_status` | `reported` for figures from an annual Census file, `estimated` for yours |
| `population` | July 1 resident population |
| `units_per_1k_pop` | `units_total` per 1,000 residents |

**Database objects:**

| Object | Returns |
| --- | --- |
| `hpi_as_of(d date)` | `state_abbr, year, quarter, index_sa` from the newest release on or before `d` |
| `state_year_as_of(d date)` | The table above, as built from the newest release on or before `d` |
| `hpi_revisions` | View from `sql/revisions.sql`: at least `state_abbr, year, quarter, old_index_sa, new_index_sa` for the two most recent releases |

**Part 4 output:** `output/rankings.csv` (your answer: one row per state in it, best first, with a `state_abbr` column). Commit it. Don't commit `output/state_year.csv`.

`pytest` runs a few public format checks after `python -m src.part1`.

If something is unclear, decide, write down why, and keep going.
