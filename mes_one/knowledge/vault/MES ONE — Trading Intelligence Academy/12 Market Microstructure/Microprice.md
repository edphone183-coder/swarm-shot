---
title: "Microprice"
type: concept
tags: [microprice, order-book, microstructure, fair-value]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/taf/quantf/v18y2018i12p1959-1966.html
  - https://www.ma.imperial.ac.uk/~ajacquie/Gatheral60/Slides/Gatheral60 - Stoikov.pdf
related: ["[[Queue Imbalance]]", "[[Order Flow Imbalance]]", "[[CME Globex FIFO Matching and Queue Priority]]", "[[Slippage, Queue Position and Fill Modelling]]"]
testable_hypothesis: "With top-of-book data, compare the mid-price, the weighted mid-price and an estimated micro-price as predictors of the mid-price a few seconds ahead in MES."
---

# Microprice

## Definition

The **micro-price** (Stoikov, 2018) is an estimate of the fair price of an asset between the bid and the ask that takes account of the **sizes** resting at the best bid and ask and of the **spread**. It is defined as the limit of expected future mid-prices given the current top-of-book state.

## In simple English

The bid is 6000.00 and the ask is 6000.25. The halfway point says fair value is 6000.125. But if 900 contracts are waiting to buy at the bid and only 50 are offered at the ask, the next move is far more likely to be up, so the "true" price is closer to the ask. The micro-price puts a number on that.

## Mathematical definition

- Mid-price: `M = (Pb + Pa) / 2`.
- Imbalance: `I = qb / (qb + qa)`, between 0 and 1.
- **Weighted mid-price** (simple approximation): `W = I x Pa + (1 - I) x Pb`.
- **Micro-price**: `P_micro = M + g(I, S)`, where `S` is the spread and `g` is estimated from data by treating `(I, S)` as a discretised Markov state and computing the expected sequence of future mid-price changes. By construction the micro-price is a martingale: its expected future value equals its current value.

(Example prices above are illustrative only.)

## How to recognise it

Requires best bid and ask prices **and sizes**. Not computable from OHLCV.

## What it may indicate

The paper reports that the micro-price is empirically a better predictor of short-term prices than either the mid-price or the weighted mid-price. The mid-price ignores sizes; the weighted mid is noisy and not a martingale.

## When it fails

- In a one-tick-spread market such as ES and MES during US hours, `S` is almost always one tick, so the information is nearly all in `I`.
- Displayed size can be cancelled in microseconds; imbalance is a fleeting signal.
- The predicted move is a fraction of a tick, smaller than the cost of crossing the spread.
- Estimation of `g` needs large amounts of book data.

## Relevant timeframes and sessions

Sub-second to seconds.

## Entry, stop and target implications

For this project its use is in **marking and fill simulation**: valuing open positions at a micro-price rather than last trade reduces bid-ask bounce noise, and a limit order on the thin side of the book is more likely to be run over.

## Risk implications

None for an OHLCV simulator beyond recognising what information it lacks.

## Evidence and sources

Stoikov, S. (2018), "The micro-price: a high-frequency estimator of future prices", Quantitative Finance 18(12), 1959-1966. Abstract verified.

## Experimental results

No project experiments yet.

## Open questions

- Is MES's own book imbalance informative once ES's imbalance is known?
