# Cycle 041 — Eight foreign stock indexes nobody had used

Registered before fetching: `research/PREREGISTRATION_cycle_041.md`. Script `mesone/pipeline/run_international.py`,
raw numbers `results.json`, log `run.log`. Yahoo daily cash indexes (third-party, unverified, SHA-256 in results),
decisions 2000-01-01 to 2026-12-18, cash fill model of cycle 040 (fill at the close, stop exits 10% worse, 0.03% cost).
Data used from: FTSE 1984, DAX 1994, CAC 1990, Euro Stoxx 50 2007, Nikkei 1989, Hang Seng 1990, ASX 200 2001,
TSX 2007 (first years with real highs and lows, by the registered rule).

## Verdicts

- **MAIN RULE GENERALISES ABROAD** — 1,815 trades, 59.2% wins, +0.084R a trade, p 0.0002, positive in **8 of 8**
  markets. (Before 2000, where data exist: +0.011R, p 0.41 — flat, as in the US; the edge is a post-2000 effect.)
- **Exit RSI(2) > 70 (X1): CONFIRMED** — +174.2R vs +152.1R, t 3.63 vs 3.50, better in 5 of 8 markets. Wins less often
  (55.4% vs 59.2%) but holds winners longer. → paper shadow `rsi2_v3`.
- Cumulative RSI entry (E3): NOT CONFIRMED (+149.9R, better in 3 of 8). E3 + X1: NOT CONFIRMED (+152.4R, 3 of 8).
- **TOM GENERALISES** — 2,400 trades, 55.6% wins, +0.057R a trade, p < 0.0001, positive in **8 of 8** markets.

| Market | Main rule: trades / mean R / total R | Exit RSI>70: total R | Turn of month: trades / mean R |
|---|---|---:|---|
| FTSE 100 | 222 / +0.093 / +20.7 | +17.9 | 323 / +0.067 |
| DAX | 261 / +0.046 / +12.0 | +15.5 | 323 / +0.068 |
| CAC 40 | 237 / +0.037 / +8.8 | +23.6 | 323 / +0.061 |
| Euro Stoxx 50 | 158 / +0.092 / +14.5 | +18.2 | 235 / +0.015 |
| Nikkei 225 | 241 / +0.137 / +33.0 | +24.4 | 323 / +0.064 |
| Hang Seng | 245 / +0.100 / +24.5 | +37.5 | 323 / +0.119 |
| ASX 200 | 253 / +0.058 / +14.6 | +11.3 | 311 / +0.027 |
| S&P/TSX | 198 / +0.121 / +24.0 | +25.9 | 239 / +0.010 |
| **Pooled** | **1,815 / +0.084 / +152.1** | **+174.2** | **2,400 / +0.057** |

These markets overlap in time and move together in crises, so the eight are not eight independent proofs; but none of
them was used to build either engine, and every one is positive.

## Changes made

- `mesone/paper/pullback_engine.py`: optional exit `exit_rule="rsi>70"` (default unchanged); tested to match the rule
  lab trade for trade on all four futures 2000–2026 and on synthetic data.
- `rsi2_v3` paper shadow on MES, MNQ, MYM, M2K, shown in STATUS. On MNQ/MES it is part of the monthly learning rule's
  comparison (as every RSI(2) version is), so it can become main only on paper evidence or by the owner's choice.
