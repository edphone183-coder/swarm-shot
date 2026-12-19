# Pre-registration — Cycle 030: forward paper test of the learning layer

Written 2026-12-19, before any paper day is processed (first decision close 2026-12-21).

## What is added

A paper shadow `rsi2_pullback_meta` on MES, MNQ, MYM and M2K: the main rule (RSI(2), 1.5x stop, one contract, $7)
plus the cycle 027 gradient-boosting layer (HistGradientBoosting, max_depth 3, 100 iterations, seed 2026; the seven
features of cycle 027, VIX from Yahoo `^VIX`). At each entry signal the layer predicts the chance of a win and skips
the signal if it is below the training trades' break-even win rate (average loss / (average win + average loss), in R).

Training data: `paper/meta_training.csv`, the 1.5x-stop trades of the four markets with their decision-time features
(derived from the cached Yahoo histories; no raw prices are stored). The model is fitted on trades that exited
before 1 January of the current year. From 2028 on, the closed paper trades of the main RSI(2) ledgers whose signals
the shadow logged with features are added (learning from its own paper experience). The model never changes a stop,
the contract count or any risk limit; it can only skip an entry.

## How it is judged

1. Monthly, by the existing learning rule (`research/PREREGISTRATION_cycle_010.md`, MNQ+MES pooled): it becomes main
   only with at least 50 closed paper trades, more net, at least the same win rate and no larger drawdown than main.
2. Reported in the status page next to the main rule on all four markets.

Expected pace: the layer skips about 40% of signals, so 50 closed trades on MNQ+MES will take roughly two to three
years. This is the honest price of an unseen test.
