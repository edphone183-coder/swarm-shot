"""Cycle 030: build paper/meta_training.csv (1.5x-stop RSI(2) trades on four markets with decision-time features)."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from mesone.paper.meta import FEATS, feature_frame
from mesone.pipeline.run_meta_label import vix
from mesone.pipeline.run_portfolio import IDX, run
from mesone.pipeline.run_rsi2_markets_news import history

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    v, _ = vix()
    with ProcessPoolExecutor(max_workers=4) as ex:
        trades = dict(zip(IDX, ex.map(run, [(m, 1.5) for m in IDX])))
    rows = []
    for m in IDX:
        sym, _, tick = IDX[m]
        f = feature_frame(history(sym, tick)[0], v)
        rows += [{"market": m, "decided": t["decided"], "exit_date": t["exit_date"], "r": t["net_usd"] / t["risk_usd"],
                  "net_usd": t["net_usd"], **{k: float(f.loc[t["decided"], k]) for k in FEATS}} for t in trades[m]]
    df = pd.DataFrame(rows).sort_values(["decided", "market"])
    df.to_csv(ROOT / "paper" / "meta_training.csv", index=False)
    print(len(df), "rows;", df.dropna().shape[0], "complete;", df.decided.min(), df.decided.max())
    return 0


if __name__ == "__main__":
    sys.exit(main())
