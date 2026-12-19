# Cycle 039 — Second engine: the turn-of-the-month effect

Registered before any number was computed: `research/PREREGISTRATION_cycle_039.md`. Script
`mesone/pipeline/run_turn_of_month.py`; `results.json`; `trades.csv` (no raw prices). Buy at the open two trading days
before month end, stop 1.5x the usual range, sell at the close of the 3rd trading day; one contract; $7 a round trip.

## Verdict: WEAK (pre-registered: positive everywhere, but not significant)

| Market | Trades | Wins | Mean R | Net $ (one contract) | p |
|---|---:|---:|---:|---:|---:|
| MES | 314 | 53.2% | +0.040 | +$5,460 | 0.22 |
| MNQ | 314 | 52.9% | +0.038 | +$12,025 | 0.23 |
| MYM | 295 | 50.8% | +0.006 | +$2,448 | 0.46 |
| M2K (from 2017) | 112 | 52.7% | +0.064 | +$2,605 | 0.23 |
| **Pooled** | **1,035** | 52.4% | **+0.032** | **+$22,538** | **0.13** |

- Positive in all four markets and in both halves (2000–2012 +0.022R, 2013–2026 +0.039R): the effect is still there.
- But it is small (+0.03R a trade, a third of RSI(2)'s +0.09R) and a third of trades hit the stop: a 6-day hold with
  the main rule's tight stop gets shaken out often. Not significant (p 0.13 < 0.05 needed).
- Combined with RSI(2), 2004–2025: yearly correlation −0.19, but losing years 10 of 22 vs 9 for RSI(2) alone, so it
  does not smooth the year-to-year result in this form.

## Decision

Nothing is added to paper trading. The stop width is a possible reason for the weak result, but changing it after
seeing this would be fitting to the same 26 years; a wider-stop version could only be judged on data not yet seen
(paper trading from 2027).
