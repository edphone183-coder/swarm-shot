# Cycle 032 — Cap the number of positions open at once

Registered before running: `research/PREREGISTRATION_cycle_032.md`; script committed before the run. Raw numbers:
`results.json`; console: `run.log`. The joint run with no cap reproduces the four independent runs exactly.

Main rule (RSI(2), 1.5x stop, one contract per market), MES, MNQ, MYM, M2K, real futures 2003–2026, run jointly day
by day. Results in R (each trade counted by its risk).

## Verdict: NO IMPROVEMENT (by the registered mark), but a real trade-off

| 2003–2026 | Trades | Win % | Sum of R | Annual Sharpe | Max drawdown (R) | Worst month (R) | Worst year (R) |
|---|---:|---:|---:|---:|---:|---:|---:|
| No cap (current) | 725 | 62.8 | **+66.3** | **0.44** | 20.5 | −8.0 | −12.5 |
| At most 2 open | 572 | 61.2 | +39.2 | 0.34 | **10.5** | −5.5 | −6.5 |
| At most 1 open | 345 | 61.2 | +24.6 | 0.34 | **7.2** | −3.0 | −3.0 |

From 2017-07 (all four markets trading): no cap +33.7R (Sharpe 0.43, drawdown 20.5R); cap 2 +16.4R (0.28, 10.5R);
cap 1 +11.5R (0.32, 6.2R).

The cap halves the worst drawdown and the worst year, which is the "barely lose" the owner asked for, but it gives
up 40–60% of the profit and lowers the Sharpe ratio. So the mark (lower drawdown and no lower Sharpe) is not met.
Profit per unit of worst drawdown is slightly better with a cap (3.7 with cap 2, 3.4 with cap 1, against 3.2), so
it is a matter of preference: steadier but smaller. Dips that come together also tend to bounce together, and the
cap skips many of those.

For comparison, the cycle 027 learning layer (a lead, now on paper) cut the drawdown to 9.2R while keeping all of
the profit in its walk-forward. If it holds up on paper, it is the better way to "barely lose".

## Consequences

None automatic. The paper rule keeps no cap. A cap can be added at the owner's request (it is a fixed risk rule,
not a prediction).
