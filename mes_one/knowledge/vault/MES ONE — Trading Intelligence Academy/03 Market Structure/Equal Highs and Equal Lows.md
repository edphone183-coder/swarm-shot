---
title: "Equal Highs and Equal Lows"
type: hypothesis
tags: [liquidity, equal-highs, market-structure, ict]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
related: ["[[Liquidity Sweep and Stop Run]]", "[[Swing Highs and Swing Lows]]", "[[Support and Resistance and Order Clustering]]", "[[ICT and SMC Evidence Review]]"]
testable_hypothesis: "Test whether confirmed equal highs are exceeded within N bars more often than single swing highs matched for distance from price and time of day."
---

# Equal Highs and Equal Lows

## Definition

**Equal highs** are two or more swing highs at nearly the same price; **equal lows** are the mirror. In ICT/SMC language they mark **liquidity pools**: places where many stop orders are presumed to rest just beyond the level.

## In simple English

When the price has bounced off almost exactly the same ceiling twice, many traders put their stop-loss orders just above it. The idea is that this pile of orders acts like a magnet, and price is likely to poke through it sooner or later.

## Mathematical definition

Given confirmed swing highs `SH_a` and `SH_b` (`a < b`):

- They are **equal** if `|SH_a - SH_b| <= tol`, where `tol` is fixed in advance, for example 2 ticks (0.50 points) or `0.1 x ATR`.
- Require at least `m` bars between them (for example `m >= 5`) and no bar between them with `high > max(SH_a, SH_b) + tol`.
- The pool level is `max(SH_a, SH_b)`; it is "taken" when `high[t] > level`.

## How to recognise it

A double top or double bottom with a flat top or base. In classical charting the same shape is read as *resistance or support*; the two readings predict opposite outcomes.

## What it may indicate

Claimed: price will be drawn to the level and run the stops. This is a hypothesis.

## When it fails

- Stop orders are not visible in public market data; their presence is assumed, never observed.
- Trivially, in a trending market any nearby level is likely to be reached, equal or not; the test must use a matched baseline.
- The tolerance and spacing parameters are free choices.

## Relevant timeframes and sessions

Commonly marked on session highs and lows (Asia range, prior day).

## Entry, stop and target implications

Used either as a **target** (trade towards the pool) or as a **setup** (wait for the sweep, then fade it). See [[Liquidity Sweep and Stop Run]].

## Risk implications

Placing one's own stop just beyond equal highs or lows puts it where the hypothesis says it is most vulnerable.

## Evidence and sources

The only related rigorous evidence found is from currency markets: Osler (2003, Journal of Finance) shows that stop-loss orders cluster just beyond round numbers and take-profit orders at round numbers, using actual order data from a dealing bank. That supports the general idea that stops cluster at salient prices; it does not test equal highs or lows, futures, or any trading rule. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- With order-book or trade data, is there measurable extra volume when equal highs are exceeded by one tick?
