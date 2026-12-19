# Pre-registration — Cycle 041: eight foreign stock indexes nobody has used (unseen test of the main rule, two leads and the turn-of-month engine)

Written 2026-12-19 before any foreign-index data was fetched. Owner: "upgrade it 100x legitimately". Cycle 040 left
two leads chosen after looking (exit when RSI(2) > 70: X1; Connors' cumulative RSI entry: E3) and confirmed the
turn-of-month engine (3x stop) in the US. Foreign indexes are fresh data for all of them.

## Data

Yahoo Finance daily cash indexes (third-party, unverified, not committed, SHA-256 recorded): FTSE 100 (^FTSE),
DAX (^GDAXI), CAC 40 (^FCHI), Euro Stoxx 50 (^STOXX50E), Nikkei 225 (^N225), Hang Seng (^HSI), ASX 200 (^AXJO),
S&P/TSX (^GSPTSE). Main period: decisions 2000-01-01 to 2026-12-18. A market's rows start at the first calendar
year in which at least 98% of days have high > low (data-quality rule fixed now); earlier rows are dropped.
Fill model exactly as cycle 040's cash model (`mesone/pipeline/rule_lab.py`, mode "cash": fill at the decision
close, stop exits 10% worse than the stop, 0.03% cost a round trip). Each index is traded in its own currency; R is
currency-free.

## Versions (all from `rule_lab.py`, unchanged)

BASE (today's paper rule), X1 (exit RSI(2) > 70), E3 (2-day RSI(2) sum < 35), E3+X1 (both), TOM (3x stop).

## Marks (decided now)

- **MAIN RULE GENERALISES ABROAD** if BASE pooled mean R > 0 with one-sided p < 0.05 and at least 5 of 8 markets
  have mean R > 0. Otherwise reported as it is.
- A lead (X1, E3, E3+X1) is **CONFIRMED** if, pooled over the 8 markets, its total R AND t-statistic are both higher
  than BASE's, and at least 5 of 8 markets have a higher total R than BASE. If more than one is confirmed, the one with
  the highest pooled t is chosen.
- **TOM GENERALISES** if TOM pooled mean R > 0 with one-sided p < 0.05 and at least 5 of 8 markets positive.

## Consequences

- A confirmed lead becomes the paper shadow `rsi2_v3` on MES, MNQ, MYM, M2K (it cannot replace the main rule except by
  the existing learning rule or the owner's choice). Nothing else changes.
- Results are reported whatever they are, including if the main rule fails abroad.
