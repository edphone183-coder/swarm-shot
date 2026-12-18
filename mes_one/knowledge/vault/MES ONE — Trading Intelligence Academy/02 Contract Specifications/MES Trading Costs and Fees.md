---
title: "MES Trading Costs and Fees"
type: specification
tags: [costs, fees, commissions, mes, slippage]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/company/files/cme-fee-schedule-2026-10-01.pdf
  - https://investors.interactivebrokers.com/en/accounts/fees/CME.php
  - https://investors.interactivebrokers.com/en/pricing/commissions-futures.php
  - https://www.nfa.futures.org/faqs/members/nfa-assessment-fees.html
  - https://www.tradovate.com/pricing/
  - https://lp.ninjatrader.com/cme-micro-emini-equity-futures-trade-s-p-500-nasdaq-dow-jones-russell-futures
related: ["[[MES Micro E-mini S&P 500 Contract Specification]]", "[[Slippage, Queue Position and Fill Modelling]]", "[[Win Rate, Payoff Ratio and Expectancy]]", "[[Day Trader Profitability Studies]]"]
testable_hypothesis: "Re-run every simulated strategy at $4.50, $7.00 and $12.00 round-trip cost per contract; a strategy whose expectancy turns negative at $4.50 is rejected as cost-fragile."
---

# MES Trading Costs and Fees

## Definition

The all-in cost of a round trip (buy then sell, or the reverse) in one MES contract is the sum of **explicit fees** (broker commission, exchange fee, regulatory fee) and **implicit costs** (bid-ask spread and slippage).

## In simple English

Every trade pays a toll twice, once to get in and once to get out. The fixed toll for MES is small, roughly a dollar or so per round trip. The hidden toll, getting a slightly worse price than you wanted, is usually bigger.

## Mathematical definition

Per side, per contract:

| Component | Amount (USD) | Source and status |
|---|---|---|
| CME exchange fee, Micro E-mini index futures, non-member, Globex | about **0.35** | $0.35 appears on the Micro E-mini Index line of CME fee schedules; Interactive Brokers lists a pass-through of about USD 0.35 for MES/MNQ/M2K. The exact column mapping on CME's PDF could not be read cleanly, so treat as *verified via broker pass-through*. |
| Separate clearing fee | not found | **UNVERIFIED** - no separate figure was located |
| NFA assessment fee | **0.01** from 1 July 2026 to 30 June 2027; scheduled **0.02** from 1 July 2027 (it was 0.02 before the temporary cut) | verified at nfa.futures.org |
| Broker commission | 0.25 (Interactive Brokers fixed; tiered 0.25 falling to 0.10 at high volume); "as low as" 0.09 (NinjaTrader, conditional); 0.39 (Tradovate, free plan) | verified from broker pages; rates change and some plans add platform or data fees |

Explicit cost per side is therefore roughly `0.09...0.39 + 0.35 + 0.01...0.02 = 0.45...0.76`, or **about $0.90 to $1.52 per round trip**, with Interactive Brokers near $1.22-$1.24. (For comparison, IBKR lists about USD 1.38-1.39 exchange pass-through per side for ES.)

Implicit cost: one tick is $1.25. Paying the spread once on entry and once on exit, with a one-tick-wide market, costs about one tick in total relative to mid ($1.25); any additional slippage is $1.25 per tick per side.

### How the project's stress scenarios compare

| Scenario (round trip, per contract) | In index points | Implied ticks of spread plus slippage after about $1.25 of explicit fees |
|---|---|---|
| $4.50 | 0.90 | about 2.6 ticks |
| $7.00 | 1.40 | about 4.6 ticks |
| $12.00 | 2.40 | about 8.6 ticks |

(Arithmetic: `(scenario - 1.25) / 1.25`.) The base scenario is therefore about **three to five times** the explicit fees, and the harsh scenario about eight to thirteen times. They are best read as slippage assumptions, not fee assumptions.

## How to recognise it

Costs appear in a trade ledger as the difference between gross and net profit. They should be charged per contract, per side, and never netted against favourable fills.

## What it may indicate

The ratio `cost / average gross profit per trade` is the simplest health check of an intraday strategy. With a 2.00-point stop ($10.00 risk), a $4.50 round trip is 0.45R per trade.

## When it fails

- Fees change. The NFA fee has already changed twice in two years.
- Published "as low as" commissions depend on volume tiers, platform licences or account type.
- Slippage is not a constant: it is larger at the open, around news, in thin overnight hours and for stop orders. See [[Slippage, Queue Position and Fill Modelling]].

## Relevant timeframes and sessions

Explicit fees are the same at all hours; spread and slippage are not. See [[Intraday Volume and Volatility Seasonality]].

## Entry, stop and target implications

Tight stops magnify cost drag. Cost in R-multiples is `cost / (stop_points x 5)`: at $4.50 a 1-point stop loses 0.90R to costs on every trade, a 4-point stop 0.225R.

## Risk implications

A strategy that is profitable gross but not net is the most common way simulated day-trading results fail to survive. Third-party replication of a published opening-range strategy reported exactly this pattern (gross reproduced, net zero); see [[Opening Range and Opening Range Breakout]].

## Evidence and sources

cmegroup.com could not be fetched directly in this session; CME fee PDFs were seen only as garbled search extracts. Figures above were cross-checked against the Interactive Brokers exchange-fee pass-through table and broker pricing pages on 2026-12-18.

## Experimental results

No project experiments yet.

## Open questions

- Read the current CME equity fee schedule PDF directly and record the exact non-member Globex row for Micro E-mini futures and whether a separate clearing fee applies.
- Measure the real MES spread distribution by time of day from tick data (none available yet).
