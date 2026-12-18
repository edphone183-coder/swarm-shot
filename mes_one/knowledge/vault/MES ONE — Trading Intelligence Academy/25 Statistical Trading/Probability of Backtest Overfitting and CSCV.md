---
title: "Probability of Backtest Overfitting and CSCV"
type: method
tags: [overfitting, cross-validation, pbo, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://papers.ssrn.com/abstract=2326253
  - https://www.risk.net/journal-of-computational-finance/2471206/the-probability-of-backtest-overfitting
  - https://ideas.repec.org/a/rsk/journ0/2471206.html
related: ["[[Deflated Sharpe Ratio]]", "[[Purged K-Fold Cross-Validation and Embargo]]", "[[White's Reality Check]]"]
testable_hypothesis: "Whenever the simulator selects the best of N configurations, run CSCV on the N return series and block promotion if the estimated PBO exceeds a pre-registered threshold such as 0.2."
---

# Probability of Backtest Overfitting and CSCV

## Definition

The **Probability of Backtest Overfitting (PBO)** is the probability that the configuration which looks best in-sample performs **below the median** of all configurations out-of-sample. Bailey, Borwein, Lopez de Prado and Zhu estimate it with **Combinatorially Symmetric Cross-Validation (CSCV)**.

## In simple English

Take all the versions of a strategy you tried. Repeatedly pick the winner on one half of the history and see where that winner ranks on the other half. If your "winner" is often in the bottom half when it meets new data, your selection process is fitting noise.

## Mathematical definition

1. Build a matrix `M` with `T` rows (time periods) and `N` columns (one return series per configuration tried).
2. Cut the rows into `S` equal, contiguous blocks (`S` even, for example 16).
3. For every way `c` of choosing `S/2` blocks as the in-sample set (there are `C(S, S/2)` ways), the remaining blocks form the out-of-sample set.
4. In-sample, rank the `N` configurations by the performance statistic (for example Sharpe ratio) and take the best, `n*`.
5. Out-of-sample, compute the relative rank `w` of `n*` among the `N` configurations, with `0 < w < 1` (1 = best).
6. Logit: `lambda_c = ln( w / (1 - w) )`.
7. `PBO = (number of combinations with lambda_c <= 0) / (number of combinations)`.

Steps 5-7 are written from the standard description of the method; the paper's own text for the logit step was not retrieved in this session.

## How to recognise it

Output is a number in [0, 1] plus a histogram of logits. PBO near 0.5 means the selection has no out-of-sample value; PBO near 0 is good.

## What it may indicate

High PBO indicates that the *research process* (the search over configurations) overfits, regardless of how good the single best backtest looks.

## When it fails

- It needs the returns of **all** configurations tried, including failures. If only survivors are kept, PBO is biased downward.
- Blocks ignore serial dependence across block edges; with overlapping trade labels use purging as well. See [[Purged K-Fold Cross-Validation and Embargo]].
- With small `N` or strongly correlated configurations the rank statistic is coarse.
- The authors' own framing is that simple hold-out is unreliable for investment backtests; CSCV is a diagnostic, not a guarantee.

## Relevant timeframes and sessions

Works on per-day or per-session return series. With about 800 sessions and S = 16, each block is 50 sessions.

## Entry, stop and target implications

None directly.

## Risk implications

A selection process with high PBO will repeatedly promote strategies that then disappoint; capital (even simulated) and research time are wasted.

## Evidence and sources

Bailey, Borwein, Lopez de Prado and Zhu, "The Probability of Backtest Overfitting", Journal of Computational Finance (DOI 10.21314/JCF.2016.322; SSRN 2326253). Abstract-level claims verified: PBO is estimated numerically by CSCV, and hold-out is described as unreliable for backtests.

## Experimental results

No project experiments yet.

## Open questions

- What PBO threshold should gate promotion to the protected primary model? This should be fixed before experiments begin.
