# Pre-registration — Cycle 019: the research loop hunting for a high win rate (win-often shape)

Written 2026-12-19, before this run. The owner asked for "a legit 80% win rate" and then said "whatever ... make it
better". The main paper rule stays 3:1 (the owner's chosen shape); this is research beside it.

## What changes from cycle 015 (everything else is identical: charts, indicators, splits, loop, seed, Bonferroni)

- **Shape `win_often`:** stop as cycle 015 (1× usual bar range beyond the decision close, at least 6 NQ points
  intraday); target = one third of the stop distance in points from the fill (rounded up to the tick), as cycle 008's
  win-often shape. The $7 cost is paid on every trade, so a win nets much less than a third of a loss.
- **Win-rate requirement:** a rule is fit on the search years only if, in addition to cycle 015's conditions, it wins
  at least 75% of its trades there. To survive the check years and to pass the exam it must also win at least 75% of
  its trades there, besides net > $0 and the same t-test bars (p < 0.05/50 at the check, p < 0.05/survivors at the exam).
- Output: `reports/cycle_019/`.
