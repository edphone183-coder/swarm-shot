---
title: "Average True Range"
type: concept
tags: [atr, volatility, indicator, stops]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://en.wikipedia.org/wiki/Average_true_range
  - https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-true-range-atr
related: ["[[Volatility Targeting]]", "[[Stop-Loss Rules - Evidence]]", "[[Intraday Volume and Volatility Seasonality]]", "[[Kaufman Efficiency Ratio]]", "[[Fixed Fractional Position Sizing]]"]
testable_hypothesis: "Compare fixed-point stops with ATR-multiple stops on the same entries; test whether the ATR version reduces the variance of per-trade R without reducing mean R."
---

# Average True Range

## Definition

The **true range (TR)** of a bar is the largest of: the bar's high minus low; the absolute distance from the previous close to the high; and the absolute distance from the previous close to the low. The **average true range (ATR)** is a smoothed average of TR, introduced by J. Welles Wilder in *New Concepts in Technical Trading Systems* (1978).

## In simple English

ATR measures how much the price typically moves in one bar, including any jump from the previous bar's close. It says nothing about direction; it is a ruler for "how wild is the market right now".

## Mathematical definition

`TR_t = max( H_t - L_t, |H_t - C_(t-1)|, |L_t - C_(t-1)| )`

Wilder's smoothing with period `n` (14 is the most commonly cited default; sources also mention 7 and 8):

- `ATR_n` at the first valid bar = simple average of the first `n` true ranges.
- Thereafter `ATR_t = (ATR_(t-1) x (n - 1) + TR_t) / n`.

This is an exponential average with smoothing factor `1/n`. The value at bar `t` uses bar `t`'s own range, so a stop or size decision made *during* bar `t` must use `ATR_(t-1)`.

## How to recognise it

A positive number in price units (points for MES). Multiply by 5 for dollars per contract.

## What it may indicate

Current volatility. Volatility clusters, so recent ATR is informative about near-future range; this is the one thing ATR reliably does.

## When it fails

- **Intraday seasonality**: a 14-bar ATR on one-minute bars at 9:45 a.m. reflects the open; at 12:30 p.m. it reflects lunch. Compare ATR with its time-of-day norm; see [[Intraday Volume and Volatility Seasonality]].
- **Session gaps**: the first bar after the maintenance break or weekend has a TR that includes the gap, which then decays slowly through the smoothed average.
- It reacts after volatility has already changed.
- It is not a directional signal.

## Relevant timeframes and sessions

Any bar size; the meaning changes with bar size and time of day.

## Entry, stop and target implications

Stops and targets as ATR multiples (`stop = k x ATR`, `target = 3k x ATR`) keep a strategy's behaviour comparable across quiet and volatile days. The multiple `k` is a free parameter.

## Risk implications

ATR-based stops with [[Fixed Fractional Position Sizing]] implement a simple form of [[Volatility Targeting]].

## Evidence and sources

Definition from an encyclopaedia entry and a charting-education site that cite Wilder (1978); Wilder's book itself was not read. The definition is not in dispute; the grade D reflects that its use in stop placement is practitioner convention.

## Experimental results

No project experiments yet.

## Open questions

- Is a time-of-day-normalised range a better stop scale than ATR for MES?
