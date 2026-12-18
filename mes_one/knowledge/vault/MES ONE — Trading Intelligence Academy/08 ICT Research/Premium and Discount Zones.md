---
title: "Premium and Discount Zones"
type: hypothesis
tags: [premium-discount, equilibrium, ict, range]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Swing Highs and Swing Lows]]", "[[Fair Value Gap]]", "[[Order Block]]", "[[ICT and SMC Evidence Review]]", "[[VWAP and VWAP Bands]]"]
testable_hypothesis: "Test whether long entries taken below the 50% level of the coded dealing range outperform long entries taken above it, holding the setup type fixed."
---

# Premium and Discount Zones

## Definition

In ICT usage a **dealing range** runs from a significant swing low to a significant swing high. The half above the midpoint ("equilibrium") is **premium**; the half below is **discount**. The rule taught is to look for longs only in discount and shorts only in premium.

## In simple English

Take the recent low and the recent high and find the halfway price. Below halfway is "cheap", above is "expensive". The advice is to buy only when cheap and sell only when expensive.

## Mathematical definition

For a range with confirmed swing low `SL` and swing high `SH`:

- `EQ = (SL + SH) / 2`.
- Position in range: `z = (price - SL) / (SH - SL)`; discount if `z < 0.5`, premium if `z > 0.5`.
- Some versions use Fibonacci-style sub-levels such as 0.62-0.79 ("optimal trade entry"); these numbers have no verified basis.
- The range is redefined whenever a new confirmed swing extends it.

## How to recognise it

By formula, once the rule for choosing "the" range is fixed. That choice (which swings, which timeframe) is the weak point.

## What it may indicate

Claimed: better entries. Mechanically, buying lower in a range gives a shorter distance to a stop below the range low and a longer distance to a target at the range high, which improves *planned* reward-to-risk by construction. Whether it improves *outcomes* is a separate question.

## When it fails

- In trends, price stays in "premium" for long periods; the rule keeps you out or short.
- The range choice is discretionary; different choices give opposite labels.
- It is a mean-reversion assumption; nothing guarantees ranges hold.

## Relevant timeframes and sessions

Any; usually a higher-timeframe range with lower-timeframe entries.

## Entry, stop and target implications

Acts as a filter that mechanically helps satisfy the planned 3:1 constraint; see [[Take-Profit Targets and Reward-to-Risk Constraints]]. That makes it attractive for the wrong reason: it raises planned R without evidence that the win rate holds up.

## Risk implications

None specific.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]].

## Experimental results

No project experiments yet.

## Open questions

- Is `z` (position within the prior-day or overnight range) a useful continuous feature for any model?
