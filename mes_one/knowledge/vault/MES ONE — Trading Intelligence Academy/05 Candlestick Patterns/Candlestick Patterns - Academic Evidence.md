---
title: "Candlestick Patterns - Academic Evidence"
type: paper
tags: [candlesticks, patterns, evidence]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://econpapers.repec.org/RePEc:eee:jbfina:v:30:y:2006:i:8:p:2303-2323
  - https://mro.massey.ac.nz/items/edc6c1cf-63d9-4c94-a13d-92ffe1a53481/full
  - https://econpapers.repec.org/RePEc:eee:jbfina:v:61:y:2015:i:c:p:172-183
related: ["[[Technical Analysis Profitability - Academic Evidence]]", "[[Chart Patterns - Academic Evidence]]", "[[Swing Highs and Swing Lows]]", "[[Same-Bar Stop and Target Ambiguity]]"]
testable_hypothesis: "Define each candlestick pattern as code, then compare forward returns after the pattern with forward returns after randomly chosen bars matched for time of day and volatility; reject the pattern if the difference is not significant after multiple-testing correction."
---

# Candlestick Patterns - Academic Evidence

## Definition

A **candlestick** summarises one time period by its open, high, low and close. The *body* spans open to close; the *wicks* (shadows) extend to the high and low. **Candlestick patterns** are named one- to three-bar shapes (hammer, engulfing, doji and so on) that are claimed to predict short-term direction.

## In simple English

Each candle is a little picture of a tug-of-war in one time slice. Trading folklore says certain shapes mean the tug-of-war is about to be won by one side. When researchers tested the best-known shapes on large US stocks, they did not find that trading them made money.

## Mathematical definition

For bar `t` with `O, H, L, C`: `body = |C - O|`, `range = H - L`, `upper_wick = H - max(O, C)`, `lower_wick = min(O, C) - L`.

Example reproducible definitions (thresholds are arbitrary choices that must be fixed in advance):
- **Doji**: `body <= 0.1 x range` and `range > 0`.
- **Hammer**: `lower_wick >= 2 x body`, `upper_wick <= 0.25 x range`, occurring after a decline (which itself needs a definition, for example close below the close 5 bars earlier).
- **Bullish engulfing**: bar `t-1` has `C < O`; bar `t` has `C > O`, `O_t <= C_(t-1)` and `C_t >= O_(t-1)`.

On 23-hour futures, consecutive bars rarely gap, so "open below prior close" conditions from daily-stock folklore almost never occur intraday; patterns must be re-specified.

## How to recognise it

By the coded definitions above, not by eye.

## What it may indicate

Claimed: reversal or continuation. Evidence: see below.

## When it fails

- **Marshall, Young and Rose (2006, Journal of Banking and Finance 30(8), 2303-2323)** test candlestick strategies on Dow Jones Industrial Average component stocks. The underlying doctoral thesis (1992-2002 data) concludes that candlestick trading strategies **do not have value** and that there is no evidence a trader following them would out-perform the market. A 2007 follow-up by the same authors found them not generally profitable on large US stocks.
- **Lu, Chen and Hsu (2015, Journal of Banking and Finance 61)** report that on DJIA components the patterns are not profitable under the Marshall-Young-Rose holding rule but that some patterns appear profitable under a different holding strategy. That is mixed evidence and is vulnerable to the multiple-testing critique.
- No peer-reviewed study of candlestick patterns on intraday E-mini data was found.

## Relevant timeframes and sessions

The tested evidence is daily bars on stocks.

## Entry, stop and target implications

A pattern's wick is often used as a stop location. This is a convention, not a tested optimum.

## Risk implications

Dozens of patterns times several bar sizes times several holding rules is hundreds of trials; some will look good by chance. See [[Deflated Sharpe Ratio]].

## Evidence and sources

Publication details verified; the journal abstract of the 2006 paper was not retrieved, so its conclusion is taken from the thesis abstract on which it is based.

## Experimental results

No project experiments yet.

## Open questions

- Do candle features (body ratio, wick ratio) carry any information as *continuous model inputs* even if named patterns do not work as stand-alone rules?
