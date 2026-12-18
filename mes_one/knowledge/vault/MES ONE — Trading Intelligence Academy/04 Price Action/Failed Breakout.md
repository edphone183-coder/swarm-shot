---
title: "Failed Breakout"
type: hypothesis
tags: [failed-breakout, false-break, reversal, price-action]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Breakout and Retest]]", "[[Liquidity Sweep and Stop Run]]", "[[Opening Range and Opening Range Breakout]]", "[[Equal Highs and Equal Lows]]"]
testable_hypothesis: "Count coded failed breakouts and measure forward returns in the fade direction against matched random bars; reject if no significant difference net of costs."
---

# Failed Breakout

## Definition

A **failed breakout** (false break, or "fake-out") is a move beyond a level that reverses back inside within a short time. The hypothesis is that the failure itself predicts a move in the opposite direction.

## In simple English

The price pokes above the ceiling, tempting breakout buyers in, then drops back under it. Those buyers are now trapped in losing trades and must sell, which may push the price down further.

## Mathematical definition

For level `Lv` (resistance):

1. **Excursion**: a bar `e` with `high[e] > Lv`.
2. **Failure**: within `F` bars (including `e` itself for the single-bar version), a bar `f` with `close[f] < Lv`.
3. **Depth limit** (optional): `max(high[e..f]) - Lv <= d`, to exclude genuine breakouts that later reverse.
4. **Signal**: short at the close of bar `f`; stop above `max(high[e..f])` plus a buffer.

The single-bar version (wick above, close below) is the same event that ICT vocabulary calls a liquidity sweep; see [[Liquidity Sweep and Stop Run]].

## How to recognise it

A wick through a level with the close back inside, or a close outside followed within a few bars by a close back inside.

## What it may indicate

Claimed: trapped traders fuel a reversal. Untested here.

## When it fails

- A failure can itself fail: price dips back inside, then breaks out for good.
- Whether an excursion is a "breakout" or a "failed breakout" is only known `F` bars later; signals must be timestamped at bar `f`.
- In strong trends, fading breakouts is costly.
- The pattern and its opposite ([[Breakout and Retest]]) between them cover almost every outcome; only pre-registered, coded definitions make either testable.

## Relevant timeframes and sessions

Commonly cited at the overnight high and low shortly after the 9:30 a.m. ET open, and at the prior day's high and low.

## Entry, stop and target implications

The stop sits just beyond the excursion extreme, typically a short distance; the natural target is the opposite side of the range.

## Risk implications

Entries occur on wide, fast bars where slippage is high.

## Evidence and sources

Practitioner pattern; no rigorous evidence was found or read in this session.

## Experimental results

No project experiments yet.

## Open questions

- Is the reversal rate after failed breaks of the overnight range different from the unconditional reversal rate at the same clock time?
