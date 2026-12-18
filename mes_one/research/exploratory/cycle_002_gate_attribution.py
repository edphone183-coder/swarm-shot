"""EXPLORATORY, POST HOC — not pre-registered. Cycle 002, research set only.

Question: pre-registered test R5 came back positive (the trade-quality gate beat a random gate of
the same size, measured in R). Is that market skill, or is it cost geometry?

Cost geometry: R is net P&L divided by net risk. A no-skill trade loses its costs on average, and
$7 is a much larger share of a tight stop than of a wide one. A model that only learns "prefer wide
stops" therefore raises mean R without predicting anything about price.

The check: measure the same selection effect in pre-cost TICKS, which costs and stop width cannot
flatter, and see how much of the model's ranking is reproduced by bracket geometry alone.

Usage: python -m research.exploratory.cycle_002_gate_attribution  (writes reports/cycle_002/gate_attribution.json)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from mesone.data.hf_es import load_hf_es
from mesone.evaluation import stationary_bootstrap_ci
from mesone.features import PRICE_LEVEL_COLUMNS
from mesone.models import build_dataset, select_threshold_nested, walk_forward
from mesone.pipeline.context import build_context, standard_profile
from mesone.pipeline.run_cycle import shadow_trades

ROOT = Path(__file__).resolve().parents[2]


def day_block_selection_ci(day: np.ndarray, value: np.ndarray, kept: np.ndarray, seed: int = 0) -> dict:
    """CI for: total(value | kept) - keep_fraction * total(value), resampling whole days."""
    df = pd.DataFrame({"day": day, "v": value, "k": kept.astype(float)})
    g = df.groupby("day", sort=True)
    per = pd.DataFrame({"all": g["v"].sum(), "kept": (df["v"] * df["k"]).groupby(df["day"]).sum(),
                        "n": g["v"].size(), "nk": g["k"].sum()})
    a = per.to_numpy()
    rng = np.random.default_rng(seed)
    n = len(a)
    stats = []
    for _ in range(4000):
        idx = np.empty(n, dtype=np.int64)
        i = 0
        while i < n:                                   # stationary bootstrap, mean block 3 days
            start = rng.integers(n)
            length = min(rng.geometric(1 / 3.0), n - i)
            idx[i:i + length] = (start + np.arange(length)) % n
            i += length
        s = a[idx].sum(axis=0)
        stats.append(s[1] - (s[3] / s[2]) * s[0])
    tot = a.sum(axis=0)
    point = tot[1] - (tot[3] / tot[2]) * tot[0]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"point": float(point), "lo": float(lo), "hi": float(hi)}


def main() -> int:
    hf = load_hf_es()
    ctx = build_context(hf.bars, known_excluded=hf.excluded)
    R = ctx.research_days
    std = standard_profile(700, 1)
    sigs = [s for s in ctx.signals_for(R) if s.strategy != "trend_retest"]
    shadows = shadow_trades(ctx, sigs, R, std)
    ds = build_dataset(shadows, on_forbidden="drop")
    X = ds.X.drop(columns=[c for c in ds.X.columns if c in set(PRICE_LEVEL_COLUMNS)], errors="ignore")
    kw = dict(n_splits=4, embargo_days=1, min_train_days=14)
    wf = walk_forward(X, ds.y, ds.r, ds.day, model="logit", **kw)
    gate = select_threshold_nested(X, ds.y, ds.r, ds.day, model="logit", **kw)
    assert len(shadows) == len(ds.y), "dataset rows must align with the shadow trades"

    strat = np.array([t.signal.strategy for t in shadows])
    risk = np.array([t.plan.risk_ticks for t in shadows], dtype=float)
    reward = np.array([t.plan.reward_ticks for t in shadows], dtype=float)
    cost_share = np.array([t.cost_cents / t.plan.net_risk_cents for t in shadows])
    pre_ticks = np.array([t.pnl_ticks for t in shadows], dtype=float)
    pre_r_gross = pre_ticks / risk                       # pre-cost P&L in units of the stop distance
    p_rw = risk / (risk + reward)                        # no-skill chance of target before stop
    y, r, day = np.asarray(ds.y), np.asarray(ds.r), np.asarray(ds.day)
    tested, kept = gate.tested, gate.mask
    T = tested

    def block(mask):
        return {"n": int(mask.sum()), "mean_risk_ticks": float(risk[mask].mean()),
                "mean_cost_share_of_risk": float(cost_share[mask].mean()),
                "win_rate": float(y[mask].mean()), "no_skill_win_rate": float(p_rw[mask].mean()),
                "mean_r_net": float(r[mask].mean()), "mean_pre_cost_ticks": float(pre_ticks[mask].mean()),
                "mean_pre_cost_r_gross": float(pre_r_gross[mask].mean()),
                "strategy_mix": {k: int(v) for k, v in pd.Series(strat[mask]).value_counts().items()}}

    ok = wf.tested & np.isfinite(wf.oof_proba)
    out = {
        "label": "EXPLORATORY, POST HOC. Research set of cycle 002 only. Not a pre-registered result.",
        "tested_all": block(T), "gate_kept": block(kept), "gate_skipped": block(T & ~kept),
        "selection_effect": {
            "net_R (the pre-registered measure)": day_block_selection_ci(day[T], r[T], kept[T]),
            "pre_cost_ticks": day_block_selection_ci(day[T], pre_ticks[T], kept[T]),
            "pre_cost_R_gross": day_block_selection_ci(day[T], pre_r_gross[T], kept[T]),
        },
        "auc": {
            "model_oof": float(roc_auc_score(y[ok], wf.oof_proba[ok])),
            "geometry_only (no-skill win chance from stop and target distance)": float(roc_auc_score(y[ok], p_rw[ok])),
            "stop_distance_only": float(roc_auc_score(y[ok], risk[ok])),
            "model_oof_within_strategy": {s: (float(roc_auc_score(y[ok & (strat == s)], wf.oof_proba[ok & (strat == s)]))
                                              if len(set(y[ok & (strat == s)])) == 2 else None)
                                          for s in sorted(set(strat))},
            "n_within_strategy": {s: int((ok & (strat == s)).sum()) for s in sorted(set(strat))},
        },
        "rank_correlation_of_model_score_with": {
            "stop_distance": float(pd.Series(wf.oof_proba[ok]).corr(pd.Series(risk[ok]), method="spearman")),
            "no_skill_win_chance": float(pd.Series(wf.oof_proba[ok]).corr(pd.Series(p_rw[ok]), method="spearman")),
        },
    }
    # pre-cost profit per day of the kept book, with a day-block interval
    days_all = np.array(sorted(set(int(d) for d in day[T])))
    per_day = pd.Series(pre_ticks[kept], index=day[kept]).groupby(level=0).sum().reindex(days_all, fill_value=0.0)
    ci = stationary_bootstrap_ci(per_day.to_numpy(), np.mean, n_boot=4000, mean_block=3.0, seed=1)
    out["gate_kept_pre_cost_ticks_per_day"] = {"mean": float(per_day.mean()), "lo": float(ci["lo"]), "hi": float(ci["hi"])}
    (ROOT / "reports" / "cycle_002" / "gate_attribution.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
