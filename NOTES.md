# Notes

## Run it

```
docker compose up -d
pip install -r requirements.txt
python -m src.part1                      # table, 2015-2025
python -m src.part2                      # adds 2026
python -m src.part3 data/fhfa/2026-10-20 # load one release (repeat per release)
python -m src.part4                      # rankings
python -m src.backtest                   # accuracy of the 2026 estimate
pytest
```

## Decisions that affect the numbers

| Choice | Why | Rejected |
|---|---|---|
| A year without four quarters has no annual price or change | The default release stops at 2025 Q3, which is not enough information to make a definitive claim about the year | Averaging the quarters available (moves 2025 by up to 0.9%); estimating Q4 from past Q3-to-Q4 changes (typical error 0.26% on 2000-2024, but no better than the plain average for 2025 once revisions are included) |
| Yearly change uses the full history | 2015 needs 2014 | Filtering to 2015 first |
| Only purchase-only, seasonally adjusted, quarterly state rows | The file holds several indexes; adding expanded-data moves 2025 by -12% (AL) to +31% (HI) | Filtering on state and year alone |
| Permit totals include Census estimates | They cover places that did not report; reported-only is 16% lower for AL 2025 | The `rep` columns |
| Explicit list of 51 FIPS codes, reconciled to Census division totals | Files mix in totals and territories whose codes change | `FIPS <= 56` |
| Population: Vintage 2020 for 2015-2019, Vintage 2025 from 2020 | Both are published figures | Smoothing the break myself |
| 2026 permits = Jan-Aug 2026 + (2025 full year - Jan-Aug 2025) | Lowest error of three methods (below) | x 12/8; dividing by the 3-year Jan-Aug share |
| 2026 population, per-1,000 and annual price are empty | We do not have enough information: nothing published covers the year. The cost is that 2026 building per resident cannot be compared across states | Projecting them |
| Suspect values are flagged, never changed | Every number still traces to its file | Correcting or dropping them |
| `hpi_revisions` lists every quarter in both newest releases, changed or not | Trend analysis needs the complete series from both releases, with no gaps. The name comes from the README; filter on `old_index_sa <> new_index_sa` for changes only | Changed rows only |

Why the revisions view keeps unchanged quarters: to measure how much history changes, you need the values that did not change too. Without them you cannot tell how often revisions happen, or whether a missing quarter was unchanged or absent. From July to October, 6,482 of 7,191 shared quarters changed. The median revision is 0.025% across all of them and 0.030% across changed ones only, so listing changes alone overstates it by about a fifth.

2026 estimate, backtest on 2018-2025 (absolute error in total units by state):

| Method | Median | 90th percentile | Worst |
|---|---|---|---|
| Add prior Sep-Dec (used) | 4.9% | 13.6% | 150% |
| Jan-Aug x 12/8 | 5.2% | 14.0% | 165% |
| Divide by 3-year Jan-Aug share | 5.5% | 14.8% | 167% |

The methods are close. Treat a single state's estimate with caution.

## Upload rules

A release is rejected, and the stored data left as it was, if the state index has a blank value, two values for one state and quarter, or fewer than 51 states. The database also enforces unique keys and required values. Nothing is silently dropped or deduplicated, because that would hide a problem in the source. Empty annual price and 2026 population are intended and allowed.

Structural checks cannot tell that a plausible value sits on the wrong date, so loading also checks content:

| Upload | Rule |
|---|---|
| A date already stored | Every value must match by state, year and quarter; then nothing is written |
| A new date | Against the stored releases on either side: no value differs by more than 3%, and no quarter disappears |
| A date loaded for the first time | No quarter may end after the folder date |

A rejected upload writes nothing. `--replace` overrides the checks on purpose. I chose rejecting over warning because a bad file would otherwise be stored as history; the cost is that a genuine but unusual release waits for a person. The limit is 3% because real releases differ by up to 1.8% from one to the next and 2.2% when one is skipped, so 2% would have rejected real data. It rests on three releases; a genuine FHFA restatement could exceed it.

A test confirms that a file with its values moved one year later is rejected, but the check does not catch every bad value: where prices barely moved, a misplaced value looks right. The first release loaded has nothing to compare with.

## Rare errors and their reach

A bad source value affects one market, and its reach grows with the number of briefs. As Algoma grows from a small customer base to thousands of customers, errors that look small can reach many of them, so their impact should be estimated and measured. Data integrity and reliability will matter more with every new customer.

- **Alaska 2022:** 578 units for the full year, 1,022 for January-August. It is 1 of 561 state-years. With 578, building fell 63% from 2021; with 1,022, 34%. The files do not say which figure is wrong.
- **Puerto Rico 2022 permit value:** 559,089,380 thousand dollars for 3,999 units, about $140 million per home. It looks like dollars entered as thousands, which the files do not confirm. It is outside this table, but any Puerto Rico product would overstate value about 1,000 times.
- **Michigan 2016, 5+ unit buildings:** 6,344 for January-August, 5,102 for the year.
- If 10,000 briefs a month each cover one state and use 2022, the Alaska value reaches about 22 of them (briefs spread like population) to 196 (spread evenly). Both are assumptions, not client data.

The build writes such cases to `output/data_quality_flags.csv`. A product should show the warning beside the number.

## What the table cannot tell an analyst

- Anything below state level: a state average says nothing about a parcel or town.
- Permits are approvals, not completed homes, and say nothing about demand.
- The population series changes at 2020. The two disagree for that year by up to 5.9% (DC), so 2019 to 2020 changes are not comparable.
- Census and population files are not versioned here. A snapshot holds what they said when it was loaded, so reloading after a Census revision would change it. Only FHFA history is tracked.
- 2026 is an estimate.

## Part 4: the answer

**Rhode Island, then Connecticut, Michigan, Ohio and Illinois** (`output/rankings.csv`).

The score is price growth from 2015 to 2024 divided by units permitted in 2016-2024 per 1,000 residents of 2015. Rhode Island: 112% growth on 11 units per 1,000.

**Does it depend on the release?** Not materially. To 2024, the top 10 is the same in all three releases and four states move one place under the February release. To 2025 (July and October), the top 10 also matches between releases. The February release cannot be ranked to 2025.

**It does depend on the definition.** The ratio favors states that build little. Measuring growth above the trend for that much building (`rank_trend_residual`) keeps Rhode Island first but moves Idaho from 41st to 2nd and Connecticut from 2nd to 25th. I chose the ratio because it answers the question as worded and is easy to explain. I rejected ranking on price growth alone: it ignores building, and its top 10 shares no state with the ratio's.

## Running it on a schedule

- After each FHFA publication, save the file to `data/fhfa/<retrieval date>/`; never overwrite a folder. Run `part3` for it, then `part4`.
- Fail the job on the hard checks (missing states, duplicate index rows, permit totals not matching divisions). Send flags to a person.
- Reloading a date is safe: it is one transaction and gives the same rows.
- `YEARS` and `ESTIMATE_YEAR` are fixed in code and need changing when the 2026 annual file arrives.
- Version the Census files by retrieval date before relying on this for history.

## How I used AI

I used an AI coding assistant to profile the source files, write the code and tests, backtest the estimation methods and draft the documentation. I set the direction and made the judgment calls: what to leave empty, how to rank states, what the revisions view holds and when a new upload should be rejected. I also asked it to focus on rare source errors and their effect as usage grows.

**Where I overruled it:** for reloading data, the AI's approach relied on structural checks (blanks, duplicates, missing states) and, when I questioned it, on matching a reload of the same date. I asked for content checks as well. The success of the platform depends on accurate data, to detect trends and analyze them across uniform date and time aggregations. It is not enough for the region and the number to be correct: if the date is wrong, customers receive incorrect and misleading information, which weakens the business intelligence that Algoma provides.

The content checks under Upload rules came from this. They do not catch every bad value, and a genuine large restatement needs a person to approve it.
