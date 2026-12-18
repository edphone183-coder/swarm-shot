---
title: "Win-Rate Confidence Intervals and Sample Size"
type: method
tags: [probability, binomial, sample-size, win-rate]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources: []
related: ["[[Win Rate, Payoff Ratio and Expectancy]]", "[[Multiple Testing in Finance - Harvey Liu Zhu]]", "[[Stationary Block Bootstrap]]", "[[Current Weaknesses - Starting Stub]]"]
testable_hypothesis: "For every reported win rate the simulator should print a 95% Wilson interval and the number of independent trades behind it."
---

# Win-Rate Confidence Intervals and Sample Size

## Definition

A **win rate** measured on `n` trades is an estimate with sampling error. A **confidence interval** states the range of true win rates that are reasonably consistent with what was observed.

## In simple English

Tossing a fair coin 20 times can easily give 13 heads. Nobody would conclude the coin lands heads 65% of the time. A trading win rate is the same: until there are many trades, the number mostly reflects luck.

## Mathematical definition

With `w` wins in `n` independent trades, `p_hat = w / n`.

- Standard error: `SE = sqrt(p_hat x (1 - p_hat) / n)`.
- **Wilson 95% interval** (better than the naive one for small `n`), with `z = 1.96`:
  `centre = (p_hat + z^2 / (2n)) / (1 + z^2 / n)`,
  `half_width = z x sqrt(p_hat x (1 - p_hat) / n + z^2 / (4 n^2)) / (1 + z^2 / n)`.

Worked examples (naive `+/- 1.96 x SE`):

| Observed win rate | Trades | Approx. 95% interval |
|---|---|---|
| 58% | 100 | 48% to 68% |
| 58% | 240 | 52% to 64% |
| 58% | 1,000 | 55% to 61% |
| 75% | 100 | 67% to 83% |
| 75% | 1,000 | 72% to 78% |

(240 trades is roughly what 800 sessions would yield at 0.3 trades per session.)

Trades needed to detect a true win rate `p1` against a null `p0` with 95% confidence and 80% power: `n = ((1.645 x sqrt(p0(1-p0)) + 0.84 x sqrt(p1(1-p1))) / (p1 - p0))^2`. For `p0 = 0.25` (the random-walk win rate at 3:1, see [[Win Rate, Payoff Ratio and Expectancy]]) versus `p1 = 0.30`, `n` is about 480 trades.

## How to recognise it

Any win rate quoted without `n` and an interval is incomplete.

## What it may indicate

Whether an observed win rate is distinguishable from the no-skill baseline for the strategy's payoff ratio.

## When it fails

- **Dependence.** Trades in the same session or regime are not independent; effective `n` is smaller. Use the [[Stationary Block Bootstrap]].
- **Selection.** If the strategy was chosen because its win rate was high, the interval is biased upward. See [[Deflated Sharpe Ratio]].
- Win rate ignores the size of wins and losses.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

None directly.

## Risk implications

The stated long-term target of 120,000 out-of-sample trades is not reachable at the current trade frequency: at 0.3 trades per session and 252 sessions per year it would take about 1,587 years. Either the frequency assumption or the target must change.

## Evidence and sources

Mathematical results derived in this note; no external source was read in this session, so the note is graded U under the vault's sourcing rule even though the mathematics is standard (binomial sampling; Wilson score interval).

## Experimental results

No project experiments yet.

## Open questions

- What is the effective number of independent trades per year once same-day and same-regime clustering is accounted for?
