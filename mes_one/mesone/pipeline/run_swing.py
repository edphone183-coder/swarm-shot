"""Cycle 006, run 2 — multi-day holds with a stop and a 3:1 target.

    python -m mesone.pipeline.run_swing      # NQ 2015-2025 and ES (research/PREREGISTRATION_cycle_006.md, run 2)

Simulation only.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from mesone.learning import GEOMETRIES, AdaptiveLearner, LearnerConfig, build_candidate_table
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_adaptive import always_take, audit_taken, load_stream
from mesone.pipeline.run_cycle import dilate_flat
from mesone.pipeline.run_night import book
from mesone.sessions import MODEL_COLUMNS, session_frame
from mesone.sessions.swing import ARMS, TREND_MIN, daily_table, hold_benchmark_ticks, swing_masks, swing_signals

ROOT = Path(__file__).resolve().parents[2]
SHAPE = GEOMETRIES[0]
BURN_DAYS = TREND_MIN + 20
COST_USD = 7.0


def profile():
    return standard_profile(700, 1, min_risk_ticks=8, max_risk_ticks=10**7, max_hold_bars=10**7)


def _drawdown(x: np.ndarray) -> float:
    eq = np.cumsum(x)
    return float(np.max(np.maximum.accumulate(np.concatenate([[0.0], eq])) - np.concatenate([[0.0], eq]))) if len(x) else 0.0


def arm_book(ctx_like, frame, day, et_min, arm, table_d, cols, tradable, eval_days, tick_usd, learner=False) -> tuple[dict, dict]:
    bars, inst = ctx_like.bars, ctx_like.inst
    cfg = profile()
    ce, ff = swing_masks(bars, day, et_min, arm, table_d)
    ce = ce & np.isin(day, tradable)
    ffd = dilate_flat(ff, bars.ts, cfg.exit_delay_bars)
    sigs = swing_signals(bars, frame, arm, cols, table_d)
    t = build_candidate_table(bars, frame, sigs, day, cfg, inst, ce, ffd, geometries=(SHAPE,))
    first = int(np.searchsorted(t.day, eval_days[0])) if len(t) else 0
    rows, _ = always_take(t, 0, first)
    rows = rows[np.isin(t.day[rows], eval_days)]
    out = {}
    for name, sel in (("rule", rows),) + ((("learner", None),) if learner else ()):
        if name == "learner":
            res = AdaptiveLearner(t, LearnerConfig(policy="profit_first", scold_factor=2.0, multi_day=True)).run()
            sel = res.taken_row[np.isin(t.day[res.taken_row], eval_days)]
        b = book(t, sel, eval_days, tick_usd, bars)
        b["_trades"] = [{"day": int(t.day[i]), "decided_utc": int(bars.ts[t.decision_idx[i]]), "exit_utc": int(bars.ts[t.exit_idx[i, 0]]),
                         "risk_usd": round(abs(int(bars.c[t.signals[i].decision_idx]) - t.signals[i].stop_ticks) * tick_usd + COST_USD, 2),
                         "net_usd": round(float(t.net_cents[i, 0]) / 100.0, 2), "r": round(float(t.r[i, 0]), 4)} for i in sel]
        if len(sel):
            di = t.decision_idx[sel]; xi = t.exit_idx[sel, 0]
            held = (bars.ts[xi] - bars.ts[di]) / 86400.0
            b["held_days"] = {"mean": round(float(held.mean()), 2), "median": round(float(np.median(held)), 2),
                              "max": round(float(held.max()), 2)}
            b["risk_share_of_10k"] = {"mean": round(b["mean_planned_risk_usd"] / 10000, 4),
                                      "max": round(float(max(abs(int(bars.c[t.signals[i].decision_idx]) - t.signals[i].stop_ticks)
                                                             for i in sel) * tick_usd / 10000), 4)}
            roll = table_d["roll_week"].reindex(day).to_numpy(dtype=bool)
            b["held_across_roll_week"] = int(sum(bool(roll[a:z + 1].any()) for a, z in zip(di, xi)))
            b["time_in_market_share"] = round(float(held.sum() / max(1.0, (bars.ts[-1] - bars.ts[np.flatnonzero(day >= eval_days[0])[0]]) / 86400.0)), 3)
        if name == "learner":
            b["praise"] = {"count": res.praise_count, "total_r": round(res.praise_total_r, 2)}
            b["scolding"] = {"count": res.scold_count, "total_r": round(res.scold_total_r, 2)}
        out[name] = (b, audit_taken(ctx_like, t, sel, np.zeros(len(sel), dtype=np.int64), cfg, ce, ffd))
    return out


def run_context(name: str, ctx, label: str, events, first_eval_day: int | None = None, learner: bool = True) -> dict:
    t0 = time.time()
    bars, inst = ctx.bars, ctx.inst
    frame = session_frame(bars)
    cols = list(MODEL_COLUMNS)
    day = frame["day"].to_numpy(); et_min = frame["et_minute"].to_numpy()
    tick_usd = inst.tick_value_cents / 100.0
    tradable = np.asarray(ctx.tradable_days, dtype=np.int64)
    eval_days = tradable[BURN_DAYS:] if first_eval_day is None else tradable[tradable >= first_eval_day]
    table_d = daily_table(bars, day)
    ns = SimpleNamespace(bars=bars, inst=inst)
    out = {"stream": name, "label": label, "symbol": bars.symbol, "tick_usd": tick_usd, "first_day": int(eval_days[0]),
           "last_day": int(eval_days[-1]), "evaluated_days": int(len(eval_days)), "books": {}, "audit": {}}
    across = 0
    for arm in ARMS:
        res = arm_book(ns, frame, day, et_min, arm, table_d, cols, tradable, eval_days, tick_usd, learner=(learner and arm == "swing_long"))
        for kind, (b, a) in res.items():
            key = arm if kind == "rule" else f"{arm}_learner"
            out["books"][key] = b; out["audit"][key] = a
            across += b.get("held_across_roll_week", 0)
            print(f"[{name}] {key}: trades={b['trades']} win={b.get('win_rate')} net=${b.get('net_usd')} held={b.get('held_days')}", flush=True)
    out["held_across_roll_week"] = across
    bench = hold_benchmark_ticks(bars, day, table_d)["per_day"]
    bench = bench[bench.index.isin(eval_days)] * tick_usd
    years = max(1e-9, len(eval_days) / 252.0)
    out["just_holding_one_contract"] = {
        "what": "price change of one contract held on every evaluated day outside roll weeks; roll cost of four round trips a year deducted",
        "net_usd": round(float(bench.sum() - 4 * COST_USD * years), 2),
        "max_drawdown_usd": round(_drawdown(bench.to_numpy()), 2),
        "by_year": {str(y): round(float(v), 2) for y, v in bench.groupby(bench.index // 10000).sum().items()}}
    sl, ss = out["books"]["swing_long"], out["books"]["swing_short"]
    lo = (sl.get("daily_net_usd") or {}).get("lo")
    q1 = bool(sl["trades"] and lo is not None and lo > 0)
    q2 = bool(ss["trades"] and ss["net_usd"] < 0)
    out["hypotheses"] = {"Q1_swing_long_interval_above_zero": q1, "Q2_swing_short_loses": q2,
                         "Q3_filter_beats_no_filter": bool(sl["trades"] and sl["net_usd"] > out["books"]["hold_long"]["net_usd"]),
                         "Q4_beats_just_holding": bool(sl["trades"] and sl["net_usd"] > out["just_holding_one_contract"]["net_usd"])}
    out["verdict"] = ("PASSED ON SEEN DATA" if q1 and q2 else "ENCOURAGING, NOT PROVEN" if sl["trades"] and sl["net_usd"] > 0 else "FAILED")
    out["runtime_s"] = round(time.time() - t0, 1)
    return out


def account_paths(trades: list[dict], start: float = 10_000.0) -> dict:
    """What a $10,000 simulated account would have done on these trades under three sizing rules.

    Whole contracts only. `risk_usd` is the planned loss of one contract at its stop, fee included."""
    rules = {"one_contract_always": lambda eq, risk: 1,
             "project_limit_0.5pct_max_$100": lambda eq, risk: int(min(0.005 * eq, 100.0) // risk),
             "risk_2pct_of_account": lambda eq, risk: int(0.02 * eq // risk)}
    out = {}
    for name, size in rules.items():
        eq = peak = start; low = start; dd = 0.0; taken = skipped = most = 0; worst = 0.0; ruined = None
        for tr in sorted(trades, key=lambda x: x["decided_utc"]):
            n = size(eq, tr["risk_usd"]) if eq > 0 else 0
            if n < 1:
                skipped += 1
                continue
            worst = max(worst, n * tr["risk_usd"] / eq)
            eq += n * tr["net_usd"]; taken += 1; most = max(most, n)
            peak = max(peak, eq); low = min(low, eq); dd = max(dd, (peak - eq) / peak)
            if eq <= 0 and ruined is None:
                ruined = tr["day"]
        out[name] = {"start_usd": start, "end_usd": round(eq, 2), "lowest_usd": round(low, 2), "trades_taken": taken,
                     "trades_skipped_too_risky": skipped, "most_contracts": most, "max_drawdown_share_of_peak": round(dd, 4),
                     "largest_planned_risk_share_of_account": round(worst, 4), "bankrupt_on": ruined}
    return out


def _strip(results: dict, out_dir: Path, tag: str) -> None:
    """Move per-trade lists out of the summary into CSV files beside it."""
    for name, st in results["streams"].items():
        for arm, b in st["books"].items():
            tr = b.pop("_trades", None)
            if tr:
                pd.DataFrame(tr).to_csv(out_dir / f"trades_{tag}_{name}_{arm}.csv", index=False)


def exam(argv=None) -> int:
    """Run 3, part A: the frozen rule on 2026 contracts never simulated on before."""
    from mesone.data.lynx_2026 import load_lynx
    from mesone.evaluation.stats import stationary_bootstrap_ci
    out_dir = ROOT / "reports" / "cycle_006"
    first = 20251222
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "006", "run": "3A",
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical simulation of a frozen rule on data not simulated on before; not live, not paper", "streams": {}}
    pooled: dict[str, pd.Series] = {}
    for market in ("NQ", "ES", "RTY"):
        bars, used = load_lynx(market)
        ctx = build_context(bars, known_excluded={})
        st = run_context(market.lower(), ctx, f"{market} 2026 contracts with {bars.symbol} economics (third-party sample, unverified)",
                         None, first_eval_day=first, learner=False)
        st["contracts_used"] = sorted({c for d, c in used.items() if d >= first})
        results["streams"][market.lower()] = st
        days = np.asarray(ctx.tradable_days, dtype=np.int64); days = days[days >= first]
        for arm in ARMS:
            tr = pd.DataFrame(st["books"][arm].get("_trades") or [], columns=["day", "net_usd"])
            pooled.setdefault(arm, pd.Series(dtype=float))
            pooled[arm] = pooled[arm].add(tr.groupby("day")["net_usd"].sum().reindex(days, fill_value=0.0), fill_value=0.0)
    results["pooled"] = {}
    for arm, ser in pooled.items():
        ser = ser.sort_index()
        ci = stationary_bootstrap_ci(ser.to_numpy(), seed=7)
        results["pooled"][arm] = {"net_usd": round(float(ser.sum()), 2), "days": int(len(ser)),
                                  "trades": int(sum(results["streams"][m]["books"][arm]["trades"] for m in results["streams"])),
                                  "wins": int(sum(results["streams"][m]["books"][arm].get("wins") or 0 for m in results["streams"])),
                                  "daily_net_usd": {k: round(float(ci[k]), 2) for k in ("estimate", "lo", "hi")}}
    results["pooled"]["just_holding"] = round(sum(st["just_holding_one_contract"]["net_usd"] for st in results["streams"].values()), 2)
    results["verdict"] = "CONSISTENT (too small to prove)" if results["pooled"]["swing_long"]["net_usd"] > 0 else "NOT CONSISTENT"
    all_trades = [t for st in results["streams"].values() for t in (st["books"]["swing_long"].get("_trades") or [])]
    results["account_10k_three_markets"] = account_paths(all_trades)
    _strip(results, out_dir, "run3_exam")
    path = out_dir / "results_run3_exam.json"
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}; verdict={results['verdict']}; pooled={results['pooled']}")
    return 0


def main(argv=None) -> int:
    from mesone.data.hf_nq import load_hf_nq
    out_dir = ROOT / "reports" / "cycle_006"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": "006", "run": 2,
               "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE",
               "category": "historical simulation of a pre-registered rule on data seen before; not live, not paper", "streams": {}}
    ctx = build_context(load_hf_nq(years=list(range(2015, 2026))))
    results["streams"]["nq"] = run_context("nq", ctx, "NQ one-minute 2015-2025 with MNQ economics (third-party, unverified)", None)
    ctx, label = load_stream("es")
    results["streams"]["es"] = run_context("es", ctx, label, None)
    results["verdict"] = results["streams"]["nq"]["verdict"]
    tag = (argv or ["run2"])[0]
    results["account_10k_nq_swing_long"] = account_paths(results["streams"]["nq"]["books"]["swing_long"].get("_trades") or [])
    if "swing_long_learner" in results["streams"]["nq"]["books"]:
        results["account_10k_nq_swing_long_learner"] = account_paths(results["streams"]["nq"]["books"]["swing_long_learner"].get("_trades") or [])
    _strip(results, out_dir, tag)
    path = out_dir / f"results_{tag}.json"
    path.write_text(json.dumps(results, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {path}; verdict={results['verdict']}")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(exam() if sys.argv[1:2] == ["exam"] else main(sys.argv[1:]))
