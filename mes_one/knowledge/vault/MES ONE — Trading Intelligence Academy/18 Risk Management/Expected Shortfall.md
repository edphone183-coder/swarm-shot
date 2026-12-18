---
title: "Expected Shortfall"
type: concept
tags: [expected-shortfall, var, tail-risk, risk]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.arxiv.org/abs/cond-mat/0104295
  - https://www.eba.europa.eu/sites/default/documents/files/document_library/1017256/A%20universal%20stress%20scenario%20approach%20to%20capitalise%20NMRF.pdf
related: ["[[Risk of Ruin]]", "[[Equity Index Price Limits and Circuit Breakers]]", "[[Volatility Targeting]]", "[[Stationary Block Bootstrap]]"]
testable_hypothesis: "Report 97.5% expected shortfall of daily simulated P&L for every strategy; reject strategies whose expected shortfall exceeds a pre-set multiple of average daily profit."
---

# Expected Shortfall

## Definition

**Value at Risk (VaR)** at level `a` is the loss that is exceeded only `(1 - a)` of the time. **Expected Shortfall (ES)**, also called conditional VaR, is the **average loss in the worst `(1 - a)` of cases**. (Note: in this note ES means expected shortfall, not the E-mini contract.)

## In simple English

VaR says "on 39 days out of 40 I lose less than X". Expected shortfall answers the more useful question: "on that fortieth day, how much do I lose on average?"

## Mathematical definition

For a loss variable `L` with continuous distribution: `ES_a = E[ L | L >= VaR_a ]`.

Empirical estimator from `n` daily losses sorted from worst to best, with `k = ceil(n x (1 - a))`: `ES_a = (1 / k) x (sum of the k largest losses)`.

Acerbi and Tasche show that expected shortfall, defined as the average loss in the worst 100(1-a)% of cases, is a **coherent** risk measure (in particular it is sub-additive), whereas VaR is not. Banking regulation (the Basel market-risk framework, FRTB) replaced 99% VaR with **97.5% expected shortfall** calibrated to a stress period.

## How to recognise it

A risk report line such as "97.5% 1-day ES = $x".

## What it may indicate

Tail thickness. Two strategies with the same volatility can have very different expected shortfall if one of them occasionally gaps through its stops.

## When it fails

- With few observations the tail average rests on a handful of days: 800 sessions at 97.5% is 20 days.
- Historical ES cannot include events absent from the sample. Add explicit stress scenarios, for example a locked-limit day from [[Equity Index Price Limits and Circuit Breakers]].
- Intraday stop-outs truncate observed losses in a backtest more neatly than they would in live trading.

## Relevant timeframes and sessions

Daily P&L is the natural unit; per-trade ES is also informative.

## Entry, stop and target implications

None directly; it constrains position size.

## Risk implications

Sizing on volatility alone ignores gap risk. A daily loss limit in the simulator is a crude but effective ES control.

## Evidence and sources

Acerbi, C. and Tasche, D., "On the coherence of Expected Shortfall" (arXiv cond-mat/0104295, first posted 2001, later journal publication). A European Banking Authority paper confirms the replacement of 1% VaR measures by 97.5% ES in the Basel framework.

## Experimental results

No project experiments yet.

## Open questions

- What daily loss limit, in R-multiples, is consistent with the project's capital-protection goals?
