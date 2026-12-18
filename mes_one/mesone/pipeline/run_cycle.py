"""Research cycle runner — executes research/PREREGISTRATION_cycle_001.md end to end.

    python -m mesone.pipeline.run_cycle            # real local data
    python -m mesone.pipeline.run_cycle --mc-paths 200000

Everything written to reports/cycle_001/ is computed here; nothing is typed in by hand.
The holdout is evaluated exactly once per run with frozen settings, after the champion rule
has been applied on the research set.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.audit import audit_backtest
from mesone.core.simulator import BacktestResult, run_backtest, simulate_trade
from mesone.core.synthetic import make_bars
from mesone.core.types import ExecConfig, Rejection, Signal, Trade
from mesone.data import load_default, session_labels, validate_bars
from mesone.evaluation import (ModelRegistry, compute_metrics, evidence_from_metrics, expected_max_tstat, stationary_bootstrap_ci)
from mesone.features import PRICE_LEVEL_COLUMNS
from mesone.ingestion.economic_calendar import load_fomc, status as calendar_status
from mesone.knowledge.index import VaultIndex
from mesone.memory import MemoryStore, classify_trade
from mesone.models import build_dataset, select_threshold_nested, walk_forward
from mesone.pipeline.context import COSTS_CENTS, DELAYS, Context, build_context, standard_profile
from mesone.research import challenge_10k_to_500k, days_from_trades, growth_requirements, run_account_paths
from mesone.risk import RiskConfig, RiskEngine
from mesone.strategies import STRATEGIES

ROOT = Path(__file__).resolve().parents[2]
START_EQUITY_CENTS = 1_000_000          # $10,000
CODE_VERSION = "cycle-001"


# --------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------

def _r(x, n: int = 3):
    """Round a number (or each number in a list) for human-readable evidence strings."""
    if isinstance(x, (list, tuple)):
        return [_r(v, n) for v in x]
    try:
        return round(float(x), n)
    except (TypeError, ValueError):
        return x

def dilate_flat(force_flat: np.ndarray, bars_ts: np.ndarray, delay: int) -> np.ndarray:
    """Flag `delay` bars earlier inside contiguous stretches so a delayed discretionary exit
    still completes before a data gap (audit finding F-04)."""
    ff = force_flat.copy()
    for k in range(1, delay + 1):
        contiguous = np.zeros(len(ff), dtype=bool)
        contiguous[:-k] = (bars_ts[k:] - bars_ts[:-k]) == 60 * k
        shifted = np.zeros(len(ff), dtype=bool)
        shifted[:-k] = force_flat[k:]
        ff |= shifted & contiguous
    return ff


def backtest(ctx: Context, signals: list[Signal], days: list[int], cfg: ExecConfig, risk=None) -> BacktestResult:
    ff = dilate_flat(ctx.force_flat, ctx.bars.ts, cfg.exit_delay_bars)
    return run_backtest(ctx.bars, signals, cfg, ctx.inst, risk=risk, can_enter=ctx.enter_mask_for(days),
                        force_flat=ff, start_equity_cents=START_EQUITY_CENTS)


def shadow_trades(ctx: Context, signals: list[Signal], days: list[int], cfg: ExecConfig) -> list[Trade]:
    """Every candidate simulated independently (no single-position constraint): the ML training set."""
    ff = dilate_flat(ctx.force_flat, ctx.bars.ts, cfg.exit_delay_bars)
    ce = ctx.enter_mask_for(days)
    out = []
    for s in signals:
        t = simulate_trade(ctx.bars, s, cfg, ctx.inst, can_enter=ce, force_flat=ff)
        if isinstance(t, Trade):
            out.append(t)
    return out


def usd(cents) -> float | None:
    return None if cents is None else round(float(cents) / 100.0, 2)


def row_from_metrics(name: str, split: str, m: dict, n_signals: int, n_rejected: int) -> dict:
    c = m["counts"]
    return {
        "name": name, "split": split, "completed": c["completed"], "wins": c["wins"],
        "win_rate": m["win_rate"]["value"], "wilson": [m["win_rate"]["wilson95_lo"], m["win_rate"]["wilson95_hi"]],
        "net": m["pnl"]["net_usd"], "before_costs": m["pnl"]["before_costs_usd"],
        "expectancy": m["expectancy"]["usd_per_trade"], "mean_r": m["expectancy"]["r_per_trade"],
        "profit_factor": m["pnl"]["profit_factor"], "payoff": m["reward_risk"]["realised_payoff_ratio"],
        "planned_rr": m["reward_risk"]["planned_rr_mean"],
        "max_dd": (m["drawdown"]["closed"] or {}).get("max_usd"), "marked_dd": (m["drawdown"]["marked"] or {}).get("max_usd"),
        "excl_best3": m["concentration"].get("net_excl_best_3_days_usd"),
        "target_hit_rate": m["exits"]["target_hit_rate"], "signals": n_signals, "rejected": n_rejected,
        "avg_win": m["expectancy"]["avg_win_usd"], "avg_loss": m["expectancy"]["avg_loss_usd"],
        "pct_profitable_days": m["concentration"].get("pct_profitable_days_all_days"),
    }


def equity_curve(trades: list[Trade]) -> list[list[float]]:
    eq = START_EQUITY_CENTS
    out = []
    for t in trades:
        eq += t.net_pnl_cents
        out.append([t.exit_ts, eq / 100.0])
    return out


def post_exit_path(ctx: Context, t: Trade) -> dict:
    """HINDSIGHT (analysis only): furthest excursions from the entry AFTER the exit, same trading day, RTH."""
    b = ctx.bars
    d = ctx.day[t.exit_idx]
    j = t.exit_idx + 1
    end = j
    n = len(b)
    while end < n and ctx.day[end] == d and not ctx.force_flat[end]:
        end += 1
    if end <= j:
        return {"max_favourable_ticks": 0, "max_adverse_ticks": 0}
    e, s = t.plan.entry_ticks, t.plan.side
    hi, lo = int(b.h[j:end].max()), int(b.l[j:end].min())
    fav = max(0, s * ((hi if s == 1 else lo) - e))
    adv = max(0, s * (e - (lo if s == 1 else hi)))
    return {"max_favourable_ticks": int(fav), "max_adverse_ticks": int(adv)}


def trade_dict_for_classifier(t: Trade) -> dict:
    p = t.plan
    return {"side": p.side, "entry_ticks": p.entry_ticks, "stop_ticks": p.stop_ticks, "target_ticks": p.target_ticks,
            "risk_ticks": p.risk_ticks, "reward_ticks": p.reward_ticks, "exit_ticks": t.exit_ticks,
            "exit_reason": t.exit_reason, "pnl_ticks": t.pnl_ticks, "net_pnl_cents": t.net_pnl_cents,
            "gross_pnl_cents": t.gross_pnl_cents, "cost_cents": t.cost_cents, "mfe_ticks": t.mfe_ticks,
            "mae_ticks": t.mae_ticks, "bars_held": t.bars_held, "ambiguous_same_bar": t.ambiguous_same_bar,
            "net_risk_cents": p.net_risk_cents, "net_reward_cents": p.net_reward_cents, "planned_rr": p.planned_rr,
            "realised_r": t.realised_r, "qty": p.qty}


def journal_entry(ctx: Context, t: Trade, tid: int, split: str, cls: dict) -> dict:
    b, inst = ctx.bars, ctx.inst
    lo = max(0, t.signal.decision_idx - 40)
    hi = min(len(b), t.exit_idx + 25)
    step = max(1, (hi - lo) // 160)
    bars = [[int(b.ts[i]), inst.from_ticks(int(b.o[i])), inst.from_ticks(int(b.h[i:i + step].max())),
             inst.from_ticks(int(b.l[i:i + step].min())), inst.from_ticks(int(b.c[min(i + step, hi) - 1]))]
            for i in range(lo, hi, step)]
    r = t.plan.risk_ticks
    return {"id": tid, "strategy": t.signal.strategy, "split": split, "side": t.plan.side,
            "decision_ts": int(b.ts[t.signal.decision_idx]) + b.bar_seconds, "entry_ts": t.entry_ts, "exit_ts": t.exit_ts,
            "entry": inst.from_ticks(t.plan.entry_ticks), "stop": inst.from_ticks(t.plan.stop_ticks),
            "target": inst.from_ticks(t.plan.target_ticks), "exit": inst.from_ticks(t.exit_ticks),
            "exit_reason": t.exit_reason, "qty": t.plan.qty, "net": usd(t.net_pnl_cents), "r": round(t.realised_r, 3),
            "mfe_r": round(t.mfe_ticks / r, 2), "mae_r": round(t.mae_ticks / r, 2), "planned_rr": round(t.plan.planned_rr, 2),
            "ambiguous": t.ambiguous_same_bar, "category": cls.get("category"), "lesson": cls.get("lesson"),
            "avoidable": cls.get("avoidable"), "bars": bars}


def day_block_ci(values_by_day: pd.Series, seed: int = 0) -> dict:
    v = values_by_day.to_numpy(dtype=float)
    if len(v) < 8:
        return {"mean": float(v.mean()) if len(v) else None, "lo": None, "hi": None, "n_days": int(len(v)),
                "note": "too few days for a bootstrap interval"}
    ci = stationary_bootstrap_ci(v, np.mean, n_boot=4000, mean_block=3.0, seed=seed)
    lo = ci.get("lo", ci.get("ci_lo", ci.get("lower")))
    hi = ci.get("hi", ci.get("ci_hi", ci.get("upper")))
    if lo is None:
        iv = ci.get("ci") or ci.get("interval") or [None, None]
        lo, hi = iv[0], iv[1]
    return {"mean": float(v.mean()), "lo": None if lo is None else float(lo), "hi": None if hi is None else float(hi),
            "n_days": int(len(v))}


def tests_status() -> dict:
    try:
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider"],
                           cwd=ROOT, capture_output=True, text=True, timeout=1500)
        tail = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
        import re
        g = lambda k: int(m.group(1)) if (m := re.search(rf"(\d+) {k}", tail)) else 0
        return {"passed": g("passed"), "failed": g("failed") + g("error"), "xfailed": g("xfailed"),
                "skipped": g("skipped"), "summary": tail, "all_passed": p.returncode == 0}
    except Exception as e:                               # pragma: no cover
        return {"passed": None, "failed": None, "summary": f"test run unavailable: {e}", "all_passed": False}


# --------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mc-paths", type=int, default=1_000_000)
    ap.add_argument("--mc-seconds", type=float, default=240.0)
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--dataset", choices=("topstepx", "hf_es"), default="topstepx")
    ap.add_argument("--cycle", default="001")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    t_start = time.time()
    global CODE_VERSION
    CODE_VERSION = f"cycle-{args.cycle}"
    out = Path(args.out) if args.out else ROOT / "reports" / f"cycle_{args.cycle}"
    out.mkdir(parents=True, exist_ok=True)
    std = standard_profile(700, 1)
    names = list(STRATEGIES)
    notes: list[str] = []
    evaluations_counted = 0

    # ---- 1. data ------------------------------------------------------------------
    if args.dataset == "hf_es":
        from mesone.data.hf_es import load_hf_es
        hf = load_hf_es()                       # the sealed vault is never loaded here
        bars = hf.bars
        dq = validate_bars(bars).to_dict()
        ctx = build_context(bars, known_excluded=hf.excluded)
        provenance_note = ("Third-party, unverified ES one-minute bars (Hugging Face mirror), evaluated with MES "
                           "contract economics as a PROXY. Preliminary evidence only.")
        sealed_note = (f"Sealed vault not loaded: {len(hf.sealed_days)} tradable days from "
                       f"{hf.sealed_days[0]} to {hf.sealed_days[-1]}.")
        print(sealed_note, flush=True)
    else:
        bars = load_default("MES")
        dq = validate_bars(bars).to_dict()
        ctx = build_context(bars)
        provenance_note, sealed_note = None, None
    R, H = ctx.research_days, ctx.holdout_days
    fmt = lambda d: f"{str(d)[:4]}-{str(d)[4:6]}-{str(d)[6:]}"
    print(f"bars={len(bars)} tradable_days={len(ctx.tradable_days)} research={len(R)} holdout={len(H)} "
          f"signals={len(ctx.signals)}", flush=True)

    store_path = ROOT / "data" / "processed" / "memory.sqlite"
    store_path.parent.mkdir(parents=True, exist_ok=True)
    if store_path.exists():
        store_path.rename(store_path.with_name(f"memory_{int(time.time())}.sqlite.bak"))   # never overwrite history
    store = MemoryStore(str(store_path))
    store.audit_append({"event": "cycle_start", "cycle": args.cycle, "dataset_hash": ctx.dataset_hash})

    def persist(name: str, category: str, cfg: ExecConfig, res: BacktestResult, sigs: list[Signal]) -> None:
        eid = store.start_experiment(name, {"cost": cfg.round_trip_cost_cents, "delay": cfg.entry_delay_bars,
                                            "min_rr": cfg.min_rr, "same_bar": cfg.same_bar_policy},
                                     ctx.dataset_hash, CODE_VERSION, category)
        uniq, seen = [], set()
        for s in sigs:
            if id(s) not in seen:
                seen.add(id(s)); uniq.append(s)
        ids = store.record_decisions_bulk(eid, uniq, ctx.bars.ts)
        idmap = {id(s): i for s, i in zip(uniq, ids)}
        store.record_trades_bulk(eid, [(idmap[id(t.signal)], t) for t in res.trades])
        for r in res.rejections:
            store.record_rejection(eid, r, idmap.get(id(r.signal)))
        store.record_research_run(eid, unique_market_dates=len({int(ctx.day[s.decision_idx]) for s in uniq}),
                                  unique_signals=len(uniq), unique_trades=len(res.trades))

    # ---- 2. research set: every strategy, standard profile + scenario matrix -----------
    strategies_rows, matrix, curves, daily, exits = [], [], {}, {}, {}
    research_results: dict[str, BacktestResult] = {}
    research_metrics: dict[str, dict] = {}
    audit_total = {"checked": 0, "failed": 0, "warnings": 0, "findings": []}

    def add_audit(res: BacktestResult, cfg: ExecConfig, days: list[int], sigs: list[Signal]) -> None:
        ff = dilate_flat(ctx.force_flat, ctx.bars.ts, cfg.exit_delay_bars)
        a = audit_backtest(res.trades, ctx.bars, cfg, ctx.inst, force_flat=ff, signals=sigs,
                           rejections=res.rejections, can_enter=ctx.enter_mask_for(days))
        audit_total["checked"] += a.get("checked", 0)
        audit_total["failed"] += a.get("failed", 0)
        w = a.get("warnings", 0)
        audit_total["warnings"] += len(w) if isinstance(w, list) else int(w or 0)
        for d in (a.get("discrepancies") or [])[:5]:
            audit_total["findings"].append(str(d)[:300])

    for name in names + ["all_combined"]:
        sigs = ctx.signals_for(R, None if name == "all_combined" else name)
        for cost in COSTS_CENTS:
            for delay in DELAYS:
                cfg = standard_profile(cost, delay)
                res = backtest(ctx, sigs, R, cfg)
                evaluations_counted += 1
                m = compute_metrics(res.trades, START_EQUITY_CENTS, f"{name}|research|c{cost}|d{delay}", "training", R)
                matrix.append({"strategy": name, "split": "research", "cost": cost / 100, "delay": delay,
                               "completed": m["counts"]["completed"], "win_rate": m["win_rate"]["value"],
                               "net": m["pnl"]["net_usd"]})
                add_audit(res, cfg, R, sigs)
                if cost == 700 and delay == 1:
                    research_results[name], research_metrics[name] = res, m
                    strategies_rows.append(row_from_metrics(name, "research", m, len(sigs), len(res.rejections)))
                    key = f"{name}|research"
                    curves[key] = equity_curve(res.trades)
                    daily[key] = [[int(d), round(float(v) / 100, 2)] for d, v in
                                  __import__("mesone.evaluation", fromlist=["daily_pnl"]).daily_pnl(res.trades, R).items()]
                    exits[key] = {k: v["n"] for k, v in m["by_exit_reason"].items()}
                    persist(key, "training", cfg, res, sigs)
        print(f"research {name}: n={research_metrics[name]['counts']['completed']} "
              f"net=${research_metrics[name]['pnl']['net_usd']}", flush=True)

    # ---- 3. same-bar ambiguity sensitivity ----------------------------------------------
    sb = {"ambiguous_trades": 0, "net_stop_first": 0.0, "net_target_first": 0.0}
    for name in names:
        sigs = ctx.signals_for(R, name)
        a = research_results[name]
        b2 = backtest(ctx, sigs, R, standard_profile(700, 1, same_bar_policy="target_first"))
        sb["ambiguous_trades"] += sum(t.ambiguous_same_bar for t in a.trades)
        sb["net_stop_first"] += a.net_cents / 100
        sb["net_target_first"] += b2.net_cents / 100
    try:
        sb["one_second_study"] = json.loads((ROOT / "reports" / "data_quality.json").read_text()).get("same_bar_study")
    except Exception:
        sb["one_second_study"] = None

    # ---- 4. trade-quality model on research-set shadow trades (H5, H6) ------------------
    ml_sigs = [s for s in ctx.signals_for(R) if s.strategy != "trend_retest"]   # trend_retest ⊂ retest_plain
    shadows = shadow_trades(ctx, ml_sigs, R, std)
    ml: dict = {"n": len(shadows)}
    gate_mask_by_signal: dict[int, bool] = {}
    wf = gate = None
    try:
        ds = build_dataset(shadows, on_forbidden="drop")
        X = ds.X.drop(columns=[c for c in ds.X.columns if c in set(PRICE_LEVEL_COLUMNS)], errors="ignore")
        kw = dict(n_splits=4, embargo_days=1, min_train_days=14)
        wf = walk_forward(X, ds.y, ds.r, ds.day, model="logit", **kw)
        wf_gbm = walk_forward(X, ds.y, ds.r, ds.day, model="gbm", **kw)
        gate = select_threshold_nested(X, ds.y, ds.r, ds.day, model="logit", **kw)
        evaluations_counted += 3
        p = wf.pooled
        ml.update({"verdict": wf.verdict, "detail": wf.verdict_detail, "auc": p.get("auc"),
                   "auc_ci": [p.get("auc_ci_low"), p.get("auc_ci_high")], "brier": p.get("brier"),
                   "brier_skill": p.get("brier_skill"), "n_tested": int(np.sum(wf.tested)),
                   "base_rate": float(np.mean(ds.y)), "features": len(X.columns),
                   "gbm": {"verdict": wf_gbm.verdict, "auc": wf_gbm.pooled.get("auc"),
                           "auc_ci": [wf_gbm.pooled.get("auc_ci_low"), wf_gbm.pooled.get("auc_ci_high")],
                           "brier_skill": wf_gbm.pooled.get("brier_skill")},
                   "reliability": [{"bin": f"{r.get('lo', r.get('bin_lo', 0)):.2f}-{r.get('hi', r.get('bin_hi', 0)):.2f}"
                                    if isinstance(r.get('lo', r.get('bin_lo')), (int, float)) else str(r.get("bin")),
                                    "n": r.get("n"), "predicted": r.get("mean_pred", r.get("predicted")),
                                    "observed": r.get("observed", r.get("frac_pos"))}
                                   for r in (wf.reliability if isinstance(wf.reliability, list)
                                             else pd.DataFrame(wf.reliability).to_dict("records"))],
                   "gate": {"ungated_total_r": gate.ungated.get("total_r"), "gated_total_r": gate.gated.get("total_r"),
                            "ungated_n": gate.ungated.get("n"), "gated_n": gate.gated.get("n"),
                            "diff_ci": list(gate.diff_total_r_ci) if gate.diff_total_r_ci is not None else None,
                            "selection_ci": list(gate.selection_r_ci) if gate.selection_r_ci is not None else None,
                            "selection_distinguishable": bool(gate.selection_distinguishable),
                            "verdict": gate.verdict}})
    except Exception as e:
        ml.update({"verdict": "unavailable", "detail": f"model stage failed: {type(e).__name__}: {e}"})
        notes.append(f"ML stage failed and was skipped: {e}")
    h5 = bool(wf is not None and wf.has_skill)
    h6 = bool(gate is not None and gate.selection_distinguishable)

    # ---- 5. H2: does the 30-minute trend filter help the retest? ------------------------
    plain = [t for t in shadows if t.signal.strategy == "retest_plain"]
    agree = lambda t: (t.signal.features.get("trend30", 0.0) * t.plan.side) > 0
    df = pd.DataFrame({"day": [int(ctx.day[t.fill_idx]) for t in plain], "r": [t.realised_r for t in plain],
                       "agree": [agree(t) for t in plain]})
    h2 = {"n_agree": int(df.agree.sum()), "n_disagree": int((~df.agree).sum()),
          "mean_r_agree": float(df[df.agree].r.mean()) if df.agree.any() else None,
          "mean_r_disagree": float(df[~df.agree].r.mean()) if (~df.agree).any() else None}
    per_day = df.groupby("day").apply(lambda g: (g[g.agree].r.sum() / max(1, g.agree.sum()))
                                      - (g[~g.agree].r.sum() / max(1, (~g.agree).sum())), include_groups=False)
    h2["diff_ci"] = day_block_ci(per_day)

    # ---- 6. champion rule (pre-registered) ------------------------------------------------
    candidates = []
    for name in names:
        m = research_metrics[name]
        exp, excl3 = m["expectancy"]["usd_per_trade"], m["concentration"].get("net_excl_best_3_days_usd")
        ok = (m["counts"]["completed"] > 0 and exp is not None and exp > 0 and excl3 is not None and excl3 > 0)
        candidates.append({"name": name, "net": m["pnl"]["net_usd"], "expectancy": exp, "excl_best3": excl3,
                           "qualifies": bool(ok)})
    qualified = sorted([c for c in candidates if c["qualifies"]], key=lambda c: -c["net"])
    registry = ModelRegistry(str(ROOT / "checkpoints" / "model_registry.json"))
    if qualified:
        champ_name = qualified[0]["name"]
        champ_reason = (f"Highest research-set net (${qualified[0]['net']}) among strategies with positive expectancy "
                        f"that stays positive without the best 3 days. Provisional: chosen from {len(R)} days.")
    else:
        champ_name = "NO-TRADE"
        champ_reason = ("No strategy had positive net expectancy on the research set that survived removing its "
                        "three best days under the standard profile ($7 round trip, 1-bar delay). "
                        "Doing nothing is the pre-registered champion in that case.")
    use_gate = h5 and h6
    print(f"champion: {champ_name}", flush=True)

    # ---- 7. holdout: touched once, frozen settings ------------------------------------------
    holdout_metrics: dict[str, dict] = {}
    holdout_results: dict[str, BacktestResult] = {}
    for name in names + ["all_combined"]:
        sigs = ctx.signals_for(H, None if name == "all_combined" else name)
        res = backtest(ctx, sigs, H, std)
        m = compute_metrics(res.trades, START_EQUITY_CENTS, f"{name}|holdout|c700|d1", "historical_oos", H)
        holdout_metrics[name], holdout_results[name] = m, res
        strategies_rows.append(row_from_metrics(name, "holdout", m, len(sigs), len(res.rejections)))
        key = f"{name}|holdout"
        curves[key] = equity_curve(res.trades)
        exits[key] = {k: v["n"] for k, v in m["by_exit_reason"].items()}
        add_audit(res, std, H, sigs)
        persist(key, "historical_oos", std, res, sigs)
        for cost in COSTS_CENTS:
            for delay in DELAYS:
                if (cost, delay) == (700, 1):
                    r2 = res
                else:
                    r2 = backtest(ctx, sigs, H, standard_profile(cost, delay))
                matrix.append({"strategy": name, "split": "holdout", "cost": cost / 100, "delay": delay,
                               "completed": len(r2.trades),
                               "win_rate": (sum(t.win for t in r2.trades) / len(r2.trades)) if r2.trades else None,
                               "net": r2.net_cents / 100})

    if champ_name == "NO-TRADE":
        headline = {"label": "NO-TRADE champion on holdout", "split": "holdout", "completed": 0, "wins": 0,
                    "win_rate": None, "wilson": [None, None], "net": 0.0, "expectancy": None, "profit_factor": None,
                    "payoff": None, "planned_rr": None, "max_dd": 0.0, "marked_dd": 0.0, "official_120k_win_rate": 0.0}
    else:
        hm = holdout_metrics[champ_name]
        rr = row_from_metrics(champ_name, "holdout", hm, 0, 0)
        headline = {"label": f"{champ_name} on holdout (frozen, evaluated once)", "split": "holdout",
                    **{k: rr[k] for k in ("completed", "wins", "win_rate", "wilson", "net", "expectancy",
                                          "profit_factor", "payoff", "planned_rr", "max_dd", "marked_dd")},
                    "official_120k_win_rate": hm["official_120k"]["official_winrate"]}

    cfg_dict = {"strategy": champ_name, "profile": "c700_d1", "min_rr": 3.0, "gate": use_gate}
    vid = registry.register_challenger(cfg_dict, CODE_VERSION, ctx.dataset_hash,
                                       notes=f"cycle 001 pre-registered champion rule -> {champ_name}")
    champ_evidence = None
    if champ_name != "NO-TRADE":
        last_days = ctx.research_days[-max(5, len(ctx.research_days) // 4):]
        recent = sum(t.net_pnl_cents for t in research_results[champ_name].trades
                     if int(ctx.day[t.entry_idx]) in set(int(x) for x in last_days))
        champ_evidence = evidence_from_metrics(research_metrics[champ_name], recent_period_net_cents=recent,
                                               max_contracts=5, risk_fraction=0.005)
    registry_status = "ok"
    if registry.current_champion() is None:
        try:
            if champ_evidence is None:
                # max_contracts / risk_fraction record the pre-registered risk budget a challenger
                # may not exceed (rule 15); they are not usage figures.
                registry.bootstrap_no_trade_champion(vid, champ_reason, max_contracts=5, risk_fraction=0.005)
            else:
                registry.bootstrap_first_champion(vid, champ_evidence, champ_reason)
        except Exception as e:  # recorded in the results file, never silently ignored
            registry_status = f"bootstrap failed: {e}"
    elif registry.current_champion().get("version_id") != vid:
        registry_status = "existing champion kept; this version stays a challenger"

    # ---- 7b. edge diagnostics: is there ANY evidence of skill before costs? ------------------
    def edge_diag(trades: list[Trade], days: list[int]) -> dict:
        n = len(trades)
        if n == 0:
            return {"n": 0}
        exp = [t.plan.risk_ticks / (t.plan.risk_ticks + t.plan.reward_ticks + std.target_fill_through_ticks) for t in trades]
        e = float(np.mean(exp))
        obs = sum(t.exit_reason == "target" for t in trades) / n
        se = math.sqrt(sum(x * (1 - x) for x in exp)) / n
        per_day = pd.Series(0.0, index=pd.Index(days))
        for t in trades:
            per_day[int(ctx.day[t.fill_idx])] += t.pnl_ticks
        ci = day_block_ci(per_day)
        return {"n": n, "target_rate_observed": obs, "target_rate_random_walk": e,
                "z_vs_random_walk": (obs - e) / se if se > 0 else None,
                "pre_cost_ticks_per_day": ci, "pre_cost_ticks_per_trade": float(np.mean([t.pnl_ticks for t in trades]))}
    edge_rows = []
    for split, results, days in (("research", research_results, R), ("holdout", holdout_results, H)):
        for name in names + ["all_combined"]:
            edge_rows.append({"strategy": name, "split": split, **edge_diag(results[name].trades, days)})

    # ---- 8. hypotheses -----------------------------------------------------------------------
    pos = [c["name"] for c in candidates if c["expectancy"] is not None and c["expectancy"] > 0]
    mono = []
    for name in names:
        nets = [next(x["net"] for x in matrix if x["strategy"] == name and x["split"] == "research"
                     and x["cost"] == 7.0 and x["delay"] == d) for d in DELAYS]
        mono.append((name, nets, nets[0] >= nets[1] >= nets[2]))
    allm = research_metrics["all_combined"]
    disc = sum(v["n"] for k, v in allm["by_exit_reason"].items() if k in ("time", "session_flat"))
    hyp = [
        {"id": "H1", "statement": "Each baseline strategy has positive net expectancy on the research set ($7, 1-bar delay).",
         "result": "supported" if len(pos) == len(names) else "not supported",
         "evidence": f"{len(pos)} of {len(names)} strategies positive: {pos or 'none'}. " +
                     "; ".join(f"{c['name']} ${c['expectancy']}/trade" for c in candidates)},
        {"id": "H2", "statement": "The 30-minute trend filter improves the breakout-retest.",
         "result": ("supported" if (h2["diff_ci"]["lo"] or -1) > 0 else
                    "not supported" if (h2["diff_ci"]["hi"] if h2["diff_ci"]["hi"] is not None else 1) < 0 else "inconclusive"),
         "evidence": f"Mean R with trend agreement {_r(h2['mean_r_agree'])} (n={h2['n_agree']}) vs without "
                     f"{_r(h2['mean_r_disagree'])} (n={h2['n_disagree']}); per-day difference "
                     f"{_r(h2['diff_ci']['mean'])} with 95% day-block interval [{_r(h2['diff_ci']['lo'])}, {_r(h2['diff_ci']['hi'])}]."},
        {"id": "H3", "statement": "Profit declines monotonically with entry delay 0 → 1 → 2 bars.",
         "result": "supported" if all(x[2] for x in mono) else "not supported" if not any(x[2] for x in mono) else "inconclusive",
         "evidence": "; ".join(f"{n}: {v}" for n, v, _ in mono) + f". Monotone for {sum(x[2] for x in mono)} of {len(mono)}."},
        {"id": "H4", "statement": "Realised payoff is far below the planned 3:1 because most trades end in time/session exits.",
         "result": "inconclusive",
         "evidence": f"All strategies combined: planned RR {allm['reward_risk']['planned_rr_mean']:.2f}, realised payoff "
                     f"{_r(allm['reward_risk']['realised_payoff_ratio'], 2)}, target hit rate {_r(allm['exits']['target_hit_rate'])}, "
                     f"time/session exits {disc} of {allm['counts']['completed']}."},
        {"id": "H5", "statement": "A walk-forward trade-quality model has detectable skill on research-set candidates.",
         "result": "supported" if h5 else ("inconclusive" if wf is None else "not supported"),
         "evidence": f"{ml.get('verdict')}: AUC {_r(ml.get('auc'))} CI {_r(ml.get('auc_ci'))}, Brier skill {_r(ml.get('brier_skill'))}, "
                     f"n tested {ml.get('n_tested')}."},
        {"id": "H6", "statement": "Gating trades with that model improves total R out of fold.",
         "result": "supported" if h6 else ("inconclusive" if gate is None else "not supported"),
         "evidence": (ml.get("gate") or {}).get("verdict", "unavailable")},
    ]
    payoff = allm["reward_risk"]["realised_payoff_ratio"]
    if payoff is not None:
        share = disc / max(1, allm["counts"]["completed"])
        hyp[3]["result"] = "supported" if (payoff < 2.0 and share > 0.5) else "not supported"
        hyp[3]["evidence"] += (" The payoff part " + ("holds" if payoff < 2.0 else "does not hold") +
                               "; the 'most trades end in time exits' part " + ("holds." if share > 0.5 else "does not hold."))

    # ---- 9. mistake analysis + journal (hindsight labelled, analysis only) ----------------------
    journal, mistakes = [], Counter()
    mistake_net: dict[str, float] = {}
    tid = 0
    for split, results in (("research", research_results), ("holdout", holdout_results)):
        for name in names:
            for t in results[name].trades:
                cls = classify_trade(trade_dict_for_classifier(t), post_exit_path(ctx, t))
                cat = cls.get("category", "unclassified")
                mistakes[cat] += 1
                mistake_net[cat] = mistake_net.get(cat, 0.0) + t.net_pnl_cents / 100
                tid += 1
                journal.append((t, tid, split, cls))
    step = max(1, len(journal) // 240)
    journal_out = [journal_entry(ctx, t, i, sp, cls) for (t, i, sp, cls) in journal[::step]]

    # ---- 10. sizing run on the $10,000 account with the independent risk engine -------------------
    best_name = champ_name if champ_name != "NO-TRADE" else max(candidates, key=lambda c: c["net"])["name"]
    rcfg = RiskConfig.load_default() if hasattr(RiskConfig, "load_default") else RiskConfig()
    engine = RiskEngine(rcfg, START_EQUITY_CENTS)
    sized = backtest(ctx, ctx.signals_for(R + H, best_name), R + H, std, risk=engine)
    rstate = engine.state()
    risk_block = {"status": rstate.get("status", "unknown"),
                  "config": {k: v for k, v in (rcfg.__dict__ if hasattr(rcfg, "__dict__") else {}).items()},
                  "events": len(engine.events), "sized_run": {
                      "strategy": best_name, "note": "research + holdout days, integer contracts, all risk limits active "
                                                     "(diagnostic of the risk engine, not a performance claim)",
                      "trades": len(sized.trades), "net": sized.net_cents / 100,
                      "refused": sum(1 for r in sized.rejections if r.reason == "risk_refused"),
                      "end_equity": rstate.get("equity_cents", START_EQUITY_CENTS + sized.net_cents) / 100}}

    # ---- 11. Monte Carlo (resampled; NOT independent evidence) --------------------------------------
    mc_trades = research_results[best_name].trades
    days_in = days_from_trades(mc_trades, R)
    mc = run_account_paths(days_in, args.mc_paths, start_equity_cents=START_EQUITY_CENTS,
                           target_equity_cents=50_000_000, risk_fraction=0.005, max_contracts=5,
                           margin_per_contract_cents=250_000, daily_loss_limit_fraction=0.02,
                           horizon_days=252, mean_block_days=3.0, seed=7, max_seconds=args.mc_seconds,
                           trading_days=R, label=f"{best_name} research trades, 252-day paths")
    ch = challenge_10k_to_500k(days_in, 2000, risk_fraction=0.005, max_contracts=5, margin_per_contract_cents=250_000,
                               daily_loss_limit_fraction=0.02, max_seconds=60, trading_days=R)
    eid = store.start_experiment("monte_carlo_account_paths", {"paths": mc.get("bootstrap_paths")}, ctx.dataset_hash,
                                 CODE_VERSION, "monte_carlo")
    store.record_research_run(eid, unique_market_dates=mc.get("unique_historical_days", 0), unique_signals=0,
                              unique_trades=mc.get("unique_historical_trades", 0),
                              simulated_scenarios=int(mc.get("simulated_path_days", 0)),
                              bootstrap_paths=int(mc.get("bootstrap_paths", 0)))
    pct = mc.get("ending_equity_usd_percentiles", {})
    mc_block = {"category": "monte_carlo", "strategy": best_name, "bootstrap_paths": mc.get("bootstrap_paths"),
                "simulated_path_days": mc.get("simulated_path_days"), "simulated_trade_events": mc.get("simulated_trade_events"),
                "unique_historical_days": mc.get("unique_historical_days"),
                "unique_historical_trades": mc.get("unique_historical_trades"),
                "p_target": mc.get("p_target"), "p_ruin": mc.get("p_ruin"), "p_drawdown_breach": mc.get("p_drawdown_breach"),
                "ending_equity_percentiles": {k.lstrip("p"): v for k, v in pct.items()},
                "max_drawdown_usd_percentiles": mc.get("max_drawdown_usd_percentiles"),
                "complete": mc.get("complete"), "elapsed_s": (mc.get("run") or {}).get("elapsed_seconds"),
                "path_days_per_second": (mc.get("run") or {}).get("path_days_per_second"),
                "horizon_days": 252, "assumptions": mc.get("assumptions"),
                "note": mc.get("disclaimer"),
                "challenge": {"bootstrap_paths": ch.get("bootstrap_paths"), "horizon_trades": ch.get("horizon_trades"),
                              "p_target": (ch.get("base") or {}).get("p_target"), "p_ruin": (ch.get("base") or {}).get("p_ruin"),
                              "years_needed_at_historical_frequency": ch.get("years_needed_at_252_sessions"),
                              "historical_input": ch.get("historical_input"), "warnings": ch.get("warnings")}}

    # ---- 12. synthetic null-market engineering check (separate category) ------------------------------
    syn = make_bars(days=40, seed=101)
    sctx = build_context(syn)
    syn_rows = []
    for name in names:
        res = backtest(sctx, sctx.signals_for(sctx.tradable_days, name), sctx.tradable_days, standard_profile(0, 0))
        tk = np.array([t.pnl_ticks for t in res.trades], float)
        syn_rows.append({"strategy": name, "trades": len(tk), "mean_ticks_before_costs": float(tk.mean()) if len(tk) else None,
                         "std_error": float(tk.std(ddof=1) / math.sqrt(len(tk))) if len(tk) > 1 else None})
    eid = store.start_experiment("synthetic_null_market", {"days": 40, "seed": 101}, sctx.dataset_hash, CODE_VERSION,
                                 "synthetic_stress")
    store.record_research_run(eid, unique_market_dates=0, unique_signals=len(sctx.signals),
                              unique_trades=0, simulated_scenarios=sum(r["trades"] for r in syn_rows),
                              notes="synthetic martingale; not market evidence")

    # ---- 13. sessions, knowledge, calendar -----------------------------------------------------------
    lab = session_labels(bars.ts)
    sdf = pd.DataFrame({"s": lab, "range": (bars.h - bars.l), "v": bars.v})
    session_stats = [{"session": s, "bars": int(len(g)), "mean_range_ticks": round(float(g.range.mean()), 2),
                      "mean_volume": round(float(g.v.mean()), 1)} for s, g in sdf.groupby("s")]
    try:
        vault = VaultIndex.load_or_build(cache=ROOT / "data" / "processed" / "vault_index.json")
        kstats = vault.stats()
    except Exception as e:
        kstats = {"notes": None, "error": str(e)}
    cal = calendar_status(load_fomc()).to_dict()

    # ---- 14. counts, learning notes, benchmark audit ---------------------------------------------------
    uniq_trades = sum(len(research_results[n].trades) + len(holdout_results[n].trades) for n in names)
    counts = {"unique_market_dates": len(ctx.tradable_days), "unique_signals": len(ctx.signals),
              "unique_trades": uniq_trades, "training_examples": len(shadows),
              "simulated_scenarios": int(mc.get("simulated_path_days", 0)) + sum(r["trades"] for r in syn_rows),
              "bootstrap_paths": int(mc.get("bootstrap_paths", 0)),
              "strategy_profile_evaluations": evaluations_counted,
              "expected_max_tstat_from_luck": round(float(expected_max_tstat(max(2, evaluations_counted))), 2)}
    try:
        ba = json.loads((ROOT / "reports" / "benchmark_audit.json").read_text())
    except Exception:
        ba = None
    best_res = max(candidates, key=lambda c: c["net"])
    worst_res = min(candidates, key=lambda c: c["net"])
    tot_cost = sum(research_metrics[n]["pnl"]["total_costs_usd"] for n in names)
    tot_before = sum(research_metrics[n]["pnl"]["before_costs_usd"] for n in names)
    learning = [
        f"Research set ({len(R)} days): the six strategies together made ${tot_before:,.2f} before costs and paid "
        f"${tot_cost:,.2f} in costs at $7 per round trip.",
        f"Best research strategy: {best_res['name']} (${best_res['net']:,.2f}); worst: {worst_res['name']} (${worst_res['net']:,.2f}).",
        f"Targets were reached on {allm['exits']['target_hit_rate']:.1%} of combined research trades; realised payoff "
        f"{allm['reward_risk']['realised_payoff_ratio']:.2f} against a planned {allm['reward_risk']['planned_rr_mean']:.2f}.",
        f"Trade-quality model: {ml.get('verdict')}.",
        f"Same-bar ambiguity affected {sb['ambiguous_trades']} research trades; assuming target-first instead of "
        f"stop-first would change combined net from ${sb['net_stop_first']:,.2f} to ${sb['net_target_first']:,.2f}.",
        f"{evaluations_counted} strategy/profile evaluations were run on the research set; luck alone would be expected "
        f"to produce a best t-statistic near {counts['expected_max_tstat_from_luck']}.",
    ]
    er, eh = (next(x for x in edge_rows if x["strategy"] == "all_combined" and x["split"] == sp) for sp in ("research", "holdout"))
    learning.insert(3, f"Skill check against a random walk: targets were hit {er['target_rate_observed']:.1%} of the time on the "
                       f"research set against {er['target_rate_random_walk']:.1%} expected with no skill at all "
                       f"(z = {er['z_vs_random_walk']:.2f}); holdout {eh['target_rate_observed']:.1%} vs "
                       f"{eh['target_rate_random_walk']:.1%} (z = {eh['z_vs_random_walk']:.2f}).")
    tests = {"summary": "skipped"} if args.skip_tests else tests_status()

    # ---- 15. write outputs ---------------------------------------------------------------------------------
    store.audit_append({"event": "cycle_end", "champion": champ_name, "unique_trades": uniq_trades})
    chain_ok = bool(store.audit_verify())
    if args.dataset == "hf_es":
        from collections import Counter as _Counter
        why_counts = _Counter(w.split(" (")[0] for w in ctx.excluded_days.values())
        dq_flags = [f"{len(ctx.excluded_days)} trading days excluded: " +
                    "; ".join(f"{n} × {w}" for w, n in why_counts.most_common()) +
                    ". The full list is in results_full.json.",
                    "Third-party file from a Hugging Face mirror; original vendor unknown; no licence; "
                    "not an official CME feed.",
                    "ES prices evaluated with MES contract economics: a proxy, not MES fills.",
                    "Coverage is patchy: whole weeks and months are missing. Contract rolls are identified "
                    "exactly from the file's contract identifiers.",
                    sealed_note]
    else:
        dq_flags = [f"{len(ctx.excluded_days)} trading days excluded: " +
                    "; ".join(f"{fmt(d)} ({why})" for d, why in sorted(ctx.excluded_days.items())),
                    "Third-party file of stated TopstepX origin; no licence; not an official CME feed.",
                    "Unadjusted continuous front-month series with a contract roll in the 13–15 March 2026 weekend break; "
                    "positions are flat across every break, but multi-day price levels just after the roll are distorted."]
    if research_metrics["all_combined"]["pnl"]["net_usd"] <= -10000.0:
        notes.append("Run at one contract with no risk engine, the combined research book lost more than the entire "
                     "$10,000 starting balance. An account traded this way would have been wiped out.")
    data_block = {"symbol": "MES", "source": bars.source, "provenance_note": provenance_note or "Third-party, unverified (GitHub mirror of "
                  "TopstepX/ProjectX data). Preliminary evidence only.", "first": fmt(ctx.tradable_days[0]),
                  "last": fmt(ctx.tradable_days[-1]), "trading_days": len(ctx.tradable_days), "bars": len(bars),
                  "quality_flags": dq_flags, "synthetic": False, "dataset_hash": ctx.dataset_hash}
    dashboard = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cycle": args.cycle,
        "banner": "PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE", "data": data_block,
        "account": {"start_equity": 10000.0, "target_equity": 500000.0, "official_trades_target": 120000},
        "champion": {"name": champ_name, "status": "provisional", "reason": champ_reason},
        "headline": headline,
        "splits": {"research": {"first": fmt(R[0]), "last": fmt(R[-1]), "days": len(R)},
                   "holdout": {"first": fmt(H[0]), "last": fmt(H[-1]), "days": len(H)}},
        "strategies": strategies_rows, "scenario_matrix": matrix, "equity_curves": curves, "daily_pnl": daily,
        "exit_reasons": exits, "trades": journal_out, "ml": ml, "hypotheses": hyp,
        "benchmark_audit": ({"summary": ba.get("plain_summary") or ba.get("summary") or ba.get("conclusions"),
                             "rows": ba.get("rows") or ba.get("benchmarks")} if isinstance(ba, dict) else None),
        "monte_carlo": mc_block, "same_bar": sb,
        "audit": {**audit_total, "findings": audit_total["findings"][:10], "audit_chain_ok": chain_ok},
        "risk": risk_block, "research_counts": counts,
        "learning": {"notes": learning + notes + ([sealed_note] if sealed_note else []),
                     "mistakes": [{"category": k, "count": v, "net": round(mistake_net[k], 2)}
                                  for k, v in mistakes.most_common()]},
        "session_stats": session_stats, "knowledge": kstats,
        "news": {"available": False, "note": "No live news feed in this environment. " + cal.get("note", ""),
                 "calendar": cal},
        "synthetic_null_check": syn_rows, "edge_diagnostics": edge_rows,
        "system": {"cpu_count": os.cpu_count(), "load_avg": list(os.getloadavg()),
                   "db_size_mb": round(store_path.stat().st_size / 1e6, 2), "tests_passed": tests.get("passed"),
                   "tests_failed": tests.get("failed"), "tests_summary": tests.get("summary"),
                   "runtime_seconds": round(time.time() - t_start, 1)},
    }
    full = {"dashboard": dashboard, "research_metrics": research_metrics, "holdout_metrics": holdout_metrics,
            "candidates": candidates, "h2": h2, "data_quality": dq, "growth_requirements": growth_requirements(),
            "challenge": ch, "monte_carlo_full": mc, "ml_full": (wf.to_dict() if wf is not None and hasattr(wf, "to_dict") else None),
            "excluded_days": {str(k): v for k, v in ctx.excluded_days.items()}, "timings": ctx.timings,
            "registry": {"status": registry_status, "version_id": vid,
                         "champion_version": (registry.current_champion() or {}).get("version_id")}}

    def dump(path: Path, obj) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o), allow_nan=False
                                  if False else True, indent=1))
        os.replace(tmp, path)

    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            f = float(o)
            return f if math.isfinite(f) else None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return clean(o.tolist())
        return o

    dump(out / "results_full.json", clean(full))
    try:
        from mesone.knowledge.writer import write_cycle_notes
        write_cycle_notes(clean(dashboard), cycle=args.cycle)
    except Exception as e:                                  # the vault must never break a research run
        print(f"vault write skipped: {e}", flush=True)
    dump(out / "dashboard_data.json", clean(dashboard))          # this cycle's own copy, kept for good
    dump(ROOT / "reports" / "dashboard_data.json", clean(dashboard))   # "latest", overwritten each cycle
    print(json.dumps(clean({"champion": champ_name, "headline": headline, "counts": counts, "audit": audit_total["failed"],
                            "tests": tests.get("summary"), "runtime_s": round(time.time() - t_start, 1)}), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
