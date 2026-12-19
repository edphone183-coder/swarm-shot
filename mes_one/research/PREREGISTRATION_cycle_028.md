# Pre-registration — Cycle 028: can a high-frequency RSI(2) version beat its costs?

Written 2026-12-19, before running. Cycle 026: the RSI(2) rule on NQ 1-minute bars trades about 21 times a day with
60% wins but makes only $0.22 a trade before costs ($2.88 realistic, $7 official). The owner wants at least 20 trades
a day. This cycle tries a small, fixed grid aimed at a larger move per trade.

## Grid (24 versions; everything else as in cycle 026: NQ New York session, MNQ $2 a point, one position at a time,
stop checked first, flat at the session's last bar)

- Bars: 1 minute.
- Entry: RSI(2) < 10 / > 90 (cycle 026) or < 5 / > 95 (deeper dips only).
- Exit: first close back across the 5-, 10- or 20-bar average.
- Stop: 1.5x or 3x the usual bar range.
- Trend: 200-bar average only (cycle 026), or also the daily trend (previous session's close above its 200-day
  average: longs only; below: shorts only).

## Periods

Search: 2015–2020. Check: 2021–2025. (NQ 1-minute data; used in earlier intraday cycles, never with these versions.)

## Choice and mark

Among versions with at least 10 trades a day in the search years (two markets at that rate would give 20 a day),
keep those with net > $0 at $2.88 in the search years; choose the one with the highest net at $2.88. It WORKS if
in the check years its net is above $0 at $2.88 and at $7. If it is positive only at $2.88: WORKS ONLY AT LOW COST.
If no version qualifies in the search years: NO VERSION. Every version's trades a day, gross per trade and net are
reported.
