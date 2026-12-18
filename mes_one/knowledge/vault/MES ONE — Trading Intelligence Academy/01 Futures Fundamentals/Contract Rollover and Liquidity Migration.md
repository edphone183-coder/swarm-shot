---
title: "Contract Rollover and Liquidity Migration"
type: concept
tags: [rollover, expiry, liquidity, lead-month]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/trading/equity-index/rolldates.html
  - https://www.cmegroup.com/education/files/getting-started-equity-quarterly-roll-analyzer.pdf
  - https://www.cmegroup.com/content/dam/cmegroup/market-regulation/rule-filings/2025/11/25-421.pdf
  - https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/calendar
related: ["[[Continuous Contracts and Back-Adjustment]]", "[[MES Micro E-mini S&P 500 Contract Specification]]", "[[ES E-mini S&P 500 Contract Specification]]"]
testable_hypothesis: "With per-contract volume data, the simulator can measure on which day front-month MES volume actually falls below next-month volume and compare it with the CME Monday convention."
---

# Contract Rollover and Liquidity Migration

## Definition

A futures contract expires. **Rollover** is the move of open positions and trading activity from the expiring contract to the next one. The contract that carries most activity is the **lead month** (often called the front month).

## In simple English

Four times a year the S&P future everyone trades is replaced by a new one that lasts three more months. For a few days both trade actively. After the roll date nearly everyone is in the new contract and the old one becomes thin.

## Mathematical definition

CME's stated convention: **the roll date for equity index futures is the Monday prior to the third Friday of the expiration month.** After the roll date it is customary to treat the second-nearest expiry as the lead month.

Algorithm for a given expiry month:
1. `expiry = third Friday of March, June, September or December`.
2. `roll_date = expiry - 4 calendar days` (the Monday of expiry week).
3. From `roll_date` onward, use the next quarterly contract as the lead month.

Verified examples: December 2026 roll 14 December, expiry 18 December; CME states that on Monday 16 September 2024 the December contract became the lead month in ES.

CME's Equity Quarterly Roll Analyzer begins tracking the roll from the Monday three weeks before expiry, which shows that roll *activity* starts well before the roll *date*.

## How to recognise it

- Open interest falls in the expiring contract and rises in the next.
- Volume in the next contract overtakes the expiring one around the roll date; actual crossover often occurs within a few days either side, not exactly on the Monday.
- The two contracts trade at different prices; the difference (the calendar spread) reflects interest rates and expected dividends.

## What it may indicate

Nothing directional. It is a data-handling event.

## When it fails

- Some practitioners and vendors roll on the Thursday eight days before expiry or "when volume crosses". One retail guide found in the search claimed "second Thursday before expiration", which does **not** match CME's page. Any data set must declare its own roll rule.
- Holding the expiring contract into expiry week exposes a simulator to thin books and to cash settlement at the SOQ on Friday morning.

## Relevant timeframes and sessions

Four roll weeks per year (March, June, September, December).

## Entry, stop and target implications

Price levels (prior highs, lows, VWAPs, volume profiles) measured on the old contract are offset from the new contract by the calendar spread. Levels must be recomputed on the contract actually traded or adjusted by the spread.

## Risk implications

A naive spliced series shows a fake gap at each roll, which can create fake signals and fake profit or loss. See [[Continuous Contracts and Back-Adjustment]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment; facts were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages. CME's roll-dates page, roll-analyzer guide and a 2025 rule filing.

## Experimental results

No project experiments yet.

## Open questions

- Does MES volume migrate on the same day as ES volume? (No per-contract data yet.)
- Is intraday behaviour measurably different in roll week? This must be tested, not assumed.
