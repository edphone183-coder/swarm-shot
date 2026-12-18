---
title: "Volume Profile - POC VAH VAL"
type: concept
tags: [volume-profile, market-profile, poc, value-area]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://en.wikipedia.com/wiki/Market_profile
  - https://www.tradingview.com/support/solutions/43000713306-time-price-opportunity-tpo-indicator
  - https://kb.esignal.com/hc/en-us/articles/6362181429403-eSignal-Market-Profile
related: ["[[VWAP and VWAP Bands]]", "[[Support and Resistance and Order Clustering]]", "[[Contract Rollover and Liquidity Migration]]", "[[Take-Profit Targets and Reward-to-Risk Constraints]]"]
testable_hypothesis: "Test whether prior-session POC, VAH and VAL are touched and reversed from more often than random levels at the same distance from the open."
---

# Volume Profile - POC VAH VAL

## Definition

A **volume profile** is a histogram of traded volume by price over a chosen period. Its key statistics are:

- **POC (point of control)**: the price with the most volume.
- **Value area**: the contiguous price band around the POC containing a set share (conventionally about **70%**) of the period's volume.
- **VAH / VAL**: the value area's high and low.

The older **Market Profile**, developed by J. Peter Steidlmayer at the Chicago Board of Trade, counts time (half-hour "TPO" letters) at each price instead of volume.

## In simple English

Turn the chart on its side and stack up how much trading happened at each price. The tallest bar is the price where most business was done. The fat middle of the pile is where the market "agreed" on value; the thin ends are prices it rejected quickly.

## Mathematical definition

1. Choose the period (for example the 9:30-16:00 ET session) and price bin (one tick, 0.25).
2. `vol[p] = total volume traded at price p`. With trade data this is exact. **With OHLCV bars it is an approximation**: a bar's volume must be spread across its range by an assumed rule (for example uniformly from low to high), which is unknowable from the bar itself.
3. `POC = argmax vol[p]` (state a tie-break rule).
4. Value area: start at the POC; repeatedly add whichever adjacent price row (or pair of rows) above or below has more volume until the included volume is at least 70% of the total.
5. `VAH`, `VAL` = upper and lower bounds of the included rows.

A **developing** profile uses only data so far in the session; a **prior-session** profile is fixed and known in advance. Using the full current-session profile before the session ends is look-ahead.

## How to recognise it

A horizontal histogram at the side of a chart.

## What it may indicate

Claimed: POC attracts price; VAH and VAL act as support and resistance; opening outside the prior value area and re-entering it leads to a traverse of the value area (the so-called 80% rule, which is **UNVERIFIED** lore).

## When it fails

- No rigorous evidence for these claims was found in this session.
- The 70% figure is a convention (loosely, one standard deviation of a normal distribution covers about 68%); profiles are often not bell-shaped.
- Volume-based and TPO-based POCs can differ.
- Bar-based approximations differ from true profiles, especially with large bars.
- Across a contract roll, prior-contract price levels are offset by the calendar spread; see [[Contract Rollover and Liquidity Migration]].

## Relevant timeframes and sessions

Session, day, week, or "composite" multi-day profiles. Separate profiles for the overnight and US sessions are common.

## Entry, stop and target implications

Used as targets (trade back to POC) or as entry levels (fade VAH and VAL). Treat as hypotheses.

## Risk implications

None specific.

## Evidence and sources

Definitions from platform documentation and an encyclopaedia entry; these are secondary sources. No CME primary description was retrieved. Grade D.

## Experimental results

No project experiments yet.

## Open questions

- How different are one-minute-bar approximated profiles from true tick profiles for MES?
