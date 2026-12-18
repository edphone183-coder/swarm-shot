---
title: "Data Revisions and Vintages - ALFRED"
type: concept
tags: [revisions, vintage, look-ahead, data]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://fred.stlouisfed.org/docs/api/fred/alfred.html
  - https://fred.stlouisfed.org/blog/2021/04/alfred-at-15-archiving-fred-data-since-2006/
related: ["[[US Economic Releases - CPI NFP PCE GDP ISM Claims]]", "[[Macro Announcement Effects on E-mini Futures]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]", "[[Purged K-Fold Cross-Validation and Embargo]]"]
testable_hypothesis: "For any macro feature, the simulator can compare model performance using first-release values against performance using today's revised values; a gap is direct evidence of look-ahead leakage."
---

# Data Revisions and Vintages - ALFRED

## Definition

Economic statistics are **revised** after first publication. A **vintage** is the version of a data series as it stood on a particular date. **ALFRED** (ArchivaL Federal Reserve Economic Data) is the St. Louis Fed's archive of vintages, allowing retrieval of data "as it existed" on past dates.

## In simple English

The jobs number announced this month will be changed next month and again later. If a backtest uses today's corrected numbers for a day in the past, it is using information nobody had at the time.

## Mathematical definition

Each observation has three dates: the period it describes, the `realtime_start` on which a value became known, and the `realtime_end` on which it was superseded. A feature used at time `t` may only use values with `realtime_start <= t < realtime_end`.

Examples from the St. Louis Fed:
- The January 1990 unemployment rate was first reported as 5.3% (2 February 1990) and revised to 5.4% on 8 March 1996, more than six years later.
- The initial estimate for January 2008 payrolls, published 1 February 2008, was a loss of 17,000 jobs; on 7 March 2008 it was revised to a loss of 22,000, and it was revised again later.

ALFRED reports over 350,000 real-time series; coverage of early vintages varies because vintages generally accumulate only from the date a series was added.

## How to recognise it

A macro data file with a single value per period and no "as of" column is a latest-vintage file and is unsafe for backtesting event reactions.

## What it may indicate

Not a signal; a data-integrity requirement.

## When it fails

- ALFRED gives the *published value*, not the market's *consensus forecast*; surprises need a second source.
- Release *time of day* is not in the vintage date; pair it with the official schedule.

## Relevant timeframes and sessions

Any feature built on macro data.

## Entry, stop and target implications

None directly.

## Risk implications

Using revised data typically inflates the apparent predictive power of macro features.

## Evidence and sources

St. Louis Fed documentation and FRED blog, via search extracts.

## Experimental results

No project experiments yet.

## Open questions

- Whether the build environment will be allowed to reach the ALFRED API (network access is currently restricted).
