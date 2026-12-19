# Cycle 040 — Deep search, proven on 38 years of history nobody had used

Registered before any rule was run on the new data: `research/PREREGISTRATION_cycle_040.md`. Code:
`mesone/pipeline/rule_lab.py` (reproduces the paper engine trade for trade on all four futures 2000–2026 and in
tests), `mesone/pipeline/run_deep_search.py`. Raw numbers `results.json`; logs `run.log`, `run_first_verdict_bug.log`.
Data: Yahoo cash-index daily (S&P 500 from 1962, Nasdaq-100 1985, Russell 2000 1987, Dow 1992) and the cached index
futures 2000–2026. Cash fills at the close with a 10% stop slippage and 0.03% cost (old opens are copies).

## 1. The main rule on history it has never seen — an important weakness

| Period | Data | Trades | Wins | Mean R | p (mean R > 0) |
|---|---|---:|---:|---:|---:|
| 1962–1987 | S&P 500 cash | 247 | 59.5% | **−0.084** | 0.96 |
| 1988–1999 | S&P, Nasdaq-100, Russell, Dow cash | 583 | 56.3% | +0.027 | 0.26 |
| 2000–2026 | four index micros (as on paper) | 725 | 62.8% | **+0.091** | 0.0015 |

Buying sharp dips lost money for 26 years before 1988, was flat-ish in the 1990s and has worked since 2000. Its edge
depends on how markets behave now (short-term dips bouncing back), and that behaviour has changed before.

## 2. Upgrade search: NO UPGRADE

Chosen on 1962–1987 by t-statistic: entry RSI(2) < 5, exit RSI(2) > 70, stop 3.0x, 100-day trend → **V2**.

| | Unseen 1988–1999: trades / wins / total R / t | Futures 2000–2026: trades / wins / total R / t / worst drawdown |
|---|---|---|
| Base (today's rule) | 583 / 56.3% / +15.9 / 0.64 | 725 / 62.8% / **+66.3** / **2.97** / 20.5R |
| V2 | 180 / 74.4% / +15.6 / 1.77 | 228 / **78.1%** / +22.6 / 2.81 / **10.0R** |

V2 wins 78% of trades with half the drawdown, but trades a third as often and makes a third of the profit: it fails
the mark (needs more total R and a higher t on both checks). Not adopted. Single changes (`results.json`,
descriptive, chosen after looking — leads only): the RSI(2) > 70 exit (+82.1R on futures, +38.4R on 1988–1999) and
Connors' cumulative RSI entry (+68.9R / +47.7R) beat the base on both checks by themselves.

## 3. Turn-of-month engine: TOM CONFIRMED → paper shadow

Stop chosen on 1962–1987: 3.0x (t 2.75 vs 2.03 for 1.5x).

| Check | Trades | Wins | Mean R | Total R | t | p |
|---|---:|---:|---:|---:|---:|---:|
| Unseen cash 1988–1999 | 528 | 67.8% | +0.268 | +141.6 | 8.3 | < 0.0001 |
| Futures 2000–2026 | 1,035 | 58.5% | **+0.040** | +41.5 | 2.52 | 0.006 |

All four futures markets positive (MES +0.043, MNQ +0.047, MYM +0.034, M2K +0.028). The cash result is far larger
than the futures one; stale prices in cash indexes (Russell especially, +0.55R) probably exaggerate it there, so the
futures figure (+0.04R) is the one to plan with. Descriptive, after looking: 2018–2026 at one contract each it made
about $3,900 a year on the four micros (48 trades a year) beside RSI(2)'s $1,600 (38 a year); together, losing years
2004–2025 fall from 9 (RSI(2) alone) to 7 of 22; yearly correlation between the two engines −0.02.

## Changes made

- New paper shadow: `tom_3x` on MES, MNQ, MYM, M2K (`mesone/paper/tom_engine.py`, exchange calendar
  `mesone/paper/calendar.py`, both tested; the calendar version matches the backtest on 99% of 2010–2026 trades —
  the rest are holiday sessions in Yahoo's data). Shown in STATUS; not part of the learning rule; no risk limit changed.
- Long-history fetch option (`since1950`, research only) in `mesone/paper/fetch.py`.
- Bug found and fixed before reporting: the first run printed "TOM NOT CONFIRMED" because a p-value of 0.0 was read
  as missing (`run_first_verdict_bug.log`); only that check changed.
