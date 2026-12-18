---
title: "Fair Value Gap"
type: hypothesis
tags: [fvg, imbalance, ict, smc]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://forextester.com/blog/fair-value-gap-backtest/
  - https://backtrex.com/en/backtests/ict-fair-value-gap-nasdaq
related: ["[[ICT and SMC Evidence Review]]", "[[Order Block]]", "[[Premium and Discount Zones]]", "[[Swing Highs and Swing Lows]]", "[[Win-Rate Confidence Intervals and Sample Size]]"]
testable_hypothesis: "For every coded FVG, compare the probability that price returns to the gap within N bars with the probability that it returns to a control level at the same distance placed at a random time; then test forward returns after the touch against the same control."
---

# Fair Value Gap

## Definition

A **fair value gap (FVG)**, also called an imbalance, is a three-candle formation in which the wicks of the first and third candles do not overlap, leaving a price range that was crossed by the middle candle alone.

## In simple English

The price moved so quickly in one candle that it left a "hole": a band of prices that only that one candle traded through. The idea taught in ICT circles is that the market tends to come back later to "fill" the hole, and that the hole can act as support or resistance when it does.

## Mathematical definition

For three consecutive bars `1, 2, 3`:

- **Bullish FVG** if `low[3] > high[1]`. Gap zone = `[high[1], low[3]]`.
- **Bearish FVG** if `high[3] < low[1]`. Gap zone = `[high[3], low[1]]`.
- The gap is **known only at the close of bar 3**.
- Optional minimum size: `gap_height >= g` (for example 2 ticks or `0.25 x ATR`), fixed in advance.
- **Mitigation / fill**: first later bar whose low (bullish case) trades into the zone; "full fill" when it reaches `high[1]`. Midpoint ("consequent encroachment" in ICT terms) = average of the zone bounds.

![[fair-value-gap.svg]]

## How to recognise it

By the inequality above. Note that the pattern is identical to a wide-range candle whose neighbours do not overlap; it is a volatility event described in different words.

## What it may indicate

Claimed: (a) price will return to the gap; (b) the gap will then hold as support or resistance. These are two separate hypotheses.

## When it fails

- **Fill rates are uninformative without a control.** A price a short distance away is very likely to be revisited regardless of how it was formed. One vendor study found in this session (not peer-reviewed) examined 264,541 EURUSD one-hour gaps and reported that although 94.9% filled within a month, the gap's touch rate was no better than that of a control level, and that the reward curve "lies on top of the chance curve". A separate unreviewed backtest of an FVG strategy on the Nasdaq reported +38% over ten years against +527% for buy-and-hold.
- Small gaps occur constantly on one-minute bars; with a minimum-size filter, bar-size choice and entry rule, the parameter space is large.
- Using bar 3's low before bar 3 has closed is look-ahead.

## Relevant timeframes and sessions

Any. Largest gaps form at the open and on news bars, exactly where execution is worst.

## Entry, stop and target implications

Convention: limit entry at the gap edge or midpoint, stop beyond the far side of the gap or of bar 1, target a prior swing. Limit entries need the conservative fill rule in [[CME Globex FIFO Matching and Queue Priority]].

## Risk implications

High trial count; treat any positive backtest as provisional until it passes [[Deflated Sharpe Ratio]].

## Evidence and sources

Definitions here are reconstructed from common practitioner usage, which varies between teachers; no canonical or peer-reviewed specification exists, and none was verified in this session. A search in this session for peer-reviewed or otherwise rigorous public evidence of a persistent edge from ICT or Smart Money Concepts found none; results were vendor blogs, community scripts and unreviewed backtests. See [[ICT and SMC Evidence Review]]. The two cited pages are commercial blog posts and are included as the only quantified tests found, not as reliable evidence.

## Experimental results

No project experiments yet.

## Open questions

- Controlled fill-and-hold test on MES with matched random levels.
