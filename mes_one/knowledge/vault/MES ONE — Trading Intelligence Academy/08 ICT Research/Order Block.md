---
title: "Order Block"
type: hypothesis
tags: [order-block, ict, smc, supply-demand]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Fair Value Gap]]", "[[Break of Structure and Change of Character]]", "[[ICT and SMC Evidence Review]]", "[[Cumulative Volume Delta and Absorption]]", "[[Support and Resistance and Order Clustering]]"]
testable_hypothesis: "Code the order-block definition below, then compare bounce frequency at order-block zones against zones of the same size placed at random candles matched for time of day."
---

# Order Block

## Definition

In ICT/SMC usage an **order block** is the last opposite-coloured candle before a strong ("displacement") move that breaks structure. A **bullish order block** is the last down-close candle before an up-move that breaks a swing high; a bearish order block is the mirror.

## In simple English

Just before the price shot upward there was one last red candle. The story told is that big institutions were buying during that candle, did not get all they wanted, and will buy again if price comes back to it. So that candle's price range is treated as a likely support zone.

## Mathematical definition

One reproducible version (many others exist):

1. Detect a bullish BOS or CHoCH at bar `t` per [[Break of Structure and Change of Character]].
2. Let the **impulse** be the run of bars ending at `t` that started from the most recent confirmed swing low.
3. Optional displacement filter: the impulse contains at least one [[Fair Value Gap]], or its range is at least `k x ATR`.
4. The bullish order block is the **last bar with `close < open`** at or before the impulse's first bar. Zone = `[low, high]` of that bar (some versions use open to low only).
5. The zone is valid from bar `t` (when the break is known) until price closes below its low.
6. Signal: first return of price into the zone.

## How to recognise it

Only by a coded rule. Published examples are overwhelmingly chosen with hindsight.

## What it may indicate

Claimed: unfilled institutional orders rest in the zone. This cannot be checked with candle data, and resting orders cannot be attributed to "institutions" even with full order-book data.

## When it fails

- The institutional-footprint story is **unfalsifiable from OHLCV**; see [[Cumulative Volume Delta and Absorption]] for what would be needed even to begin testing it.
- Definitions differ on which candle, which part of the candle, and what counts as displacement; five or more free choices.
- Zones are wide on fast moves, so "price returned to the zone" is likely by chance.
- Classical "supply and demand zones" and "support turned resistance" describe the same idea; no evidence was found that the ICT labelling adds predictive content.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

Convention: limit entry at the zone's near edge, stop beyond the far edge, target the high of the impulse or beyond.

## Risk implications

Wide zones mean wide stops; the 3:1 requirement then needs distant targets.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- Is there any difference in outcome between order-block zones and same-sized zones drawn at the origin of *any* strong move?
