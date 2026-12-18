---
title: "Order Types and Stop Orders on CME Globex"
type: concept
tags: [order-types, stop-orders, globex, execution]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/confluence/display/EPICSANDBOX/Order+Types+for+Futures+and+Options
  - https://www.cmegroup.com/education/protection-functionality-for-market-and-stop-orders
  - https://www.cmegroup.com/education/courses/things-to-know-before-trading-cme-futures/futures-order-types
  - https://www.cmegroup.com/education/glossary
related: ["[[CME Globex FIFO Matching and Queue Priority]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Same-Bar Stop and Target Ambiguity]]", "[[Stop-Loss Rules - Evidence]]"]
testable_hypothesis: "The simulator can compare stop-market, stop-limit and stop-with-protection fill rules on the same signals and report how much of any edge depends on the optimistic rule."
---

# Order Types and Stop Orders on CME Globex

## Definition

An **order type** tells the exchange how an order may be executed.

- **Limit order**: buy at or below (sell at or above) a stated price. It may rest in the book and may never fill.
- **Market order**: execute now against the best available prices. On CME Globex a market order is handled as **market with protection**.
- **Stop order**: becomes active only when the market trades at or through a trigger price.
- **Stop-limit**: once triggered, enters the book as a limit order at a stated limit price.
- **Stop with protection**: once triggered, can execute only within a *protection range* beyond the trigger.

## In simple English

A limit order says "I will only take this price or better", so you may miss the trade. A market order says "fill me now", so you may get a worse price. A stop order sleeps until the price touches your trigger and then wakes up as one of the other two. On Globex even "market" orders have a safety band so that they cannot fill at absurd prices.

## Mathematical definition

Let `B` and `A` be best bid and ask, and `pp` the product's protection points.

- **Market with protection (buy)**: matched at the best available prices up to `A + pp`. Any unfilled quantity then rests as a limit order at `A + pp`.
- **Stop with protection (sell, trigger `T`)**: activated when the market trades at or through `T`; executes at available prices down to `T - pp`; the remainder rests as a limit order at that bound.
- **Stop-limit (sell, trigger `T`, limit `L <= T`)**: activated at `T`, rests as a limit at `L`; unfilled if the market is already below `L`.

CME documentation says protection-point values usually equal half of the product's *non-reviewable range*. The current value for ES and MES was **not found** (UNVERIFIED). CME sources differ slightly on whether the triggered stop-with-protection is described as a market order with a price bound or as a limit order at that bound; the practical effect is the same.

## How to recognise it

In broker platforms these appear as LMT, MKT, STP, STP LMT. Many retail platforms hold stops on the broker's server and send a market order when triggered (broker-specific; UNVERIFIED), which adds latency.

## What it may indicate

Clusters of resting stop orders are the idea behind [[Liquidity Sweep and Stop Run]]. Stop orders are not visible in public market data, so their location can only be inferred.

## When it fails

- **Stop-market**: fills are worse than the trigger in fast markets, and unbounded across the maintenance break, weekends or halts.
- **Stop-limit**: may not fill at all, leaving the position unprotected.
- **Limit entries**: suffer adverse selection; they fill most reliably when the price is about to go through them.

## Relevant timeframes and sessions

Slippage on stops is largest at 9:30 a.m. ET, at 8:30 a.m. and 2:00 p.m. ET news times, and in thin overnight hours. See [[Macro Announcement Effects on E-mini Futures]].

## Entry, stop and target implications

A conservative simulator fills a stop at the trigger **minus at least one tick** (for a sell stop), never at the trigger exactly, and fills a limit only when price trades **through** it, not merely at it. See [[Slippage, Queue Position and Fill Modelling]].

## Risk implications

Realised loss on a stopped trade exceeds the planned risk on average, which lowers realised reward-to-risk below the planned ratio. See [[Take-Profit Targets and Reward-to-Risk Constraints]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment; facts were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages. CME Client Systems wiki, glossary and education pages.

## Experimental results

No project experiments yet.

## Open questions

- Current protection points and non-reviewable range for MES.
- Typical realised slippage for MES stop orders by time of day (requires tick data).
