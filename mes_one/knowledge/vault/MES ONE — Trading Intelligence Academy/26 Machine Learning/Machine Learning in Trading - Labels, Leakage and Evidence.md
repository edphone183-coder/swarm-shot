---
title: "Machine Learning in Trading - Labels, Leakage and Evidence"
type: method
tags: [machine-learning, labelling, triple-barrier, meta-labelling, leakage]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.nber.org/papers/w25398
  - https://econpapers.repec.org/RePEc:oup:rfinst:v:33:y:2020:i:5:p:2223-2273.
  - https://catalogimages.wiley.com/images/db/pdf/9781119482086.toc.pdf
  - https://www.oreilly.com/library/view/advances-in-financial/9781119482086/c04.xhtml
related: ["[[Purged K-Fold Cross-Validation and Embargo]]", "[[Probability of Backtest Overfitting and CSCV]]", "[[Deflated Sharpe Ratio]]", "[[Multi-Timeframe Analysis and Look-Ahead Bias]]", "[[Reinforcement Learning for Trading - Evidence and Pitfalls]]", "[[Behavioural Biases in Trading]]"]
testable_hypothesis: "Train the first model on synthetic driftless data with the full pipeline; any out-of-sample accuracy materially above the no-skill baseline proves leakage in the pipeline rather than skill."
---

# Machine Learning in Trading - Labels, Leakage and Evidence

## Definition

**Supervised machine learning** for trading fits a model that maps features known at decision time to a **label** describing what happened next. Two labelling ideas from Lopez de Prado's *Advances in Financial Machine Learning* (2018) fit this project's stop/target framing:

- **Triple-barrier labelling**: each candidate trade is labelled by which of three barriers is touched first: profit target (upper), stop-loss (lower) or a time limit (vertical).
- **Meta-labelling**: a primary rule proposes trades and their direction; a secondary model predicts only whether each proposed trade will be profitable, and so decides whether (and how large) to take it.

## In simple English

Show the computer thousands of past situations and what happened afterwards, and let it learn which situations tended to end at the target rather than the stop. Meta-labelling is like a second opinion: a simple rule says "buy here", and the model's only job is to say "take it" or "skip it".

## Mathematical definition

For a candidate entry at `t0` with price `P0`, stop distance `s`, target distance `3s` and horizon `H`:

- `t1 = first time in (t0, t0 + H]` at which `P <= P0 - s` or `P >= P0 + 3s`, else `t0 + H`.
- Label `y = +1` if the target was first, `-1` if the stop was first, `0` (or the sign of the return) at the time limit.
- Store `(t0, t1)` for every sample: needed for purging and for sample weights when label intervals overlap.

No-skill baseline for the 3:1 barrier pair: `P(y = +1)` of about 25% before the time limit is considered (see [[Win Rate, Payoff Ratio and Expectancy]]). Because classes are imbalanced, **accuracy is misleading**: a model that always predicts "stop" is about 75% accurate and useless. Use precision on the "take" class, expectancy of taken trades net of costs, and calibration.

## How to recognise it

A dataset with one row per candidate trade, feature timestamps, label end times, and a documented validation scheme.

## What it may indicate

Evidence that machine learning can add value in return prediction comes mainly from **monthly cross-sectional stock returns**: Gu, Kelly and Xiu (2020, Review of Financial Studies 33(5), 2223-2273) compare methods and find trees and neural networks perform best, attribute the gain to nonlinear predictor interactions, and find all methods agree on the dominant signals (variants of momentum, liquidity and volatility). That setting has tens of thousands of stock-months. It is **not** evidence that ML finds edge in a single intraday futures series with a few hundred trades.

## When it fails

- **Tiny effective sample.** A few hundred trades cannot support a flexible model with dozens of features; it will memorise noise.
- **Leakage.** Overlapping labels and shuffled cross-validation; features computed with future bars; scaling with full-sample statistics. See [[Purged K-Fold Cross-Validation and Embargo]] and [[Multi-Timeframe Analysis and Look-Ahead Bias]].
- **Same-bar ambiguity in labels.** Barrier labels from OHLC bars inherit [[Same-Bar Stop and Target Ambiguity]]; label pessimistically.
- **Non-stationarity.** Relationships decay; a model trained on one regime is tested on another.
- **Objective mismatch.** Optimising accuracy or win rate teaches the model to prefer small, frequent wins; see [[Behavioural Biases in Trading]].
- **Hyper-parameter search** is multiple testing; count every configuration for [[Deflated Sharpe Ratio]].

## Relevant timeframes and sessions

Any; the label horizon defines the embargo needed.

## Entry, stop and target implications

Meta-labelling keeps the entry, stop and target rule simple and inspectable while letting a model filter trades, which is easier to audit than an end-to-end model.

## Risk implications

The protected primary model should be replaced only when a challenger beats it on data neither has seen, with the comparison pre-registered.

## Evidence and sources

Gu, Kelly and Xiu verified at abstract level. The book's chapter structure (Chapter 3: triple-barrier method and meta-labelling; Chapter 4: sample weights and overlapping outcomes; Chapter 7: purged k-fold) was verified from the publisher's table of contents; the mechanics above follow the widely reproduced description, not a reading of the book text in this session.

## Experimental results

No project experiments yet.

## Open questions

- What is the simplest model (logistic regression on fewer than ten features) that should serve as the baseline every complex model must beat?
