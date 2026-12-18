---
title: "VWAP and VWAP Bands"
type: concept
tags: [vwap, volume, benchmark, mean-reversion]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/trading/equity-index/fairvaluefaq.html
  - https://www.cxoadvisory.com/momentum-investing/complex-intraday-time-series-momentum-strategy-applied-to-spy/
related: ["[[Volume Profile - POC VAH VAL]]", "[[Mark-to-Market and Daily Settlement]]", "[[Intraday Momentum]]", "[[Premium and Discount Zones]]", "[[Globex Trading Hours and Daily Maintenance Break]]"]
testable_hypothesis: "Test whether the sign of (price - session VWAP) at a fixed clock time predicts the return to the close, against the simpler predictor (price - session open)."
---

# VWAP and VWAP Bands

## Definition

The **volume-weighted average price (VWAP)** over a period is total traded value divided by total traded volume: the average price paid per contract. **VWAP bands** are lines drawn a number of volume-weighted standard deviations above and below it.

## In simple English

VWAP answers "what price did the average contract trade at today?" If the current price is above it, the average buyer today is in profit; below it, in loss. Institutions use it as a yardstick for how well their orders were executed.

## Mathematical definition

With trades (or bars) `i` since the anchor time, price `p_i` and volume `v_i`:

- `VWAP = sum(p_i x v_i) / sum(v_i)`.
- Volume-weighted variance: `var = sum(v_i x (p_i - VWAP)^2) / sum(v_i)`; bands at `VWAP +/- k x sqrt(var)`.
- From bars, `p_i` is approximated by the typical price `(H + L + C) / 3`; this is an approximation of true trade-level VWAP.
- **Anchor** must be stated: Globex session start (6:00 p.m. ET), cash open (9:30 a.m. ET), or an event time ("anchored VWAP").

VWAP is computed only from past data, so it has no look-ahead, but early in the session it rests on little volume and is unstable.

## How to recognise it

A slowly moving line that price crosses back and forth; flatter as the day goes on because each new trade is a smaller share of the total.

## What it may indicate

- A fair-price reference for the session. Its official role: CME daily settlement prices for ES are a 30-second VWAP (see [[Mark-to-Market and Daily Settlement]]).
- Claimed by practitioners: support or resistance, trend filter (above = bullish), mean-reversion target. These claims are untested here.
- One working paper's intraday momentum strategy is described (by a third-party summary) as using VWAP as a trailing-stop reference; see [[Intraday Momentum]].

## When it fails

- Price-relative-to-VWAP is highly correlated with the day's return so far; it may add nothing beyond "is the market up or down today".
- Different anchors give different lines; choosing the anchor after the fact is overfitting.
- On 23-hour data, a Globex-anchored VWAP is dominated by whichever period has most volume (the US session), so overnight it is thinly based.
- Bands assume a stable distribution around VWAP; on trend days price rides one band all day.

## Relevant timeframes and sessions

Intraday; resets each session.

## Entry, stop and target implications

Used as a target for mean-reversion trades or as a trailing stop for trend trades. Neither use has rigorous support that was found.

## Risk implications

None specific.

## Evidence and sources

The definition is arithmetic. No peer-reviewed study of VWAP as a trading signal was read; the origin of VWAP as an execution benchmark is usually credited to Berkowitz, Logue and Noser (1988), which was **not** verified in this session. Grade D for the trading claims.

## Experimental results

No project experiments yet.

## Open questions

- Which anchor, if any, yields a VWAP feature with incremental predictive value in MES?
