# Pre-registration — Cycle 039: a second engine — the turn-of-the-month effect

Written 2026-12-19 before any turn-of-month number was computed in this project. Owner: "improve it, do anything".
Idea (published): US stock returns cluster around the turn of the month, from the last trading day to the third
trading day of the next month (Ariel 1987, J. Financial Economics; Lakonishok & Smidt 1988, Review of Financial
Studies; McConnell & Xu 2008, Financial Analysts Journal, found it persisted through 2005 and in futures). It is a
different signal from RSI(2) (a calendar date, not a dip), so it adds ~12 trades a year per market that do not wait
for a selloff.

## Rule (fixed now, long only, one contract)

- Decide at the close of the **third-to-last** trading day of the month; buy at the next open (second-to-last day).
- Protective stop: 1.5x the 20-day median daily range below the fill (the main rule's stop). A gap through it fills
  at the open. The stop is never widened or removed.
- Sell at the close of the **third trading day** of the new month (if not stopped earlier).
- $7 a round trip. Trading days come from the data's own dates (the exchange calendar is published in advance, so
  knowing which day is the month's last is not look-ahead).
- Markets: MES (ES=F), MNQ (NQ=F), MYM (YM=F), M2K (RTY=F), Yahoo daily 2000–2026 (cached, same files as before).
- R = net dollars / planned risk (fill to stop + $7).

## Marks (decided now)

- **SECOND ENGINE PASSES** if (1) pooled mean R > 0 with one-sided p < 0.05, (2) at least 3 of 4 markets have mean
  R > 0, and (3) the pooled mean R is > 0 in BOTH halves, 2000–2012 and 2013–2026 (it must not be only an old effect).
- **WEAK** if (1) fails but (2) and (3) hold. **FAILS** otherwise.
- Reported (decides nothing): losing years 2004–2025 for RSI(2) alone vs RSI(2) + turn-of-month (R, one contract
  each, separate positions), and their yearly correlation.

## Consequences

PASSES → a paper shadow ledger of the turn-of-month engine on the four index micros starts (it cannot change the
main rule, limits or champion; combining it with the main rule is the owner's decision after paper evidence).
WEAK or FAILS → nothing is added.
