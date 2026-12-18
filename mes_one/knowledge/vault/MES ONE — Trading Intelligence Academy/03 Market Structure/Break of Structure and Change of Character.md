---
title: "Break of Structure and Change of Character"
type: hypothesis
tags: [market-structure, bos, choch, smc, ict]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Swing Highs and Swing Lows]]", "[[ICT and SMC Evidence Review]]", "[[Order Block]]", "[[Failed Breakout]]", "[[Time-Series Momentum]]"]
testable_hypothesis: "After each coded BOS, measure the forward return over the next N bars against time-of-day-matched random bars; reject if the continuation rate is not significantly above the baseline net of costs."
---

# Break of Structure and Change of Character

## Definition

In Smart Money Concepts vocabulary, a **break of structure (BOS)** is price moving beyond the most recent swing point *in the direction of the existing trend*. A **change of character (CHoCH)**, also called a market structure shift, is the first break of a swing point *against* the existing trend.

## In simple English

An uptrend is a staircase of higher peaks and higher dips. Each time price climbs above the last peak, that is a break of structure: the staircase continues. If price instead falls below the last dip, the character has changed: the staircase may be over.

## Mathematical definition

Using confirmed swings from [[Swing Highs and Swing Lows]]:

1. Maintain `last_SH` and `last_SL`, the most recent confirmed swing high and low, and a state `trend` in {up, down, undefined}.
2. **Bullish break** at bar `t`: `close[t] > last_SH` (a stricter "body close" rule) or `high[t] > last_SH` (a looser "wick" rule). Choose one rule in advance.
3. If `trend == up`, the break is a **BOS**. If `trend == down`, it is a **CHoCH** and `trend` becomes `up`.
4. Bearish cases mirror this with `last_SL`.
5. A level can be broken only once; after a break, wait for a new confirmed swing.

## How to recognise it

By the state machine above. Hand-drawn examples online often use swings that were not yet confirmed at the time.

## What it may indicate

Claimed: BOS signals trend continuation; CHoCH signals reversal. In plainer terms a BOS is a breakout of a recent high or low, an idea with a long history in technical analysis (trading-range breaks; see [[Technical Analysis Profitability - Academic Evidence]]).

## When it fails

- In ranging markets BOS and CHoCH alternate rapidly ("whipsaw").
- Results depend on the swing parameters and on the wick-versus-close rule; every combination is a separate trial.
- A break by one tick that immediately reverses is the pattern described in [[Failed Breakout]] and [[Liquidity Sweep and Stop Run]]; the same event is labelled as confirmation by one concept and as a trap by another, which makes the framework hard to falsify unless coded.

## Relevant timeframes and sessions

Any; practitioners commonly mark structure on a higher timeframe and enter on a lower one. See [[Multi-Timeframe Analysis and Look-Ahead Bias]].

## Entry, stop and target implications

Typical convention: enter on a pullback after the break, stop beyond the swing that started the breaking move, target the next opposing swing. None of this has been validated.

## Risk implications

Stops at obvious swing points are exposed to brief excursions.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- Does BOS add anything beyond a plain N-bar breakout with the same look-back?
