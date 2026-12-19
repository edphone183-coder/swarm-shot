# Pre-registration — Cycle 029: one month of trading with $1,000 at 20+ trades a day

Written 2026-12-19, before running. The owner asked for analytics on a month of trading with $1,000 and at least 20
trades a day.

## Rule

The version chosen in cycle 028 if it WORKS; otherwise the cycle 026 1-minute RSI(2) rule (the only rule in the
project that trades about 20 times a day). One MNQ contract per trade (the smallest Nasdaq contract; no fractions).

## Method (real history, not resampled)

For every calendar month from 2021-01 to 2025-12 (the most recent NQ 1-minute data), start a fresh $1,000 account
on the month's first session and trade every signal in order. Costs: $2.88 (realistic) and $7 (official) per round
trip. Margin: a broker day-trading margin of $100 per micro contract is assumed (a placeholder; brokers differ;
unverified). The account stops trading for the rest of the month once equity is below $100 ("blown").

## Reported

Per cost level: number of months, trades per day, win rate, ending balance (median, best, worst, 10th and 90th
percentiles), share of months that end above $1,000, share of months blown, average daily result, worst day.
Also the daily RSI(2) main rule with $1,000: whether it can take any trade (margin and risk per contract).
