---
title: "Breakout and Retest"
type: hypothesis
tags: [breakout, retest, price-action, entry]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
related: ["[[Failed Breakout]]", "[[Opening Range and Opening Range Breakout]]", "[[Support and Resistance and Order Clustering]]", "[[Break of Structure and Change of Character]]", "[[CME Globex FIFO Matching and Queue Priority]]"]
testable_hypothesis: "Compare net expectancy of (a) entering on the breakout bar and (b) entering only on a coded retest, including the trades that never retest; reject the retest rule if (b) is not better per unit of risk."
---

# Breakout and Retest

## Definition

A **breakout** occurs when price closes beyond a defined level (a range boundary, prior high or low). A **retest** is a subsequent return to that level from the other side, which then holds. The breakout-and-retest hypothesis is that entering on the retest gives a better entry than chasing the breakout.

## In simple English

The price breaks above a ceiling. Rather than buying straight away, you wait to see whether it dips back to the old ceiling and bounces, as if the ceiling had become a floor. If it does, you buy there with a nearby stop.

## Mathematical definition

For a resistance level `Lv` and long setups:

1. **Breakout**: first bar `b` with `close[b] > Lv + x`, where `x` is a buffer (for example 1 tick or `0.1 x ATR`).
2. **Retest window**: bars `b+1 .. b+W`.
3. **Retest touch**: a bar `r` in the window with `low[r] <= Lv + y` (tolerance `y`).
4. **Hold**: `close[r] > Lv` (or the next bar closes above the high of bar `r`).
5. **Entry**: at the close of the holding bar, or by limit at `Lv + y`.
6. **Invalidation**: any close below `Lv - z` before entry cancels the setup; this becomes a [[Failed Breakout]].

![[breakout-retest.svg]]

## How to recognise it

By the five-step state machine with `x, y, z, W` fixed in advance.

## What it may indicate

Claimed: former resistance acts as support. A possible mechanism from currency-market evidence: take-profit orders cluster at salient levels and stop-loss orders just beyond them (Osler 2003), so trends tend to stall at such levels and accelerate once through them.

## When it fails

- **Selection effect**: the strongest breakouts never retest, so a retest-only rule skips the best trades and takes the hesitant ones.
- **Limit-order fills**: a limit at the level is filled most reliably when price is about to go through it (adverse selection) and may not be filled on a one-tick touch; see [[CME Globex FIFO Matching and Queue Priority]].
- Four free parameters invite overfitting.
- No rigorous study of this pattern on index futures was found.

## Relevant timeframes and sessions

Often applied to the opening range, prior-day high and low, and overnight high and low.

## Entry, stop and target implications

Stop below the retest low (or below `Lv - z`); the small stop distance is the pattern's appeal because it makes a 3:1 target arithmetically easier. A smaller stop is also hit more often and costs more in R; see [[MES Trading Costs and Fees]].

## Risk implications

High frequency of small losses; cost-sensitive.

## Evidence and sources

Practitioner pattern. The Osler paper is indirect, currency-market evidence about order clustering, not a test of this setup.

## Experimental results

No project experiments yet.

## Open questions

- What fraction of coded breakouts in MES retest within `W` bars, and how does that fraction vary by time of day?
