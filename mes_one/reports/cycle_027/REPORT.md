# Cycle 027 — A learning layer that skips RSI(2) trades likely to lose

Registered before running: `research/PREREGISTRATION_cycle_027.md` (commit `78afd24`); script committed before the
run. Raw numbers: `results.json`; console: `run.log`.

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. RSI(2) with the 1.5x stop on MES, MNQ, MYM, M2K
(real futures, one contract, $7). The model is refitted each year from 2010 on earlier trades only and predicts the
next year's trades. 572 trades tested (2010–2026). Features: RSI(2), distance above the 200-day average, volatility
regime, 5-day return, distance above the 20-day low, VIX and VIX stretch.

## Verdict (registered model: logistic regression): NO HELP

| Set | Trades | Win % | Sum of R | Mean R | Max drawdown (R) | Net |
|---|---:|---:|---:|---:|---:|---:|
| All trades | 572 | 60.8 | +45.7 | +0.080 | 20.5 | +$16,870 |
| Kept by logistic | 465 | 59.6 | +18.6 | +0.040 | 27.7 | +$4,960 |
| Skipped by logistic | 107 | 66.4 | +27.1 | +0.253 | | +$11,910 |

The logistic model skipped the **best** trades (one-sided p that kept trades are better: 0.98). It would have cut
profit by more than half and made the drawdown worse.

## Secondary model (gradient boosting) — no verdict, a lead

| Set | Trades | Win % | Sum of R | Mean R | Max drawdown (R) | Net |
|---|---:|---:|---:|---:|---:|---:|
| Kept by gradient boosting | 348 | 64.4 | **+47.9** | **+0.138** | **9.2** | +$17,332 |
| Skipped by gradient boosting | 224 | 55.4 | −2.2 | −0.010 | | −$463 |

Gradient boosting kept 61% of the trades, kept all of the profit, raised profit per trade by about 70%, and cut the
worst drawdown from 20.5R to 9.2R (p = 0.024 that kept trades are better). Per market: it helped on MES (skipped
−7.3R) and M2K (skipped −3.3R); on MNQ (skipped +4.6R) and MYM (skipped +3.8R) it threw away profitable trades.

Why this is only a lead: two models were tried and the registered one failed. The gradient-boosting result is the
better of two tries, so its p-value overstates the evidence. The fair test is new data: run it forward on paper.

## Consequences

Nothing changes automatically. Recommended next step: run the gradient-boosting layer as a paper shadow of the main
rule, so it is tested on days that have not happened yet.
