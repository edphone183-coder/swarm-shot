---
title: "Hansen's SPA Test"
type: method
tags: [data-snooping, bootstrap, multiple-testing, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://typeset.io/pdf/a-test-for-superior-predictive-ability-1fbgz05jht.pdf
  - https://bashtage.github.io/kevinsheppard.com/files/teaching/mfe/advanced-econometrics/AFE_Week_4_handout.pdf
related: ["[[White's Reality Check]]", "[[Stationary Block Bootstrap]]", "[[Deflated Sharpe Ratio]]"]
testable_hypothesis: "Run SPA alongside the Reality Check on the same rule universe; a material gap between the two p-values indicates that poor rules are diluting the Reality Check."
---

# Hansen's SPA Test

## Definition

Hansen's (2005) **test for Superior Predictive Ability (SPA)** refines White's Reality Check in two ways: it **studentises** each rule's performance (divides by its standard error) and it uses a **sample-dependent null distribution** that discounts rules which are clearly worse than the benchmark.

## In simple English

The Reality Check can be fooled by padding the list with terrible rules, which makes the test less able to spot a good one. SPA scales every rule by how noisy it is and stops very bad rules from influencing the answer.

## Mathematical definition

With `dbar_k` the mean performance differential of rule `k` and `w_k` a consistent estimate of the standard deviation of `sqrt(n) x dbar_k`:

- Statistic: `T = max( max over k of sqrt(n) x dbar_k / w_k , 0 )`.
- Null recentring: use `mu_k = dbar_k` if `sqrt(n) x dbar_k / w_k <= -sqrt(2 ln ln n)`, otherwise `mu_k = 0`; bootstrap the distribution of `max_k sqrt(n) x (dbar*_k - dbar_k + mu_k) / w_k`.
- Hansen reports three p-values (lower, consistent, upper); the consistent one is normally quoted.

The threshold and recentring are from the standard description of the test and were not re-read in the paper this session.

## How to recognise it

Reported as "SPA p-value (consistent)" often next to the Reality Check p-value.

## What it may indicate

As for the Reality Check, but with more power when the rule universe contains many poor rules.

## When it fails

- Standard errors `w_k` are themselves estimated by bootstrap and are unstable for rules that trade rarely.
- Like the Reality Check it identifies whether *any* rule is superior, not the full set of superior rules (stepwise extensions exist; a hybrid test by Song (2012) addresses some cases where both tests are weak).

## Relevant timeframes and sessions

Any common return calendar.

## Entry, stop and target implications

None directly.

## Risk implications

Using only the Reality Check with a padded universe risks rejecting a genuine edge; using neither risks accepting a false one.

## Evidence and sources

Hansen, P. R. (2005), "A Test for Superior Predictive Ability", Journal of Business and Economic Statistics (DOI 10.1198/073500105000000063). The abstract states the test uses a studentised statistic and a sample-dependent null, is more powerful and less sensitive to poor and irrelevant alternatives than the Reality Check. Kevin Sheppard's lecture notes summarise the two refinements.

## Experimental results

No project experiments yet.

## Open questions

- Which bootstrap block length should be used for per-session MES strategy returns? See [[Stationary Block Bootstrap]].
