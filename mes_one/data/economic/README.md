# data/economic — verified reference data

Written 2026-12-18 by the research/knowledge arm. Simulation and research use only.

## How verification was done (read this first)

Direct page fetches of `www.federalreserve.gov` and `www.cmegroup.com` were **blocked** by the session's network settings. Everything below was checked through web-search extracts restricted to those domains, on 2026-12-18. That is weaker than reading the full page. Before relying on this file for event filters, re-check each year against the Federal Reserve calendar once the hosts are allowed.

## fomc_meetings.csv

Columns: `date,statement_time_et,has_sep,source_url`. 63 rows, 2019 to 2026, 31 with `has_sep=1`.

- `date` is the final day of each **scheduled** FOMC meeting (the statement day).
- `source_url` is the year-level Federal Reserve page seen in search results: the historical page for 2019 and 2020, the tentative-schedule press release for 2021 to 2025, and the current calendar page for 2026.

### What was verified

- All 63 dates appeared in federalreserve.gov search extracts (calendar pages, press-conference pages, projection-material pages or minutes press releases).
- Two meetings ended on a Thursday, not a Wednesday: 2020-11-05 and 2024-11-07.
- The scheduled 17-18 March 2020 meeting was cancelled. It has no row, so 2020 has seven rows and no March projections.

### What is weaker or not verified

- **2021-04-28 and 2021-07-28** were seen only in the tentative schedule press release, not on a per-meeting page.
- **`statement_time_et` = 14:00** is the standing convention. A 2:00 p.m. release time was seen explicitly only for some meetings (2020-07-29, 2020-12-16, 2021-09-22, 2021-12-15, the four 2023 projection releases, the 2024 projection releases, 2026-06-17, 2026-12-09). For the rest it is assumed. UNVERIFIED per row.
- **`has_sep`**: `1` for March, June, September and December meetings. Projection pages were seen directly for most of these; September 2022 and March 2025 were seen only as comparison rows in later tables. `has_sep=0` is inferred from the absence of projection materials, not from a positive statement.
- **Press conference start time** (commonly 2:30 p.m. ET): UNVERIFIED, not in the file.
- **Excluded on purpose**: unscheduled meetings, conference calls and notation votes (for example 4 October 2019, 3 and 15 March 2020, 22 August 2025). A simulator that needs every policy surprise must add these from the historical pages.

## What is missing from this directory

- CPI, Employment Situation, PCE, GDP, ISM and jobless-claims release calendars. No dates were collected; several 2025-26 releases were rescheduled, so they must come from the agencies' own schedules (bls.gov, bea.gov), never from a rule of thumb.
- Consensus forecasts and first-release (vintage) values. See the vault note "Data Revisions and Vintages - ALFRED".
- A CME holiday file. No holiday dates were written because none were verified line by line. The official calendar was located in search results at `https://www.cmegroup.com/trading-hours` and `https://cmegroup.com/tools-information/holiday-calendar.html`; take equity-index holiday hours from there.
- FOMC years before 2019 and after 2026.
