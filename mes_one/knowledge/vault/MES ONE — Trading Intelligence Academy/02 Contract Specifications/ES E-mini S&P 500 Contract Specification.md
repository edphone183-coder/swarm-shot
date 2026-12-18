---
title: "ES E-mini S&P 500 Contract Specification"
type: specification
tags: [es, contract-spec, cme, futures]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
  - https://www.cmegroup.com/confluence/display/EPICSANDBOX/E-Mini+Standard+and+Poors+500+Futures
  - https://www.cmegroup.com/articles/faqs/faq-e-mini-equity-index-futures-expansion.html
  - https://www.cmegroup.com/content/dam/cmegroup/market-regulation/rule-filings/2025/11/25-421.pdf
related: ["[[MES Micro E-mini S&P 500 Contract Specification]]", "[[CME Globex FIFO Matching and Queue Priority]]", "[[Mark-to-Market and Daily Settlement]]", "[[E-mini Futures Lead Price Discovery]]"]
testable_hypothesis: "n/a"
---

# ES E-mini S&P 500 Contract Specification

## Definition

The E-mini S&P 500 future (Globex code **ES**) is the benchmark US equity index future. Its value is **$50 multiplied by the S&P 500 Index**. MES is priced off the same index and settles to ES-derived prices.

## In simple English

ES is the big brother of MES: every point is worth $50 instead of $5. Most of the trading, and therefore most of the price discovery, happens in ES. MES follows it tick for tick because traders can exchange ten MES for one ES.

## Mathematical definition

| Field | Value | Status |
|---|---|---|
| Contract unit | $50 x S&P 500 Index | verified |
| Minimum price fluctuation (outright) | 0.25 index points = $12.50 (0.25 x $50) | multiplier verified; tick size matches MES |
| Trading hours | CME Globex: Sunday 6:00 p.m. - Friday 5:00 p.m. ET, with a daily maintenance period 5:00-6:00 p.m. ET | verified |
| Listed contracts | Quarterly (Mar, Jun, Sep, Dec) for 21 consecutive quarters | verified on the spec page (an older CME page says "nearest five", so the listing rule has changed) |
| Termination of trading | 9:30 a.m. ET on the 3rd Friday of the contract month | verified |
| Settlement | Cash, to the Special Opening Quotation (SOQ) of the index on the 3rd Friday | verified |
| Daily settlement | VWAP of lead-month Globex trades 14:59:30-15:00:00 CT (= 3:59:30-4:00:00 p.m. ET), rounded to the nearest 0.10 index point | verified from CME settlement documents (some dated 2020-21) |
| Matching algorithm | **F = FIFO** | verified in a November 2025 CME rule filing |
| Rulebook chapter | CME Chapter 358 | **UNVERIFIED** (not retrieved in this session) |

## How to recognise it

Symbols follow the same month-letter convention as MES, for example ESZ26 for December 2026. CME's calendar showed ESZ26 with last trade on 18 December 2026 (the third Friday).

## What it may indicate

Not applicable: specification.

## When it fails

- If SOQ publication fails on the third Friday, CME rules provide fallbacks (the wiki describes using the first earlier day on which the index is scheduled to be published, and last-sale prices for stocks that do not open).
- A simulator that uses MES bars only will miss that ES leads; quotes in MES are arbitraged to ES and can be momentarily stale.

## Relevant timeframes and sessions

Identical hours to MES. See [[Globex Trading Hours and Daily Maintenance Break]].

## Entry, stop and target implications

ES is ten times MES in dollar terms. For research on a small account, MES allows position sizes in steps of one-tenth of an ES, which makes [[Fixed Fractional Position Sizing]] practical.

## Risk implications

Because ES is where the depth is, large market events (limit moves, halts) are defined on the ES lead month and propagate to MES. See [[Equity Index Price Limits and Circuit Breakers]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment (the host is outside the session's network allow-list). The facts below were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages, which quote the pages' text. Re-check against the live page before relying on any figure.

## Experimental results

No project experiments yet.

## Open questions

- Is 3 months of ES top-of-book data enough to calibrate MES queue and slippage models, given the 10:1 arbitrage link?
