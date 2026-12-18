---
title: "Cumulative Volume Delta and Absorption"
type: concept
tags: [order-flow, cvd, absorption, data-requirements]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://papers.ssrn.com/abstract=1989555
  - https://econpapers.repec.org/RePEc:eee:jfinec:v:120:y:2016:i:2:p:269-285
  - https://repec.econ.au.dk/repec/creates/rp/13/rp13_43.pdf
related: ["[[Order Flow Imbalance]]", "[[Queue Imbalance]]", "[[Order Block]]", "[[Liquidity Sweep and Stop Run]]", "[[Current Weaknesses - Starting Stub]]"]
testable_hypothesis: "If tick data with aggressor flags becomes available, compare true per-bar delta with the OHLCV-based approximations below and report the correlation; the approximations are rejected as features if the correlation is low."
---

# Cumulative Volume Delta and Absorption

## Definition

- **Volume delta** of a bar: volume of trades initiated by buyers (executed at the ask) minus volume initiated by sellers (executed at the bid).
- **Cumulative volume delta (CVD)**: the running sum of delta.
- **Absorption**: heavy aggressive volume on one side that fails to move the price, interpreted as passive limit orders soaking it up.

## In simple English

Every trade has an impatient side, the one who crossed the spread to get it done. Delta counts whether impatient buyers or impatient sellers were busier. Absorption is when lots of impatient sellers hit the market and yet the price does not fall, suggesting a big patient buyer is sitting there.

## Mathematical definition

For trades `j` in bar `t` with size `v_j` and aggressor sign `s_j` (+1 buyer-initiated, -1 seller-initiated):

`delta_t = sum_j s_j x v_j`, `CVD_t = sum over u <= t of delta_u`.

A coded absorption flag: `|delta_t| >= k x median|delta|` for that time of day **and** `|close_t - open_t| <= 1 tick` (or price moves against the delta sign).

## How to recognise it

Requires **trade-by-trade data with the aggressor side**. CME's market data feed identifies the aggressor on each trade; a vendor's "tick data" may or may not preserve it (check; UNVERIFIED for any specific vendor).

## What it may indicate

Short-horizon pressure. Academic work on the closely related order flow imbalance finds a strong contemporaneous relation with price changes over short intervals; see [[Order Flow Imbalance]].

## When it fails

### Why CVD and absorption CANNOT be computed from OHLCV candles

An OHLCV bar contains five numbers: open, high, low, close and **total** volume. It does not record, for any trade, whether the buyer or the seller was the aggressor. Infinitely many different buy/sell splits are consistent with the same bar. Therefore:

- **Delta from OHLCV is an estimate, never a measurement.** Common proxies such as `volume x (close - open) / (high - low)` or "up-bar volume minus down-bar volume" are functions of price alone; they add no information beyond the candle itself and must not be labelled CVD.
- **Bulk volume classification (BVC)** (Easley, Lopez de Prado and O'Hara) deliberately estimates buy and sell volume from the standardised price change of each bar. Its authors report that it classifies well and relates to information-based trading; an independent study by Andersen and Bondarenko finds it **inferior to a tick rule on individual trades** and reports systematic errors correlated with volume and volatility. The authors disclose a patent interest in BVC.
- **Absorption** needs to know that aggressive volume hit resting orders at a specific price; candles cannot show this at all. A "high volume, small body" candle is equally consistent with balanced two-way trading.
- Even with true delta, "who" was absorbing (institution or not) is unknowable.

Other failure modes with real data: delta is strongly correlated with the bar's return (it mostly restates it); CVD "divergences" are frequent and weak; iceberg orders and trades inside the spread blur classification.

## Relevant timeframes and sessions

Seconds to minutes. Delta norms vary by time of day; normalise as in [[Intraday Volume and Volatility Seasonality]].

## Entry, stop and target implications

None can be relied on in an OHLCV-only simulator. Any rule in this project that mentions delta, CVD, absorption, footprint or "institutional buying" must be disabled or clearly labelled as a price-only proxy until tick data with aggressor flags is available.

## Risk implications

Mislabelled proxy features give false confidence that the model "sees order flow".

## Evidence and sources

Easley, Lopez de Prado and O'Hara, "Discerning information from trade data" (Journal of Financial Economics 120, 2016) and related BVC working papers; Andersen and Bondarenko's critique. Abstract-level verification. Grade C: the concept is well defined and order-flow effects are documented, but the popular trading interpretations of CVD and absorption are untested here and the candle-based versions are not valid measurements.

## Experimental results

No project experiments yet.

## Open questions

- Does the project's future data source preserve the CME aggressor flag?
