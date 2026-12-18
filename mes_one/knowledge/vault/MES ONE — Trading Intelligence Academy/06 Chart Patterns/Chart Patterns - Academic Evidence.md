---
title: "Chart Patterns - Academic Evidence"
type: paper
tags: [chart-patterns, evidence, head-and-shoulders]
evidence_grade: C
status: educational
available_from: 2026-12-18
sources:
  - https://www.nber.org/papers/w7613
  - https://econpapers.repec.org/RePEc:bla:jfinan:v:55:y:2000:i:4:p:1705-1765
  - https://rpc.cfainstitute.org/-/media/documents/article/cfa-digest/2001/dig-v31-n1-811-pdf.pdf
related: ["[[Candlestick Patterns - Academic Evidence]]", "[[Technical Analysis Profitability - Academic Evidence]]", "[[Swing Highs and Swing Lows]]", "[[Breakout and Retest]]"]
testable_hypothesis: "Implement one objective pattern detector on confirmed swing points and test whether the distribution of returns after detection differs from the unconditional distribution at matched times of day."
---

# Chart Patterns - Academic Evidence

## Definition

**Chart patterns** are multi-bar geometric shapes (head-and-shoulders, double tops and bottoms, triangles, rectangles) said to forecast price direction. Lo, Mamaysky and Wang (2000) made them testable by defining them algorithmically.

## In simple English

Chartists see shapes in price charts the way people see animals in clouds. The contribution of this research was to make a computer find the shapes by fixed rules, so that the claim could be tested fairly. The result: after some shapes, the pattern of returns was statistically different from normal. That is not the same as showing you can make money from them.

## Mathematical definition

Lo, Mamaysky and Wang smooth prices with **nonparametric kernel regression**, locate local extrema `E_1, E_2, ...` of the smoothed curve, and define patterns as inequalities on consecutive extrema. For example a head-and-shoulders top over five extrema requires: `E_1` a maximum; `E_3 > E_1` and `E_3 > E_5` (head above both shoulders); `E_1` and `E_5` within a small percentage of their average; `E_2` and `E_4` (the troughs) within a small percentage of their average. (The paper uses a 1.5% tolerance; that figure is from memory and **UNVERIFIED** here.)

A simpler detector for this project replaces kernel extrema with confirmed swing points from [[Swing Highs and Swing Lows]].

## How to recognise it

By algorithm only. The subjectivity of visual pattern-spotting is exactly what the paper set out to remove.

## What it may indicate

Using US stocks from 1962 to 1996, the authors compare the unconditional distribution of daily returns with the distribution conditional on each pattern and conclude that **several technical indicators provide incremental information and may have some practical value**. The wording is deliberately cautious.

## When it fails

- "Distribution differs" does not imply positive expected profit after costs; the paper does not claim a trading strategy.
- The CFA Institute digest notes that defining the patterns still involves analyst judgement.
- With confirmation lag, a pattern is recognised some bars after it completes; a detector that uses the final extremum before it is confirmed has look-ahead bias.
- Daily US stocks 1962-1996 are a long way from intraday MES.

## Relevant timeframes and sessions

Daily in the evidence.

## Entry, stop and target implications

Folklore "measured move" targets (project the pattern's height from the breakout) have no rigorous support that was found.

## Risk implications

Pattern families multiply trials; apply [[White's Reality Check]] across all patterns and parameters tested.

## Evidence and sources

Lo, A. W., Mamaysky, H. and Wang, J. (2000), "Foundations of Technical Analysis: Computational Algorithms, Statistical Inference, and Empirical Implementation", Journal of Finance 55(4), 1705-1765; NBER Working Paper 7613. Abstract-level conclusion verified.

## Experimental results

No project experiments yet.

## Open questions

- Does any algorithmic pattern on 5-minute MES bars change the forward return distribution once time-of-day and volatility are controlled for?
