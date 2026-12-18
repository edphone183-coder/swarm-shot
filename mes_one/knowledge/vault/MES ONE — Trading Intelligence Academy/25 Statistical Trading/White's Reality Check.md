---
title: "White's Reality Check"
type: method
tags: [data-snooping, bootstrap, multiple-testing, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.econometricsociety.org/publications/econometrica/2000/09/01/reality-check-data-snooping
  - https://users.ssc.wisc.edu/~bhansen/718/White2000.pdf
  - https://econpapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:5:p:1647-1691
related: ["[[Hansen's SPA Test]]", "[[Stationary Block Bootstrap]]", "[[Technical Analysis Profitability - Academic Evidence]]", "[[Deflated Sharpe Ratio]]"]
testable_hypothesis: "Apply the Reality Check to the full set of rule variants the simulator has evaluated against a no-trade benchmark; report the bootstrap p-value for the best rule."
---

# White's Reality Check

## Definition

White's (2000) **Reality Check** is a bootstrap test of the null hypothesis that the **best** of many models has no predictive superiority over a benchmark. It accounts for the fact that the best model was chosen after looking at all of them (*data snooping*).

## In simple English

You tried many trading rules and one made money. The Reality Check asks how much the luckiest rule would have made if none of them had any real edge, by reshuffling history many times in blocks. If your best rule does not clearly beat that, it is not evidence of skill.

## Mathematical definition

For `K` rules and `n` periods, let `d_(k,t)` be rule `k`'s performance minus the benchmark's in period `t`, and `dbar_k` its mean.

- Test statistic: `V = max over k of sqrt(n) x dbar_k`.
- For each bootstrap sample `b = 1..B`, resample time indices with the [[Stationary Block Bootstrap]] (the same indices for all rules, to keep cross-rule correlation) and compute `V*_b = max over k of sqrt(n) x (dbar*_(k,b) - dbar_k)`.
- p-value: fraction of `b` with `V*_b >= V`.

This algorithm is the standard textbook form; the paper's full procedure was not re-read in this session.

## How to recognise it

A single p-value for a whole family of rules, rather than one p-value per rule.

## What it may indicate

A small p-value indicates that at least one rule beats the benchmark beyond what snooping explains. It does not say which other rules are good.

## When it fails

- **Poor rules dilute power.** Adding many bad or irrelevant rules raises the bar for everyone; this is the weakness [[Hansen's SPA Test]] addresses.
- The universe of rules must be the complete set considered, not just the ones remembered.
- It controls the chance of one false discovery (family-wise error); it is conservative when many rules are genuinely good.

## Relevant timeframes and sessions

Any; requires a common calendar of return observations across all rules.

## Entry, stop and target implications

None directly.

## Risk implications

The classic application, Sullivan, Timmermann and White (1999), applied the Reality Check to a large universe of simple technical rules on about 100 years of Dow Jones data, extending Brock, Lakonishok and LeBaron's 26 rules. Their out-of-sample findings were not verified in this session and are deliberately not summarised here.

## Evidence and sources

White, H. (2000), "A Reality Check for Data Snooping", Econometrica 68(5), 1097-1126 (DOI 10.1111/1468-0262.00152). Publication details and purpose verified; algorithm details from standard secondary descriptions.

## Experimental results

No project experiments yet.

## Open questions

- Should the benchmark be zero (cash) or buy-and-hold MES over the same sessions?
