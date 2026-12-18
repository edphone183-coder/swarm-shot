---
title: "Purged K-Fold Cross-Validation and Embargo"
type: method
tags: [cross-validation, leakage, machine-learning, validation]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.oreilly.com/library/view/advances-in-financial/9781119482086/c04.xhtml
  - https://catalogimages.wiley.com/images/db/pdf/9781119482086.toc.pdf
  - https://en.wikipedia.org/wiki/Purged_cross-validation
related: ["[[Machine Learning in Trading - Labels, Leakage and Evidence]]", "[[Probability of Backtest Overfitting and CSCV]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]"]
testable_hypothesis: "Train the same model with ordinary shuffled k-fold and with purged, embargoed k-fold; the gap in validation score estimates the leakage that the ordinary method hides."
---

# Purged K-Fold Cross-Validation and Embargo

## Definition

**Purged k-fold cross-validation** is k-fold cross-validation for time-ordered financial data in which training samples whose labels overlap in time with the test fold are removed (*purged*), and an additional buffer of samples immediately **after** the test fold is dropped (*embargo*). It was popularised by Lopez de Prado, *Advances in Financial Machine Learning* (2018), Chapter 7.

## In simple English

A trade opened at 10:00 and closed at 11:30 "knows" what happened until 11:30. If another sample from 10:45 sits in the test set, the model has effectively seen part of the answer. Purging deletes those overlapping training samples; the embargo adds a safety gap because markets have memory.

## Mathematical definition

Each sample `i` has a feature time `t0_i` and a label end time `t1_i` (when the trade outcome became known). For a test fold covering `[a, b]` (earliest `t0` to latest `t1` in the fold):

- **Purge**: remove training sample `j` if `[t0_j, t1_j]` intersects `[a, b]`.
- **Embargo**: also remove training samples with `b < t0_j <= b + h`, where `h` is the embargo length. A size of about 1% of the sample is often quoted from the book (figure **UNVERIFIED** here).
- Folds are contiguous in time and **never shuffled**.

Combinatorial Purged Cross-Validation (CPCV, Chapter 12 of the book) extends this to produce many backtest paths.

## How to recognise it

A validation report that states fold boundaries as dates, the purge rule and the embargo length. A report that says only "5-fold CV, accuracy 71%" on intraday trade data is almost certainly leaking.

## What it may indicate

A large drop in score when moving from ordinary to purged CV indicates that the features or labels overlap in time.

## When it fails

- Features with long look-back windows (for example a 20-day volatility) overlap the test fold from the **other side**; the embargo only protects after the test fold, so such features need their own lag discipline.
- Session-level structure: with one trade per session, folds should cut on whole sessions.
- It does not correct for multiple testing; combine with [[Deflated Sharpe Ratio]].

## Relevant timeframes and sessions

Essential for any label that spans more than one bar (triple-barrier, time-to-exit).

## Entry, stop and target implications

Label end time `t1` is the time the stop, target or time-exit was hit; it must be stored for every simulated trade so that purging is possible.

## Risk implications

Leakage produces models that look accurate in validation and fail immediately out of sample.

## Evidence and sources

The book's table of contents (Wiley, O'Reilly) confirms Chapter 7 "Cross-Validation in Finance" with sections on purging, embargo and a purged k-fold class, and Chapter 4 on overlapping outcomes. Mechanics above follow the widely reproduced description; the book text itself was not read in this session.

## Experimental results

No project experiments yet.

## Open questions

- What embargo is appropriate when features include prior-day and overnight information?
