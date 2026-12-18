---
title: "Volatility Targeting"
type: method
tags: [volatility-targeting, position-sizing, risk]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://www.nber.org/papers/w22208
  - https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf
  - https://www.lehigh.edu/~xuy219/research/COWY.pdf
related: ["[[Average True Range]]", "[[Fixed Fractional Position Sizing]]", "[[Market Regimes and Regime Switching]]", "[[Time-Series Momentum]]"]
testable_hypothesis: "Compare a fixed-point stop with an ATR-scaled stop under fixed-fractional sizing and test whether the volatility-scaled version has a lower dispersion of daily P&L for the same mean."
---

# Volatility Targeting

## Definition

**Volatility targeting** scales position size inversely to recent volatility so that the portfolio's expected risk stays roughly constant through calm and turbulent periods.

## In simple English

When the market is jumpy, trade smaller; when it is quiet, trade bigger. The aim is for an average day to carry about the same amount of risk whatever the market is doing.

## Mathematical definition

`position_t = (target_vol / forecast_vol_t) x base_position`, where `forecast_vol_t` is an estimate available **before** time `t` (for example yesterday's realised volatility or an exponentially weighted average).

Moreira and Muir scale monthly factor returns by the inverse of the previous month's realised **variance**: `f_managed = (c / RV_(t-1)) x f_t`.

Intraday analogue for MES: set the stop as a multiple of [[Average True Range]] and size by [[Fixed Fractional Position Sizing]]; the number of contracts then falls automatically as volatility rises.

## How to recognise it

Position sizes that shrink after volatile periods.

## What it may indicate

Volatility is far more predictable than returns (it clusters), which is why risk can be managed even when direction cannot be forecast.

## When it fails

- **Evidence is mixed.** Moreira and Muir (2017) report that volatility-managed portfolios produce large alphas and higher Sharpe ratios; Harvey and co-authors (2018) extend the analysis to more than 60 assets. A later Journal of Financial Economics study found the out-of-sample gains much less clear across a broad set of strategies.
- Volatility spikes are often followed by rebounds; cutting size after the spike can miss the recovery.
- A volatility forecast that uses the current bar is look-ahead.
- Leverage is required in quiet periods, and quiet periods end abruptly.

## Relevant timeframes and sessions

Published evidence is monthly. Intraday use is an analogy that must be tested.

## Entry, stop and target implications

ATR-scaled stops keep the stop outside "normal noise" in both regimes, at the price of variable dollar risk per contract (offset by sizing).

## Risk implications

Stabilises the distribution of daily P&L and makes risk limits meaningful; does not by itself create an edge.

## Evidence and sources

Moreira, A. and Muir, T. (2017), "Volatility-Managed Portfolios", Journal of Finance 72(4), 1611-1644; Harvey et al. (2018), "The Impact of Volatility Targeting", Journal of Portfolio Management 45(1). Abstract-level findings verified. The replication study's exact counts are not quoted because the extract seen was internally inconsistent.

## Experimental results

No project experiments yet.

## Open questions

- Does MES intraday volatility, measured before 9:30 a.m. ET, forecast the day's range well enough to set stops?
