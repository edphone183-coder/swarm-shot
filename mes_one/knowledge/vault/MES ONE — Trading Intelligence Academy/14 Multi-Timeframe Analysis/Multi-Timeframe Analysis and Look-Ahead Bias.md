---
title: "Multi-Timeframe Analysis and Look-Ahead Bias"
type: method
tags: [multi-timeframe, look-ahead, resampling, features]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Swing Highs and Swing Lows]]", "[[Purged K-Fold Cross-Validation and Embargo]]", "[[Continuous Contracts and Back-Adjustment]]", "[[Time-Series Momentum]]", "[[Data Revisions and Vintages - ALFRED]]"]
testable_hypothesis: "Build every higher-timeframe feature twice, once with correct completed-bar alignment and once with the naive same-timestamp join; a performance gap between the two measures the look-ahead the naive join introduces."
---

# Multi-Timeframe Analysis and Look-Ahead Bias

## Definition

**Multi-timeframe analysis** uses information from larger bars (for example 60-minute or daily) as context for decisions made on smaller bars (for example 1- or 5-minute). **Look-ahead bias** is the use of information that was not available at the decision time.

## In simple English

Traders like to check the "bigger picture" before taking a small-chart trade. In a backtest this is where cheating creeps in by accident: at 10:07 the 10:00-11:00 hourly candle is not finished, so its high, low and close are not yet known. If the code uses them anyway, the backtest has seen the future.

## Mathematical definition

Let a higher-timeframe bar cover `[T, T + D)`. Its values (high, low, close, any indicator on them) become available at `T + D`, not at `T`.

**Alignment rule**: a lower-timeframe decision at time `t` may use only higher-timeframe bars with `T + D <= t`. In data-frame terms: label higher-timeframe bars by their **close time**, then join with a backward "as-of" merge; never join on the bar's start label.

A partially formed bar may be used only as "developing" values computed from data up to `t` (for example the high so far).

Checklist of look-ahead sources:
1. Start-labelled higher-timeframe bars joined on timestamp.
2. Swing points used before confirmation ([[Swing Highs and Swing Lows]]).
3. Indicators computed with centred windows or with the current bar when the decision is made intra-bar.
4. Whole-session statistics (session VWAP, volume profile, day's range) used before the session ends.
5. Normalising features with full-sample mean and standard deviation.
6. Back-adjusted prices that embed future roll gaps ([[Continuous Contracts and Back-Adjustment]]).
7. Revised economic data ([[Data Revisions and Vintages - ALFRED]]).
8. Daily "close" taken at 5:00 p.m. ET used for decisions at 4:00 p.m. ET.

## How to recognise it

- Results that are too good, especially very high win rates.
- Performance that collapses when all features are lagged by one extra bar.
- A unit test: truncate the data at time `t`, recompute features, and confirm that every feature value at or before `t` is unchanged.

## What it may indicate

Higher-timeframe trend or range state is a legitimate context feature when aligned correctly. Evidence for trend persistence exists at monthly horizons ([[Time-Series Momentum]]); none was found for the specific practice of "top-down" intraday analysis.

## When it fails

Whenever alignment is wrong; and even when correct, the higher-timeframe information is `D` old on average by half a bar or more.

## Relevant timeframes and sessions

Daily bars on Globex data must define the day boundary (5:00 p.m. ET session end versus 4:00 p.m. settlement versus midnight).

## Entry, stop and target implications

Higher-timeframe levels (prior-day high and low) are known in advance and safe; current-day levels are not.

## Risk implications

Look-ahead is the most likely explanation for any simulated result far above documented edge sizes; see [[Win Rate, Payoff Ratio and Expectancy]].

## Evidence and sources

A methodological note; no external source was needed. Graded D because the *usefulness* of multi-timeframe analysis itself is practitioner convention.

## Experimental results

No project experiments yet.

## Open questions

- Add an automated truncation test to the software's test suite for every feature.
