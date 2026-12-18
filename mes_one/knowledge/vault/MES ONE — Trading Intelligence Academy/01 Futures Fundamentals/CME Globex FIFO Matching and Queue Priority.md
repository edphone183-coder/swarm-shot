---
title: "CME Globex FIFO Matching and Queue Priority"
type: concept
tags: [matching-algorithm, fifo, queue, microstructure]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/confluence/display/EPICSANDBOX/Supported+Matching+Algorithms
  - https://www.cmegroup.com/confluence/display/EPICSANDBOX/CME+Globex+Matching+Algorithm+Steps
  - https://www.cmegroup.com/content/dam/cmegroup/market-regulation/rule-filings/2025/11/25-421.pdf
  - https://www.cmegroup.com/tools-information/lookups/advisories/ser/SER-7120.html
related: ["[[Order Types and Stop Orders on CME Globex]]", "[[Queue Imbalance]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[ES E-mini S&P 500 Contract Specification]]"]
testable_hypothesis: "With order-book data, the simulator can estimate how often a limit order joining the back of the queue at the touch would have been filled before price moved away, and compare that with a naive touch-equals-fill rule."
---

# CME Globex FIFO Matching and Queue Priority

## Definition

CME Globex matches E-mini S&P 500 futures with algorithm **F: First In, First Out (FIFO)**, also called price-time priority. The best price always trades first; among orders at the same price, the order that arrived earliest trades first.

## In simple English

Orders at one price form a queue, like people waiting at a shop counter. If you join a queue of 300 contracts at the bid, 300 contracts must trade (or cancel) ahead of you before your order fills.

## Mathematical definition

For a resting limit order with `Q_ahead` contracts ahead of it at the same price, the order is filled only after cumulative volume traded at that price plus cancellations ahead of it reaches `Q_ahead`.

Priority rules from CME's client wiki: an order's priority is its timestamp when received. An order **loses priority and is re-queued** if the trader
1. increases its quantity,
2. changes its price, or
3. changes its account number.

(Reducing quantity is not in the list of changes that lose priority.)

Verification: a November 2025 CME rule filing lists ES with matching algorithm "F, First In First Out"; a CME advisory states that CME and CBOT stock index futures outright and spread markets use FIFO. The MES specification page itself was not retrieved, so FIFO for MES is inferred from the stock-index-complex statement.

## How to recognise it

Not visible in OHLCV bars. It needs order-book (market-by-order or market-by-price) data.

## What it may indicate

Queue position has value: orders near the front fill more often and with less adverse selection. This is one reason professional participants invest in speed.

## When it fails

A simulator that assumes "price touched my limit, so I was filled" ignores the queue. In a liquid, large-tick market such as ES and MES, price frequently touches a level and reverses after only part of the queue has traded.

## Relevant timeframes and sessions

Queues are longest in US cash hours and shortest overnight (general microstructure knowledge; no MES depth data verified here).

## Entry, stop and target implications

- Limit entries and limit profit targets: count a fill only if price trades at least one tick **through** the limit, unless queue position is explicitly modelled.
- Bar-based backtests of limit-order strategies are optimistic by construction.

## Risk implications

Winning trades exited by limit targets are the ones most affected: missing some target fills while taking every stop loss lowers the realised win rate.

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment; facts were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages.

## Experimental results

No project experiments yet.

## Open questions

- What fraction of touches of a level at the best bid or ask in MES trade through it? (Needs tick data.)
