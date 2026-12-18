---
title: "Order Flow Imbalance"
type: paper
tags: [order-flow, ofi, price-impact, microstructure]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://arxiv.org/abs/1011.6402
  - https://ideas.repec.org/a/oup/jfinec/v12y2013i1p47-88.html
related: ["[[Queue Imbalance]]", "[[Microprice]]", "[[Cumulative Volume Delta and Absorption]]", "[[Slippage, Queue Position and Fill Modelling]]"]
testable_hypothesis: "With top-of-book data, regress 10-second MES mid-price changes on OFI over the same interval and report R-squared and the slope's relation to average depth; then test whether lagged OFI predicts the next interval at all."
---

# Order Flow Imbalance

## Definition

**Order flow imbalance (OFI)** measures the net pressure at the best bid and ask from all order-book events: limit orders added, cancellations and market orders. Cont, Kukanov and Stoikov show that over short intervals price changes are driven mainly by OFI.

## In simple English

Think of the best bid and best ask as two piles of orders. Buying pressure either adds to the bid pile or eats into the ask pile; selling pressure does the reverse. OFI keeps the score. When the score is strongly positive over the last few seconds, the price has almost always moved up over those same seconds.

## Mathematical definition

For consecutive book states `n-1, n` with best bid price and size `(Pb, qb)` and best ask `(Pa, qa)`:

`e_n = I[Pb_n >= Pb_(n-1)] x qb_n - I[Pb_n <= Pb_(n-1)] x qb_(n-1) - I[Pa_n <= Pa_(n-1)] x qa_n + I[Pa_n >= Pa_(n-1)] x qa_(n-1)`

`OFI over an interval = sum of e_n`.

Model: `delta_P = beta x OFI + noise`, with `beta` **inversely proportional to market depth**.

(The event formula is the standard statement of the paper's definition and was not re-read in the preprint this session.)

## How to recognise it

Needs every update of best bid and ask prices and sizes (top-of-book, "level 1" with sizes). Cannot be computed from candles or from trades alone.

## What it may indicate

The paper (50 US stocks, NYSE TAQ data) finds a **linear relation between OFI and price changes** with slope inversely proportional to depth, and shows that this implies the well-known square-root relation between price moves and volume, which the authors find noisier and less robust than the OFI relation.

## When it fails

- The relation is **contemporaneous**: it explains the price change over the same interval. Predicting the *next* interval is a much weaker effect and is where competition among fast participants is fiercest.
- Stocks in 2010 are not index futures today; ES and MES are large-tick, very deep markets where queue dynamics dominate (see [[Queue Imbalance]]).
- MES depth is partly a reflection of ES; OFI in ES probably matters more for MES prices than MES's own OFI (untested).

## Relevant timeframes and sessions

Seconds to tens of seconds.

## Entry, stop and target implications

Not usable for entries in an OHLCV simulator. Its main value here is for **realistic fill modelling**: when OFI is against a resting limit order, the order is more likely to be filled and then lose.

## Risk implications

Any backtest that fills limit orders without regard to order flow ignores adverse selection.

## Evidence and sources

Cont, R., Kukanov, A. and Stoikov, S., "The Price Impact of Order Book Events", Journal of Financial Econometrics 12(1), 47-88; arXiv 1011.6402. Abstract verified.

## Experimental results

No project experiments yet.

## Open questions

- Out-of-sample predictive power of lagged ES OFI for MES at 1-10 second horizons, net of a one-tick spread.
