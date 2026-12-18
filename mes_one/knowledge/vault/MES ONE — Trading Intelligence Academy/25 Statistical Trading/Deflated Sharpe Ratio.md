---
title: "Deflated Sharpe Ratio"
type: method
tags: [sharpe-ratio, multiple-testing, overfitting, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://papers.ssrn.com/abstract=2460551
  - https://en.wikipedia.org/wiki/Deflated_Sharpe_ratio
  - https://gmarti.gitlab.io/qfin/2018/05/30/deflated-sharpe-ratio.html
related: ["[[Probability of Backtest Overfitting and CSCV]]", "[[Multiple Testing in Finance - Harvey Liu Zhu]]", "[[White's Reality Check]]", "[[Win-Rate Confidence Intervals and Sample Size]]"]
testable_hypothesis: "For every strategy the simulator promotes, log the number of configurations tried and report DSR; reject promotion when DSR is below 0.95."
---

# Deflated Sharpe Ratio

## Definition

The **Deflated Sharpe Ratio (DSR)** of Bailey and Lopez de Prado (2014) is the probability that a strategy's true Sharpe ratio is greater than zero, **after** correcting for (a) the number of strategy variants that were tried before this one was selected and (b) non-normal returns (skewness and fat tails) and a short track record.

## In simple English

If you test a thousand random strategies, the best one will look brilliant by luck alone. DSR asks: "given how many things I tried, how good would the luckiest useless strategy look?" and then checks whether your winner clearly beats that bar.

## Mathematical definition

Let `SR` be the observed Sharpe ratio **per observation period (not annualised)**, `T` the number of return observations, `g3` the skewness and `g4` the kurtosis of returns (normal = 3).

**Probabilistic Sharpe Ratio** against a benchmark `SR*`:

`PSR(SR*) = Phi( (SR - SR*) x sqrt(T - 1) / sqrt(1 - g3 x SR + ((g4 - 1) / 4) x SR^2) )`

**Expected maximum Sharpe ratio** among `N` independent trials with no skill, where `V` is the variance of the trial Sharpe ratios, `gamma = 0.5772...` (Euler-Mascheroni constant), `e` is Euler's number and `Z` is the inverse standard normal CDF:

`SR0 = sqrt(V) x ( (1 - gamma) x Z(1 - 1/N) + gamma x Z(1 - 1/(N x e)) )`

**Deflated Sharpe Ratio**: `DSR = PSR(SR0)`.

A common acceptance rule is `DSR > 0.95`.

## How to recognise it

It is a number between 0 and 1 reported beside a backtest. A backtest reported with no count of trials cannot have a DSR, which is itself a warning.

## What it may indicate

A low DSR says the result is what selection bias alone would be expected to produce.

## When it fails

- **N is under-counted.** Every parameter setting, feature set, data filter and model seed looked at counts, including discarded ones and those tried by a predecessor system.
- **Trials are correlated.** Variants of one idea are not independent; using raw N over-penalises, while ignoring N under-penalises. A common remedy is to cluster similar strategies and use the number of clusters as an effective N.
- **Kurtosis convention.** The formula uses raw kurtosis (normal = 3). Some software passes excess kurtosis (normal = 0), which silently changes the result.
- **Small T.** With a few hundred trades the PSR denominator is itself poorly estimated.

## Relevant timeframes and sessions

Any. Apply it to the return series at the frequency the strategy is evaluated (per trade or per day), never to annualised numbers.

## Entry, stop and target implications

None directly; it governs which rules are allowed to be believed.

## Risk implications

Deploying, even in simulation, a strategy chosen from many trials without deflation overstates expected performance and understates drawdown.

## Evidence and sources

Bailey, D. H. and Lopez de Prado, M. (2014), "The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality" (SSRN 2460551). The original PDF was not opened in this session; the formula components above (expected-maximum term with `Z(1 - 1/N)` and `Z(1 - 1/(N e))`, the Euler-Mascheroni constant, and the skewness and kurtosis denominator) were confirmed against secondary descriptions that quote the paper. Check the exact equations in the paper before publishing results.

## Experimental results

No project experiments yet.

## Open questions

- How many effective trials did the prior system's roughly 130 development versions represent? Without that number its reported results cannot be deflated.
