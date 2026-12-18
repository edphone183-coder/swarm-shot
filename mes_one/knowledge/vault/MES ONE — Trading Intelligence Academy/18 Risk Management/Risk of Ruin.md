---
title: "Risk of Ruin"
type: concept
tags: [ruin, drawdown, probability, risk]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Fixed Fractional Position Sizing]]", "[[Kelly Criterion and Fractional Kelly]]", "[[Martingale and Averaging Down Dangers]]", "[[Stationary Block Bootstrap]]", "[[Futures Margin and Leverage]]"]
testable_hypothesis: "Estimate by bootstrap the probability that simulated equity falls below a ruin threshold within N trades at each candidate risk fraction; choose the risk fraction from that curve, not from average return."
---

# Risk of Ruin

## Definition

**Risk of ruin** is the probability that a trading account falls to a level from which it cannot continue (zero, or a chosen threshold such as -50%) before reaching a goal or within a given number of trades.

## In simple English

Even a good strategy has losing streaks. If each loss is too large a slice of the account, an ordinary bad streak ends the game before the edge has time to show.

## Mathematical definition

**Classical gambler's ruin** (stake 1 unit each time, win +1 with probability `p`, lose -1 with probability `q = 1 - p`, start with `n` units, play indefinitely):

- If `p <= q`: ruin is certain.
- If `p > q`: `P(ruin) = (q / p)^n`.

Example: `p = 0.55`, risking 5% of starting capital per trade (`n = 20`): `(0.45/0.55)^20 = 1.8%`. Risking 20% (`n = 5`): `36.7%`.

For unequal payoffs (win `+R`, lose `-1`) there is no simple closed form; solve `p x z^(R+1) - z + q = 0` for the root `0 < z < 1` and use `z^n`, or simulate.

**Practical method (preferred):** Monte Carlo. Resample the strategy's net per-trade results (with the [[Stationary Block Bootstrap]] to keep streaks), apply the sizing rule, and count the fraction of paths that breach the threshold within the horizon.

## How to recognise it

A table of "probability of X% drawdown within N trades" for several risk fractions.

## What it may indicate

The largest risk per trade the strategy can bear. Usually far smaller than intuition suggests.

## When it fails

- Formulas assume a **known, constant** edge. The real edge is estimated with error and may decay; ruin probability computed from an over-estimated edge is too low.
- Fixed-fractional sizing never mathematically reaches zero, so "ruin" must be defined as a drawdown threshold.
- Gaps and slippage make some losses larger than 1R.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

None directly.

## Risk implications

Run the calculation with the **lower confidence bound** of the win rate, not the point estimate. See [[Win-Rate Confidence Intervals and Sample Size]].

## Evidence and sources

Mathematical results derived in this note; no external source was read for them in this session, so they are graded under the vault's sourcing rule rather than by how certain the arithmetic is. The gambler's-ruin formula is a classical probability result (source UNVERIFIED in this session; the arithmetic examples were computed directly).

## Experimental results

No project experiments yet.

## Open questions

- What drawdown threshold should define "ruin" for the simulated account?
