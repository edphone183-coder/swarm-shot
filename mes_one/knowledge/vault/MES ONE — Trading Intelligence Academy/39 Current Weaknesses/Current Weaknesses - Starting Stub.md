---
title: "Current Weaknesses - Starting Stub"
type: concept
tags: [weaknesses, limitations, stub]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Research Roadmap - Starting Stub]]", "[[Win-Rate Confidence Intervals and Sample Size]]", "[[Cumulative Volume Delta and Absorption]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Deflated Sharpe Ratio]]", "[[Vault Conventions and Frontmatter Schema]]"]
testable_hypothesis: "n/a"
---

# Current Weaknesses - Starting Stub

> **Starting stub.** This note was written by the research arm before any experiment was run. The research application is expected to **overwrite** it with measured weaknesses.

## Definition

A plain list of the known limitations of the project at its starting point (18 December 2026).

## In simple English

These are the things we already know we cannot do, do not have, or cannot trust.

## Mathematical definition

Not applicable to this note.

## How to recognise it

Not applicable to this note.

## What it may indicate

1. **No verified tick data.** There is no trade-by-trade or order-book data for MES or ES. Consequences: slippage and queue models are assumptions; order-flow concepts (delta, CVD, absorption, order flow imbalance, queue imbalance, micro-price) cannot be computed; same-bar ambiguities cannot be resolved by drill-down.
2. **Only synthetic and limited data in the cloud build environment.** Synthetic data can test software correctness (for example that a driftless random walk yields about a 25% win rate at 3:1); it cannot reveal market edge. Nothing learned on synthetic data is evidence about markets.
3. **Restricted network access in the build environment.** Primary web sources (cmegroup.com, federalreserve.gov and others) could not be fetched directly; reference facts in this vault were verified through search extracts and need re-checking.
4. **The prior system's roughly 800 sessions are contaminated for model selection.** That history was used repeatedly across about 130 development versions. Any model, rule or parameter chosen with reference to results on those sessions is selected in-sample; performance there says little about the future, and the number of trials is unknown, so results cannot be deflated ([[Deflated Sharpe Ratio]]). Those sessions may be used for software testing and for exploratory analysis, never as out-of-sample evidence.
5. **120,000 out-of-sample trades is infeasible at about 0.3 trades per session.** It would need about 400,000 sessions, roughly 1,587 years at 252 sessions a year. For comparison, 800 sessions yield about 240 trades, for which a 58% win rate has a 95% interval of roughly 52% to 64% ([[Win-Rate Confidence Intervals and Sample Size]]).
6. **The headline goal has no documented precedent.** A 75% win rate at a realised 3:1 payoff implies +2R per trade and an annualised Sharpe ratio near 10 at the stated trade frequency ([[Win Rate, Payoff Ratio and Expectancy]]). No source read documents intraday results near this. The prior system's reported win rate of about 58% and simulated profit of $4,767 come from one execution scenario on contaminated data and are unverified.
7. **Economic calendar coverage is partial.** Only FOMC dates (2019-2026) have been compiled; CPI, payrolls and other release dates, consensus forecasts and data vintages are missing.
8. **No independent replication** of any strategy claim cited in this vault has been performed by the project.

## When it fails

Not applicable to this note.

## Relevant timeframes and sessions

Not applicable to this note.

## Entry, stop and target implications

Not applicable to this note.

## Risk implications

Not applicable to this note.

## Evidence and sources

Not applicable to this note.

## Experimental results

No project experiments yet.

## Open questions

- Which of these weaknesses can be removed by acquiring data, and which are permanent features of the problem?
