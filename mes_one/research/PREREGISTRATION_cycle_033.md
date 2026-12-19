# Pre-registration — Cycle 033: the position cap as a paper shadow

Written 2026-12-19, before any paper day is processed. Cycle 032 found that capping open positions at 2 across the
four markets halves the drawdown but costs about 40% of the profit; by its registered mark it was NO IMPROVEMENT and
it is not adopted. The owner left the choice to the researcher. It is added as a paper shadow `rsi2_pullback_cap2`
(the main rule; a new entry is skipped when 2 positions are open or decided across MES, MNQ, MYM, M2K; same-day
signals served MES, MNQ, MYM, M2K), run jointly day by day. If any of the four price feeds fails on a day, the cap
ledgers wait and catch up the next run. It is judged only by the existing monthly learning rule (cycle 010) on its
MNQ+MES ledgers; nothing else changes.
