---
title: "Support and Resistance and Order Clustering"
type: concept
tags: [support-resistance, round-numbers, order-clustering]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://ideas.repec.org/a/bla/jfinan/v58y2003i5p1791-1819.html
  - https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr125.pdf
related: ["[[Equal Highs and Equal Lows]]", "[[Breakout and Retest]]", "[[Volume Profile - POC VAH VAL]]", "[[Continuous Contracts and Back-Adjustment]]", "[[Take-Profit Targets and Reward-to-Risk Constraints]]"]
testable_hypothesis: "Test whether MES intraday reversals occur more often within one tick of round numbers (multiples of 25 or 50 points) than at randomly chosen prices, using per-contract unadjusted prices."
---

# Support and Resistance and Order Clustering

## Definition

**Support** is a price level at which declines have tended to stop; **resistance** is a level at which advances have tended to stop. The classical claims are (1) trends tend to reverse at such levels, and (2) trends tend to accelerate once such a level is broken.

## In simple English

Some prices seem to act like floors and ceilings. One well-evidenced reason, at least in currency markets, is simply where people leave their orders: profit-taking orders pile up at round numbers and stop-loss orders pile up just past them.

## Mathematical definition

Reproducible level definitions (each is a separate hypothesis):

- **Prior-session levels**: previous day's high, low and settlement; overnight high and low.
- **Round numbers**: prices where `price mod 25 = 0` (or 50, 100).
- **Swing clusters**: prices where at least `m` confirmed swing points lie within tolerance `tol`.
- **Volume levels**: point of control and value-area edges from [[Volume Profile - POC VAH VAL]].

Reaction test at level `Lv`: a "bounce" is a touch within `tol` followed by a move of at least `k x ATR` away before a move of `k x ATR` through.

## How to recognise it

By the definitions above. Hand-drawn levels are not reproducible and tend to be drawn with hindsight.

## What it may indicate

**Osler (2003, Journal of Finance 58(5), 1791-1819)** analysed the first available data on individual currency stop-loss and take-profit orders (in the working paper, almost 9,700 orders at a large dealing bank, September 1999 to April 2000) and found:
- take-profit orders cluster particularly strongly **at** round numbers, which could explain reversals at support and resistance;
- stop-loss orders cluster strongly **just beyond** round numbers (sell stops just below, buy stops just above), which could explain acceleration after a break.

## When it fails

- The evidence is from the dealer currency market around 2000. Whether the same clustering exists in CME equity index futures today is untested here.
- On **back-adjusted** continuous data, historical levels and round numbers are shifted and meaningless; see [[Continuous Contracts and Back-Adjustment]].
- With enough candidate levels, price is always "near a level"; tests need a baseline of random levels.
- Order clustering explains short-lived reactions; it does not imply a profitable rule after costs.

## Relevant timeframes and sessions

Intraday reactions; levels are usually defined from the prior session or overnight.

## Entry, stop and target implications

If stops cluster just beyond salient levels, placing your own stop there puts it where many others are; some practitioners therefore add a volatility buffer. Limit targets exactly at round numbers may sit behind long queues.

## Risk implications

Level-based strategies are sensitive to a tick or two of level error, so data quality and contract choice matter.

## Evidence and sources

Osler's Journal of Finance paper and its New York Fed staff-report version, verified at abstract level. An earlier Osler paper often cited as "Support for Resistance" (2000) could not be confirmed in this session (UNVERIFIED). Grade C: good evidence for the mechanism in one market, none for MES.

## Experimental results

No project experiments yet.

## Open questions

- Do MES trade prices or volumes show clustering at multiples of 5, 10, 25 or 50 points?
