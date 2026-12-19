# Pre-registration — Cycle 034: the standing "120,000 trades from $1,000" projection

Written 2026-12-19, before running. The owner wants every update to say what 120,000 trades would do to $1,000.
This is a projection by resampling real trades, NOT new market evidence, and it is only as good as the edge
behind it (cycle 031: about 35–70% chance the main rule's edge is real).

## Scenarios (2,000 paths each, 120,000 trades a path, blocks of 5 consecutive real trades, seed 2026)

A. **Main rule, $1,000, 2% risk limit, whole contracts** (the project's risk rules): contracts = floor(2% of equity /
   today's risk of one contract), capped by margin (50% of equity at $2,500 per contract, placeholder). Zero ->
   the trade is skipped.
B. **Main rule, $1,000, always one contract, no risk limit, margin ignored** (what a reckless account would do).
C. **Main rule, enough capital, one contract a trade, no compounding** (what the edge itself adds up to).
D. **20-a-day rule (cycle 026, 1-minute RSI(2) on NQ), $1,000, one MNQ contract, $2.88 per round trip.**

Trades: A–C from `paper/meta_training.csv` (725 real-futures trades of the main rule, 2003–2026); each trade's R times
today's risk of one contract of its market (median risk of that market's trades decided in the last two years).
D from the 55,081 real one-minute trades of cycle 026. An account is "out" once equity is below $100 (A, B, D).

## Reported

Per scenario: trades actually taken, share of paths out (and median trade count when out), ending balance
percentiles (5, 25, 50, 75, 95) after 120,000 trades, probability of ending above $1,000, average profit per trade,
and the calendar time 120,000 trades take at the rule's real pace (main rule: trades per year since 2017-07; 20-a-day
rule: trades per session day).
