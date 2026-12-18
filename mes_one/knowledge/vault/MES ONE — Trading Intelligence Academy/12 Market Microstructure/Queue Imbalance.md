---
title: "Queue Imbalance"
type: paper
tags: [queue-imbalance, order-book, microstructure, prediction]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://arxiv.org/pdf/1512.03492
  - https://ideas.repec.org/p/arx/papers/1512.03492.html
related: ["[[Microprice]]", "[[Order Flow Imbalance]]", "[[CME Globex FIFO Matching and Queue Priority]]", "[[Slippage, Queue Position and Fill Modelling]]"]
testable_hypothesis: "With top-of-book data, fit a logistic regression of next mid-price move direction on queue imbalance for MES and report the probability curve; expect a strong relation because MES is a large-tick contract."
---

# Queue Imbalance

## Definition

**Queue imbalance** is the normalised difference between the sizes at the best bid and best ask. Gould and Bonart show that it predicts the **direction of the next mid-price move**.

## In simple English

If far more contracts are waiting to buy at the best bid than to sell at the best ask, the small ask queue will probably be used up first, and the price will tick up. Queue imbalance measures how lopsided the two queues are.

## Mathematical definition

`QI = (qb - qa) / (qb + qa)`, between -1 and +1.

Logistic model for the probability that the next mid-price move is upward: `P(up) = 1 / (1 + exp(-(a + b x QI)))`.

## How to recognise it

Needs best bid and ask sizes at each book update.

## What it may indicate

Gould and Bonart fit logistic regressions for 10 liquid Nasdaq stocks and, for every stock, strongly reject the hypothesis of no relationship between queue imbalance and the direction of the next mid-price move. Compared with a null model, the fits give a **considerable improvement for large-tick stocks** and a moderate improvement for small-tick stocks. Local logistic regression does slightly better at higher computational cost.

ES and MES are large-tick instruments (the spread is usually one tick), so the large-tick result is the relevant one, although the study is on equities.

## When it fails

- It predicts the **direction of the next one-tick move**, not when it happens or what follows.
- To profit a trader must be at the front of the queue on the right side, or pay a one-tick spread that equals the whole predicted move. This is a speed game.
- Displayed queues can be withdrawn ("spoofing" is illegal but fleeting liquidity is not).
- Not computable from OHLCV.

## Relevant timeframes and sessions

Tick by tick.

## Entry, stop and target implications

The practical lesson for a slower strategy: a **passive limit order tends to be filled when the queue imbalance has turned against it**, i.e. just before price moves through it. Fills on limit orders are therefore negatively selected. A bar-based simulator must penalise limit fills accordingly; see [[Slippage, Queue Position and Fill Modelling]].

## Risk implications

Over-optimistic limit-order fills are a major source of inflated simulated win rates.

## Evidence and sources

Gould, M. D. and Bonart, J., "Queue Imbalance as a One-Tick-Ahead Price Predictor in a Limit Order Book", arXiv 1512.03492 (2015). Abstract verified; accuracy figures were not read and are not quoted.

## Experimental results

No project experiments yet.

## Open questions

- Quantify adverse selection for a limit order joining the back of the MES best-bid queue.
