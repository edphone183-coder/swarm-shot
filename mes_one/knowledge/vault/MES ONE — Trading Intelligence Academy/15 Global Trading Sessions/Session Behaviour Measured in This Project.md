---
title: "Session Behaviour Measured in This Project"
type: finding
tags: [sessions, volatility, costs, measured]
evidence_grade: B
status: measured-in-simulation
available_from: 2026-12-18
sources:
  - reports/cycle_004/results.json
related: ["[[Global Trading Sessions and Time Zones]]", "[[Intraday Volume and Volatility Seasonality]]", "[[Daylight Saving Mismatch Weeks]]"]
testable_hypothesis: "The noise-band rule in New York hours stays profitable after costs on NQ 2022-2025 (sealed data, one test)."
---

# Session Behaviour Measured in This Project

## In simple English

The futures market is open about 23 hours a day, but it is three different markets depending on who is awake.
Asia hours are quiet, London hours are busier, New York hours are the busiest by far. The bot now knows which
session it is in and keeps a separate score for each rule in each session.

## What was measured (third-party data, unverified, simulation only)

| Session (New York time) | NQ one-minute move | NQ volume per minute | ES one-minute move | ES volume per minute |
|---|---|---|---|---|
| Asia 18:00-03:00 | 7.3 ticks | 53 | 3.0 ticks | 139 |
| London 03:00-09:30 | 9.8 ticks | 121 | 5.0 ticks | 468 |
| New York 09:30-16:00 | 19.5 ticks | 760 | 9.6 ticks | 3,222 |

NQ 2015-2021, ES 2020-11 to 2024-02.

## What it means for trading

- **Quiet is expensive.** A $7 round trip is 14 ticks on the micro Nasdaq contract: about two minutes of movement
  in Asia hours, about forty seconds in New York hours. The same rule pays a larger share of each move at night.
- **Breakouts need company.** Both entry rules lost in Asia hours on both datasets. The best results were in New
  York hours.
- **Adapting means measuring in units of recent movement,** not in fixed points. Stops and distances are expressed
  in ATR, and the learner sees how today's session compares with the same session's last 20 days.

## Limits

Session boundaries are fixed in New York time and ignore clock-change mismatch weeks. Night-time costs were
assumed equal to daytime costs, which flatters the night results. Nothing here is a trading recommendation.
