---
title: "Win Rate, Payoff Ratio and Expectancy"
type: concept
tags: [expectancy, win-rate, reward-risk, risk]
evidence_grade: U
status: educational
available_from: 2026-12-18
sources:
  - https://profiles.wustl.edu/en/publications/market-intraday-momentum/
  - https://www.alexandria.unisg.ch/handle/20.500.14171/122124
  - https://econpapers.repec.org/RePEc:fgv:eesptd:525
related: ["[[Win-Rate Confidence Intervals and Sample Size]]", "[[Take-Profit Targets and Reward-to-Risk Constraints]]", "[[MES Trading Costs and Fees]]", "[[Day Trader Profitability Studies]]", "[[Intraday Momentum]]", "[[Kelly Criterion and Fractional Kelly]]"]
testable_hypothesis: "On driftless synthetic random-walk prices the simulator should measure a win rate close to 1/(1+R) before costs for any stop/target pair with payoff R; a materially higher figure indicates a simulator bug such as look-ahead or optimistic same-bar handling."
---

# Win Rate, Payoff Ratio and Expectancy

## Definition

- **Win rate** `p`: the fraction of trades that end in profit.
- **Payoff ratio** `R`: average win divided by average loss (in the same units).
- **Expectancy**: average profit per trade, usually expressed in multiples of the amount risked ("R-multiples").

## In simple English

Winning often is not the same as making money. A strategy that wins nine times out of ten but loses ten times as much on the tenth trade loses money. What matters is win rate **and** how big wins are compared with losses, minus costs.

## Mathematical definition

If every win is `+R` and every loss is `-1` (in units of risk), with cost `c` per trade in the same units:

`E = p x R - (1 - p) - c`

**Breakeven win rate**: set `E = 0` with `c = 0`: `p* = 1 / (1 + R)`.

| Payoff R | Breakeven win rate |
|---|---|
| 0.5 | 66.7% |
| 1 | 50.0% |
| 2 | 33.3% |
| 3 | 25.0% |
| 5 | 16.7% |

![[breakeven-win-rate-curve.svg]]

**The random-walk baseline.** For a price with no drift, the probability of reaching a target `R` units away before a stop 1 unit away is `1 / (1 + R)` (the gambler's-ruin result). So for a planned 3:1 trade the *no-skill* win rate is **25%**, and it is exactly the breakeven rate: with no edge, expectancy is zero before costs and negative after them.

**What 75% at a realised 3:1 would mean.**
- `E = 0.75 x 3 - 0.25 = +2.0R` per trade.
- Per-trade standard deviation: `sqrt(0.75 x (3-2)^2 + 0.25 x (-1-2)^2) = sqrt(3) = 1.73R`; per-trade Sharpe ratio about 1.15.
- At 0.3 trades per session and 252 sessions a year (about 76 trades), the annualised Sharpe ratio would be about `1.15 x sqrt(76) = 10`.
- Full Kelly stake would be `p - (1 - p)/R = 66.7%` of capital per trade.
- It means winning **three times as often** as the random-walk baseline.

## How to recognise it

Compute from a trade ledger after costs. Always report `p`, `R`, `E`, the number of trades and the interval from [[Win-Rate Confidence Intervals and Sample Size]].

## What it may indicate

Expectancy above zero **net of realistic costs, out of sample, after correction for multiple testing** is the only meaningful definition of an edge.

## When it fails

- **Realised R is below planned R.** Stops slip, targets are missed in the queue, trades are closed early at the end of the session. A planned 3:1 often realises less. See [[Take-Profit Targets and Reward-to-Risk Constraints]].
- **Win rate and R trade off.** Moving the target closer raises win rate and lowers R mechanically; nothing has improved.
- **Costs in R.** With a 2-point MES stop, a $4.50 round trip is 0.45R, which moves the breakeven win rate at 3:1 from 25% to `(1 + 0.45) / 4 = 36.3%`.

## Relevant timeframes and sessions

Any.

## Entry, stop and target implications

The identity gives a quick sanity test for any proposed rule: state `R`, look up `p*`, add costs, and ask what evidence there is that the rule wins more often than that.

## Risk implications

How far is +2R per trade from what has been documented?

- The best-known academic intraday effect, first half-hour return predicting last half-hour return in SPY, has a predictive R-squared of about **1.6%** (see [[Intraday Momentum]]). That is a real but small tilt in the odds.
- A published (not peer-reviewed) intraday momentum strategy claims an annualised Sharpe ratio of 1.33 net of costs; a third-party re-implementation obtained under 0.5.
- Studies of retail day traders find that the large majority lose money (see [[Day Trader Profitability Studies]]).

No source read in this session documents anything close to a 75% win rate at a realised 3:1 payoff. Such a result in the simulator should first be treated as a symptom of a bug, look-ahead or overfitting, and investigated as such.

## Evidence and sources

The identities are derived above. Mathematical results derived in this note; no external source was read for them in this session, so they are graded under the vault's sourcing rule rather than by how certain the arithmetic is. The empirical comparison points are sourced in the linked notes.

## Experimental results

No project experiments yet.

## Open questions

- What realised (not planned) R does the simulator produce once conservative fills are applied?
- What is the highest win rate at a realised 3:1 that survives [[Deflated Sharpe Ratio]] on untouched data?
