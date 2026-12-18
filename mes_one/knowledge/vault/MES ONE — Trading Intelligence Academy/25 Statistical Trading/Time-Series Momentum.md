---
title: "Time-Series Momentum"
type: paper
tags: [momentum, trend-following, futures]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250
  - https://papers.ssrn.com/abstract=2089463
  - https://www.aqr.com/Insights/Datasets/Time-Series-Momentum-Original-Paper-Data
related: ["[[Intraday Momentum]]", "[[Market Regimes and Regime Switching]]", "[[Volatility Targeting]]"]
testable_hypothesis: "Test whether the sign of MES's trailing 12-month (or 1-month) return has any relationship with the profitability of long versus short intraday signals; expect a weak or null result and treat anything else with suspicion."
---

# Time-Series Momentum

## Definition

**Time-series momentum** (also called trend-following) is the tendency of an asset's own past return to predict its future return with the same sign. Moskowitz, Ooi and Pedersen (2012) document it across 58 liquid futures and forward contracts in equity indices, currencies, commodities and bonds.

## In simple English

Markets that have gone up over the past year have tended to keep going up for a while, and markets that have fallen have tended to keep falling, before partly reversing later.

## Mathematical definition

For instrument `s`, a basic signal is `sign(r_(s, t-12m, t))`, the sign of the past 12-month excess return. The paper sizes each position inversely to its recent volatility so that each instrument contributes similar risk: `position = sign(past return) x (target_vol / sigma_(s,t))`.

## How to recognise it

A trend filter based only on the instrument's own past return over one to twelve months.

## What it may indicate

The authors report persistence in returns for one to twelve months that partially reverses over longer horizons, consistent with initial under-reaction and delayed over-reaction; a diversified time-series momentum portfolio earned abnormal returns with little exposure to standard factors and did best in extreme markets; speculators profited from it at the expense of hedgers.

## When it fails

- The evidence is for **monthly horizons and a diversified portfolio of dozens of markets**. It does not establish intraday trend persistence in a single contract.
- A later paper questions whether predictability holds specifically at the 12-month horizon because of small-sample problems with persistent regressors.
- Trend strategies have long flat or losing stretches in range-bound markets.

## Relevant timeframes and sessions

Weeks to months. Its intraday relative is discussed in [[Intraday Momentum]].

## Entry, stop and target implications

Possible use here is as a slow **context feature** (higher-timeframe bias), not as an intraday entry rule. See [[Multi-Timeframe Analysis and Look-Ahead Bias]].

## Risk implications

Volatility scaling is integral to the published result; see [[Volatility Targeting]].

## Evidence and sources

Moskowitz, T. J., Ooi, Y. H. and Pedersen, L. H. (2012), "Time series momentum", Journal of Financial Economics 104(2), 228-250. Abstract-level findings verified; numerical results were not read and are not quoted.

## Experimental results

No project experiments yet.

## Open questions

- Is there any evidence that daily or weekly trend state changes the *distribution* of intraday MES ranges enough to matter for stop placement?
