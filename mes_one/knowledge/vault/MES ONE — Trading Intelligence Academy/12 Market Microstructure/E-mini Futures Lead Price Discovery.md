---
title: "E-mini Futures Lead Price Discovery"
type: paper
tags: [price-discovery, e-mini, microstructure, lead-lag]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://econpapers.repec.org/RePEc:bla:jfinan:v:58:y:2003:i:6:p:2375-2400
  - https://archive.nyu.edu/handle/2451/27374
related: ["[[ES E-mini S&P 500 Contract Specification]]", "[[MES Micro E-mini S&P 500 Contract Specification]]", "[[SMT Divergence]]", "[[Order Flow Imbalance]]"]
testable_hypothesis: "With synchronised ES and MES data, measure the lead-lag correlation at one-second resolution; the hypothesis that MES lags ES is rejected if no asymmetry is found."
---

# E-mini Futures Lead Price Discovery

## Definition

**Price discovery** is the process by which new information is incorporated into prices. When several instruments track the same index, one usually moves first. Hasbrouck (2003) finds that for the S&P 500 and Nasdaq-100, **most price discovery occurs in the E-mini futures market**.

## In simple English

The S&P 500 can be traded through futures, ETFs and the individual shares. When news arrives, the E-mini future reacts first and the others follow a moment later.

## Mathematical definition

Hasbrouck's **information share** decomposes the variance of the common efficient-price innovation in a cointegrated system of prices into the proportion attributable to each market. The specific information-share values were not retrieved in this session.

## How to recognise it

Cross-correlation of returns at very short lags: the leading market's past returns predict the lagging market's current return, not vice versa.

## What it may indicate

From the abstract: the US equity index market comprised floor-traded futures, ETFs, electronically traded small-denomination futures (E-minis) and sector ETFs; for the S&P 500 and Nasdaq-100, most price discovery occurs in the E-mini market; for the S&P 400 MidCap it is shared between the regular future and the ETF.

## When it fails

- The study predates MES (which launched many years later) and today's market structure. That ES leads MES is a reasonable inference from the 10:1 fungibility and ES's far greater volume, but it is **not established by this paper** and is untested here.
- Lead-lag at millisecond scale is not exploitable without co-located infrastructure.

## Relevant timeframes and sessions

Milliseconds to seconds.

## Entry, stop and target implications

For research: when order-book data is acquired, ES data may be more informative about MES's next move than MES's own book. For simulation: MES fills should be consistent with contemporaneous ES prices.

## Risk implications

None specific.

## Evidence and sources

Hasbrouck, J. (2003), "Intraday Price Formation in U.S. Equity Index Markets", Journal of Finance 58(6), 2375-2400. Abstract verified.

## Experimental results

No project experiments yet.

## Open questions

- Current ES-to-MES lead time and whether it varies across the 23-hour day.
