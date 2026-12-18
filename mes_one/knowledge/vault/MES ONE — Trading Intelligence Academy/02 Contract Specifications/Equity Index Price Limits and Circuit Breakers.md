---
title: "Equity Index Price Limits and Circuit Breakers"
type: specification
tags: [price-limits, circuit-breakers, cme, risk]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/trading/equity-index/sp-500-price-limits-faq.html
  - https://www.cmegroup.com/trading/equity-index/us-based-equity-index-futures-price-limits-faq.html
  - https://www.cmegroup.com/trading/price-limits.html
  - https://www.cmegroup.com/education/articles-and-reports/understanding-price-limits-and-circuit-breakers
  - https://www.cmegroup.com/notices/ser/2022/05/SER-8991.pdf
related: ["[[MES Micro E-mini S&P 500 Contract Specification]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Expected Shortfall]]"]
testable_hypothesis: "The simulator can test whether any strategy's worst simulated loss depends on fills that would have been impossible while a price limit or halt was in force."
---

# Equity Index Price Limits and Circuit Breakers

## Definition

CME equity index futures have two layers of protection against disorderly moves: **static price limits** tied to a reference price (7%, 13% and 20%), and **dynamic circuit breakers** based on a rolling 60-minute window.

## In simple English

If the S&P 500 future falls too far, trading is either stopped for a while or is not allowed to go lower. Overnight the market cannot move more than 7% either way. On top of that, a very fast move (3.5% inside an hour) triggers a two-minute pause.

## Mathematical definition

Times are US Central (CT); add one hour for Eastern.

| Window (CT) | Rule | Status |
|---|---|---|
| 5:00 p.m. - 8:30 a.m. (overnight) | **7% up and down** limit around a reference derived from the 3:00 p.m. futures fixing | verified |
| 8:30 a.m. - 2:25 p.m. (US cash hours) | **Downside only**: successive 7%, 13% and 20% levels below the prior reference price; tied to the cash market's Level 1 (7%) and Level 2 (13%) market-wide halts | verified |
| 3:00 p.m. - 4:00 p.m. | Hard 7% up-and-down limit based on the 3:00 p.m. reference; the downside limit is whichever is closer to that price: 7% below it or the day's 20% level | verified |
| Dynamic circuit breaker | If price moves more than +/-3.5% within a rolling 60-minute look-back, trading pauses for **two minutes** (five seconds if triggered in the settlement period or the last two minutes of trading). Methodology effective 1 April 2019. | verified, but CME sources differ on exactly which hours the 3.5% breaker applies |

Not verified here: the length of the coordinated cash-market halts (one CME explainer extract said 10 minutes; US market-wide circuit-breaker halts are widely described as 15 minutes) and the rule for 2:25-3:00 p.m. CT. Treat both as **UNVERIFIED**.

## How to recognise it

In data, a limit shows up as price pinned at a level with no trades beyond it, or as a gap in the tape of two minutes or more during an otherwise active period.

## What it may indicate

A limit or halt is a regime marker for extreme stress. No tradable edge is claimed.

## When it fails

Limits do not cap losses for a position holder: when the market is limit-down a long position **cannot be sold** below the limit, and when trading resumes the price may be far away.

## Relevant timeframes and sessions

Overnight limits matter most for positions held outside US hours. The daytime rule is asymmetric (declines only).

## Entry, stop and target implications

A simulated stop-market order must not be filled during a halt, and must not be filled at a price beyond the limit. The conservative treatment is to fill at the first trade after the halt.

## Risk implications

Worst-case loss per contract is not bounded by the stop distance. Stress tests should include a locked-limit scenario. See [[Expected Shortfall]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment (the host is outside the session's network allow-list). The facts below were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages, which quote the pages' text. Re-check against the live page before relying on any figure.

The exact percentage levels are stable policy, but the dollar levels change daily with the reference price; CME's live price-limit table is the authority.

## Experimental results

No project experiments yet.

## Open questions

- How many limit or dynamic-breaker events occurred in ES since 2019, and on which dates? (Needs exchange notices; not researched.)
