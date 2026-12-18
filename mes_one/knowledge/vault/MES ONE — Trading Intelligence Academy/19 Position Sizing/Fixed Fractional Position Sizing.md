---
title: "Fixed Fractional Position Sizing"
type: method
tags: [position-sizing, risk-per-trade, contracts]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://www.maths.ed.ac.uk/mckinnon/blackouts/StochOptFinanceAndEnergySpringer/Chap1_KellyZiemba.pdf
related: ["[[Kelly Criterion and Fractional Kelly]]", "[[Risk of Ruin]]", "[[Volatility Targeting]]", "[[MES Micro E-mini S&P 500 Contract Specification]]", "[[Futures Margin and Leverage]]"]
testable_hypothesis: "Compare fixed-contract sizing with fixed-fractional sizing on the same simulated trade list and report maximum drawdown and terminal equity distribution for each."
---

# Fixed Fractional Position Sizing

## Definition

**Fixed fractional sizing** risks the same fraction `f` of current account equity on every trade. The number of contracts follows from the distance between entry and stop.

## In simple English

Decide what share of the account you are prepared to lose if the stop is hit, say half a percent. Then buy however many contracts make the stop-out loss equal to that amount. Wider stop, fewer contracts.

## Mathematical definition

For MES (multiplier $5):

`contracts = floor( f x equity / (stop_distance_points x 5 + cost_per_contract) )`

Example: equity $10,000, `f = 0.5%` ($50), stop 2.00 points ($10), stress cost $4.50: `floor(50 / 14.50) = 3` contracts.

If the result is 0 the trade is skipped; rounding up would silently exceed the risk budget.

## How to recognise it

Position size varies inversely with stop distance and scales with equity.

## What it may indicate

Not a signal. It is the default professional convention against which other sizing rules should be compared.

## When it fails

- **Granularity.** On a small account one MES contract may already exceed the budget; many trades are skipped, which changes the strategy's statistics.
- **Slippage.** The actual loss can exceed the planned loss; include a slippage allowance in the denominator.
- **Correlated positions.** Several simultaneous trades in the same market are one risk, not several.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

The stop must be known before entry; sizing is impossible for a trade without a defined stop.

## Risk implications

With fixed fractional sizing, drawdowns shrink the position automatically (the opposite of a martingale). The fraction `f` should be well below the full-Kelly fraction; see [[Kelly Criterion and Fractional Kelly]].

## Evidence and sources

This is a practitioner convention; no peer-reviewed study of it specifically was read. Its theoretical justification is the Kelly/growth-optimal literature (MacLean, Thorp and Ziemba), which treats fractional strategies as trading growth for security.

## Experimental results

No project experiments yet.

## Open questions

- What `f` keeps the bootstrap probability of a 20% drawdown below a chosen level for the strategy actually found?
