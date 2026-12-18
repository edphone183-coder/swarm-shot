---
title: "MES Micro E-mini S&P 500 Contract Specification"
type: specification
tags: [mes, contract-spec, cme, futures]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/markets/equities/sp/micro-e-mini-sandp-500/specs
  - https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500.contractSpecs.html
related: ["[[ES E-mini S&P 500 Contract Specification]]", "[[MES Trading Costs and Fees]]", "[[Globex Trading Hours and Daily Maintenance Break]]", "[[Equity Index Price Limits and Circuit Breakers]]", "[[Contract Rollover and Liquidity Migration]]", "[[Mark-to-Market and Daily Settlement]]"]
testable_hypothesis: "n/a"
---

# MES Micro E-mini S&P 500 Contract Specification

## Definition

The Micro E-mini S&P 500 future (Globex code **MES**) is a cash-settled futures contract listed by CME whose value is **$5 multiplied by the S&P 500 Index**. It is one-tenth the size of the E-mini S&P 500 (ES).

## In simple English

One MES contract behaves like owning five dollars for every point of the S&P 500. If the index future moves one full point, one contract gains or loses $5. The smallest step the price can take is a quarter of a point, worth $1.25.

## Mathematical definition

| Field | Value | Status |
|---|---|---|
| Contract unit | $5 x S&P 500 Index | verified |
| Price quotation | US dollars and cents per index point | verified |
| Minimum price fluctuation (outright) | 0.25 index points = **$1.25** | verified |
| Minimum fluctuation (calendar spread) | 0.05 index points = $0.25 | verified |
| Point value | 4 ticks = 1.00 point = **$5.00** | verified |
| Listed contracts | Quarterly (Mar, Jun, Sep, Dec), 5 consecutive quarters | verified |
| Termination of trading | 9:30 a.m. ET on the 3rd Friday of the contract month | verified |
| Settlement method | Financially (cash) settled | verified |
| Final settlement price | Special Opening Quotation (SOQ), same value as the corresponding E-mini | verified |
| Daily settlement | 30-second VWAP of the **E-mini counterpart's** Globex trades, 3:59:30-4:00:00 p.m. ET | verified (an older CME FAQ version shows 4:14:30-4:15:00 p.m. ET, so the window has changed over time) |
| Trading hours | Sunday 6:00 p.m. - Friday 5:00 p.m. ET, daily maintenance 5:00-6:00 p.m. ET | verified on the ES page; see [[Globex Trading Hours and Daily Maintenance Break]] |
| Offset with ES | Eligible at a 10:1 ratio, on request through the clearing broker | verified |
| Matching algorithm | FIFO (documented for ES and the stock-index complex) | see [[CME Globex FIFO Matching and Queue Priority]] |
| Launch date | 6 May 2019 | **UNVERIFIED** in this session |
| Exchange margin in dollars | changes frequently | **UNVERIFIED**; see [[Futures Margin and Leverage]] |

Profit and loss for a position of `q` contracts (positive = long): `PnL = q x 5 x (exit_price - entry_price) - costs`.

## How to recognise it

Contract symbols combine the root, a month letter and a year digit: H = March, M = June, U = September, Z = December. For example MESH7 is the March 2027 contract. (Month-letter convention is standard futures practice; not re-verified at CME in this session.)

## What it may indicate

Not applicable: this is a specification, not a signal.

## When it fails

- Data vendors may publish **continuous** MES series whose historical levels differ from prices that actually traded. See [[Continuous Contracts and Back-Adjustment]].
- MES daily settlement is derived from ES trades, so an MES-only tape does not reproduce the settlement price.
- The 0.25 tick is coarse relative to intraday noise: a one-tick error on entry and exit is $2.50 per contract, which is large compared with typical exchange fees. See [[MES Trading Costs and Fees]].

## Relevant timeframes and sessions

Trades nearly 23 hours a day, Sunday evening to Friday afternoon (US Eastern). Liquidity is concentrated in the US cash session, 9:30 a.m.-4:00 p.m. ET. See [[Global Trading Sessions and Time Zones]].

## Entry, stop and target implications

All simulated prices must be rounded to the 0.25 grid. A stop 2.00 points away risks 8 ticks = $10.00 per contract before costs. A planned 3:1 target on that stop is 6.00 points = $30.00.

## Risk implications

Notional exposure is 5 x index level per contract (for example, an index level of 6,000 would mean $30,000 of exposure per contract; the level is illustrative only). Leverage is therefore set by the trader's account size, not by the margin requirement.

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment (the host is outside the session's network allow-list). The facts below were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages, which quote the pages' text. Re-check against the live page before relying on any figure.

- CME contract specification page for MES (contract unit, tick, listing cycle, termination).
- CME Micro E-mini FAQ (one-tenth size, 10:1 offset, settlement on E-mini VWAP, SOQ).

## Experimental results

No project experiments yet.

## Open questions

- What is the current CME maintenance margin for MES, and how often has it changed since 2019?
- Confirm the launch date and the exact date the daily settlement window moved from 4:15 p.m. to 4:00 p.m. ET.
