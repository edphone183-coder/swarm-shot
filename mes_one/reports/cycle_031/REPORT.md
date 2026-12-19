# Cycle 031 — How much should the main rule be trusted?

Registered before computing: `research/PREREGISTRATION_cycle_031.md`; script `mesone/pipeline/run_trust.py`
committed before the run. Raw numbers: `results.json`.

Main rule: RSI(2), 1.5x stop, one contract each on MES, MNQ, MYM, M2K, real futures 2003–2026: 725 trades, 284 months,
+66.3R in total (+0.23R a month), positive in 62.5% of years (15 of 24), +49.3R without its best year (2026).

## 1. Deflated Sharpe ratio (adjusts for how many strategies were tried)

Sharpe ratio of monthly R: 0.13 a month, **0.44 a year** (skew −0.74, fat tails: kurtosis 7.4).

| Strategies assumed tried (N) | Sharpe needed just from luck (monthly) | Probability the edge is real | Trusted (≥ 0.95)? |
|---:|---:|---:|---|
| 1 | 0.000 | **0.98** | yes |
| 10 | 0.094 | 0.70 | no |
| 100 | 0.150 | 0.35 | no |
| 1,000 | 0.194 | 0.14 | no |
| 13,000 (everything this project ever tested) | 0.233 | 0.04 | no |

Which N is fair? RSI(2) was not found by searching 13,000 rules: it is a published rule (2008) chosen in advance in
cycle 013. But this project did try about ten main daily rules and five stop sizes before settling on this version,
so a fair N is roughly 10–100. **On that basis the chance the edge is real is roughly 35–70%: a coin flip to
likely, not proven.**

## 2. Month-block bootstrap

10,000 resamples of whole months: p = 0.018 that the mean month is ≤ 0R. This ignores the search (it is the N = 1
view) and resamples the same 23 years; it is not new evidence.

## 3. Registered tests since cycle 020, Holm-corrected

| Test | p | Holm-adjusted p |
|---|---:|---:|
| Cycle 024 A: RSI(2) on new markets | 0.023 | 0.160 |
| Cycle 024 B: news filter | 0.158 | 0.948 |
| Cycle 020 walk-forward SPY | 0.18 | 0.948 |
| Cycle 022 RSI(2) on real futures | 0.19 | 0.948 |
| Cycle 020 walk-forward QQQ | 0.23 | 0.948 |
| Cycle 022 C_calm | 0.37 | 0.948 |
| Cycle 027 logistic layer | 0.98 | 0.983 |

**No registered result is significant after correcting for the number of tests.** The best (RSI(2) on Dow and
Russell) goes from 0.023 to 0.16.

## 4. Years

Losing years: 2005, 2007, 2008, 2014, 2016, 2018 (−12.5R, the worst), 2020, 2022, 2023. Best: 2026 (+17.0R), 2021
(+14.8R), 2017 (+10.8R).

## Plain answer

The main rule has the most consistent evidence of anything this project tested: it made money on four markets and
across 23 years, and on markets it was never shaped on. But it is a small edge (Sharpe about 0.44) with fat-tailed
losing years. After allowing for how much was tried, the honest chance that it is a real edge is about 35–70%.
Forward paper trading is the only way to raise that number.
