---
title: "Stationary Block Bootstrap"
type: method
tags: [bootstrap, resampling, time-series, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://gnosis.library.ucy.ac.cy/handle/7/57533
  - https://arxiv.org/pdf/1707.02048
related: ["[[White's Reality Check]]", "[[Hansen's SPA Test]]", "[[Win-Rate Confidence Intervals and Sample Size]]", "[[Risk of Ruin]]"]
testable_hypothesis: "Bootstrap per-session P&L with expected block lengths of 1, 5 and 20 sessions; if the confidence interval for mean P&L widens materially with block length, the i.i.d. assumption is understating uncertainty."
---

# Stationary Block Bootstrap

## Definition

The **stationary bootstrap** of Politis and Romano (1994) is a way to resample a time series that keeps its short-range dependence. It joins together blocks of consecutive observations whose **lengths are random and geometrically distributed**, so that the resampled series is itself stationary.

## In simple English

Ordinary bootstrapping shuffles individual days, which destroys streaks and volatility clusters. The stationary bootstrap copies runs of consecutive days instead. The run lengths are random, averaging a length you choose.

## Mathematical definition

Given observations `x_1..x_T` and a parameter `p` in (0, 1]:

1. Draw a start index `I` uniformly from `1..T`; set the first resampled value to `x_I`.
2. For each next position: with probability `p` draw a new uniform random index; otherwise take the observation that follows the previous one, wrapping from `x_T` to `x_1`.
3. Stop after `T` values.

Block lengths are Geometric(`p`) with **mean `1/p`**. Later literature attributes to Politis and Romano the guidance that `p` should shrink at a rate proportional to `T^(-1/3)`. Repeat `B` times (for example 5,000) and recompute the statistic each time to obtain its sampling distribution.

## How to recognise it

A confidence interval described as "stationary bootstrap, mean block length m".

## What it may indicate

Honest uncertainty for statistics of dependent data: mean P&L, Sharpe ratio, maximum drawdown, win rate.

## When it fails

- It assumes stationarity and weak dependence. A strategy whose edge has decayed (see the overnight-drift example in [[Overnight versus Intraday Returns]]) violates this, and no bootstrap repairs it.
- Results depend on `1/p`. Report a range.
- It resamples what happened; it cannot generate events that never occurred in the sample (for example a limit-down day).

## Relevant timeframes and sessions

Usually applied to per-session or per-trade P&L series.

## Entry, stop and target implications

None directly.

## Risk implications

Drawdown distributions from i.i.d. resampling are too optimistic when losses cluster.

## Evidence and sources

Politis, D. N. and Romano, J. P. (1994), "The Stationary Bootstrap", Journal of the American Statistical Association 89(428), 1303-1313 (DOI 10.1080/01621459.1994.10476870). Abstract and catalogue records verified; the algorithm above matches descriptions in later papers that cite it (geometric block lengths, expected length `1/p`, stationarity of the resampled series).

## Experimental results

No project experiments yet.

## Open questions

- Automatic block-length selection (Politis and White) was not researched in this session.
