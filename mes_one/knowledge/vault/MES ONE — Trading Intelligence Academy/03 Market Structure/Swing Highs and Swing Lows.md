---
title: "Swing Highs and Swing Lows"
type: method
tags: [market-structure, pivots, fractal, look-ahead]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Break of Structure and Change of Character]]", "[[Equal Highs and Equal Lows]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]", "[[Liquidity Sweep and Stop Run]]", "[[Chart Patterns - Academic Evidence]]"]
testable_hypothesis: "Compute swing points with and without the confirmation lag on the same data; any strategy whose results collapse when the lag is enforced was using future information."
---

# Swing Highs and Swing Lows

## Definition

A **swing high** is a bar whose high is higher than the highs of a fixed number of bars on each side; a **swing low** is the mirror image. They are also called pivots or fractals. They are the building blocks of every market-structure concept in this vault.

## In simple English

A swing high is a little peak on the chart: the price went up, then came back down. You can only be sure it was a peak *after* a few lower bars have printed. That waiting time is the catch that many backtests forget.

## Mathematical definition

With left width `L` and right width `Rw` (commonly `L = Rw = 2`, a five-bar fractal):

- Bar `i` is a swing high if `high[i] > high[i-k]` for `k = 1..L` and `high[i] > high[i+k]` for `k = 1..Rw`. (Decide in advance whether ties count; strict inequality is used here.)
- Swing low: same with lows and `<`.
- **Confirmation time**: the swing at bar `i` becomes known only at the **close of bar `i + Rw`**. Any signal that references it must be timestamped no earlier than that.

![[swing-pivot-confirmation-lag.svg]]

Alternative definitions: **ZigZag** (a swing is confirmed when price reverses by a threshold percentage or ATR multiple); kernel-regression extrema (see [[Chart Patterns - Academic Evidence]]). Each has its own lag.

## How to recognise it

By the algorithm, with `L`, `Rw` and the tie rule recorded.

## What it may indicate

Nothing by itself. Swing points are reference levels used by other concepts (structure breaks, stops, liquidity pools).

## When it fails

- **Look-ahead**: plotting libraries mark the swing at bar `i`; code that reads that marker at bar `i` has seen `Rw` bars into the future. This is the single most common bug in structure-based backtests.
- **Repainting**: ZigZag's last leg changes until confirmed.
- **Parameter sensitivity**: different `L, Rw` give different "structure"; there is no correct setting.
- **Bar-size dependence**: swings on 1-minute and 5-minute bars disagree.

## Relevant timeframes and sessions

Any bar size. Around the maintenance break the neighbour bars are separated by an hour's gap; decide whether swings may span it.

## Entry, stop and target implications

Structural stops are usually placed a buffer beyond the most recent **confirmed** swing. Because confirmation is late, price may already be `Rw` bars away from the swing when it becomes usable.

## Risk implications

Unconfirmed swings inflate backtests; confirmed swings are honest but late. The honest version is the only one allowed.

## Evidence and sources

An algorithmic definition, not an empirical claim; no source was required. Graded D because the concept's trading usefulness rests on practitioner convention.

## Experimental results

No project experiments yet.

## Open questions

- Which `(L, Rw)` or ATR-threshold gives swing levels that are most stable across bar sizes?
