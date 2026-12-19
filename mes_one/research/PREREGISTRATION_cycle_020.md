# Pre-registration — Cycle 020: built to hold up on unseen data — robust rule ensemble and a walk-forward model

Written 2026-12-19, before either method has been run.

## Why

Cycles 015–019 picked the single best-looking rule from a search, and those rules fell apart on later years. Two
methods meant to generalise better are tested. Both use daily QQQ→MNQ (1999–2024) and SPY→MES (2000–2019), the cycle
015 indicators (35) and the cycle 016 patterns (28 on/off flags), and the cycle 015 trade (decide at the close, enter
next open, stop 1× usual range, target 3:1 after $7, max 20 days, one position at a time, long or short).

## A. Robust rule ensemble (`ensemble`)

- Candidates: every 1- and 2-condition rule from the cycle 015 grammar (indicator in one of 7 quintile bands), both
  sides, quintile edges from each market's search years (its first 60% of days).
- **Robust** = on BOTH markets, the rule has at least 40 search-year trades, and in EACH third of the search years
  it has at least 8 trades and makes money (6 cells, all positive).
- Trade on day i on side s if at least 2 robust rules of side s fire and none of the other side.
- Evaluated on the remaining 40% of each market's days (QQQ 2014-05 to 2024-01, SPY 2011-12 to 2019-11).

## B. Walk-forward model (`walkforward_gbm`)

- Examples: every day of both markets, one model per side; label = the 3:1 trade entered at that day's next open
  made money; features = the 35 indicators + 28 pattern flags. An example is usable only if its trade finished before
  the training date.
- Model: scikit-learn HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
  l2_regularization=1.0, min_samples_leaf=50, random_state=2026), refitted on 1 January of every year from 2008 on
  both markets' usable examples.
- Trade on day i on the side with the higher predicted chance, if that chance is at least 0.33.
- Evaluated on 2008-01-01 to the end of each market (every prediction is out of sample).

## Pass marks (each method, each market)

1. Net > $0 at $7.
2. One-sided t-test of mean per-trade result (in units of risk) > 0 with p < 0.025 (two markets).
Both on both markets → "PASSED". Also reported against C_calm (the main paper rule) over the same years: sum of R and
worst drawdown in R; "BEATS THE MAIN RULE" only if the method's sum of R per R of worst drawdown is higher on both.

## Disclosure

All these years were used by earlier cycles; for A the evaluation years were the check years of cycle 015's loop
(though no rule was picked from them). B is out of sample by construction (each year predicted by a model fitted only
on earlier finished trades).
