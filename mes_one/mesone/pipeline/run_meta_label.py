"""Cycle 027: meta-labelling layer for the RSI(2) main rule (research/PREREGISTRATION_cycle_027.md)."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mesone.daily.pullback import rsi
from mesone.pipeline.run_portfolio import IDX, run
from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_027"
CACHE = ROOT / "data" / "raw" / "yahoo_futures_daily"
FEATS = ["rsi2", "dist_trend", "vol_regime", "ret5", "dist_low20", "vix", "vix_stretch"]
FIRST_TEST, MIN_TRAIN = 2010, 150


def vix() -> tuple[pd.Series, str]:
    p = CACHE / "VIX_since2000.csv"
    if not p.exists():
        from mesone.paper.fetch import fetch_daily
        fetch_daily("^VIX", 0.01, rng="since2000", drop_bad=True).to_csv(p, index=False)
    d = pd.read_csv(p, dtype={"date": str})
    return d.set_index("date")["c"], hashlib.sha256(p.read_bytes()).hexdigest()


def features(market: str, v: pd.Series) -> pd.DataFrame:
    sym, _, tick = IDX[market]
    h, _ = history(sym, tick)
    c, hi, lo = h.c, h.h, h.l
    ur = (hi - lo).rolling(20, min_periods=20).median() / c
    f = pd.DataFrame({"date": h.date, "rsi2": rsi(c), "dist_trend": c / c.rolling(200, min_periods=100).mean() - 1,
                      "vol_regime": ur / ur.rolling(250, min_periods=100).median(), "ret5": c / c.shift(5) - 1,
                      "dist_low20": c / lo.rolling(20, min_periods=20).min() - 1})
    vv = v.reindex(f.date).ffill(limit=3).to_numpy()            # same-day VIX close (published before 17:00 ET)
    f["vix"] = vv
    f["vix_stretch"] = vv / pd.Series(vv).rolling(10, min_periods=10).mean().to_numpy() - 1
    return f.set_index("date")


def max_dd(r: np.ndarray) -> float:
    eq = np.r_[0, np.cumsum(r)]
    return float((np.maximum.accumulate(eq) - eq).max())


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time()
    v, vsha = vix()
    with ProcessPoolExecutor(max_workers=4) as ex:
        trades = dict(zip(IDX, ex.map(run, [(m, 1.5) for m in IDX])))
    rows = []
    for m in IDX:
        f = features(m, v)
        for t in trades[m]:
            rows.append({"market": m, "decided": t["decided"], "exit_date": t["exit_date"], "r": t["net_usd"] / t["risk_usd"],
                         "net_usd": t["net_usd"], **f.loc[t["decided"], FEATS].to_dict()})
    df = pd.DataFrame(rows).sort_values("decided").reset_index(drop=True)
    df["win"] = (df.net_usd > 0).astype(int)
    df = df.dropna(subset=FEATS).reset_index(drop=True)
    models = {"logistic": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)),
              "gbm": lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=100, random_state=2026)}
    res = {"vix": {"source": "Yahoo Finance ^VIX daily (third-party, unverified)", "sha256": vsha, "first": v.index[0], "last": v.index[-1]},
           "trades_with_features": len(df), "by_model": {}}
    for name, mk in models.items():
        keep = pd.Series(True, index=df.index); prob = pd.Series(np.nan, index=df.index); tested = pd.Series(False, index=df.index)
        for y in range(FIRST_TEST, 2027):
            tr = df[df.exit_date < f"{y}-01-01"]; te = df[df.decided.str[:4] == str(y)]
            if len(tr) < MIN_TRAIN or te.empty:
                continue
            w, l = tr.r[tr.r > 0].mean(), -tr.r[tr.r <= 0].mean()
            breakeven = l / (w + l)
            model = mk().fit(tr[FEATS].to_numpy(), tr.win.to_numpy())
            p = model.predict_proba(te[FEATS].to_numpy())[:, 1]
            prob[te.index] = p; keep[te.index] = p >= breakeven; tested[te.index] = True
        T = df[tested]; K = T[keep[tested]]; S = T[~keep[tested]]
        pval = float(stats.ttest_ind(K.r, S.r, equal_var=False, alternative="greater").pvalue) if len(S) > 2 else None
        helps = len(S) > 0 and S.r.sum() < 0 and pval is not None and pval < 0.05 and max_dd(K.r.to_numpy()) <= max_dd(T.r.to_numpy())
        per = {}
        for m in IDX:
            Tm, Km, Sm = T[T.market == m], K[K.market == m], S[S.market == m]
            per[m] = {"all": {"trades": len(Tm), "sum_r": round(Tm.r.sum(), 2), "net_usd": round(Tm.net_usd.sum(), 2), "win_pct": round(100 * Tm.win.mean(), 1) if len(Tm) else None},
                      "kept": {"trades": len(Km), "sum_r": round(Km.r.sum(), 2), "net_usd": round(Km.net_usd.sum(), 2), "win_pct": round(100 * Km.win.mean(), 1) if len(Km) else None},
                      "skipped": {"trades": len(Sm), "sum_r": round(Sm.r.sum(), 2), "net_usd": round(Sm.net_usd.sum(), 2)}}
        res["by_model"][name] = {
            "tested_trades": len(T), "kept": len(K), "skipped": len(S),
            "all": {"sum_r": round(T.r.sum(), 2), "mean_r": round(T.r.mean(), 4), "win_pct": round(100 * T.win.mean(), 1), "max_dd_r": round(max_dd(T.r.to_numpy()), 2), "net_usd": round(T.net_usd.sum(), 2)},
            "kept_stats": {"sum_r": round(K.r.sum(), 2), "mean_r": round(K.r.mean(), 4), "win_pct": round(100 * K.win.mean(), 1), "max_dd_r": round(max_dd(K.r.to_numpy()), 2), "net_usd": round(K.net_usd.sum(), 2)},
            "skipped_stats": {"sum_r": round(S.r.sum(), 2), "mean_r": round(S.r.mean(), 4) if len(S) else None, "win_pct": round(100 * S.win.mean(), 1) if len(S) else None, "net_usd": round(S.net_usd.sum(), 2)},
            "p_kept_better": round(pval, 4) if pval is not None else None,
            "per_market": per, "verdict": ("HELPS" if helps else "NO HELP") if name == "logistic" else "secondary (no verdict)"}
    res["seconds"] = round(time.time() - t0, 1)
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=float))
    for name, d in res["by_model"].items():
        print(name, "tested", d["tested_trades"], "kept", d["kept"], "skipped", d["skipped"])
        print("  all", d["all"]); print("  kept", d["kept_stats"]); print("  skipped", d["skipped_stats"]); print("  p", d["p_kept_better"], d["verdict"])
        for m, x in d["per_market"].items():
            print("   ", m, x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
