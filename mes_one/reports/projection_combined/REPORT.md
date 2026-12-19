RESAMPLED REAL TRADES — NOT NEW MARKET EVIDENCE

# Combined book: main rule + turn-of-month, 1 / 5 / 10 years

Script `mesone/pipeline/run_projection_combined.py`, raw numbers `results.json`, log `run.log`. Descriptive only:
it changes no rule, no paper setting and no risk limit.

## Read this first

- **The turn-of-month engine is a paper shadow, not the main rule.** It was confirmed in cycle 040 and runs in
  paper as a shadow only; the main rule is still the RSI(2) pullback.
- **The 2000–2026 futures years were used to choose and confirm both engines** (the turn-of-month stop was picked
  on 1962–1987 cash data, but its confirmation and the main rule's whole history use these same futures years).
  Resampling them again is not a fresh test: expect less in the future than shown here.
- **Concurrent positions across markets are allowed**: each engine holds at most one position per market, both
  engines can be in the same market at once, and each position is sized on its own from the balance at its entry
  (open risk on other positions is not subtracted). Balance and drops are on closed trades only.
- Sizing is cycle 035's, unchanged: contracts = min(floor(2% × balance / risk), floor((balance − 0.5 × start) /
  (2 × risk))); zero contracts = the trade is skipped. Wiped out = balance below $100.
- Method: 2,000 paths, seed 2041, block bootstrap by calendar month over 275 real months
  (2004-01 to 2026-11); every trade that exited in a drawn month comes with it, in exit-date
  order. The same month sequence is used for every book and start. M2K data starts in 2017, so most drawn months
  hold only MES, MNQ and MYM trades.

## Today's risk per contract (median planned risk, trades decided in the last two years)

| Engine | MES | MNQ | MYM | M2K | Smallest balance that can take one contract at 2% |
|---|---:|---:|---:|---:|---:|
| main rule (RSI(2)) | $571 | $1,154 | $418 | $375 | $18,762 |
| turn-of-month 3x | $1,198 | $2,606 | $864 | $603 | $30,150 |

## Trades a year (real trades in the pool months, 2004-01 to 2026-11)

| Book | Trades a year | Mean R | Wins | $ a year at one contract each, today's size | Most positions open at once |
|---|---:|---:|---:|---:|---:|
| main_rule | 30.8 | +0.080 | 61.8% | $1,563 | 4 |
| turn_of_month | 40.8 | +0.038 | 58.9% | $2,510 | 4 |
| both | 71.7 | +0.056 | 60.1% | $4,073 | 8 |

## Results

| Book | Start | Ever trades (10 yrs) | Trades taken a year (median) | Wiped out (10 yrs) | % down after 1 yr | % down after 5 yrs | % down after 10 yrs | Median profit a year (5 yrs) | Median worst drop (5 yrs) | 5th / 50th / 95th pct after 5 yrs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| main_rule | $10,000 | 0.0% | 0.0 | 0.0% | 0.0% | 0.0% | 0.0% | $0 | 0.0% | $10,000 / $10,000 / $10,000 |
| main_rule | $25,000 | 100.0% | 12.6 | 0.0% | 32.8% | 21.3% | 12.7% | $399 | 8.4% | $22,739 / $26,997 / $33,688 |
| main_rule | $50,000 | 100.0% | 22.4 | 0.0% | 32.6% | 19.6% | 13.0% | $1,043 | 12.9% | $43,499 / $55,214 / $78,945 |
| main_rule | $100,000 | 100.0% | 30.8 | 0.0% | 34.4% | 23.2% | 14.4% | $3,276 | 17.8% | $80,218 / $116,380 / $174,831 |
| turn_of_month | $10,000 | 0.0% | 0.0 | 0.0% | 0.0% | 0.0% | 0.0% | $0 | 0.0% | $10,000 / $10,000 / $10,000 |
| turn_of_month | $25,000 | 0.0% | 0.0 | 0.0% | 0.0% | 0.0% | 0.0% | $0 | 0.0% | $25,000 / $25,000 / $25,000 |
| turn_of_month | $50,000 | 100.0% | 16.8 | 0.0% | 40.9% | 33.1% | 25.9% | $366 | 7.0% | $44,654 / $51,832 / $58,677 |
| turn_of_month | $100,000 | 100.0% | 29.0 | 0.0% | 39.6% | 31.9% | 24.2% | $1,332 | 11.1% | $83,408 / $106,660 / $130,199 |
| both | $10,000 | 0.0% | 0.0 | 0.0% | 0.0% | 0.0% | 0.0% | $0 | 0.0% | $10,000 / $10,000 / $10,000 |
| both | $25,000 | 100.0% | 12.6 | 0.0% | 32.8% | 21.3% | 12.8% | $399 | 8.5% | $22,739 / $26,994 / $33,920 |
| both | $50,000 | 100.0% | 40.6 | 0.0% | 31.4% | 20.9% | 13.7% | $1,249 | 16.2% | $41,497 / $56,247 / $88,659 |
| both | $100,000 | 100.0% | 62.0 | 0.0% | 33.0% | 23.2% | 13.2% | $4,430 | 22.8% | $78,032 / $122,150 / $214,206 |

Every horizon (1, 5 and 10 years, with 5th/50th/95th percentiles, 95th-percentile worst drop and trades by
market) is in `results.json`.

## Notes (computed from the results)

- The main rule needs at least $18,762 before 2% of the balance covers its cheapest contract; below that every trade is skipped. MNQ needs $57,700.
- The turn-of-month needs at least $30,150 before 2% of the balance covers its cheapest contract; below that every trade is skipped. MNQ needs $130,288.
- Never takes a single trade in 10 years (all paths): main_rule at $10,000; turn_of_month at $10,000; turn_of_month at $25,000; both at $10,000.
- MNQ trades taken by any $10,000 book over 10 years, all paths: 0.
- $50,000 after 5 years, median profit a year: main rule $1,043, turn-of-month $366, both $1,249; % down: 19.6% / 33.1% / 20.9%; median worst drop: 12.9% / 7.0% / 16.2%.
- $100,000 after 5 years, median profit a year: main rule $3,276, turn-of-month $1,332, both $4,430; % down: 23.2% / 31.9% / 23.2%; median worst drop: 17.8% / 11.1% / 22.8%.
- Adding the turn-of-month book does not split the risk budget: each engine takes its own 2% per position from the same balance (up to 8 positions open at once in the real data), so the combined book earns more and also drops further; it is not a lower-risk version of the main rule.
- 0% wiped out holds partly by construction: the floor guard keeps half the start unless one loss exceeds 2x its planned risk, and the worst real trade in the pool was -1.00R. A gap through the stop, a halted market or the edge not being real can still lose money.
