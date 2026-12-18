---
title: "Behavioural Biases in Trading"
type: concept
tags: [psychology, disposition-effect, overconfidence, behaviour]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://faculty.haas.berkeley.edu/odean/papers/disposition/disposition.html
  - https://faculty.haas.berkeley.edu/odean/papers/returns/returns.html
  - https://faculty.haas.berkeley.edu/odean/Papers/Courage/Courage.pdf
related: ["[[Day Trader Profitability Studies]]", "[[Martingale and Averaging Down Dangers]]", "[[Stop-Loss Rules - Evidence]]", "[[Research Roadmap - Starting Stub]]"]
testable_hypothesis: "The simulator can test for a disposition-like pattern in its own learned policy: do losing trades stay open longer than winning trades relative to plan?"
---

# Behavioural Biases in Trading

## Definition

**Behavioural biases** are systematic departures from rational decision-making. Two with strong evidence among individual investors are the **disposition effect** (selling winners too early and holding losers too long) and **overconfidence** (trading too much).

## In simple English

People hate admitting a loss, so they hang on to losing trades and hope. They enjoy being right, so they grab small profits quickly. And most people think they are better than average, so they trade more than they should and pay more in costs.

## Mathematical definition

Odean's measure of the disposition effect compares the **proportion of gains realised**, `PGR = realised gains / (realised gains + paper gains)`, with the **proportion of losses realised**, `PLR = realised losses / (realised losses + paper losses)`. A disposition effect is `PGR > PLR`.

## How to recognise it

In a trade ledger: average holding time of losers longer than winners; stops moved further away; profit targets cut short; trade frequency rising after wins.

## What it may indicate

- **Odean (1998), "Are Investors Reluctant to Realize Their Losses?"**: in records of 10,000 accounts at a large discount brokerage, investors showed a strong preference for realising winners rather than losers, not explained by rebalancing or trading costs.
- **Barber and Odean (2000), "Trading Is Hazardous to Your Wealth"**: more than 60,000 households at a discount broker, February 1991 to December 1996. Households that traded most earned the lowest returns; the paper's conclusion is in its title. (Specific turnover and net-return figures are not quoted here because the extract seen was incomplete.)

## When it fails

- These are findings about human stock investors. An algorithm does not feel regret, but it can **inherit** the bias: a model trained to maximise win rate will learn to take small profits and avoid realising losses, which is the disposition effect expressed in code.
- A human supervising the system can re-introduce bias by overriding it after losses or by favouring versions with prettier recent results.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

Pre-committed stops and targets, fixed before entry and not moved against the trade, are the mechanical defence.

## Risk implications

Optimising for win rate rather than net expectancy is the systematic version of the disposition effect and leads towards [[Martingale and Averaging Down Dangers]]. The project's 75% win-rate goal should therefore always be reported together with realised payoff ratio and expectancy; see [[Win Rate, Payoff Ratio and Expectancy]].

## Evidence and sources

Author-hosted pages for both papers (Terrance Odean, UC Berkeley).

## Experimental results

No project experiments yet.

## Open questions

- Which objective function for model selection best avoids learning a disposition-like policy: net expectancy, Sharpe ratio, or a drawdown-penalised score?
