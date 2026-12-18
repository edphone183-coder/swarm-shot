---
title: "Martingale and Averaging Down Dangers"
type: concept
tags: [martingale, averaging-down, ruin, risk]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Risk of Ruin]]", "[[Fixed Fractional Position Sizing]]", "[[Behavioural Biases in Trading]]", "[[Win Rate, Payoff Ratio and Expectancy]]"]
testable_hypothesis: "Simulate a doubling-after-loss sizing rule on any strategy and confirm that its probability of ruin rises towards one as the number of trades grows, while expectancy per unit staked is unchanged."
---

# Martingale and Averaging Down Dangers

## Definition

A **martingale** staking system increases position size after each loss (classically, doubling) so that one win recovers all previous losses. **Averaging down** is the same idea inside a single trade: adding to a losing position to improve the average entry price.

## In simple English

Doubling your bet after every loss feels safe because you only need to win once. The catch is that the bets grow explosively. Sooner or later a losing streak arrives that needs more money than you have, and that one streak wipes out all the small wins.

## Mathematical definition

Even-money bets with loss probability `q`; stakes 1, 2, 4, ...

- After `k` consecutive losses the cumulative loss is `2^k - 1` units and the next stake is `2^k`.
- Probability of `k` straight losses: `q^k`.
- Each completed cycle wins 1 unit with probability `1 - q^k` and loses `2^k - 1` with probability `q^k` if capital allows at most `k` bets.
- Expected profit per cycle: `(1 - q^k) - q^k x (2^k - 1) = 1 - (2q)^k`. For a fair game (`q = 0.5`) this is exactly 0; for an unfavourable game it is negative. **Staking cannot change the sign of expectancy.**
- Over `m` independent cycles the chance of meeting at least one capital-exhausting streak is `1 - (1 - q^k)^m`, which tends to 1.

Example: `q = 0.5`, capital for 7 doublings (127 units). Each cycle fails with probability 1/128; over 500 cycles the chance of at least one failure is about 98%.

## How to recognise it

- Position size that grows after losses.
- An equity curve that climbs smoothly with rare, very large drops.
- A very high win rate combined with a payoff ratio far below 1.

## What it may indicate

A reported win rate near or above 75% is a warning sign that sizing or averaging-down may be hiding losses. Always check the largest loss and the size of each trade.

## When it fails

Always, given enough trades, unless the underlying bets have positive expectancy; and in that case a non-escalating size would have been safer.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

Adding to a loser moves the effective stop further away in money terms even when the chart stop is unchanged. The simulator should define risk per *idea*, not per order.

## Risk implications

Martingale converts many small gains into a single account-ending loss; with low day-trade margins this can happen within one session. See [[Futures Margin and Leverage]].

## Evidence and sources

Mathematical results derived in this note; no external source was read for them in this session, so they are graded under the vault's sourcing rule rather than by how certain the arithmetic is. The result is the classical optional-stopping argument found in probability textbooks.

## Experimental results

No project experiments yet.

## Open questions

- Does any anti-martingale rule (reducing size in drawdown) improve risk-adjusted results in simulation beyond what [[Fixed Fractional Position Sizing]] already does automatically?
