---
title: "Liquidity Sweep and Stop Run"
type: hypothesis
tags: [liquidity-sweep, stop-run, ict, smc]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
related: ["[[Equal Highs and Equal Lows]]", "[[Failed Breakout]]", "[[Order Types and Stop Orders on CME Globex]]", "[[ICT and SMC Evidence Review]]", "[[Cumulative Volume Delta and Absorption]]"]
testable_hypothesis: "Measure forward returns after coded sweeps of the overnight and prior-day highs and lows against time-matched random bars; separately test whether volume on the sweep bar is abnormal for its time of day."
---

# Liquidity Sweep and Stop Run

## Definition

A **liquidity sweep** (stop run, "stop hunt", "Judas swing") is a brief move beyond an obvious swing high or low, presumed to trigger the stop orders resting there, followed by a quick return inside the prior range.

## In simple English

Lots of traders hide their stop-loss orders just above an obvious peak. The price nips above the peak, sets off all those stops, and then falls straight back. The teaching is that this "sweep" often marks the start of a move the other way.

## Mathematical definition

For a liquidity level `Lv` (a confirmed swing high, equal highs, prior-day high or session high):

- **Sweep bar** `s`: `high[s] > Lv` and `close[s] < Lv`.
- Multi-bar version: `high[s] > Lv`, and within `F` bars a close below `Lv`, with maximum excursion `<= d`.
- Signal direction: short after a sweep of highs; long after a sweep of lows.
- Known at the close of the bar that closes back inside.

This is mechanically the same as the single-bar [[Failed Breakout]].

## How to recognise it

A wick through a prior extreme with the body closing back inside.

## What it may indicate

Claimed: stops were triggered and absorbed by larger participants, who then drive price the other way. The *intent* cannot be observed in any data.

## When it fails

- Stop orders are not displayed; their triggering is inferred. With trade-level data one could at least check for a volume burst at the level; with OHLCV even that is impossible.
- Many sweeps are simply the first tick of a real breakout that pauses and continues.
- "Price took the highs then reversed" is certain to be found somewhere on any chart; base rates matter.

## Relevant timeframes and sessions

Commonly taught at the London open (sweeping the Asian range) and the New York open (sweeping the London or overnight range). See [[Kill Zones]] and [[Power of Three]].

## Entry, stop and target implications

Convention: enter after the close back inside (or on a lower-timeframe CHoCH), stop beyond the sweep extreme, target the opposite side of the range or an opposing liquidity pool.

## Risk implications

Entry occurs right after a volatile bar, with stops a short distance away and likely slippage.

## Evidence and sources

Osler (2003) provides currency-market evidence that stop-loss orders cluster just beyond round numbers and that such clustering can produce rapid moves once triggered ("price cascades" in her related work). That is evidence that stop clusters exist and matter; it describes acceleration through the level, the **opposite** of the reversal the sweep hypothesis predicts. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- After a one-tick break of the overnight high in MES, how often does price continue versus reverse, by time of day?
