---
title: "Kaufman Efficiency Ratio"
type: concept
tags: [efficiency-ratio, trend-strength, indicator, regime]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/kaufmans-adaptive-moving-average-kama
  - https://arxiv.org/pdf/2208.11574
related: ["[[Average True Range]]", "[[Market Regimes and Regime Switching]]", "[[Time-Series Momentum]]", "[[Technical Analysis Profitability - Academic Evidence]]"]
testable_hypothesis: "Test whether the efficiency ratio over the previous N bars predicts the efficiency ratio over the next N bars (regime persistence); if not, it is unusable as a regime filter."
---

# Kaufman Efficiency Ratio

## Definition

The **efficiency ratio (ER)**, from Perry Kaufman's work on adaptive moving averages (*Smarter Trading*, 1995), is the net price change over a window divided by the sum of the absolute bar-to-bar changes over the same window.

## In simple English

If the price went from A to B in a straight line, it was perfectly "efficient": ratio 1. If it zig-zagged up and down a great deal and ended up where it started, the ratio is 0. It measures how trend-like versus how choppy the recent path was.

## Mathematical definition

For closes `C` and window `n`:

`ER_t = |C_t - C_(t-n)| / sum over i = 0..n-1 of |C_(t-i) - C_(t-i-1)|`, with `ER_t = 0` if the denominator is 0. `0 <= ER <= 1`.

Kaufman's adaptive moving average uses ER to set its speed: `SC = (ER x (fast - slow) + slow)^2` with `fast = 2/(2+1)` and `slow = 2/(30+1)`, then `KAMA_t = KAMA_(t-1) + SC x (C_t - KAMA_(t-1))`. Commonly quoted settings are KAMA(10, 2, 30).

## How to recognise it

A value between 0 and 1. A signed version, `(C_t - C_(t-n)) / denominator`, also carries direction.

## What it may indicate

Trend strength or "noise level" of the recent path. For a pure random walk with Gaussian steps, ER is roughly `1 / sqrt(n)` (about 0.32 for `n = 10`; about 0.25 if every step has the same size), which gives a no-skill reference level. (Ratio-of-expectations approximation derived here, not taken from a source; confirm by simulation.)

## When it fails

- It describes the **past** window. Whether trendiness persists into the next window is an empirical question that must be tested.
- Sensitive to `n` and to bar size; microstructure noise (bid-ask bounce) on small bars lowers ER mechanically.
- Different publication dates (1995 and 1998) appear in secondary sources for KAMA.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

Proposed use: as a regime feature (take breakout setups only when ER is high, mean-reversion setups when low). Untested.

## Risk implications

Adding a regime filter with a threshold is another tuned parameter.

## Evidence and sources

Charting-education documentation and an arXiv paper that uses KAMA within a regime-switching model. No rigorous evidence of predictive value was read. Grade D.

## Experimental results

No project experiments yet.

## Open questions

- Autocorrelation of ER across consecutive windows in MES at 5-, 15- and 60-minute scales.
