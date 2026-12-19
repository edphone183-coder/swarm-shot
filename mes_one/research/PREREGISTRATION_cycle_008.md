# Pre-registration — Cycle 008: can the profitable swing entries win 75% of the time after fees?

Written 2026-12-19, before this run.

## The owner's request and the trade-off

The owner asked for profit after fees and a 75% win rate. The project's standing shape is 3:1 (the target three
times the stop). At 3:1 a market with no edge hits the target about one time in four, so 75% wins at 3:1 is not a
reachable goal and is not pursued. A 75% win rate needs the opposite shape: a target about one third of the stop.
This cycle measures that shape on the one rule that has made money after fees (cycle 006 `swing_long`), so the
owner can choose between the two with numbers. **The 3:1 rule stays the project's challenger unless the owner
decides otherwise.**

## What changes and what does not

Entries, trend filter, roll-week rule, trend exit, $7 fee, one-bar delay, one micro contract: unchanged from
cycle 006 (`mesone/sessions/swing.py`). Only the bracket changes:

| Shape | Stop | Target | Planned net reward : risk | Wins with no edge |
|---|---|---|---|---|
| **win_often_1to3 (primary)** | 1 usual daily range (as cycle 006) | 1/3 of that | about 0.30 : 1 | about 75% |
| wide3_t1.0 (secondary) | 3 usual daily ranges | 1 usual daily range | about 0.32 : 1 | about 75% |
| net3.0 (comparison) | 1 usual daily range | 3:1 after costs | 3 : 1 | about 25% |

The primary shape was chosen for one reason: it keeps the cycle 006 stop, so the money at risk per trade does not
grow. `wide3_t1.0` is the cycle-003 shape with the same no-edge win rate and three times the risk.

## Data

- NQ 2015–2025 and ES 2020-11 to 2024-02: seen. The swing entries' results at 3:1 are known (cycle 006); these two
  shapes have not been run on them.
- **ES sealed period, 2024-02-13 to 2024-07-19 (about 106 trading days): never loaded by any backtest.** It is
  opened here, once. The trend filter and usual range need earlier history; they read only days before each
  decision, as always.
- 2026 NQ, ES and RTY contracts: the entries were seen in cycle 006; these shapes were not.

## Verdict, on the primary shape in the sealed ES period

BOTH TARGETS MET if its win rate is at least 75% and net profit after $7 fees is above zero; otherwise PROFIT ONLY,
WIN RATE ONLY or NEITHER. *Predicted: win rate 70–85%, net above zero, about 60%.* The sealed period is short (a
few dozen trades at most) and was a rising market, so even BOTH TARGETS MET would not be proof.

## Disclosure required in the report

Win-often shapes lose about three times what they win. One losing trade erases about three winners. The report
must show average win, average loss, worst trade, drawdown, the net figure beside the 3:1 shape on the same
entries, and what a $10,000 account would have done.
