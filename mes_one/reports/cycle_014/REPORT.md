# Cycle 014 — can the bot read charts? Chart patterns and chart look-alikes at 3:1

**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.** Simulated only. Registered before running:
`research/PREREGISTRATION_cycle_014.md` (commit `35c6b36`). Runner: `mesone/pipeline/run_charts.py`; full numbers in
`results.json`. Daily QQQ→MNQ (2000–2024) and SPY→MES (2000–2019), one contract, 3:1 after $7, long and short.

| Market | Rule | Trades | Win % (95% range) | Net at $7 | Worst drop | Net per $ of drop | Net at real cost |
|---|---|---|---|---|---|---|---|
| QQQ | C_calm 3:1 (main rule, for reference) | 427 | 26.9 (22.9–31.3) | +$13,220 | $3,012 | 4.39 | — |
| QQQ | chart_patterns | 217 | 25.3 (20.0–31.5) | **−$1,732** | $3,001 | −0.58 | −$838 |
| QQQ | chart_lookalike | 212 | 29.2 (23.5–35.7) | **−$757** | $3,886 | −0.19 | +$116 |
| SPY | C_calm 3:1 (main rule, for reference) | 304 | 26.3 (21.7–31.5) | +$2,857 | $2,696 | 1.06 | — |
| SPY | chart_patterns | 241 | 29.0 (23.7–35.1) | +$3,178 | $1,617 | 1.97 | +$3,810 |
| SPY | chart_lookalike | 133 | 27.8 (20.9–36.0) | +$614 | $2,558 | 0.24 | +$962 |

## Verdict

- **chart_patterns: FAILED** — lost money on QQQ (−$1,732), so mark 1 fails; on QQQ its net per drawdown is far below
  the main rule's. It did well on SPY (+$3,178, better than C_calm per drawdown), which is not enough under the
  registered marks.
- **chart_lookalike: FAILED** — lost on QQQ (−$757); weak on SPY (+$614).

The 95% ranges of every win rate overlap the ~25% that a 3:1 trade needs just to break even. Neither way of "reading
the chart" showed a reliable edge.

## By pattern (exploratory, after seeing results — NOT evidence)

| Pattern | QQQ trades / net | SPY trades / net |
|---|---|---|
| inverse head-and-shoulders (buy) | 27 / +$5,829 | 38 / +$1,231 |
| double bottom (buy) | 75 / −$3,905 | 84 / +$906 |
| double top (sell) | 87 / −$2,539 | 85 / +$1,655 |
| head-and-shoulders (sell) | 28 / −$1,118 | 34 / −$613 |

Inverse head-and-shoulders was positive on both markets, but it was picked out of 8 results after seeing them, from
65 trades. It is recorded as a lead only; it would need its own registration and data neither market here has seen.

## Champion

Unchanged: NO-TRADE remains the champion; the paper-traded main version stays C_calm 3:1. Nothing added to paper
trading from this cycle.
