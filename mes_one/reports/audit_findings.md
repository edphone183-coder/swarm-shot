# Audit findings — simulator red-team (independent replay auditor)

Scope: `mesone/core/simulator.py`, `mesone/core/bracket.py`, read line by line **after** the auditor
(`mesone/audit/auditor.py`) had been written from the written rules alone. All bar series used below are
SYNTHETIC (`make_bars` plus hand-made adversarial series with gaps, limit moves, flat bars and timestamp
holes). Nothing here is a performance result.

## Verdict

**No critical and no moderate issue found.** No look-ahead, no optimistic fill, no off-by-one and no
accounting error was found in the simulator or the bracket planner at the default `min_rr = 3.0`.
Six minor / cosmetic items are listed below; none of them inflates P&L in the default configuration.

## Evidence

* Differential test (`tests/test_audit_differential.py::test_differential_deterministic_grid`):
  120 seeded configurations (entry/exit delay 0–3, entry/stop/exit slippage 0–2, cost 0/450/700/1200,
  both same-bar policies, trade-through 0/1/2, `min_rr` 0.25–3.0 incl. 1.1 and 2.7, with and without
  `force_flat` / `can_enter` arrays and a sizer returning 0–3 contracts), both sides, 14 stop distances,
  hints, caps, expiries, duplicate and conflicting signals. **8,191 trades and 37,428 rejections** were
  re-derived; all six exit reasons and ambiguous bars occurred. Zero discrepancies other than F-01.
* A wider one-off sweep of 600 random configurations (39,577 trades, 183,681 rejections) gave the same
  result: only F-01.
* The auditor itself is checked by 130 hand-built fixture and mutation tests (`tests/test_audit_unit.py`)
  that never touch the simulator.

Checked and found correct: fill only at the open of `d + 1 + entry_delay`; the fill bar's high/low used
for stop/target (legitimate, the fill is at that bar's open); no time/flat exit on the fill bar;
stop-gap fills at the open; a target needs a trade-through, a touch does not fill; same-bar ambiguity
flagged and resolved by policy; bracket stays live while a delayed exit is pending; `data_end` drops the
last mark; `busy_until` forbids re-entry on the exit bar; cost charged per contract; quantity fixed
before the outcome is simulated; `max_reward_ticks` rejection uses only the fill price (causal).

## Findings

### F-01 — minor — MAE/MFE can be smaller than the realised loss/gain
`mae_ticks` excludes stop slippage, and neither `mae` nor `mfe` includes the exit price of a
time / session-flat exit. P&L is unaffected; any analytics using "loss ≤ MAE" or "capture = pnl / MFE"
are wrong on these trades (2,555 of 8,191 trades in the stressed grid).
Repro (long, stop 19990, entry 20000):
`ExecConfig(stop_slippage_ticks=1)`, fill bar `(20000, 20003, 19990, 19992)` → `pnl_ticks = -11`,
`mae_ticks = 10`. Also `ExecConfig(max_hold_bars=1)`, next bar opens 19993 → loss 7, `mae_ticks = 2`;
next bar opens 20030 → gain 30, `mfe_ticks = 2`.
Fix: after the loop, `mae = max(mae, -pnl_ticks)` and `mfe = max(mfe, pnl_ticks)`.
Tests: `test_f01_*` (strict xfail).

### F-02 — minor — a scheduled exit on a bar that opens through the stop uses exit slippage
The time/flat exit is tested before the stop-gap rule, so the fill is `open − exit_slippage` labelled
`time`, where a resting stop would fill at `open − stop_slippage`. Optimistic by the difference only
when `stop_slippage_ticks > exit_slippage_ticks`.
Repro: `ExecConfig(max_hold_bars=1, stop_slippage_ticks=2)`, long stop 19990, bar after the fill opens
19950 → exit `time` at 19950 (a stop-gap fill would be 19948).
Fix: on the scheduled bar use `max(exit_slippage, stop_slippage)` when the open is at/through the stop.

### F-03 — cosmetic — float boundary in `min_reward_ticks` for non-dyadic `min_rr`
`cfg.min_rr * net_risk` is a float product; at exact tick boundaries the result is sometimes one tick
above the exact minimum, sometimes not (3,137 of 435,708 grid cases for 1.1 / 2.2 / 2.7; never below,
never for 3.0, 2.5, 1.5).
Repro: `min_reward_ticks(MES, 50, ExecConfig(min_rr=1.1, round_trip_cost_cents=0))` returns 56; 55 ticks
give exactly 1.1 R. Fix: `Fraction(str(min_rr))` and integer ceil. Test: `test_f03_*` (strict xfail).
The auditor accepts either exact reading of such a `min_rr`.

### F-04 — minor — force-flat by "last bar before a gap" is defeated by `exit_delay_bars ≥ 1`
With a single flagged bar before a hole, a delayed exit executes at the first open after the hole.
Repro: `force_flat = [F, F, T, F]`, `ExecConfig(exit_delay_bars=1)`, long stop 19990, bar 3 opens 19900
→ `session_flat` exit with −100 ticks against 10 ticks of planned risk. Pessimistic, not optimistic.
Related (data module, documented by its author): `gap_before_mask` needs `ts[i+1]`; it is causal only for
scheduled closes. In the local MES 1-minute file all 62 holes > 30 min are scheduled (60 daily/weekend
closes plus the 2026-02-16 and 2026-04-03 holiday early closes), so this is latent, not active.
Fix: schedule the flat exit `exit_delay_bars` earlier from a calendar, or exit at the flagged bar's close.

### F-05 — minor — same-bar duplicates: a valid signal is discarded if an earlier-sorted one is invalid
`run_backtest` keeps only `group[0]` (sorted by strategy name) and rejects the rest as
`duplicate_signal` before knowing whether `group[0]` can trade.
Repro: at one decision bar, `Signal(0, 1, "a_tight", 19998)` (risk 2 → `risk_too_small`) and
`Signal(0, 1, "b_valid", 19990)` → no trade; `b_valid` is rejected as `duplicate_signal`.
Results therefore depend on strategy names. Fix: try the group in an explicit priority order until one
becomes a trade.

### F-06 — cosmetic / assumption notes
* A fill-bar open at/through the stop is rejected as `invalidated_before_entry`; `stop_not_protective`
  is unreachable from `simulate_trade`. The auditor treats the two codes as equivalent.
* Risk bounds, the cap and "fill beyond stop" are evaluated on the actual fill price. This is causal but
  assumes the live entry is a conditional/limit order; a blind market order would be filled and pay costs.
* `data_end` exits are booked as ordinary trades at the last close with no slippage; evaluation should
  exclude or flag them. `max_hold_bars` counts bars, not time; `max_hold_bars=0` still holds one bar.
* A hint beyond `max_reward_ticks` rejects the trade (`rr_unreachable`) even when the minimum-RR target
  is within the cap.

## Auditor limits (honest scope)
* The look-ahead check on stops/hints is a heuristic warning only; signal causality must be proven by
  the strategy modules' prefix-invariance tests.
* Quantity is taken from the record (the risk gate's decision cannot be re-derived); `risk_refused`
  rejections are reported as unverified.
