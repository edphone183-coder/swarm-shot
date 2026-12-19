"""Honest charts for MES One (simulation only; nothing here trades real money).

Writes PNG charts (matplotlib, Agg, dpi 200) and a README with one plain-English caption per chart to
reports/charts/. Uses only data already on disk: the cached Yahoo daily files in data/raw and the stored results of
cycles 035 and 040.

    python -I -c "import sys; sys.path.insert(0,'<repo>/mes_one'); from mesone.pipeline.make_charts import main; raise SystemExit(main())"

Charts
1. equity_main_vs_tom_futures.png  cumulative R, 2000-2026, four index micro futures, main rule vs turn of month
2. main_rule_by_era.png            main rule yearly total R 1962-2026 with the three eras marked
3. win_rate_vs_profit.png          win % vs total R for the main rule, V2 and every one-change option (cycle 040)
4. zero_wipeout_by_capital.png     % of resampled paths below the start after 1 and 5 years (cycle 035)
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from mesone.pipeline import rule_lab as L  # noqa: E402
from mesone.pipeline.run_rsi2_markets_news import history  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "charts"
SPX_FILE = ROOT / "data" / "raw" / "yahoo_index_daily" / "GSPC_since1950.csv"
C040 = ROOT / "reports" / "cycle_040" / "results.json"
C035 = ROOT / "reports" / "cycle_035" / "results.json"
FUT = {"MES": ("ES=F", 5.0, 0.25), "MNQ": ("NQ=F", 2.0, 0.25), "MYM": ("YM=F", 0.5, 1.0), "M2K": ("RTY=F", 5.0, 0.10)}
DPI = 200

# Reference palette (dataviz skill, light mode). Categorical slots 1-3 are validated all-pairs on white.
SURFACE, INK, INK2 = "#ffffff", "#191919", "#666666"
GRID, AXIS = "#e7e7e7", "#c2c2c2"
S1, S2, S3 = "#257de0", "#f47230", "#00b894"          # blue, orange, aqua
POS, NEG = "#257de0", "#ec4647"                       # diverging poles (gain / loss)
MUTED = "#9c9c9c"                                     # de-emphasis gray for "other options"
BAND = "#f4f4f4"                                      # era / no-trade shading, one step off the surface


def _style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
        "axes.edgecolor": AXIS, "axes.linewidth": 1.0, "axes.labelcolor": INK2, "axes.labelsize": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "xtick.color": INK2, "ytick.color": INK2, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False, "legend.fontsize": 9,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round", "text.parse_math": False,
    })


def _titles(fig, title: str, subtitle: str, y: float = 0.975) -> None:
    fig.text(0.04, y, title, ha="left", va="top", fontsize=14, fontweight="bold", color=INK)
    fig.text(0.04, y - 0.058, subtitle, ha="left", va="top", fontsize=9.5, color=INK2, linespacing=1.45)


def _footer(fig, text: str) -> None:
    fig.text(0.04, 0.018, text, ha="left", va="bottom", fontsize=8, color=INK2, linespacing=1.4)


def _fmt_r(v: float) -> str:
    return f"{v:+.1f} R".replace("-", "\u2212")


def _max_dd(r: np.ndarray) -> float:
    eq = np.r_[0.0, np.cumsum(r)]
    return float((np.maximum.accumulate(eq) - eq).max())


# ---------------------------------------------------------------- data
def futures_trades() -> tuple[list[dict], list[dict]]:
    base, tom = [], []
    for _, (sym, usd, tick) in FUT.items():
        h, _ = history(sym, tick)
        base += L.simulate(h, L.BASE, "futures", usd, tick, start="2000-01-01")
        tom += L.tom(h, 3.0, "futures", usd, tick, start="2000-01-01")
    return base, tom


def spx_cash() -> pd.DataFrame:
    h = pd.read_csv(SPX_FILE, dtype={"date": str})
    return h[h.date >= "1962-01-01"].reset_index(drop=True)          # pre-1962 S&P bars have no real high/low


def _curve(trades: list[dict]) -> pd.Series:
    """Cumulative R by exit date (same-day exits summed), starting at 0."""
    if not trades:
        return pd.Series(dtype=float)
    s = pd.Series([t["r"] for t in trades], index=pd.to_datetime([t["exit_date"] for t in trades])).groupby(level=0).sum()
    return s.sort_index().cumsum()


# ---------------------------------------------------------------- chart 1
def chart_equity(base: list[dict], tom: list[dict]) -> dict:
    both = base + tom
    rows = {}
    fig, ax = plt.subplots(figsize=(10, 5.8))
    fig.subplots_adjust(left=0.07, right=0.80, top=0.80, bottom=0.13)
    series = [("Main rule (RSI(2) pullback)", base, S1), ("Turn of month", tom, S2), ("Both together", both, S3)]
    for k, (name, tr, col) in enumerate(series):
        c = _curve(tr)
        x = [pd.Timestamp("2000-01-01")] + list(c.index)
        y = [0.0] + list(c.values)
        ax.step(x, y, where="post", color=col, linewidth=1.4, label=name, zorder=5 - k)
        r = np.array([t["r"] for t in sorted(tr, key=lambda t: t["exit_date"])])
        rows[name] = {"trades": len(r), "sum_r": float(r.sum()), "win_pct": 100 * float((r > 0).mean()), "max_dd_r": _max_dd(r)}
    ax.axhline(0, color=AXIS, linewidth=1.0, zorder=2)
    ax.set_xlim(pd.Timestamp("2000-01-01"), pd.Timestamp("2027-01-01"))
    ax.set_ylabel("Cumulative R (1 R = the trade's planned risk)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}".replace("-", "\u2212")))
    ax.grid(axis="x", visible=False)
    # direct end labels with leader lines (ends may sit close, so labels go in the right margin)
    ends = sorted(((rows[n]["sum_r"], n, col) for n, _, col in series), reverse=True)
    ylo, yhi = ax.get_ylim()
    gap = 0.11 * (yhi - ylo)
    placed = []
    for v, n, col in ends:
        yl = v if not placed else min(v, placed[-1] - gap)
        placed.append(yl)
        d = rows[n]
        ax.annotate(f"{n}\n{_fmt_r(d['sum_r'])} · {d['trades']} trades\nworst drop {d['max_dd_r']:.1f} R",
                    xy=(pd.Timestamp("2026-12-31"), v), xycoords="data",
                    xytext=(1.015, (yl - ylo) / (yhi - ylo)), textcoords="axes fraction",
                    ha="left", va="center", fontsize=8.5, color=INK, linespacing=1.3,
                    arrowprops=dict(arrowstyle="-", color=col, linewidth=1.0, shrinkA=0, shrinkB=0))
    ax.set_ylim(ylo, yhi)
    _titles(fig, "Two simulated engines on index micro futures, 2000\u20132026",
            "Simulated. One contract per trade, $7 costs (futures). Decide at the close, fill at the next open.\n"
            "MES, MNQ, MYM and M2K pooled by exit date. Turn of month uses a 3.0\u00d7 stop. Lines are not smoothed.")
    _footer(fig, "Futures 2000\u20132026 were used in earlier research cycles, so this is not unseen data.\n"
                 "\u201cBoth together\u201d can hold two positions in one market at once. Source: Yahoo daily bars (cached), rule_lab.")
    fig.savefig(OUT / "equity_main_vs_tom_futures.png", dpi=DPI)
    plt.close(fig)
    return rows


# ---------------------------------------------------------------- chart 2
ERAS = [("1962\u20131987", 1962, 1987, "Search years\n(S&P 500 cash)"),
        ("1988\u20131999", 1988, 1999, "Unseen check\n(S&P 500 cash)"),
        ("2000\u20132026", 2000, 2026, "Index micro futures\n(MES+MNQ+MYM+M2K)")]


def chart_eras(base_fut: list[dict]) -> dict:
    cash = L.simulate(spx_cash(), L.BASE, "cash", start="1962-01-01", end="1999-12-31")
    tr = cash + base_fut
    df = pd.DataFrame({"year": [int(t["decided"][:4]) for t in tr], "r": [t["r"] for t in tr]})
    yearly = df.groupby("year").r.sum().reindex(range(1962, 2027), fill_value=0.0)
    era_stats = {}
    for lab, a, b, _ in ERAS:
        sub = df[(df.year >= a) & (df.year <= b)]
        era_stats[lab] = {"trades": len(sub), "sum_r": float(sub.r.sum()), "years_down": int((yearly.loc[a:b] < 0).sum()),
                          "years": b - a + 1}
    fig, ax = plt.subplots(figsize=(11, 6.0))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.76, bottom=0.14)
    for i, (lab, a, b, _) in enumerate(ERAS):
        if i % 2 == 1:
            ax.axvspan(a - 0.5, b + 0.5, color=BAND, zorder=0, linewidth=0)
        if i > 0:
            ax.axvline(a - 0.5, color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
    cols = [POS if v >= 0 else NEG for v in yearly.values]
    ax.bar(yearly.index, yearly.values, width=0.72, color=cols, zorder=3, linewidth=0)
    ax.axhline(0, color=AXIS, linewidth=1.0, zorder=4)
    ax.set_xlim(1961.2, 2026.8)
    ax.grid(axis="x", visible=False)
    ax.set_xticks(list(range(1965, 2026, 5)))
    ax.set_ylabel("Total R in the year (by decision date)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}".replace("-", "\u2212")))
    lo, hi = yearly.min(), yearly.max()
    pad = 0.45 * (hi - lo)
    ax.set_ylim(lo - 0.08 * (hi - lo), hi + pad)
    top = ax.get_ylim()[1]
    for lab, a, b, desc in ERAS:
        s = era_stats[lab]
        txt = f"{lab}  {desc.splitlines()[0]}\n{desc.splitlines()[1]}\nTotal {_fmt_r(s['sum_r'])} · {s['trades']} trades\n{s['years_down']} of {s['years']} years down"
        ax.text(a - 0.2, top - 0.03 * (hi - lo), txt, ha="left", va="top", fontsize=8.5, color=INK, linespacing=1.35,
                fontweight="normal")
    s0 = era_stats[ERAS[0][0]]
    ax.text(1962.0, lo - 0.02 * (hi - lo), f"The rule lost money here: {_fmt_r(s0['sum_r'])} over 1962\u20131987",
            ha="left", va="top", fontsize=8.5, color=INK, fontweight="bold")
    ax.legend(handles=[Patch(color=POS, label="Year made money"), Patch(color=NEG, label="Year lost money")],
              loc="upper right", bbox_to_anchor=(1.0, 1.10), ncol=2, handlelength=1.0)
    _titles(fig, "Main rule (RSI(2) pullback): simulated total R per year, 1962\u20132026",
            "Simulated. 1962\u20131999: S&P 500 cash index, conservative fills (stop exits 10% worse, 0.03% cost), one market.\n"
            "2000\u20132026: four index micro futures pooled, one contract per trade, $7 costs (futures). More markets = more trades per year.",
            y=0.975)
    _footer(fig, "1 R = the trade's planned risk. Years with no trade show no bar (e.g. 2000\u20132002 on futures).\n"
                 "Source: Yahoo daily bars (cached), rule_lab.BASE; era totals match reports/cycle_040/results.json.")
    fig.savefig(OUT / "main_rule_by_era.png", dpi=DPI)
    plt.close(fig)
    return {"eras": era_stats, "worst_year": (int(yearly.idxmin()), float(lo)), "best_year": (int(yearly.idxmax()), float(hi))}


# ---------------------------------------------------------------- chart 3
OPTION_NAMES = {
    "E1": "entry RSI<5", "E2": "entry RSI<15", "E3": "entry 2-day RSI<35",
    "X1": "exit RSI>70", "X2": "exit above prior high", "X3": "exit SMA5 or 10 days",
    "S1": "stop 1.0\u00d7", "S2": "stop 2.0\u00d7", "S3": "stop 3.0\u00d7",
    "T1": "100-day trend", "T2": "50-day trend", "T3": "no trend filter",
    "F1": "skip 2\u00d7 volatility", "F2": "skip after \u221210% week",
}
# label anchor (x win %, y total R, horizontal alignment), hand-placed so labels do not collide; None = no own label
LABEL_AT = {"E1": (63.6, 40.0, "left"), "E2": (61.5, 56.5, "right"), "E3": (64.4, 69.0, "left"),
            "X1": (61.7, 82.1, "left"), "X2": (61.5, 61.2, "right"), "X3": None,
            "S1": (53.4, 69.3, "left"), "S2": (66.6, 50.5, "left"), "S3": (70.6, 42.5, "left"),
            "T1": (62.6, 51.5, "right"), "T2": (65.0, 44.0, "left"), "T3": (61.9, 98.1, "left"),
            "F1": (64.4, 63.2, "left"), "F2": (64.4, 59.6, "left")}


def chart_tradeoff() -> dict:
    d = json.loads(C040.read_text())
    fut = d["check_futures_2000_2026"]
    pts = {"BASE": fut["BASE"], "V2": fut["V2"]}
    pts.update({k: v["futures_2000_2026"] for k, v in d["singles_descriptive"].items()})
    fig, ax = plt.subplots(figsize=(10, 6.4))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.81, bottom=0.13)
    for k, v in pts.items():
        if k in ("BASE", "V2"):
            continue
        ax.scatter(v["win_pct"], v["sum_r"], s=64, color=MUTED, edgecolor=SURFACE, linewidth=2, zorder=3)
        at = LABEL_AT.get(k)
        if at is None:
            continue
        far = abs(at[1] - v["sum_r"]) > 1.5 or abs(at[0] - v["win_pct"]) > 0.6
        lab = f"{k} {OPTION_NAMES[k]}"
        if k == "T3":                                                  # honest context: big futures total, big loss in 1962-1987
            lab += f" (lost {_fmt_r(d['search_spx_1962_1987']['T3']['sum_r'])} on the S&P 500 in 1962\u20131987)"
        ax.annotate(lab, (v["win_pct"], v["sum_r"]), xytext=(at[0], at[1]), textcoords="data",
                    ha=at[2], va="center", fontsize=8, color=INK2,
                    arrowprops=dict(arrowstyle="-", color=AXIS, linewidth=0.8, shrinkA=2, shrinkB=4) if far else None)
    b, v2 = pts["BASE"], pts["V2"]
    ax.scatter(b["win_pct"], b["sum_r"], s=110, color=S1, edgecolor=SURFACE, linewidth=2, zorder=5)
    ax.scatter(v2["win_pct"], v2["sum_r"], s=110, color=S2, edgecolor=SURFACE, linewidth=2, zorder=5)
    x3 = pts["X3"]
    x3_same = abs(x3["sum_r"] - b["sum_r"]) < 1e-9 and abs(x3["win_pct"] - b["win_pct"]) < 1e-9
    ax.annotate(f"Main rule: {b['win_pct']:.1f}% wins, {_fmt_r(b['sum_r'])}, {b['trades']} trades"
                + ("\n(X3 exit SMA5 or 10 days gives the same trades)" if x3_same else ""),
                (b["win_pct"], b["sum_r"]), xytext=(51.0, 88.0), textcoords="data", ha="left", va="bottom",
                fontsize=9, color=INK, fontweight="bold",
                arrowprops=dict(arrowstyle="-", color=INK2, linewidth=0.8, shrinkA=0, shrinkB=5))
    ax.annotate(f"V2 (4 changes): {v2['win_pct']:.1f}% wins, {_fmt_r(v2['sum_r'])}\n{v2['trades']} trades: about "
                f"{v2['sum_r'] / b['sum_r']:.0%} of the main rule's total",
                (v2["win_pct"], v2["sum_r"]), xytext=(-10, 26), textcoords="offset points", ha="right", va="bottom",
                fontsize=9, color=INK, fontweight="bold",
                arrowprops=dict(arrowstyle="-", color=INK2, linewidth=0.8, shrinkA=0, shrinkB=5))
    ax.set_xlim(50, 82)
    ax.set_ylim(0, 110)
    ax.set_xlabel("Win rate, % of trades that made money")
    ax.set_ylabel("Total R over 2000\u20132026 (1 R = planned risk)")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=8, color=S1, label="Main rule (RSI(2) pullback)"),
                       Line2D([], [], marker="o", linestyle="", markersize=8, color=S2, label="V2: RSI<5, exit RSI>70, stop 3\u00d7, 100-day trend"),
                       Line2D([], [], marker="o", linestyle="", markersize=7, color=MUTED, label="Main rule with one change")],
              loc="lower right")
    _titles(fig, "A higher win rate did not mean more profit (simulated)",
            "Simulated. Four index micro futures 2000\u20132026 pooled, one contract per trade, $7 costs (futures).\n"
            "Each grey point changes one setting of the main rule. Fewer trades and a wider stop raise the win rate but shrink the total.")
    _footer(fig, "Source: reports/cycle_040/results.json (check_futures_2000_2026 and singles_descriptive).\n"
                 "Futures 2000\u20132026 are not unseen data; the one-change points are descriptive only.")
    fig.savefig(OUT / "win_rate_vs_profit.png", dpi=DPI)
    plt.close(fig)
    return {"BASE": b, "V2": v2, "best_single": max(((k, p) for k, p in pts.items() if k not in ("BASE", "V2")), key=lambda kv: kv[1]["sum_r"]),
            "t3_search": d["search_spx_1962_1987"]["T3"]["sum_r"],
            "highest_win_single": max(((k, p) for k, p in pts.items() if k not in ("BASE", "V2")), key=lambda kv: kv[1]["win_pct"])}


# ---------------------------------------------------------------- chart 4
def chart_capital() -> dict:
    d = json.loads(C035.read_text())
    rows = [r for r in d["rows"] if r["rule"] in ("guard_2pct", "guard_5pct") and not r["margin_cap"]]
    starts = sorted({r["start"] for r in rows})
    labels = [f"${s / 1000:g}k" for s in starts]
    out = {}
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.9), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.69, bottom=0.17, wspace=0.08)
    w = 0.34
    for ax, rule, risk in zip(axes, ("guard_2pct", "guard_5pct"), ("2%", "5%")):
        by = {r["start"]: r for r in rows if r["rule"] == rule}
        x = np.arange(len(starts))
        never = [i for i, s in enumerate(starts) if by[s]["pct_ever_traded"] == 0]
        if never:
            ax.axvspan(min(never) - 0.5, max(never) + 0.5, color=BAND, zorder=0, linewidth=0)
            mid = (min(never) + max(never)) / 2
            ax.text(mid, 21, f"Never trades\n{labels[min(never)]}\u2013{labels[max(never)]}\n\none micro contract\nrisks $375\u2013$1,154,\n"
                             f"more than {risk}\nof the balance", ha="center", va="center", fontsize=8.5, color=INK, linespacing=1.3)
        for j, (hz, col, name) in enumerate((("1_year", S1, "after 1 year"), ("5_years", S2, "after 5 years"))):
            xs = [i + (j - 0.5) * (w + 0.04) for i in x if i not in never]
            ys = [by[starts[i]]["horizons"][hz]["pct_below_start"] for i in x if i not in never]
            ax.bar(xs, ys, width=w, color=col, zorder=3, linewidth=0, label=f"% of paths below the start {name}")
            for xx, yy in zip(xs, ys):
                ax.text(xx, yy + 0.8, f"{yy:.0f}%", ha="center", va="bottom", fontsize=8, color=INK)
        out[rule] = {labels[i]: {"ever_traded": by[s]["pct_ever_traded"], "down_1y": by[s]["horizons"]["1_year"]["pct_below_start"],
                                 "down_5y": by[s]["horizons"]["5_years"]["pct_below_start"], "wiped": by[s]["pct_wiped_out"],
                                 "median_profit_1y": by[s]["horizons"]["1_year"]["median_profit_per_year"]}
                     for i, s in enumerate(starts)}
        ax.set_xticks(x, labels)
        ax.set_xlim(-0.6, len(starts) - 0.4)
        ax.grid(axis="x", visible=False)
        ax.axhline(0, color=AXIS, linewidth=1.0, zorder=4)
        ax.set_title(f"Risk up to {risk} of the balance per trade (with floor guard)", loc="left", fontsize=10.5, color=INK, pad=8)
        ax.set_xlabel("Starting balance")
    axes[0].set_ylim(0, 45)
    axes[0].set_ylabel("% of simulated paths below the starting balance")
    axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.035, 0.825), ncol=2, handlelength=1.0)
    wiped = max(r["pct_wiped_out"] for r in rows)
    _titles(fig, "Simulated: how often the account is down, by starting balance",
            f"Simulated. Resampled from {d['pool_trades']} real main-rule futures trades (2000\u20132026), 2,000 paths.\n"
            f"Whole micro contracts, sized so one trade risks at most 2% or 5% of the balance.\n"
            f"Wiped out: {wiped:.0f}% of paths in every row \u2014 partly by construction (the guard keeps half the start untouched).",
            y=0.975)
    _footer(fig, "Being up is not steady income: at $25k and 2% the median is about +$570 a year, and 32% of paths are down after year 1. "
                 "Source: reports/cycle_035/results.json (rows, horizons).")
    fig.savefig(OUT / "zero_wipeout_by_capital.png", dpi=DPI)
    plt.close(fig)
    return out


# ---------------------------------------------------------------- README
def write_readme(eq: dict, er: dict, tr: dict, cap: dict) -> None:
    m, t, bo = eq["Main rule (RSI(2) pullback)"], eq["Turn of month"], eq["Both together"]
    e = er["eras"]
    b, v2 = tr["BASE"], tr["V2"]
    g2, g5 = cap["guard_2pct"], cap["guard_5pct"]
    never2 = [k for k, v in g2.items() if v["ever_traded"] == 0]
    never5 = [k for k, v in g5.items() if v["ever_traded"] == 0]
    txt = f"""# MES One charts (simulated)

Everything here is **simulated**: back-tests on historical daily bars or resampled back-test trades. Nothing trades
real money. Made by `mesone/pipeline/make_charts.py` from data already on disk (cached Yahoo daily bars and
`reports/cycle_035`, `reports/cycle_040` results). 1 R = a trade's planned risk (entry to stop, plus costs).

## equity_main_vs_tom_futures.png
Cumulative R from 2000 to 2026 on the four index micro futures (MES, MNQ, MYM, M2K, pooled by exit date, one contract
per trade, $7 costs). The main rule (RSI(2) pullback) ends at {_fmt_r(m['sum_r'])} from {m['trades']} trades (worst drop
from a high {m['max_dd_r']:.1f} R); the turn-of-month engine ends at {_fmt_r(t['sum_r'])} from {t['trades']} trades (worst drop
{t['max_dd_r']:.1f} R); both together end at {_fmt_r(bo['sum_r'])} (worst drop {bo['max_dd_r']:.1f} R). Both climb slowly with
long flat and losing stretches; these futures years were used in earlier research, so they are not unseen data.

## main_rule_by_era.png
The main rule's total R per year from 1962 to 2026. On the S&P 500 cash index it **lost** {_fmt_r(e['1962\u20131987']['sum_r'])}
over the 1962\u20131987 search years ({e['1962\u20131987']['trades']} trades, {e['1962\u20131987']['years_down']} of 26 years down), made
{_fmt_r(e['1988\u20131999']['sum_r'])} in the unseen 1988\u20131999 check ({e['1988\u20131999']['trades']} trades), and made
{_fmt_r(e['2000\u20132026']['sum_r'])} on the four futures in 2000\u20132026 ({e['2000\u20132026']['trades']} trades,
{e['2000\u20132026']['years_down']} of 27 years down). The edge is not constant across eras. Cash years use conservative
fills (stop exits 10% worse, 0.03% cost) and one market, so they have fewer trades per year than the futures years.

## win_rate_vs_profit.png
Win rate against total R on the futures 2000\u20132026 for the main rule, the cycle-040 "V2" rule and each one-change
option. V2 wins {v2['win_pct']:.1f}% of trades but makes only {_fmt_r(v2['sum_r'])} from {v2['trades']} trades, about
{v2['sum_r'] / b['sum_r']:.0%} of the main rule's {_fmt_r(b['sum_r'])} at {b['win_pct']:.1f}% wins. The highest-win single change
({tr['highest_win_single'][0]}, {OPTION_NAMES[tr['highest_win_single'][0]]}: {tr['highest_win_single'][1]['win_pct']:.1f}% wins) makes
{_fmt_r(tr['highest_win_single'][1]['sum_r'])}; the largest total ({tr['best_single'][0]}, {OPTION_NAMES[tr['best_single'][0]]}:
{_fmt_r(tr['best_single'][1]['sum_r'])}) wins only {tr['best_single'][1]['win_pct']:.1f}% (and dropping the trend filter lost
{_fmt_r(tr['t3_search'])} on the S&P 500 in 1962\u20131987). A high win rate is not the goal; total R after costs is.

## zero_wipeout_by_capital.png
Share of 2,000 resampled paths that are below the starting balance after 1 and 5 years, for $1k\u2013$50k starts with
the floor guard and 2% or 5% risk per trade (cycle 035). 0% of paths are wiped out in every row, but at 2% risk
{', '.join(never2)} **never trade at all** (one micro contract risks $375\u2013$1,154, more than 2% of those balances), and at
5% risk {', '.join(never5)} never trade. Where it does trade, about {min(v['down_1y'] for v in g2.values() if v['ever_traded']):.0f}\u2013{max(v['down_1y'] for v in list(g2.values()) + list(g5.values()) if v['ever_traded']):.0f}% of paths are down after
1 year and {min(v['down_5y'] for v in list(g2.values()) + list(g5.values()) if v['ever_traded']):.0f}\u2013{max(v['down_5y'] for v in list(g2.values()) + list(g5.values()) if v['ever_traded']):.0f}% after 5 years: survival is not the same as steady profit.
"""
    (OUT / "README.md").write_text(txt)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    _style()
    base, tom = futures_trades()
    eq = chart_equity(base, tom)
    er = chart_eras(base)
    tr = chart_tradeoff()
    cap = chart_capital()
    write_readme(eq, er, tr, cap)
    for f in sorted(OUT.iterdir()):
        print(f.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
