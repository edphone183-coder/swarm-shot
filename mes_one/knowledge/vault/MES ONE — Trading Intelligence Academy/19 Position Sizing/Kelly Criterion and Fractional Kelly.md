---
title: "Kelly Criterion and Fractional Kelly"
type: method
tags: [kelly, position-sizing, growth, risk]
evidence_grade: B
status: educational
available_from: 2026-12-18
sources:
  - https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf
  - https://www.maths.ed.ac.uk/mckinnon/blackouts/StochOptFinanceAndEnergySpringer/Chap1_KellyZiemba.pdf
  - https://homepage.sns.it/marmi/esameIUE/kelly.pdf
related: ["[[Fixed Fractional Position Sizing]]", "[[Risk of Ruin]]", "[[Win Rate, Payoff Ratio and Expectancy]]", "[[Win-Rate Confidence Intervals and Sample Size]]"]
testable_hypothesis: "Compute the Kelly fraction from the lower confidence bound of simulated win rate and payoff; verify by bootstrap that staking above full Kelly reduces median terminal equity."
---

# Kelly Criterion and Fractional Kelly

## Definition

The **Kelly criterion** (Kelly, 1956) chooses the fraction of capital to stake that maximises the long-run **growth rate** of capital, equivalently the expected logarithm of wealth. **Fractional Kelly** stakes a fixed proportion (for example half) of that amount.

## In simple English

Bet too little and your money grows slowly; bet too much and the losing streaks destroy you even if the odds are in your favour. Kelly is the mathematical sweet spot in between. Because nobody knows their true odds exactly, sensible people bet well below it.

## Mathematical definition

Bet wins `b` per unit staked with probability `p`, loses the stake with probability `q = 1 - p`:

- Growth rate: `g(f) = p x ln(1 + b f) + q x ln(1 - f)`.
- Maximiser: `f* = (b p - q) / b = p - q / b`.
- In trading terms with payoff ratio `R`: `f* = p - (1 - p) / R`.

For even-money bets this is `f* = p - q` (as written by MacLean, Thorp and Ziemba).

Small-edge approximation: staking `c x f*` gives growth of about `(2c - c^2)` times the maximum, with volatility `c` times that of full Kelly. So **half Kelly** (`c = 0.5`) keeps about 75% of the growth with half the volatility, and **double Kelly** (`c = 2`) has zero growth. (Derived from the quadratic approximation of `g`; not quoted from a source.)

Examples: `p = 0.40, R = 2`: `f* = 0.40 - 0.60/2 = 10%`. `p = 0.30, R = 3`: `f* = 0.30 - 0.70/3 = 6.7%`.

## How to recognise it

A sizing rule derived from estimated win rate and payoff.

## What it may indicate

An upper bound on sensible risk per trade. Any proposal to risk more than full Kelly is unambiguously wrong for a growth objective.

## When it fails

- **Estimation error.** `p` and `R` are estimated from limited, possibly overfitted data. Over-estimating the edge leads to over-betting, which is far more costly than under-betting. This is the main reason practitioners use fractional Kelly; MacLean, Thorp and Ziemba describe fractional strategies as trading growth for security.
- **Non-stationarity.** Edges decay.
- **Drawdowns.** Full Kelly produces very large drawdowns even when the inputs are exactly right.
- **Fat tails and gaps** are not captured by a two-outcome model.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

"Fraction of capital staked" maps to "fraction of equity lost if the stop is hit", i.e. the `f` in [[Fixed Fractional Position Sizing]].

## Risk implications

Use the lower confidence bound of `p`, net-of-cost realised `R`, then take a quarter to a half of the result as an upper limit. For a research simulator with unproven edges the Kelly fraction is effectively zero until an edge is validated.

## Evidence and sources

Kelly, J. L. (1956), "A New Interpretation of Information Rate", Bell System Technical Journal: the growth rate of a gambler's capital equals the rate of information transmission over the channel, generalised to arbitrary odds. MacLean, Thorp and Ziemba, "Good and bad properties of the Kelly criterion", and their later survey: fractional Kelly trades growth for security.

## Experimental results

No project experiments yet.

## Open questions

- How much should the Kelly fraction be shrunk for selection bias as well as sampling error?
