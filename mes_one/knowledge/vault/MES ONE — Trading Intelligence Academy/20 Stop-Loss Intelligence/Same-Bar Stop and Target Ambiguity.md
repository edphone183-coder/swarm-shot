---
title: "Same-Bar Stop and Target Ambiguity"
type: method
tags: [backtesting, ohlc, fill-model, look-ahead]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Slippage, Queue Position and Fill Modelling]]", "[[Order Types and Stop Orders on CME Globex]]", "[[Stop-Loss Rules - Evidence]]", "[[Take-Profit Targets and Reward-to-Risk Constraints]]"]
testable_hypothesis: "Run every backtest twice, once resolving same-bar conflicts as stop-first and once as target-first; the gap between the two results is a direct measure of how much the reported performance depends on unknowable intrabar order."
---

# Same-Bar Stop and Target Ambiguity

## Definition

When a single price bar's range contains **both** the stop price and the target price of an open trade, OHLC data cannot tell which was reached first. This is the **same-bar ambiguity**.

## In simple English

A one-minute candle only records four prices: open, high, low and close. If the candle's high touched your target and its low touched your stop, the candle does not say which happened first. A backtest has to guess, and the guess can turn a losing strategy into a winning one.

## Mathematical definition

For a long trade with stop `S` and target `G` (`S < entry < G`), a bar with `low <= S` and `high >= G` is ambiguous.

![[same-bar-ambiguity.svg]]

Resolution policies:

1. **Pessimistic (recommended default)**: assume the stop was hit first.
2. **Optimistic**: assume the target was hit first (never use for reported results).
3. **Heuristic path**: assume open -> nearer extreme -> farther extreme -> close. Plausible, but still a guess.
4. **Drill down**: consult finer data (one-second bars or ticks) for that bar only. The only correct method.

Related entry-bar problem: on the bar where an entry fills, the bar's later range may also contain the stop or target. With bar data, treat the entry bar pessimistically as well.

## How to recognise it

Count ambiguous bars in the trade ledger. If more than a few per cent of trades end on an ambiguous bar, the bar size is too coarse for the stop and target distances used.

## What it may indicate

A strategy whose results depend strongly on the resolution policy has stops and targets too tight for its data resolution.

## When it fails

Any policy other than drill-down can be wrong. The pessimistic policy is wrong in the safe direction.

## Relevant timeframes and sessions

Worst on wide-range bars: the 9:30 a.m. ET open, 8:30 a.m. and 2:00 p.m. ET announcements, and any bar size of five minutes or more with stops of a few points.

## Entry, stop and target implications

With a 3:1 plan the target is three times further than the stop, so on an ambiguous bar the stop was usually nearer the open; the pessimistic assumption is also the more likely one.

## Risk implications

This is one of the most common sources of inflated win rates in bar-based backtests, and a plausible contributor to any implausibly high win rate. See [[Win Rate, Payoff Ratio and Expectancy]].

## Evidence and sources

A logical property of OHLC data rather than an empirical claim; no external source was needed or read. Graded D only because no formal source is cited.

## Experimental results

No project experiments yet.

## Open questions

- With one-minute MES bars, what fraction of trades with a 2-point stop end on an ambiguous bar? (Needs data.)
