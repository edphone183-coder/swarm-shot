# MES One — Cycle 008 report: 75% wins and profit after fees, and what it costs

Date: 2026-12-19. Simulation only. No broker, no orders, no credentials.

## PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE

## Verdict on the sealed ES period, as registered: **BOTH TARGETS MET**

The cycle 006 swing entries, unchanged, with the target set at one third of the stop. On the ES period that no
backtest had ever loaded (2024-02-13 to 2024-07-19, 106 trading days, MES economics, $7 fee):

**63 trades, 50 wins, 79.4% win rate (67.8%–87.5%), +$592.75 after fees.**

It is not proof: 63 trades in a rising market, a daily interval of −$15.77 to +$24.83, and without its five best
days the result is −$1.00.

## Every dataset, same entries, three shapes (one micro contract, $7 fee)

| Data | **75% shape: trades / win rate / net** | 3:1 shape: trades / win rate / net |
|---|---|---|
| ES sealed 2024 (never seen) | **63 / 79.4% / +$592.75** | 12 / 33.3% / +$1,436.00 |
| NQ 2015–2025 (seen) | **1,262 / 76.9% / +$2,901.00** | 314 / 37.6% / +$25,241.00 |
| ES 2022–2024 (seen) | 59 / 79.7% / +$655.75 | 20 / 30.0% / +$288.75 |
| NQ 2026 | 46 / 82.6% / +$3,823.00 | 11 / 45.5% / +$6,483.00 |
| ES 2026 | 49 / 77.6% / +$870.75 | 13 / 23.1% / −$21.00 |
| RTY 2026 | 45 / 80.0% / +$909.50 | 9 / 55.6% / +$1,808.00 |
| **All** | **1,524 / 77.4% / +$9,752.75** | 379 / 37.2% / +$35,235.75 |

The 2026 entries were seen in cycle 006; this shape was not. The secondary shape (stop three daily ranges,
target one) also won about 75% on NQ 2015–2025 (+$21,988.50) but risked $946 per trade on average and up to $3,128
lost on one trade in 2026.

## The catch, on the ten NQ years

| | 75% shape | 3:1 shape |
|---|---|---|
| Average win / average loss | **$104.24 / −$336.34** | $723.79 / −$306.97 |
| Profit before fees | +$11,735.00 | +$27,439.00 |
| Fees paid | $8,834 | $2,198 |
| Net | +$2,901.00 | +$25,241.00 |
| Largest drawdown | $6,071.50 | $5,190.00 |
| Daily result | +$1.17 (−4.99 to +7.28) | +$10.20 (+0.93 to +19.73) |
| Losing years | 2015, 2016, **2018 (−$3,451.50)**, 2022, 2023 | 2016, 2018, 2022 |
| Net at a $12 fee | **−$3,409.00** | +$23,671.00 |
| $10,000, one contract always | $12,901.00, worst fall **57%** from peak | $35,241.00, worst fall 22% |
| $10,000, 2% risk per trade | $9,086.00 (a loss) | $14,164.50 |

Each loss wipes out about three wins. The 75% shape takes four times as many trades, pays four times the fees, and
keeps about a ninth of the profit. On ten years its daily result cannot be told apart from zero. It met the
owner's targets, but it is the weaker money-maker by a wide margin.

## Report items (short form)

1 previous `cycle-007`; 2 new `cycle-008` (shape variant, not promoted); 3 code: `mesone/pipeline/run_winrate.py`,
`audit_taken(geometries=...)`, a test in `tests/test_swing.py`; 4–5 registered in
`research/PREREGISTRATION_cycle_008.md` (commit `d592ca0`); 6 NQ 2015–2025, ES 2020–2024 including the sealed
period, 2026 NQ/ES/RTY; 7 106 new dates (the ES sealed period, now spent); 8 1,524 trades for the primary shape;
9 no learner; 10 18 scenarios; 11–22 in the tables; 23 one-bar delay throughout; 24 the 75% shape loses at $12 on
NQ, the 3:1 shape does not; 25 sealed result is −$1.00 without its five best days; 26 no daily interval is above
zero for the 75% shape; 27 737 tests passed, 1 expected failure; 28 long-only, bull-market data, too large for
$10,000 under the project's 0.5% limit (no trade allowed), sealed sample small; 29 D33; 30 not eligible (unseen
sample 63 trades); 31 owner to choose the shape; then forward paper-tracking.

Independent audit: 2,380 trades re-derived from raw bars, 0 failures, 0 mismatches.

## WHAT I LEARNED ABOUT TRADING TODAY

**Win rate is chosen, profit is earned.** The same entries won 37.6% with a 3:1 bracket and 76.9% with a 1:3
bracket on the same ten years. Nothing about the decisions changed; only where the exits sat. What did not change
is the edge underneath, the index's tendency to rise while in an uptrend. The 3:1 shape let that edge run and
collected $87 a trade before fees. The 75% shape cashed it in early, collected $9, and paid $7.
