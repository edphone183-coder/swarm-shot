---
title: "Opening Range and Opening Range Breakout"
type: hypothesis
tags: [opening-range, breakout, entry, orb]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://papers.ssrn.com/abstract=4416622
  - https://www.cxoadvisory.com/technical-trading/day-trading-with-an-opening-range-breakout-strategy
  - https://www.mql5.com/en/blogs/post/776235
  - https://ideas.repec.org/a/eee/finlet/v10y2013i1p27-33.html
related: ["[[Intraday Momentum]]", "[[Breakout and Retest]]", "[[Failed Breakout]]", "[[MES Trading Costs and Fees]]", "[[Intraday Volume and Volatility Seasonality]]"]
testable_hypothesis: "Simulate a 5-minute ORB on MES at $4.50, $7.00 and $12.00 round-trip cost; the hypothesis of a tradable edge is rejected if net expectancy is not positive at $4.50 on data not used for any tuning."
---

# Opening Range and Opening Range Breakout

## Definition

The **opening range (OR)** is the high and low of the first `k` minutes of the regular session. An **opening range breakout (ORB)** strategy buys when price moves above the OR high (or sells below the OR low), on the hypothesis that the early direction persists.

## In simple English

Watch the first few minutes after the 9:30 bell and mark the highest and lowest prices. If the market later pushes out of that box, the idea is to trade in the direction of the push.

## Mathematical definition

For session open `t0` = 9:30:00 ET and window `k` minutes:

- `OR_high = max(high)` and `OR_low = min(low)` over bars with `t0 <= t < t0 + k`.
- The range is **known only at `t0 + k`**; no signal may use it earlier.
- Long trigger: first bar after `t0 + k` with `high > OR_high` (stop-entry at `OR_high + 1 tick`). Short: mirror.
- Typical exits: stop at the other side of the range (or a fraction of it), target a multiple of the range, or exit at the close.

The variant in Zarattini and Aziz (2023) uses the first 5-minute bar of QQQ and trades in the direction of that bar.

## How to recognise it

A horizontal box over the first `k` minutes with later bars closing outside it.

## What it may indicate

Possible continuation of the opening imbalance. This is a hypothesis; the evidence is limited.

## When it fails

- **Published claims are fragile to costs.** Zarattini and Aziz (SSRN 4416622, 2023; not peer-reviewed) report that a 5-minute ORB portfolio on QQQ over 2016-2023 outperformed buy-and-hold. A third-party summary (CXO Advisory) gives 33.2% versus 14.9% compound annual growth over January 2016-February 2023 on 1,795 trades and notes **zero slippage was assumed**. An independent blog replication on five index CFDs reports that gross results reproduced but **net results were zero** after costs. One author operates trading-education businesses, so promotional statements are not independent evidence.
- **Peer-reviewed evidence is thin.** Holmberg, Lonnbark and Lundstrom (2013, Finance Research Letters 10, 27-33) test ORB profitability with a method that uses daily open, high, low and close; their headline conclusion was not retrieved in this session (UNVERIFIED).
- **Sample period.** 2016-2023 was a strong trend period for the Nasdaq-100.
- **False breaks** are common; see [[Failed Breakout]].
- The breakout bar is among the widest of the day, so stop-entry slippage is at its worst.

## Relevant timeframes and sessions

9:30 a.m. ET cash open. An overnight "opening range" at 6:00 p.m. ET has no supporting evidence.

## Entry, stop and target implications

Stop-entry orders fill at or beyond the trigger; model at least one tick of adverse slippage. A stop at the far side of a wide opening range can be many points, which reduces size under [[Fixed Fractional Position Sizing]] and pushes a 3R target beyond the plausible daily range.

## Risk implications

One trade per day at most. Results are sensitive to `k`, to the exit rule and to cost; each variation tried is a trial for [[Deflated Sharpe Ratio]].

## Evidence and sources

See the linked sources. Grade C: one working paper with strong claims and a material conflict of interest, one unreviewed replication that contradicts it net of costs, and one peer-reviewed paper whose conclusion was not verified.

## Experimental results

No project experiments yet.

## Open questions

- Net-of-cost ORB expectancy on MES by year, 2019 onward.
- Is any ORB edge distinguishable from the generic first-half-hour effect in [[Intraday Momentum]]?
