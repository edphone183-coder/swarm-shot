# Pre-registration — Cycle 031: how much should the main rule be trusted?

Written 2026-12-19, before computing anything below. No rule changes; this measures trust.

1. **Deflated Sharpe ratio** (Bailey & López de Prado, 2014) of the main rule (RSI(2), 1.5x stop, one contract on
   each of MES, MNQ, MYM, M2K; `paper/meta_training.csv`, 725 real-futures trades 2003–2026), on monthly sums of R
   (months without trades count as 0). Reported for N = 1, 10, 100, 1,000 and 13,000 strategies tried (the project
   has tested roughly 13,000 rules and versions in total). Variance of the trials' Sharpe ratios: the null value
   1/(T−1). Trusted at a given N if the deflated Sharpe probability ≥ 0.95.
2. **Month-block bootstrap** (10,000 resamples of whole months, seed 2026) of the mean monthly R: one-sided p of
   mean > 0. These are the same 23 years resampled, not new evidence.
3. **Holm correction** of the registered primary p-values since cycle 020: cycle 020 walk-forward QQQ 0.23 and SPY
   0.18; cycle 022 RSI(2) 0.19 and C_calm 0.37; cycle 024 A 0.023 and B 0.158; cycle 027 logistic 0.98.
4. Per year: sum of R and share of positive years; the same with the best year removed.
