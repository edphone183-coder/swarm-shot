---
title: "Continuous Contracts and Back-Adjustment"
type: method
tags: [continuous-contract, back-adjustment, data, rollover]
evidence_grade: D
status: educational
available_from: 2026-12-18
sources:
  - https://quantpedia.com/continuous-futures-contracts-methodology-for-backtesting/
  - https://towardsdatascience.com/rolling-on-the-futures-curve-continuous-futures-prices-99382ee4bb4e/
  - https://www.sierrachart.com/SupportBoard.php?ThreadID=107074
related: ["[[Contract Rollover and Liquidity Migration]]", "[[Support and Resistance and Order Clustering]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]"]
testable_hypothesis: "The simulator can compute the same level-based signal on unadjusted per-contract data and on a back-adjusted series and count how often the two disagree."
---

# Continuous Contracts and Back-Adjustment

## Definition

A **continuous contract** is an artificial price series made by joining successive futures contracts so that a long history can be charted or backtested. **Back-adjustment** changes older prices to remove the price jump at each roll.

## In simple English

Each S&P future lives only a few months, so a multi-year chart has to be stitched together. At each join the old and new contracts trade at different prices. You can leave the jump in (wrong returns) or shift all older prices to hide it (wrong price levels). There is no version that gets both right.

## Mathematical definition

Let `g_k = P_new(t_k) - P_old(t_k)` be the price gap at roll `k`, and `r_k = P_new(t_k) / P_old(t_k)` the ratio.

- **Unadjusted (spliced)**: prices as traded; a spurious return appears at each roll.
- **Difference ("Panama") back-adjustment**: add the cumulative sum of all later gaps to every older price. Point differences and dollar P&L are preserved; percentage returns are distorted further back in time, and very old prices can drift far from traded values (they can even go negative in some markets).
- **Ratio back-adjustment**: multiply older prices by the cumulative product of later ratios. Percentage returns are preserved; point distances and tick grids are not.

## How to recognise it

A back-adjusted chart shows historical prices that are not multiples of 0.25 (ratio method) or that differ from the index level of the time by tens or hundreds of points (difference method). Sources note that back-adjusted prices "never actually traded".

## What it may indicate

Nothing about the market; it is a property of the data.

## When it fails

- **Level-based concepts** (support and resistance, round numbers, prior-day high and low, order blocks) are wrong on back-adjusted data older than the latest roll: the level a trader saw at the time was a different number.
- **Percentage features** are wrong on difference-adjusted data.
- **Re-adjustment**: each new roll changes all older values in a back-adjusted series, so features stored earlier no longer match. This is a quiet source of look-ahead inconsistency.

## Relevant timeframes and sessions

Intraday strategies that never hold through a roll can avoid the problem entirely by simulating on **individual contracts** and switching contract on the roll date.

## Entry, stop and target implications

Compute entries, stops and targets on the actual contract's traded prices. Use adjusted series only for long-horizon features such as multi-month trend, and say which method was used.

## Risk implications

A backtest whose edge appears only on one adjustment method is suspect.

## Evidence and sources

Practitioner sources only (a Quantpedia methodology article, a data-science blog and a charting-vendor support thread). They agree on the mechanics, which are arithmetic. No peer-reviewed source was read, hence grade D for sourcing although the mathematics is not in dispute.

## Experimental results

No project experiments yet.

## Open questions

- Which roll rule and adjustment does the project's eventual data vendor apply by default?
