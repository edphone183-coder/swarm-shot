---
title: "SMT Divergence"
type: hypothesis
tags: [smt, divergence, intermarket, ict]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[MNQ and NQ Nasdaq-100 Contract Specifications]]", "[[Swing Highs and Swing Lows]]", "[[E-mini Futures Lead Price Discovery]]", "[[ICT and SMC Evidence Review]]"]
testable_hypothesis: "Detect coded SMT divergences between MES and MNQ and compare forward MES returns after divergences with forward returns after non-divergent swings at matched times."
---

# SMT Divergence

## Definition

**SMT divergence** ("smart money technique") is an ICT term for a disagreement between two correlated markets at a swing point: one makes a new extreme while the other fails to. For index futures the usual pair is S&P 500 (ES/MES) and Nasdaq-100 (NQ/MNQ).

## In simple English

Normally the S&P and the Nasdaq move together. If the S&P pushes to a new low but the Nasdaq refuses to, the teaching is that the selling is running out of steam and a bounce is likely.

## Mathematical definition

Using confirmed swing lows in both markets on the same bar size:

- Let `A1, A2` be consecutive swing lows in market A and `B1, B2` the swing lows in market B nearest in time (within `w` bars).
- **Bullish SMT**: `A2 < A1` (lower low) while `B2 > B1` (higher low), or vice versa.
- **Bearish SMT**: mirror with swing highs.
- Known when the later of the two second swings is confirmed.

## How to recognise it

By the paired-swing rule. Requires synchronised data for both markets.

## What it may indicate

Claimed: reversal. A plainer reading: sector rotation between technology-heavy and broader indices, which says nothing certain about direction.

## When it fails

- The two indices have different compositions; they diverge for fundamental reasons (for example a large technology stock moving on earnings).
- Swing-matching tolerance `w` and swing width are free parameters.
- Adding a second market doubles data requirements and adds trials.
- Divergences are frequent; most are followed by nothing notable.

## Relevant timeframes and sessions

Usually applied at session extremes.

## Entry, stop and target implications

Used as confirmation for a [[Liquidity Sweep and Stop Run]] entry.

## Risk implications

None specific.

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]]. Academic work on *price discovery* between related index products exists (see [[E-mini Futures Lead Price Discovery]]) but addresses which market leads, not divergence signals.

## Experimental results

No project experiments yet.

## Open questions

- Is the MES-MNQ return spread mean-reverting intraday at any horizon, net of costs in both contracts?
