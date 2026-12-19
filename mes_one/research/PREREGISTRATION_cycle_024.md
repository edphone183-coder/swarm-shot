# Pre-registration — Cycle 024: new markets and a news filter for the RSI(2) main rule

Written 2026-12-19, before any data for the new markets was fetched and before the news split was computed.
The RSI(2) pullback rule is frozen exactly as it paper trades (2x-range stop, one contract, $7 per round trip,
paper engine, breaker off for the measurement).

## A. Markets the project has never used

Yahoo Finance daily, fetched once (third-party, unverified, not committed, SHA-256 recorded), from 2000 or the
first available day:

| Market | Yahoo | Micro contract | $ per point | Tick | Roll handling |
|---|---|---|---|---|---|
| Dow | YM=F | MYM | 0.50 | 1.0 | quarterly equity roll weeks (as ES/NQ) |
| Russell 2000 | RTY=F | M2K | 5.00 | 0.10 | quarterly equity roll weeks |
| Gold (exploratory) | GC=F | MGC | 10.00 | 0.10 | not modelled (use_rolls off) |
| Crude oil (exploratory) | CL=F | MCL | 100.00 | 0.01 | not modelled (use_rolls off) |

Gold and oil roll on other schedules that the engine does not model; Yahoo's contract switches put price jumps
into those series, so they are exploratory only and get no verdict. None of these markets was used anywhere in
the project before, so every trade on them is unseen for the rule.

**Mark A:** the rule GENERALISES if, on both MYM and M2K, net after $7 > $0 and the win rate ≥ 55%. It shows
EVIDENCE OF AN EDGE only if, in addition, the pooled one-sided t-test of net per trade > 0 (MYM + M2K) has p < 0.05.
Otherwise DOES NOT GENERALISE.

## B. News filter: skip dips made by major news

Hypothesis (published idea: price moves on news tend to continue, moves without news tend to reverse; e.g. Chan
2003, J. Financial Economics): an RSI(2) dip whose decision day was a major US release day is less likely to bounce.

- Major release day: the decision day (the dip's close) is an FOMC statement day (scheduled list as in
  `mesone/ingestion/econ_news.py`), or has "CPI m/m", "Core CPI m/m" or "Non-Farm Employment Change" in the
  calendar snapshot (2007-01-01 to 2025-04-07; third-party, unverified).
- Data: ES (MES) and NQ (MNQ) real futures, RSI(2) trades decided 2007-01-01 to 2025-04-04. These years are seen
  for the rule; the split by news is new.

**Mark B:** the filter HELPS if, on both MES and MNQ, the news-dip trades have a lower net per trade than the other
trades and a negative total, and the pooled one-sided Welch t-test (news-dip trades worse) has p < 0.05. Otherwise
NO HELP (and if news dips do better, that is reported).

## Consequences

Nothing changes automatically. A news filter could only be used on paper after a live, verified calendar source
for 2027 is available and the owner agrees; adding new markets to paper trading is also the owner's decision.
