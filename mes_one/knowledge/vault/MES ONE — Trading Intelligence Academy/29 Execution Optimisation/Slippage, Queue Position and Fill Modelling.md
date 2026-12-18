---
title: "Slippage, Queue Position and Fill Modelling"
type: method
tags: [execution, slippage, fill-model, simulation]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://www.risk.net/journal-risk/2161150/optimal-execution-portfolio-transactions
  - https://en.wikipedia.org/wiki/Almgren%E2%80%93Chriss_model
  - https://www.cmegroup.com/confluence/display/EPICSANDBOX/Supported+Matching+Algorithms
  - https://arxiv.org/pdf/1512.03492
  - https://www.cmegroup.com/articles/2025/reassessing-liquidity-beyond-order-book-depth.html
related: ["[[CME Globex FIFO Matching and Queue Priority]]", "[[Order Types and Stop Orders on CME Globex]]", "[[MES Trading Costs and Fees]]", "[[Same-Bar Stop and Target Ambiguity]]", "[[Queue Imbalance]]", "[[Equity Index Price Limits and Circuit Breakers]]", "[[Intraday Volume and Volatility Seasonality]]"]
testable_hypothesis: "Run each strategy under optimistic, base and pessimistic fill models; a strategy is acceptable only if net expectancy is positive under the pessimistic model."
---

# Slippage, Queue Position and Fill Modelling

## Definition

A **fill model** is the set of rules by which a simulator decides whether, when and at what price an order would have been executed. **Slippage** is the difference between the price a strategy assumed and the price it gets. **Implementation shortfall** is the total difference between the paper result (at the decision price) and the realised result.

## In simple English

A backtest has to pretend to trade. If it pretends too generously (always getting the price it wanted, always being first in the queue) it will show profits that could never be collected. A fill model is the simulator's honesty policy.

## Mathematical definition

Conservative default rules for an OHLCV-bar simulator of a one- or two-contract MES strategy:

| Order | Fill condition | Fill price |
|---|---|---|
| Market (buy) at bar `t+1` open | always | `open[t+1] + 1 tick` (half the spread plus slippage) |
| Stop-market (sell stop at `S`) | `low <= S` | `min(S, open) - k ticks`, `k >= 1`; if the bar opens below `S`, fill at `open - k ticks` |
| Limit (buy at `L`) | `low <= L - 1 tick` (price must trade **through**) | `L` |
| Limit, optimistic variant (for sensitivity only) | `low <= L` | `L` |
| Target and stop in the same bar | see [[Same-Bar Stop and Target Ambiguity]] | stop first |
| Any order during the 17:00-18:00 ET break, a halt, or beyond a price limit | no fill | first tradable price afterwards |

Slippage `k` should depend on conditions: larger in the first minutes after 9:30 a.m. ET, in windows around scheduled news, and overnight.

For larger orders, the standard framework is **Almgren and Chriss** (Journal of Risk 3(2), 2001): trading cost has a *permanent* impact component (a lasting shift in price proportional to the amount traded) and a *temporary* component (proportional to trading speed), and the trader chooses a schedule on an efficient frontier between expected cost and cost variance. For one or two MES contracts market impact is negligible relative to spread; the framework matters only if size grows.

## How to recognise it

A written fill policy, a slippage parameter in configuration, and a sensitivity table in every report.

## What it may indicate

The gap between optimistic and pessimistic results measures how much of a strategy's apparent edge is execution assumption. If the edge exists only under optimistic fills, it is not an edge.

## When it fails

- **No calibration data.** Without tick or order-book data for MES the slippage parameters are assumptions. The project's $4.50, $7.00 and $12.00 scenarios are the current substitute; see [[MES Trading Costs and Fees]].
- **Limit-order adverse selection**: fills cluster when the book is about to move through the order ([[Queue Imbalance]]); a through-fill rule captures part of this by denying the marginal touches.
- **Depth is not constant**: CME documented a day in April 2025 with ES book depth 68% lower than the quarter's average while volume was far higher.
- **Latency** between signal and order is ignored in bar models; entering at the next bar's open is the minimum honest delay.

## Relevant timeframes and sessions

All; parameters should vary with [[Intraday Volume and Volatility Seasonality]].

## Entry, stop and target implications

Stop-entry and stop-exit orders always pay slippage. Limit targets are not always filled. Both effects reduce realised reward-to-risk below plan.

## Risk implications

Over-optimistic fills, together with look-ahead, are the leading explanations for simulated win rates that exceed anything documented in the literature.

## Evidence and sources

Almgren and Chriss verified at abstract level through the journal listing and an encyclopaedia summary. FIFO rules from CME. The specific conservative rules in the table are this project's design choices, not empirical findings; hence grade C overall.

## Experimental results

No project experiments yet.

## Open questions

- Calibrate `k` by time of day once MES tick data is available.
- Measure the touch-versus-through fill rate for resting limits in MES.
