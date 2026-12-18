---
title: "Research Roadmap - Starting Stub"
type: method
tags: [roadmap, planning, stub]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Current Weaknesses - Starting Stub]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Purged K-Fold Cross-Validation and Embargo]]", "[[Deflated Sharpe Ratio]]", "[[ICT and SMC Evidence Review]]", "[[Intraday Momentum]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]"]
testable_hypothesis: "n/a"
---

# Research Roadmap - Starting Stub

> **Starting stub.** A proposed order of work written before any experiment was run. The research application is expected to **overwrite** it as priorities change.

## Definition

A suggested sequence of research steps, ordered so that each step makes the next one trustworthy.

## In simple English

First make sure the simulator cannot fool us. Then get honest data. Then test the simplest, best-documented ideas. Only then try clever ones.

## Mathematical definition

Not applicable to this note.

## How to recognise it

Not applicable to this note.

## What it may indicate

**Stage 0 - Simulator integrity (synthetic data only)**
1. Driftless random walk: every stop/target strategy must show win rate near `1/(1+R)` and negative expectancy after costs.
2. Truncation test for look-ahead on every feature ([[Multi-Timeframe Analysis and Look-Ahead Bias]]).
3. Pessimistic fill model and same-bar policy as defaults ([[Slippage, Queue Position and Fill Modelling]]).
4. Session calendar with daylight-saving handling, maintenance break, FOMC dates.

**Stage 1 - Data**
5. Acquire per-contract (unadjusted) MES and ES one-minute bars with a documented roll rule; ideally tick data with aggressor flags.
6. Reserve an untouched hold-out period that no person or model examines until a final test. Treat the prior system's roughly 800 sessions as exploratory only.
7. Build verified calendars for CPI, Employment Situation and PCE releases.

**Stage 2 - Descriptive facts (no strategies)**
8. Volume and volatility by minute of day; spread and slippage by time of day if tick data exists.
9. Hourly mean returns by year (does the overnight drift's disappearance show in MES?).
10. Roll-week behaviour; behaviour around scheduled releases.

**Stage 3 - Pre-registered tests of documented effects**
11. Intraday momentum, first half hour versus last half hour ([[Intraday Momentum]]).
12. Opening range breakout at the three cost levels.
13. One coded definition per ICT/SMC concept against matched random baselines ([[ICT and SMC Evidence Review]]).

**Stage 4 - Modelling**
14. Simple meta-labelling baseline with purged, embargoed cross-validation.
15. Report every result with trial count, [[Deflated Sharpe Ratio]] and PBO.

**Stage 5 - Goal review**
16. Restate the long-term objective in terms that can be measured with available sample sizes (for example positive net expectancy with t-statistic above 3 on untouched data) alongside the aspirational 75% target.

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

- Budget and source for tick data.
- Length of the final hold-out period.
