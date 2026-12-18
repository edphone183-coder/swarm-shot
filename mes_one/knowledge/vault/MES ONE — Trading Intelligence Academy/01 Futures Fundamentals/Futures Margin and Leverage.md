---
title: "Futures Margin and Leverage"
type: concept
tags: [margin, leverage, performance-bond, risk]
evidence_grade: A
status: educational
available_from: 2026-12-18
sources:
  - https://www.cmegroup.com/solutions/risk-management/performance-bonds-margins/faq-performance-bonds-margins.html
  - https://www.cmegroup.com/content/dam/cmegroup/education/files/cme-clearing-risk-management-and-financial-safeguards.pdf
  - https://www.cmegroup.com/education/articles-and-reports/understanding-margin-changes
  - https://www.tradovate.com/pricing/
related: ["[[Mark-to-Market and Daily Settlement]]", "[[Fixed Fractional Position Sizing]]", "[[Risk of Ruin]]", "[[MES Micro E-mini S&P 500 Contract Specification]]"]
testable_hypothesis: "The simulator can test whether sizing by broker day-trade margin (instead of by stop distance) produces a materially higher simulated probability of account ruin."
---

# Futures Margin and Leverage

## Definition

Futures **margin** (CME calls it a *performance bond*) is a good-faith deposit that must be in the account to hold a position. It is not a down payment and not a cost; it is collateral against daily losses.

- **Initial margin**: the deposit required to open a position.
- **Maintenance margin**: the floor the account equity must stay above. If equity falls below it, a margin call requires the account to be restored to the initial level.
- **Intraday ("day-trade") margin**: a much smaller amount that a *broker*, not the exchange, chooses to accept for positions opened and closed inside the day session.

## In simple English

The exchange asks you to put down a safety deposit for each contract. Brokers often let day traders put down far less, sometimes about fifty dollars for one MES. That tiny deposit says nothing about how much you can lose: the loss is set by how far the price moves.

## Mathematical definition

- Notional exposure per contract: `N = multiplier x price` (MES multiplier = 5).
- Leverage actually used: `L = contracts x N / account_equity`.
- CME documents state that speculative customers post the *initial* level, while clearing members and hedgers are margined at the *maintenance* level, and that the buffer between the two is currently **10%** (initial = 1.10 x maintenance). CME Clearing sets levels from worst-case loss scenarios over a horizon that is usually one trading day, and changes them as volatility changes.

Current dollar margins for MES are **UNVERIFIED** here because they change frequently.

Broker examples found: Tradovate and NinjaTrader advertise $50 day-trade margin for Micro E-mini contracts; one listing shows AMP "as low as $40". These are marketing figures and broker-specific.

## How to recognise it

In an account statement: "initial requirement", "maintenance requirement", "excess liquidity". In a simulator: a check before each order that `equity >= required_margin x contracts`.

## What it may indicate

Nothing about market direction. Exchange margin increases do signal that the clearing house sees higher volatility.

## When it fails

- Day-trade margin is withdrawn at the broker's cut-off before the close and around some news events; positions may be liquidated automatically (broker-specific, UNVERIFIED).
- A $50 margin on a contract whose 1% move is worth far more than $50 means the broker's risk desk, not your stop, may close the trade.

## Relevant timeframes and sessions

Intraday margin applies only within the broker's day session; overnight positions need full exchange margin.

## Entry, stop and target implications

Margin should never determine position size. Size from the stop distance and a fixed fraction of equity; see [[Fixed Fractional Position Sizing]].

## Risk implications

With $50 day-trade margin, a trader could in principle hold 20 MES on a $1,000 account. A 10-point adverse move would then lose 20 x 10 x $5 = $1,000, the whole account. Low margin makes ruin easy; see [[Risk of Ruin]].

## Evidence and sources

Verification method: cmegroup.com could not be fetched directly from the build environment; facts were confirmed on 2026-12-18 through search-engine extracts of the cited CME pages. Broker margin figures come from broker marketing pages and a third-party comparison.

## Experimental results

No project experiments yet.

## Open questions

- Historical series of CME MES maintenance margin (for a realistic overnight-capital model).
