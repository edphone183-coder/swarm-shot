---
title: "Time-Based Exits and End-of-Day Flattening"
type: method
tags: [exits, time-stop, end-of-day, risk]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
  - https://profiles.wustl.edu/en/publications/market-intraday-momentum/
related: ["[[Take-Profit Targets and Reward-to-Risk Constraints]]", "[[Stop-Loss Rules - Evidence]]", "[[Globex Trading Hours and Daily Maintenance Break]]", "[[Intraday Momentum]]", "[[Futures Margin and Leverage]]"]
testable_hypothesis: "Compare net expectancy and expected shortfall for flatten times of 15:55, 16:00 and 16:55 ET and for holding overnight, using identical entries."
---

# Time-Based Exits and End-of-Day Flattening

## Definition

A **time-based exit** closes a position at a preset time or after a preset holding period, regardless of price. **End-of-day flattening** closes all positions before the session ends.

## In simple English

"If it hasn't worked by a certain time, get out", and "never carry a day trade overnight". These rules stop a trade from drifting on indefinitely and avoid the risk of news arriving while the market is shut.

## Mathematical definition

- **Max holding time**: exit at market at `t_entry + H`.
- **Session flatten**: exit at market at clock time `T_flat` (ET). Candidates: just before the 16:00 cash close and settlement; or before the 17:00 Globex close.
- **No-new-entries cut-off**: no entries after `T_cut < T_flat`, chosen so that a 3R target is still plausible.

Realised R for time exits lies anywhere between -1 and +3; they are neither wins at target nor losses at stop, and they reduce the realised payoff ratio relative to plan.

## How to recognise it

Ledger exit reason = time. The share of trades ending this way is a key descriptive statistic.

## What it may indicate

A high share of time exits means stops and targets are too far apart for the time available.

## When it fails

- Flattening exactly at 16:00 ET trades into the most crowded half-minute of the day (the settlement window); a few minutes earlier or later behaves differently.
- A time exit discards whatever information the open trade carried; documented late-day continuation ([[Intraday Momentum]]) suggests the last half hour is not neutral.
- Holding through 17:00 ET exposes the position to the maintenance-break gap and to the broker's overnight margin requirement.

## Relevant timeframes and sessions

End of the US session; also before scheduled tier-one news if a blackout rule is used.

## Entry, stop and target implications

Time exits should be modelled as market orders with spread and slippage costs.

## Risk implications

Flattening daily caps gap risk at the cost of paying a round trip every day. For a simulation-only research system it also simplifies accounting: equity is realised daily.

## Evidence and sources

Session times from CME. The choice of flatten time is practitioner convention with no rigorous evidence found. Grade D.

## Experimental results

No project experiments yet.

## Open questions

- Distribution of unrealised R at the flatten time for trades that hit neither stop nor target.
