---
title: "Power of Three"
type: hypothesis
tags: [power-of-three, amd, ict, sessions]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Liquidity Sweep and Stop Run]]", "[[Kill Zones]]", "[[Opening Range and Opening Range Breakout]]", "[[ICT and SMC Evidence Review]]", "[[Overnight versus Intraday Returns]]"]
testable_hypothesis: "Classify each session by the coded accumulation-manipulation-distribution template and test whether the 'manipulation' leg predicts the direction of the rest of the session better than a coin flip."
---

# Power of Three

## Definition

**Power of Three** (also AMD: accumulation, manipulation, distribution) is an ICT narrative for the shape of a trading day or session: a quiet range (**accumulation**), a false move against the eventual direction (**manipulation**), then the true directional move (**distribution**).

## In simple English

The story goes: first the market drifts sideways; then it fakes one way to trap people; then it makes its real move the other way. On a daily candle this would look like: open, a short wick one way, then a long body the other way.

## Mathematical definition

One testable version for a session with reference open `O` (for example the 00:00 ET or 09:30 ET price):

1. **Accumulation**: bars in an initial window (for example the Asian session) with range `<= a x ATR`. Record `acc_high`, `acc_low`.
2. **Manipulation**: within a second window (for example London open), price trades beyond one side of the accumulation range and then closes back inside (a [[Liquidity Sweep and Stop Run]]). Direction of manipulation `m` = side swept.
3. **Prediction**: the session closes on the opposite side of `O` from `m`.
4. **Distribution**: price exits the accumulation range on the opposite side and extends by at least `k x` the accumulation range.

A simpler daily-bar statement: "the day's extreme that forms first is on the opposite side of the open from the close". This can be tested directly with intraday data.

## How to recognise it

Only with the windows and thresholds fixed in advance. After the fact, almost any day can be narrated in these terms.

## What it may indicate

Claimed: the early false move reveals the day's true direction.

## When it fails

- **Hindsight labelling**: which move was "manipulation" is known only at the end of the day.
- On trend days the first move simply continues.
- For any random walk, a day's high and low usually form on opposite sides of the open, and one of them necessarily comes first; the baseline rate of "false move then real move" is high without any manipulation. The test must beat that baseline.
- The word "manipulation" asserts intent for which there is no evidence in price data.

## Relevant timeframes and sessions

Usually framed as Asia = accumulation, London = manipulation, New York = distribution.

## Entry, stop and target implications

Convention: enter after the sweep, stop beyond it, target the opposite side.

## Risk implications

Narrative flexibility makes discretionary application unfalsifiable; only the coded form is allowed in this project.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- What is the random-walk baseline probability of the AMD shape for realistic intraday volatility profiles? (Simulate.)
