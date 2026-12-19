"""Learning layer for the RSI(2) paper rule (research/PREREGISTRATION_cycle_030.md, from cycle 027).

Gradient boosting predicts, at an entry signal, whether the trade will win; the signal is skipped when the predicted
chance is below the training trades' break-even win rate. It is refitted once per calendar year on trades that
exited before 1 January: the historical table `paper/meta_training.csv` plus the main RSI(2) ledgers' own closed
paper trades (`paper/meta_paper_rows.csv`). It can only skip an entry. Missing data -> the signal is skipped (fail
closed) and logged.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from mesone.daily.pullback import rsi

FEATS = ["rsi2", "dist_trend", "vol_regime", "ret5", "dist_low20", "vix", "vix_stretch"]
SEED, MIN_TRAIN = 2026, 150
TRAINING = "meta_training.csv"
PAPER_ROWS = "meta_paper_rows.csv"


def feature_frame(h: pd.DataFrame, vix: pd.Series) -> pd.DataFrame:
    """Decision-time features for every row of `h` (columns date,o,h,l,c), using that row and earlier rows only."""
    h = h.reset_index(drop=True)
    c, hi, lo = h.c.astype(float), h.h.astype(float), h.l.astype(float)
    ur = (hi - lo).rolling(20, min_periods=20).median() / c
    f = pd.DataFrame({"date": h.date, "rsi2": rsi(c), "dist_trend": c / c.rolling(200, min_periods=100).mean() - 1,
                      "vol_regime": ur / ur.rolling(250, min_periods=100).median(), "ret5": c / c.shift(5) - 1,
                      "dist_low20": c / lo.rolling(20, min_periods=20).min() - 1})
    vv = vix.reindex(f.date).ffill(limit=3).to_numpy(dtype=float)     # same-day VIX close (published before 17:00 ET)
    f["vix"] = vv
    f["vix_stretch"] = vv / pd.Series(vv).rolling(10, min_periods=10).mean().to_numpy() - 1
    return f.set_index("date")


def training_rows(d: Path, year: int) -> pd.DataFrame:
    parts = [pd.read_csv(d / n, dtype={"decided": str, "exit_date": str}) for n in (TRAINING, PAPER_ROWS) if (d / n).exists()]
    df = pd.concat(parts, ignore_index=True).drop_duplicates(["market", "decided"]) if parts else pd.DataFrame()
    return df[df.exit_date < f"{year}-01-01"].dropna(subset=FEATS) if len(df) else df


class Layer:
    def __init__(self, d: Path, year: int):
        from sklearn.ensemble import HistGradientBoostingClassifier
        tr = training_rows(d, year)
        if len(tr) < MIN_TRAIN:
            raise ValueError(f"only {len(tr)} training trades")
        w, l = tr.r[tr.r > 0].mean(), -tr.r[tr.r <= 0].mean()
        self.breakeven = float(l / (w + l))
        self.model = HistGradientBoostingClassifier(max_depth=3, max_iter=100, random_state=SEED).fit(
            tr[FEATS].to_numpy(), (tr.r > 0).astype(int).to_numpy())
        self.n_train, self.year = len(tr), year

    def prob(self, x: np.ndarray) -> float:
        return float(self.model.predict_proba(x.reshape(1, -1))[0, 1])


def make_filter(d: Path, vix: pd.Series):
    layers: dict[int, Layer] = {}

    def flt(market: str, upto: pd.DataFrame, day: str):
        y = int(day[:4])
        try:
            if y not in layers:
                layers[y] = Layer(d, y)
            x = feature_frame(upto[["date", "o", "h", "l", "c"]], vix).iloc[-1][FEATS].to_numpy(dtype=float)
        except Exception as e:                                         # fail closed
            return False, {"why": f"(unavailable: {e})"}
        if not np.all(np.isfinite(x)):
            return False, {"why": "(features unavailable)", "features": dict(zip(FEATS, map(_r, x)))}
        lay = layers[y]; p = lay.prob(x)
        keep = p >= lay.breakeven
        return keep, {"p_win": round(p, 4), "breakeven": round(lay.breakeven, 4), "n_train": lay.n_train,
                      "features": dict(zip(FEATS, map(_r, x))),
                      "why": f"(predicted win chance {p:.2f} {'>=' if keep else '<'} break-even {lay.breakeven:.2f})"}
    return flt


def record_paper_rows(d: Path, market: str, main_state: dict, hist: pd.DataFrame, vix: pd.Series) -> int:
    """Append the main RSI(2) ledger's closed paper trades (with decision-time features) to the paper training rows."""
    p = d / PAPER_ROWS
    have = pd.read_csv(p, dtype={"decided": str}) if p.exists() else pd.DataFrame(columns=["market", "decided"])
    done = set(zip(have.market, have.decided))
    new = [t for t in main_state["trades"] if (market, t["decided"]) not in done]
    if not new:
        return 0
    f = feature_frame(hist, vix)
    rows = [{"market": market, "decided": t["decided"], "exit_date": t["exit_date"], "r": t["net_usd"] / t["risk_usd"],
             "net_usd": t["net_usd"], **{k: f.loc[t["decided"], k] for k in FEATS}} for t in new if t["decided"] in f.index]
    if rows:
        pd.concat([have, pd.DataFrame(rows)], ignore_index=True).to_csv(p, index=False)
    return len(rows)


def _r(v: float):
    return round(float(v), 6) if np.isfinite(v) else None
