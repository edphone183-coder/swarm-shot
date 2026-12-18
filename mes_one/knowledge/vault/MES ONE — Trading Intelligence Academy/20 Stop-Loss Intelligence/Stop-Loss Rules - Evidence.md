---
title: "Stop-Loss Rules - Evidence"
type: paper
tags: [stop-loss, exits, momentum, risk]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://dspace.mit.edu/handle/1721.1/114876
  - https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:234-254
related: ["[[Order Types and Stop Orders on CME Globex]]", "[[Same-Bar Stop and Target Ambiguity]]", "[[Take-Profit Targets and Reward-to-Risk Constraints]]", "[[Average True Range]]", "[[Liquidity Sweep and Stop Run]]"]
testable_hypothesis: "On driftless synthetic data, adding any stop-loss rule should not raise expectancy; on real data, test whether expectancy after stop-outs differs from zero before crediting the stop with value."
---

# Stop-Loss Rules - Evidence

## Definition

A **stop-loss rule** closes a position when its loss reaches a preset level. Kaminski and Lo (2014) analyse when such rules add or subtract value.

## In simple English

A stop limits how much one trade can lose. Whether it also improves *average* results depends on how prices behave: if losses tend to be followed by more losses, getting out helps; if prices are random or tend to bounce back, the stop just locks in losses and pays costs.

## Mathematical definition

Kaminski and Lo study a simple 0/1 rule: exit to a safe asset after a cumulative loss beyond a threshold, re-enter after a recovery signal.

- Under the **random walk hypothesis**, such stop-loss rules **reduce** the strategy's expected return.
- Under **momentum** (positive serial correlation), stop-loss rules can add value.
- Empirically, using monthly US equity returns from 1950 to 2004 with long-term government bonds as the safe asset, they find certain stop-loss rules added 50 to 100 basis points per month during stop-out periods.

Common stop placements, as algorithms:
- **Fixed distance**: `stop = entry - d` points (long).
- **Volatility multiple**: `stop = entry - k x ATR_n`. See [[Average True Range]].
- **Structural**: `stop = last confirmed swing low - buffer`. See [[Swing Highs and Swing Lows]].
- **Time stop**: exit after `m` bars regardless of price.

## How to recognise it

A ledger column for exit reason: stop, target, time, end of session.

## What it may indicate

Nothing by itself. The distribution of exit reasons is a useful diagnostic: a strategy whose profits all come from end-of-session exits is a different strategy from one whose profits come from targets.

## When it fails

- The supporting evidence is monthly and for an equity/bond switch; it does not show that tight intraday stops add expected return.
- Tight stops inside normal noise are hit often; each hit pays spread and slippage.
- Structural stops sit where many other traders' stops sit, which is the premise of [[Liquidity Sweep and Stop Run]] (itself unproven).
- Stops do not cap losses through gaps, halts or the maintenance break.

## Relevant timeframes and sessions

Intraday stop-outs are most frequent around the 9:30 a.m. ET open and scheduled news.

## Entry, stop and target implications

A stop is mainly a **risk-definition device** that makes position sizing possible; it should not be assumed to improve expectancy. Under a random walk the stop distance trades off win rate against payoff exactly, as in [[Win Rate, Payoff Ratio and Expectancy]].

## Risk implications

Simulate stop fills with adverse slippage. See [[Slippage, Queue Position and Fill Modelling]].

## Evidence and sources

Kaminski, K. M. and Lo, A. W. (2014), "When do stop-loss rules stop losses?", Journal of Financial Markets 18, 234-254. Findings taken from the abstract and the MIT-hosted working paper record.

## Experimental results

No project experiments yet.

## Open questions

- Is there measurable intraday momentum after losses in MES that would justify a stop on expectancy grounds, not only on risk grounds?
