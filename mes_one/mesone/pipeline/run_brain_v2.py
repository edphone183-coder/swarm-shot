"""Cycle 038: brain v2 challengers vs the current learning layer (research/PREREGISTRATION_cycle_038.md).

    python -m mesone.pipeline.run_brain_v2
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mesone.paper.meta import FEATS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "cycle_038"
FIRST_TEST, MIN_TRAIN, SEED = 2010, 150, 2026
EXTRA = ["breadth", "weekday", "market_code"]
MCODE = {"MES": 0, "MNQ": 1, "MYM": 2, "M2K": 3}


def gbm():
    return HistGradientBoostingClassifier(max_depth=3, max_iter=100, random_state=SEED)


class Ensemble:
    def fit(self, X, y):
        self.ms = [gbm().fit(X, y),
                   RandomForestClassifier(n_estimators=300, max_depth=4, min_samples_leaf=10, random_state=SEED, n_jobs=2).fit(X, y),
                   make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)).fit(X, y)]
        return self

    def predict_proba(self, X):
        return np.mean([m.predict_proba(X) for m in self.ms], axis=0)


BRAINS = {"v1": (gbm, FEATS), "B1_ensemble": (Ensemble, FEATS), "B2_more_context": (gbm, FEATS + EXTRA)}


def load() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "paper" / "meta_training.csv", dtype={"decided": str, "exit_date": str})
    df = df.sort_values(["decided", "market"]).reset_index(drop=True)
    df["breadth"] = df.groupby("decided").market.transform("count")
    df["weekday"] = pd.to_datetime(df.decided).dt.weekday
    df["market_code"] = df.market.map(MCODE)
    df["win"] = (df.r > 0).astype(int)
    return df.dropna(subset=FEATS).reset_index(drop=True)


def max_dd(r: np.ndarray) -> float:
    eq = np.r_[0, np.cumsum(r)]
    return float((np.maximum.accumulate(eq) - eq).max())


def walk(df: pd.DataFrame, mk, feats) -> tuple[pd.Series, pd.Series]:
    keep = pd.Series(True, index=df.index); tested = pd.Series(False, index=df.index)
    for y in range(FIRST_TEST, 2027):
        tr = df[df.exit_date < f"{y}-01-01"]; te = df[df.decided.str[:4] == str(y)]
        if len(tr) < MIN_TRAIN or te.empty:
            continue
        w, l = tr.r[tr.r > 0].mean(), -tr.r[tr.r <= 0].mean()
        p = mk().fit(tr[feats].to_numpy(), tr.win.to_numpy()).predict_proba(te[feats].to_numpy())[:, 1]
        keep[te.index] = p >= l / (w + l); tested[te.index] = True
    return keep, tested


def holm(p: dict) -> dict:
    items = sorted(p.items(), key=lambda kv: kv[1]); n = len(items); out, m = {}, 0.0
    for i, (k, v) in enumerate(items):
        m = max(m, min(1.0, (n - i) * v)); out[k] = m
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    df = load()
    res: dict = {"trades": len(df), "brains": {}}
    for name, (mk, feats) in BRAINS.items():
        keep, tested = walk(df, mk, feats)
        T = df[tested]; K = T[keep[tested]]; S = T[~keep[tested]]
        p = float(stats.ttest_ind(K.r, S.r, equal_var=False, alternative="greater").pvalue) if len(S) > 2 else 1.0
        yrs = K.groupby(K.exit_date.str[:4]).r.sum()
        res["brains"][name] = {"tested": len(T), "kept": len(K), "skipped": len(S),
                               "kept_sum_r": round(float(K.r.sum()), 2), "kept_mean_r": round(float(K.r.mean()), 4),
                               "kept_win_pct": round(100 * float(K.win.mean()), 1), "kept_max_dd_r": round(max_dd(K.r.to_numpy()), 2),
                               "skipped_sum_r": round(float(S.r.sum()), 2), "p_kept_better": round(p, 4),
                               "kept_losing_years": int((yrs < 0).sum()), "years": int(len(yrs)),
                               "all_sum_r": round(float(T.r.sum()), 2), "all_max_dd_r": round(max_dd(T.r.to_numpy()), 2)}
    v1 = res["brains"]["v1"]
    adj = holm({k: res["brains"][k]["p_kept_better"] for k in ("B1_ensemble", "B2_more_context")})
    for k, ap in adj.items():
        b = res["brains"][k]
        b["holm_p"] = round(ap, 4)
        b["verdict"] = "BETTER BRAIN" if (b["kept_sum_r"] >= v1["kept_sum_r"] and b["kept_max_dd_r"] <= v1["kept_max_dd_r"] and ap < 0.05) else "NOT BETTER"
    passing = [k for k in adj if res["brains"][k]["verdict"] == "BETTER BRAIN"]
    res["added_to_paper"] = max(passing, key=lambda k: res["brains"][k]["kept_sum_r"]) if passing else None
    (OUT / "results.json").write_text(json.dumps(res, indent=1))
    for k, b in res["brains"].items():
        print(k, b)
    print("ADDED", res["added_to_paper"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
