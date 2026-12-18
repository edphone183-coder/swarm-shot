---
title: "Multiple Testing in Finance - Harvey Liu Zhu"
type: paper
tags: [multiple-testing, t-statistic, false-discovery, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.nber.org/papers/w20592
  - https://papers.ssrn.com/abstract=2513152
  - https://ideas.repec.org/a/oup/rfinst/v29y2016i1p5-68..html
related: ["[[Deflated Sharpe Ratio]]", "[[White's Reality Check]]", "[[Probability of Backtest Overfitting and CSCV]]"]
testable_hypothesis: "Record the t-statistic of mean per-trade net P&L for each candidate strategy and require it to exceed 3.0, not 2.0, before the strategy is described as promising."
---

# Multiple Testing in Finance - Harvey Liu Zhu

## Definition

Harvey, Liu and Zhu (2016), "... and the Cross-Section of Expected Returns", argue that because hundreds of return predictors have been tested on the same data, the usual significance threshold (t-statistic above 2) is far too lenient. Their multiple-testing framework implies that a newly proposed factor should clear **a t-statistic greater than 3.0**.

## In simple English

If twenty people each test a useless idea, one of them will find a "significant" result by chance. Finance researchers have tested hundreds of ideas. So an idea needs much stronger evidence than the textbook says before it deserves belief.

## Mathematical definition

For mean per-period return `m`, standard deviation `s` and `n` observations, `t = m / (s / sqrt(n))`.

Standard corrections when `M` hypotheses are tested at overall level `alpha`:
- **Bonferroni**: require each p-value below `alpha / M`.
- **Holm**: order p-values `p_(1) <= ... <= p_(M)`; reject while `p_(k) <= alpha / (M + 1 - k)`.
- **Benjamini-Hochberg-Yekutieli**: controls the false discovery rate rather than the chance of any single false discovery.

The paper's conclusion: "a newly discovered factor needs to clear a much higher hurdle, with a t-ratio greater than 3.0", and "most claimed research findings in financial economics are likely false" (both quoted from the abstract).

## How to recognise it

A research log that states how many hypotheses were tested alongside each reported t-statistic.

## What it may indicate

A t-statistic between 2 and 3 on a searched-for strategy should be treated as "not yet evidence".

## When it fails

- The 3.0 hurdle was derived for cross-sectional equity factors published in journals. An intraday strategy found after trying thousands of parameter combinations may need a higher hurdle.
- t-statistics assume roughly independent observations; clustered trades inflate them.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

None directly.

## Risk implications

How many trades does t > 3 need? For a per-trade Sharpe ratio `k = m / s`, `n > (3 / k)^2`. With `k = 0.1` (a respectable per-trade edge) that is 900 trades; with `k = 0.05`, 3,600 trades.

## Evidence and sources

Review of Financial Studies 29(1), 5-68 (2016); NBER Working Paper 20592. Abstract claims verified. The paper's count of factors examined was not verified in this session and is not quoted.

## Experimental results

No project experiments yet.

## Open questions

- What hurdle is appropriate for this project given the prior system's undocumented search? One defensible answer is to treat all prior results as exploratory and require t > 3 on data never used before.
