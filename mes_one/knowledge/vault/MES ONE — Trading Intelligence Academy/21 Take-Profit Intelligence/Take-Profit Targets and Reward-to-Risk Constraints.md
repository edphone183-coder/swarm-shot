---
title: "Take-Profit Targets and Reward-to-Risk Constraints"
type: method
tags: [take-profit, reward-risk, targets, exits]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
related: ["[[Win Rate, Payoff Ratio and Expectancy]]", "[[Stop-Loss Rules - Evidence]]", "[[Same-Bar Stop and Target Ambiguity]]", "[[CME Globex FIFO Matching and Queue Priority]]", "[[Support and Resistance and Order Clustering]]", "[[Time-Based Exits and End-of-Day Flattening]]"]
testable_hypothesis: "Record planned and realised R for every simulated trade and test whether mean realised R on winners is statistically below the planned 3.0 once conservative fills and time exits are applied."
---

# Take-Profit Targets and Reward-to-Risk Constraints

## Definition

A **take-profit target** is a price at which a winning trade is closed. A **planned reward-to-risk ratio** is the distance from entry to target divided by the distance from entry to stop. The project requires a planned minimum of **3:1**.

## In simple English

Before entering, you decide where you will get out with a loss and where you will get out with a profit. A 3:1 plan means the profit target is three times as far away as the stop. Because it is further away, price reaches it much less often.

## Mathematical definition

- Planned: `R_plan = |target - entry| / |entry - stop|`.
- Realised: `R_real = net_profit / planned_risk`, measured per trade after costs and actual fills.
- Constraint check before entry: `R_plan >= 3`. If the nearest logical target gives less, the trade is rejected (and logged in the Rejected Opportunities folder by the software).

Under a driftless random walk the probability of reaching the target first is `1 / (1 + R_plan)`: 25% at 3:1.

Typical target definitions, as algorithms:
- **Fixed multiple**: `target = entry + 3 x (entry - stop)`.
- **Structural**: nearest opposing level (prior high, [[Volume Profile - POC VAH VAL]] edge, session VWAP band) provided it is at least 3R away.
- **Volatility cap**: reject trades whose 3R target lies beyond what the remaining session can plausibly deliver, for example beyond a multiple of the average remaining-session range.

## How to recognise it

Ledger fields: planned R, realised R, exit reason, maximum favourable excursion (MFE) and maximum adverse excursion (MAE).

## What it may indicate

The gap between planned and realised R measures execution realism. MFE shows how far winners ran beyond or short of the target.

## When it fails

- **The constraint does not create edge.** Requiring 3:1 only moves the breakeven win rate to 25%; it says nothing about whether the actual win rate exceeds it.
- **Realised R is lower than planned**: (a) limit targets are not always filled when touched, see [[CME Globex FIFO Matching and Queue Priority]]; (b) stops slip; (c) many trades end at the session time-exit between stop and target; (d) costs.
- **Distant targets and time**: a 3R target on an intraday trade needs a large move before the close; late-session entries rarely qualify.
- **Round numbers**: FX evidence shows take-profit orders cluster at round numbers (Osler 2003), so limit targets exactly at round numbers may face long queues. Whether this holds in MES is untested.

## Relevant timeframes and sessions

The earlier in the session a trade starts, the more time a 3R target has.

## Entry, stop and target implications

Tightening the stop to manufacture a 3:1 ratio raises the stop-out rate and the cost in R (see [[MES Trading Costs and Fees]]). The ratio should come from the market structure, not from shrinking the stop.

## Risk implications

Reporting planned R instead of realised R overstates expectancy. All performance statistics should use realised R.

## Evidence and sources

The random-walk identity is derived in [[Win Rate, Payoff Ratio and Expectancy]]. Osler (2003) is the only empirical source cited, and it concerns currency markets. The rest is practitioner method, hence grade D.

## Experimental results

No project experiments yet.

## Open questions

- What is the distribution of realised R for trades that were planned at exactly 3:1?
- Do partial exits or trailing stops raise net expectancy, or merely raise win rate at the expense of payoff?
