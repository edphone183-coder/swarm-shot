---
title: "US Economic Releases - CPI NFP PCE GDP ISM Claims"
type: concept
tags: [economic-calendar, cpi, nfp, macro, event-risk]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.bls.gov/schedule/news_release/empsit.htm
  - https://www.bls.gov/schedule/2026/home.htm
  - https://www.bls.gov/bls/2025-lapse-revised-release-dates.htm
  - https://www.bea.gov/news/schedule
  - https://www.ismworld.org/supply-management-news-and-reports/reports/rob-report-calendar/
  - https://www.dol.gov/ui/data.pdf
  - https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
related: ["[[Macro Announcement Effects on E-mini Futures]]", "[[FOMC Meetings and the Pre-FOMC Drift]]", "[[Data Revisions and Vintages - ALFRED]]", "[[Kill Zones]]"]
testable_hypothesis: "n/a"
---

# US Economic Releases - CPI NFP PCE GDP ISM Claims

## Definition

The scheduled US releases most relevant to equity index futures, with publisher and official release time:

| Release | What it measures | Publisher | Usual time (ET) | Status |
|---|---|---|---|---|
| **Employment Situation** (non-farm payrolls, "NFP") | Monthly jobs, unemployment rate, earnings | Bureau of Labor Statistics (BLS) | 8:30 a.m., usually a Friday | verified |
| **Consumer Price Index (CPI)** | Monthly consumer inflation | BLS | 8:30 a.m. | verified |
| **Personal Income and Outlays** (contains the **PCE price index**) | Monthly income, spending and the Fed's preferred inflation gauge | Bureau of Economic Analysis (BEA) | 8:30 a.m. | verified |
| **Gross Domestic Product (GDP)** | Quarterly output; several estimates per quarter | BEA | 8:30 a.m. | verified |
| **ISM Manufacturing PMI** | Monthly survey of purchasing managers | Institute for Supply Management | 10:00 a.m., first business day of the month | verified via ISM pages and calendars |
| **ISM Services PMI** | Same, services sector | ISM | 10:00 a.m., third business day | verified via ISM pages |
| **Initial jobless claims** | Weekly new unemployment-insurance claims | Department of Labor | 8:30 a.m., Thursdays | verified |
| **FOMC statement** | Interest-rate decision | Federal Reserve | 2:00 p.m., eight scheduled meetings a year | verified |

## In simple English

These are the regular "report cards" on the US economy. Each comes out at a fixed, pre-announced time. Traders care about them because they shape expectations of interest rates and growth.

## Mathematical definition

What moves prices is the **surprise**: `actual - consensus forecast`. See [[Macro Announcement Effects on E-mini Futures]] for the standardised form. A release exactly in line with consensus often produces little net move however large the number.

## How to recognise it

From the publishers' official schedules: BLS and BEA publish release calendars a year ahead; ISM follows a business-day rule; the Fed publishes meeting calendars.

## What it may indicate

Elevated volatility in the minutes around the release.

## When it fails

- **Schedules move.** After lapses in US government appropriations in 2025 and 2026, BLS and BEA rescheduled releases: for example the January 2026 Employment Situation moved from Friday 6 February to Wednesday 11 February 2026, and BEA released two months of Personal Income and Outlays on 22 January 2026 at 10:00 a.m. A calendar built from "first Friday" rules would be wrong on those dates.
- ISM dates shift around holidays.
- Third-party calendars sometimes list estimated, not official, dates.
- The numbers are **revised**; see [[Data Revisions and Vintages - ALFRED]].

## Relevant timeframes and sessions

8:30 a.m. ET is one hour before the cash open, so reactions occur in the futures market first. 8:30 a.m. ET is 1:30 p.m. in London for most of the year and 12:30 p.m. during the [[Daylight Saving Mismatch Weeks]].

## Entry, stop and target implications

The simulator needs a point-in-time event calendar (scheduled time as known beforehand) to implement blackout windows without look-ahead.

## Risk implications

Tier-one releases (jobs, CPI, FOMC) are the main scheduled sources of gap-like moves in MES during otherwise thin pre-open trading.

## Evidence and sources

Release times verified through search extracts of bls.gov, bea.gov, dol.gov, ismworld.org and federalreserve.gov on 2026-12-18. This project stores only FOMC dates so far; no CPI or NFP date file has been built.

## Experimental results

No project experiments yet.

## Open questions

- Build verified historical calendars for CPI, Employment Situation and PCE (2019 onward), including rescheduled dates.
- Source of historical consensus forecasts with timestamps.
