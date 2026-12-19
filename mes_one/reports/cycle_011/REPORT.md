# MES One — Cycle 011 report: ICT-style patterns at 3:1

Date: 2026-12-19. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## Verdict, as registered: both rules **FAILED**

| | Silver bullet (fair value gap after a liquidity sweep, 10–11am) | Judas swing (false break of the overnight range, 9:30–10:30) |
|---|---|---|
| **NQ 2015–2025** (2,574 days) | 1,117 trades, 31.5% wins, **−$6,011.00** | 1,173 trades, 26.9% wins, **−$2,586.00** |
| before fees | +$1,808.00 (+$1.62 a trade) | +$5,625.00 (+$4.80 a trade) |
| average win / loss | $118.25 / −$62.27 | $147.14 / −$57.03 |
| daily result | −$2.34 (−5.04 to +0.37) | −$1.00 (−3.83 to +1.80) |
| losing years | 9 of 11 | 7 of 11 |
| **ES 2022–2024** | 120 trades, 25.0%, −$1,368.75 | 148 trades, 22.3%, −$1,063.50 |
| **2026 NQ + ES + RTY** | 76 trades, −$1,897.25 | 144 trades, +$541.50 |

All at 3:1 after costs, one micro contract, $7 per round trip, flat by 15:55. Independent audit: 2,778 trades, 0
failures, 0 mismatches.

## Reading

- A 3:1 trade wins about 25% of the time by chance. The silver bullet won 31.5% on NQ, the Judas swing 26.9%.
  Neither clears that by enough to pay the fee.
- The Judas swing is the best same-day rule this project has tested: +$4.80 a trade before fees on NQ, against
  under $1 for every earlier one (D32). At a $4.50 fee it would have made +$346.50 over ten years; at $2.50,
  +$2,692.50. On ES it lost before fees, so even that is not a reliable edge.
- ICT names describe what institutions are said to be doing. These tests can only see prices, and in prices the
  patterns behave close to chance.

## WHAT I LEARNED ABOUT TRADING TODAY

**A popular pattern is not the same as a profitable one.** Fair value gaps and liquidity sweeps are easy to see on
a chart after the fact, because the chart shows how the move ended. Written as exact rules and run on every day,
including the days a trader would skip in hindsight, they win about as often as a coin weighted for a 3:1 target.
