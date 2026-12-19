# Pre-registration — Cycle 022: both paper rules on real futures, the largest unseen test available

Written 2026-12-19, before any data for this cycle was downloaded or looked at. No rule is changed or tuned.

## Why

Every long-history result so far used ETF proxies (QQQ→MNQ to 2024-01-10, SPY→MES to 2019-11-14). Cycle 021 ran the
main rule on 17 months of real futures and it lost. A longer real-futures history exists in the same free Yahoo
chart endpoint the paper trader already uses (`range=max` instead of `range=2y`). The years after the proxies end
were never used to choose either rule's settings, which makes them the largest unseen test this project can run.
The owner asked for a bot "like the ChatGPT bot" (supplied: about 58% wins, about $15.53 per trade after $7, MES).
The RSI(2) pullback rule (cycle 013) is this project's closest match in style, so both paper rules are tested.

## Rules (frozen, unchanged)

- `C_calm`: 3:1 after $7, the main paper rule (`mesone/paper/engine.py`).
- `rsi2_pullback`: cycle 013, published parameters (Connors & Alvarez 2008) plus a 2x-range stop
  (`mesone/paper/pullback_engine.py`). Not 3:1.

Both run through their paper engines, day by day, with contract-roll handling on (nothing held into a roll week),
one contract, $7 per round trip, fills as in paper trading. The 17R circuit breaker is switched off for this
measurement so the whole period is measured; the date it would first have paused each ledger is reported.

## Data

Yahoo Finance `ES=F` and `NQ=F` daily, `range=max`, fetched once, third-party and unverified, kept out of git
(`data/raw/yahoo_futures_daily/`), SHA-256 recorded. Bars failing the OHLC consistency check are dropped and counted.
Continuous front-month prices are not back-adjusted; roll gaps remain in the indicators (disclosed limitation).

## Windows

- **Primary (unseen):** entries decided from **2019-11-15** to the last complete bar on ES (MES economics, $5/pt)
  and from **2024-01-11** on NQ (MNQ economics, $2/pt).
- Sub-window 2025-07-18 onward reported separately (C_calm's part of it was already reported in cycle 021).
- Secondary (mostly seen through the proxies): everything from 2001 on, to compare real futures with the proxies.

Disclosed overlaps: ES 2024-02-13 to 2024-07-19 was used once by the swing entries in cycle 008; NQ 2015–2026 was
used by `swing_long` (C_calm's parent, without the calm filter) in cycle 006; C_calm's filter was chosen on QQQ
2015–2024. RSI(2) settings are the published ones.

## What is reported

Per rule, market and window: trades, wins, win rate, average win and loss, profit factor, net, net per trade, sum of
R, maximum drawdown, worst trade, exits by reason, net by year, one-sided t-test p of mean net per trade > 0, and the
breaker date. Also both rules together (one contract each) and today's median risk per contract for RSI(2).

## Marks (decided now)

A rule **HOLDS UP** on the primary window if its net after $7 is above $0 on both markets; for RSI(2), its win rate
must also be at least 55% on both. It shows **EVIDENCE OF AN EDGE** only if, in addition, the pooled one-sided
p-value is below 0.05. Otherwise **FAILS**. Nothing changes automatically: the paper rules stay as they are, and
any change of the main rule is the owner's decision.
