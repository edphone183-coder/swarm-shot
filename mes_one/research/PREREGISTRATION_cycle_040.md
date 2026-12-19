# Pre-registration — Cycle 040: deep search for a better main rule, proven on 38 years nobody has used

Written 2026-12-19. Owner: "take your time, you're barely changing anything". Until now every idea was judged on
the same 2000–2026 futures years. Yahoo has cash-index daily history the project has never used. Only data QUALITY
was inspected before writing this (which years have real highs/lows, and that old opens copy the previous close);
no rule, return or trade was computed on it.

## Data (Yahoo Finance daily cash indexes, third-party, unverified, not committed; SHA-256 in results)

| Index | Real high/low from | Used |
|---|---|---|
| S&P 500 (^GSPC) | 1962 | search 1962–1987; check 1988–1999 |
| Nasdaq-100 (^NDX) | 1985 | check 1988–1999 |
| Russell 2000 (^RUT) | 1987 | check 1988–1999 |
| Dow (^DJI) | 1992 | check 1992–1999 |

Indicators may use earlier bars (warm-up); a trade belongs to the period of its decision day.

## Fill model for cash indexes (same for every version)

Old opens are copies of the previous close, so: decide at the close and fill at that close (a market-on-close
proxy); stop hit when the day's low ≤ stop, filled at the stop minus 10% of the planned stop distance (conservative,
since gaps cannot be seen); other exits at the close; cost 0.03% of the price per round trip (about $9 on MES today,
above the $7 used on paper). R = (exit − fill − cost) / (fill − stop + cost).

Real futures check: the four index micros 2000–2026 (cached Yahoo files used since cycle 022), filled exactly like
the paper engine (next open, gaps through the stop fill at the open, $7, roll weeks skipped).

## Versions (one change at a time from the base = today's paper main rule)

| Group | Base | Options |
|---|---|---|
| Entry | RSI(2) < 10 | E1 RSI(2) < 5; E2 RSI(2) < 15; E3 2-day sum of RSI(2) < 35 (Connors' cumulative RSI) |
| Exit | first close above the 5-day average | X1 RSI(2) > 70; X2 close above the previous day's high; X3 base or after 10 days |
| Stop | 1.5x the 20-day median range | S1 1.0x; S2 2.0x; S3 3.0x |
| Trend | close above the 200-day average | T1 100-day; T2 50-day; T3 no trend filter |
| Risk filter | none | F1 skip when the 20-day range is above 2x its 1-year median; F2 skip when the 5-day return is below −10% |

## Selection (search period only: S&P 500 1962–1987)

In each group the option with the highest t-statistic of R (mean / sd × √n, at least 30 trades) is chosen if it beats
the base's; otherwise the base setting stays. The choices are combined into **V2**, one rule. Nothing else is tuned.

## Marks (decided now)

- **UPGRADE CONFIRMED** if V2 differs from the base and, on BOTH the unseen check (cash 1988–1999, pooled) and the
  real-futures check (2000–2026, pooled), V2 has a higher total R AND a higher t-statistic than the base, and V2's
  mean R is > 0 on the unseen check. Otherwise **NO UPGRADE**.
- Also reported: the base rule's own result on 1962–1987 and 1988–1999 (one-sided p of mean R > 0) — this is the
  first test of the main rule on fully unseen history, whatever V2 does.
- Turn-of-month engine (cycle 039 rule; on cash: decide at the close of the 3rd-to-last day, fill at that close):
  stop 1.5x vs 3.0x chosen on the search period by t-statistic; **TOM CONFIRMED** if on the unseen check its pooled
  mean R > 0 with one-sided p < 0.05 and on futures 2000–2026 mean R > 0.

## Consequences

UPGRADE CONFIRMED → V2 starts as a paper shadow on the four micros at once; it may replace the main rule only by the
existing paper learning rule or the owner's choice. TOM CONFIRMED → a TOM paper shadow starts. Nothing touches the
risk limits, the breaker or the champion. Every number is reported, including failures.
