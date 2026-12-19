# Pre-registration — Cycle 036: bonds and currencies to smooth the main rule

Written 2026-12-19, before any data for these markets was fetched. Owner: "make it more better by 10 times".
Cycle 035 showed the main rule (RSI(2), 1.5x stop) is down in about a third of single years because it trades only
~38 times a year on four stock indexes that move together. More trades in markets that do NOT move with stocks would
make losing years rarer — if the rule works there. The rule is frozen exactly as it paper trades (1.5x-range stop,
one contract, $7 a round trip, paper engine, breaker off for the measurement).

## Markets (never used by the project; every trade on them is unseen for the rule)

Yahoo Finance daily since 2000 (third-party, unverified, not committed, SHA-256 recorded), continuous front month
(not back-adjusted, so contract switches leave price jumps; the equity roll-week skip is used for all as an
approximation — Treasury futures actually roll at month end, so some jumps remain; this is a known weakness):

| Market | Yahoo | Contract used for dollars | $ per point | Tick used |
|---|---|---|---|---|
| 10-year Treasury note | ZN=F | ZN (no micro of this price form) | 1,000 | 1/64 |
| 30-year Treasury bond | ZB=F | ZB | 1,000 | 1/32 |
| Euro | 6E=F | M6E (micro) | 12,500 | 0.00001 |
| Japanese yen | 6J=F | MJY (micro) | 1,250,000 | 0.0000005 |
| British pound | 6B=F | M6B (micro) | 6,250 | 0.00001 |
| Australian dollar | 6A=F | M6A (micro) | 10,000 | 0.00001 |

The edge is judged in **R** (profit divided by the planned risk, cost included), so contract size does not decide it.

## Marks (decided now)

- Pooled one-sided t-test of R per trade > 0 over all six markets.
- **ADD (as a paper shadow)** if pooled p < 0.05 AND at least 4 of 6 markets have mean R > 0.
- **PROMISING** if pooled mean R > 0 and at least 4 of 6 positive, but p ≥ 0.05 → nothing added; reported.
- **DOES NOT WORK HERE** otherwise.
- Holm correction is applied to the six per-market p-values and reported; per-market results decide nothing alone.
- Reported (decides nothing): yearly R of the new group vs the current four (correlation), and, for 2001–2026 in real
  order at one contract each, the share of losing years for (a) current four, (b) current four + passing markets.

## Consequences

Nothing changes automatically. An ADD result only starts a paper shadow ledger; the paper main rule, risk limits and
champion are untouched. Changing what the main rule trades remains the owner's decision.
