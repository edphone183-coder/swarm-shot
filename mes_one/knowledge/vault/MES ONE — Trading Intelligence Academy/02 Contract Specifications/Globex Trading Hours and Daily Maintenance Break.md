---
title: "Globex Trading Hours and Daily Maintenance Break"
type: specification
tags: [trading-hours, globex, sessions, cme]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
  - https://www.cmegroup.com/trading-hours
  - https://www.cmegroup.com/trading/equity-index/fairvaluefaq.html
related: ["[[Global Trading Sessions and Time Zones]]", "[[Daylight Saving Mismatch Weeks]]", "[[Mark-to-Market and Daily Settlement]]", "[[Time-Based Exits and End-of-Day Flattening]]"]
testable_hypothesis: "n/a"
---

# Globex Trading Hours and Daily Maintenance Break

## Definition

CME Globex lists equity index futures from **Sunday 6:00 p.m. to Friday 5:00 p.m. Eastern Time**, with a **daily maintenance period from 5:00 p.m. to 6:00 p.m. ET** (4:00-5:00 p.m. Central). A Globex "trade date" therefore starts at 6:00 p.m. ET on the previous calendar evening.

## In simple English

The market is open about 23 hours a day, five days a week. It shuts for one hour each afternoon, New York time, and all weekend from Friday 5 p.m. to Sunday 6 p.m.

## Mathematical definition

In exchange-local Central Time the session is 17:00 (previous day) to 16:00. A bar timestamp `t` (ET) belongs to trade date `D` if `18:00 on D-1 <= t < 17:00 on D` (with Sunday evening belonging to Monday's trade date).

![[session-clock-23h.svg]]

## How to recognise it

- No trades or quotes between 17:00 and 18:00 ET on weekdays.
- A price gap is possible across the maintenance break and, more often, across the weekend.
- The daily settlement price is fixed from trading at 3:59:30-4:00:00 p.m. ET, **one hour before** the session actually closes. See [[Mark-to-Market and Daily Settlement]].

## What it may indicate

Nothing by itself. It defines the clock on which every session-based concept ([[Kill Zones]], [[Opening Range and Opening Range Breakout]]) must be computed.

## When it fails

- **Holidays.** CME publishes holiday schedules with early halts and late re-opens for equity products. Dates must be taken from the official calendar; see the file `data/economic/cme_equity_holidays_note.md`. Historic CME notices describe equity index products halting mid-day on US holidays and resuming in the evening.
- **History.** An older CME page describes a 3:15-3:30 p.m. CT trading halt and a 4:15 p.m. ET settlement; these belong to an earlier regime. The date of the change is **UNVERIFIED** here, so historical data before roughly 2021 needs its own session template.
- **Time zones.** Globex hours are fixed in US Central/Eastern time. Seen from London or Tokyo, they shift by an hour during the [[Daylight Saving Mismatch Weeks]].

## Relevant timeframes and sessions

All. The simulator should store timestamps in UTC and derive ET with a proper time-zone database, never with a fixed offset.

## Entry, stop and target implications

Positions held through 5:00 p.m. ET are exposed to the maintenance gap, and resting stop orders cannot be executed while the market is closed. A stop can therefore fill far beyond its trigger at 6:00 p.m.

## Risk implications

Brokers usually require the larger overnight (exchange) margin for positions held past their day-trade cut-off, which is typically shortly before 5:00 p.m. ET (broker-specific; UNVERIFIED). See [[Futures Margin and Leverage]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment (the host is outside the session's network allow-list). The facts below were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages, which quote the pages' text. Re-check against the live page before relying on any figure.

## Experimental results

No project experiments yet.

## Open questions

- Exact historical dates of session-template changes (removal of the 3:15 p.m. CT halt; settlement moving to 4:00 p.m. ET).
