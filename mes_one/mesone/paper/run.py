"""Daily paper-trading run (simulation only).

    python -m mesone.paper.run

Fetches end-of-day prices, advances each market's ledger by the completed days it has not processed,
and writes paper/ledger_<market>.json and paper/STATUS.md. Never places an order anywhere.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

from mesone.daily.swing import PAPER_VARIANTS as VARIANTS
from mesone.paper.engine import RULE, new_state, step, summary
from mesone.paper.fetch import ET, fetch_daily
from mesone.paper.learn import load_main, review
from mesone.paper import meta, pullback_engine as rsi2, tom_engine as tom

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "paper"
MARKETS = {"MNQ": ("NQ=F", 2.0, 0.25), "MES": ("ES=F", 5.0, 0.25)}
# Added 2026-12-19 at the owner's go-ahead after cycle 024: the RSI(2) rule only, on markets it was never shaped on.
# They are not part of the monthly learning rule (which compares versions on MNQ and MES, as registered in cycle 010).
EXTRA_MARKETS = {"MYM": ("YM=F", 0.5, 1.0), "M2K": ("RTY=F", 5.0, 0.10)}
# Realistic cost per round trip, for reporting beside the official $7: NinjaTrader free-plan fees for a micro
# contract ($1.88: commission, exchange/NFA and clearing, from its published schedule, Aug 2026, unverified)
# plus one tick of slippage on entry and on exit. The trading rule itself still plans with $7.
REAL_COST = {"MNQ": 1.88 + 2 * 0.50, "MES": 1.88 + 2 * 1.25, "MYM": 1.88 + 2 * 0.50, "M2K": 1.88 + 2 * 0.50}
START_DATE = "2026-12-21"          # first close at which a paper decision may be made; fixed, never moved
# RSI(2) stop: 1.5x the usual daily range since 2026-12-19 (owner's choice after cycle 025; better than 2.0x in 5 of
# 6 comparisons). A 2.0x copy runs as a shadow on MNQ/MES so the monthly learning rule can switch back on paper evidence.
RSI2_VERSIONS = {"rsi2_pullback": 1.5, "rsi2_pullback_2x": 2.0, "rsi2_pullback_meta": 1.5, "rsi2_v3": 1.5}
V3 = "rsi2_v3"                       # cycle 041: main rule with the RSI(2) > 70 exit, confirmed on 8 unseen foreign indexes
CAP, CAP_N = "rsi2_pullback_cap2", 2  # main rule with at most 2 positions open across the four markets (cycles 032-033)
CAP_ORDER = ("MES", "MNQ", "MYM", "M2K")
META = "rsi2_pullback_meta"          # main rule + cycle 027/030 learning layer (it can only skip entries)


def rsi2_state(m: str, sym: str, usd: float, tick: float, name: str) -> dict:
    st = rsi2.new_state(m, sym, usd, tick, START_DATE, stop_ranges=RSI2_VERSIONS.get(name, 1.5), exit_rule="rsi>70" if name == V3 else None)
    st["variant"] = name
    st["rule"] = (f"cycle 013 RSI(2) pullback (Connors & Alvarez 2008) + {RSI2_VERSIONS.get(name, 1.5)}x-range protective stop, one contract"
                  + (" + learning layer that may skip entries (cycle 030)" if name == META else "")
                  + (" + exit at the first close with RSI(2) above 70 (cycle 041)" if name == V3 else "")
                  + (f" + at most {CAP_N} positions open across MES, MNQ, MYM, M2K (cycle 033)" if name == CAP else ""))
    return st


def step_capped(states: dict, H: dict, cap: int = CAP_N) -> None:
    """Advance the capped ledgers jointly, one date at a time, so the cap sees every market's open positions."""
    busy = lambda: sum((states[m]["position"] is not None) + (states[m]["pending_entry"] is not None) for m in states)
    flt = lambda m, u, d: (busy() < cap, {"why": f"({cap} positions already open or decided)"})
    idx = {m: dict(zip(H[m]["date"], H[m].index)) for m in states}
    dates = sorted(set().union(*({d for d in H[m]["date"] if d > (states[m]["last_processed_date"] or "")} for m in states)))
    for d in dates:
        for m in states:
            if d in idx[m]:
                rsi2.step(states[m], H[m].loc[:idx[m][d]], entry_filter=flt)


DESCRIBE = {
    RULE: "the 3:1 swing rule with the turbulent-market filter (cycle 009 `C_calm`)",
    rsi2.NAME: ("the RSI(2) pullback rule (cycle 013: buys a dip in an uptrend, sells on the first bounce, protective stop "
                "at 1.5x the usual daily range since cycle 025; NOT 3:1), made main by the owner on 2026-12-19 after it held up on unseen real "
                "futures in cycle 022"),
}


def main() -> int:
    DIR.mkdir(exist_ok=True)
    lines = []
    failed = False
    H = {}                                 # each market's price history today, for the jointly stepped capped ledgers
    try:                                   # VIX for the learning layer; without it the layer's ledgers wait (fail closed)
        vix = fetch_daily("^VIX", 0.01, drop_bad=True).set_index("date")["c"]
        flt = meta.make_filter(DIR, vix)
    except Exception as e:
        vix = flt = None
        lines.append(f"VIX: no data today ({e}); learning-layer ledgers unchanged")
    for m, (sym, usd, tick) in MARKETS.items():
        try:
            hist = fetch_daily(sym, tick)
        except Exception as e:
            failed = True
            lines.append(f"{m}: no data today ({e}); ledgers unchanged")
            continue
        H[m] = hist
        for v in VARIANTS:
            path = ledger_path(m, v)
            state = json.loads(path.read_text()) if path.exists() else new_state(m, sym, usd, tick, START_DATE, v)
            ev = step(state, hist)
            path.write_text(json.dumps(state, indent=1))
            if v == load_main(DIR)["main"]:
                for e in ev:
                    lines.append(f"{m} {e['date']}: " + ("; ".join(e["actions"]) or "no action") + f" (close {e['c']})")
                if not ev:
                    lines.append(f"{m}: no new completed day")
        # cycle 013 RSI(2) pullback: main version since the owner's choice of 2026-12-19; 2.0x-stop copy as a shadow
        for name in RSI2_VERSIONS:
            if name == META and flt is None:
                continue
            path = ledger_path(m, name)
            state = json.loads(path.read_text()) if path.exists() else rsi2_state(m, sym, usd, tick, name)
            is_main = load_main(DIR)["main"] == name
            ev = rsi2.step(state, hist, entry_filter=flt if name == META else None)
            if name == rsi2.NAME and vix is not None:
                meta.record_paper_rows(DIR, m, state, hist, vix)
            for e in ev:
                if is_main:
                    lines.append(f"{m} {e['date']}: " + ("; ".join(e["actions"]) or "no action") + f" (close {e['c']})")
            if is_main and not ev:
                lines.append(f"{m}: no new completed day")
            path.write_text(json.dumps(state, indent=1))
    for m, (sym, usd, tick) in EXTRA_MARKETS.items():
        try:
            hist = fetch_daily(sym, tick)
        except Exception as e:
            failed = True
            lines.append(f"{m}: no data today ({e}); ledger unchanged")
            continue
        H[m] = hist
        for name in (rsi2.NAME, META, V3):
            if name == META and flt is None:
                continue
            path = ledger_path(m, name)
            state = json.loads(path.read_text()) if path.exists() else rsi2_state(m, sym, usd, tick, name)
            for e in rsi2.step(state, hist, entry_filter=flt if name == META else None):
                if e["actions"] and name == rsi2.NAME:
                    lines.append(f"{m} {e['date']} [RSI(2), added market]: " + "; ".join(e["actions"]) + f" (close {e['c']})")
            if name == rsi2.NAME and vix is not None:
                meta.record_paper_rows(DIR, m, state, hist, vix)
            path.write_text(json.dumps(state, indent=1))
    if all(m in H for m in CAP_ORDER):
        info = {**MARKETS, **EXTRA_MARKETS}
        states = {m: (json.loads(ledger_path(m, CAP).read_text()) if ledger_path(m, CAP).exists()
                      else rsi2_state(m, *info[m], CAP)) for m in CAP_ORDER}
        step_capped(states, H)
        for m in CAP_ORDER:
            ledger_path(m, CAP).write_text(json.dumps(states[m], indent=1))
    else:
        lines.append("capped ledgers unchanged today (they need all four price feeds)")
    info = {**MARKETS, **EXTRA_MARKETS}
    for m in CAP_ORDER:                    # cycle 040: turn-of-month second engine, paper shadow (not part of the learning rule)
        if m not in H:
            continue
        path = ledger_path(m, tom.NAME)
        state = json.loads(path.read_text()) if path.exists() else tom.new_state(m, *info[m], START_DATE)
        for e in tom.step(state, H[m]):
            if e["actions"]:
                lines.append(f"{m} {e['date']} [turn of month]: " + "; ".join(e["actions"]) + f" (close {e['c']})")
        path.write_text(json.dumps(state, indent=1))
    if not failed:
        note = review(DIR, MARKETS, tuple(VARIANTS) + tuple(RSI2_VERSIONS) + (CAP,))
        if note:
            lines.append(note)
    write_status()
    print("\n".join(lines))
    return 1 if failed else 0


def ledger_path(m: str, v: str) -> Path:
    # the main version's ledger keeps its original file name; shadow versions get their own
    return DIR / (f"ledger_{m}.json" if v == RULE else f"ledger_{m}_{v}.json")


def now_text(s: dict) -> str:
    pos = s["open_position"]
    txt = "PAUSED by the circuit breaker (owner review needed); " if s["paused"] else ""
    if pos:
        tgt = (f", target {pos['target']}" if "target" in pos else f", sell at the close of trading day 3 of {pos['exit_month']}"
               if "exit_month" in pos else ", exit on the first close with RSI(2) above 70" if pos.get("exit_rule") == "rsi>70"
               else ", exit on the first close above the 5-day average")
        return txt + f"long since {pos['entry_date']} at {pos['entry']}, stop {pos['stop']}{tgt}"
    return txt + ("buying at next open" if s["pending_entry"] else "flat")


def write_status() -> None:
    now = dt.datetime.now(ET).strftime("%Y-%m-%d %H:%M %Z")
    main = load_main(DIR)["main"]
    out = ["# MES One — paper trading status", "",
           "**PAPER TRADING — SIMULATED. No broker, no real orders, no money at risk.**  ",
           "**PRELIMINARY RESULTS — INSUFFICIENT SAMPLE SIZE.**", "",
           f"Updated {now}. Main rule: {DESCRIBE.get(main, main)}. On daily",
           "end-of-day futures prices from Yahoo Finance (third-party, delayed, unverified). One micro contract per",
           f"market, $7 per round trip. Decisions counted from the close of {START_DATE}; nothing before that is counted.", "",
           "| Market | Days | Trades | Wins | Win rate | Net at $7 | Net at real cost | Worst trade | Drawdown | Drawdown in risk units (breaker at 17) | Now |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    out.insert(5, f"**Main version now: `{main}`.** Shadow versions run beside it on the same days; see the learning rule below.\n")
    for m in MARKETS:
        p = ledger_path(m, main)
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st)
        now_txt = now_text(s)
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        real = s["net_usd"] + s["trades"] * (7.0 - REAL_COST[m])
        out.append(f"| {m} | {s['days_processed']} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${real:,.2f} (${REAL_COST[m]:.2f}) | "
                   f"{'$%.2f' % s['worst_trade_usd'] if s['worst_trade_usd'] is not None else '—'} | ${s['max_drawdown_usd']:,.2f} | {s['drawdown_r']:.1f}R | {now_txt} |")
    named = {m: json.loads(ledger_path(m, main).read_text()) for m in list(MARKETS) + list(EXTRA_MARKETS) if ledger_path(m, main).exists()}
    if named:
        from mesone.paper.risk_desk import lines as desk_lines
        out += [""] + desk_lines(named)
    out += ["", "## All versions on MNQ + MES (same days, same fees; the 3:1 versions differ in the entry filter, C_calm_wide in",
            "the stop (2x ATR); the two RSI(2) versions differ only in the stop: 1.5x vs 2.0x the usual daily range)", "",
            "| Version | Trades | Wins | Win rate | Net | Drawdown |", "|---|---|---|---|---|---|"]
    from mesone.paper.learn import pooled
    for v in tuple(VARIANTS) + tuple(RSI2_VERSIONS) + (CAP,):
        s = pooled(DIR, MARKETS, v)
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        out.append(f"| `{v}`{' (main)' if v == main else ''} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${s['max_drawdown_usd']:,.2f} |")
    out += ["", "## RSI(2) pullback (cycle 013, not 3:1)" + (" — MAIN VERSION" if main == rsi2.NAME else " — comparison"), "",
            "Buys a dip in an uptrend, sells on the first bounce, protective stop at 1.5x the usual daily range. It passed",
            "its registered test on data after its 2008 publication (62-64% wins) and held up on unseen real futures in",
            "cycle 022 (99 trades, 63.8-70% wins, profit on both markets; not statistically significant). Dow (MYM) and",
            "Russell (M2K) were added on 2026-12-19 after it carried over to them in cycle 024.", "",
            "| Market | Trades | Wins | Win rate | Net at $7 | Net at real cost | Drawdown | Now |", "|---|---|---|---|---|---|---|---|"]
    for m in list(MARKETS) + list(EXTRA_MARKETS):
        p = ledger_path(m, rsi2.NAME)
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st)
        wr = f"{s['win_rate']:.1%}" if s["win_rate"] is not None else "—"
        now_txt = now_text(s)
        real = s["net_usd"] + s["trades"] * (7.0 - REAL_COST[m])
        out.append(f"| {m} | {s['trades']} | {s['wins']} | {wr} | ${s['net_usd']:,.2f} | ${real:,.2f} | ${s['max_drawdown_usd']:,.2f} | {now_txt} |")
    out += ["", "## Learning layer shadow (cycle 030): the main rule, but skipping signals the model expects to lose", "",
            "Gradient boosting on seven decision-time inputs (RSI(2), trend distance, volatility regime, 5-day return, distance",
            "from the 20-day low, VIX, VIX stretch), refitted every January on earlier trades including the main rule's own",
            "closed paper trades. Walk-forward 2010–2026 it kept 61% of trades, all of the profit and half the drawdown, but",
            "that was the better of two models tried (a lead, not proof). It can only skip entries.", "",
            "| Market | Signals seen | Skipped | Trades | Wins | Net at $7 | Drawdown | Now |", "|---|---|---|---|---|---|---|---|"]
    for m in list(MARKETS) + list(EXTRA_MARKETS):
        p = ledger_path(m, META)
        if not p.exists():
            continue
        st = json.loads(p.read_text()); s = summary(st); sig = st.get("signals", [])
        out.append(f"| {m} | {len(sig)} | {sum(not x['kept'] for x in sig)} | {s['trades']} | {s['wins']} | ${s['net_usd']:,.2f} | "
                   f"${s['max_drawdown_usd']:,.2f} | {now_text(s)} |")
    out += ["", "## Exit upgrade shadow (cycle 041): the main rule, but selling at the first close with RSI(2) above 70", "",
            "Confirmed on eight foreign stock indexes never used before (2000-2026: +174R vs +152R for today's exit, better in",
            "5 of 8 markets; it wins a little less often but holds winners longer). Watched on paper beside the main rule.", "",
            "| Market | Trades | Wins | Net at $7 | Drawdown | Now |", "|---|---|---|---|---|---|"]
    for m in list(MARKETS) + list(EXTRA_MARKETS):
        p = ledger_path(m, V3)
        if p.exists():
            st = json.loads(p.read_text()); s = summary(st)
            out.append(f"| {m} | {s['trades']} | {s['wins']} | ${s['net_usd']:,.2f} | ${s['max_drawdown_usd']:,.2f} | {now_text(s)} |")
    out += ["", f"## Position-cap shadow (cycles 032-033): the main rule with at most {CAP_N} positions open across the four markets", "",
            "In 2003–2026 it halved the worst drawdown (20.5R to 10.5R) but made about 40% less. Not adopted; watched on paper.", "",
            "| Market | Trades | Wins | Net at $7 | Drawdown | Now |", "|---|---|---|---|---|---|"]
    for m in CAP_ORDER:
        p = ledger_path(m, CAP)
        if p.exists():
            st = json.loads(p.read_text()); s = summary(st)
            out.append(f"| {m} | {s['trades']} | {s['wins']} | ${s['net_usd']:,.2f} | ${s['max_drawdown_usd']:,.2f} | {now_text(s)} |")
    out += ["", "## Turn-of-month engine (cycle 040): a second, separate engine, paper shadow", "",
            "Buys at the open two trading days before month end, protective stop 3x the usual daily range, sells at the close",
            "of the 3rd trading day of the next month. Confirmed on 1988-1999 cash-index history nobody had used and positive",
            "on 2000-2026 futures (+0.04R a trade, 1,035 trades, all four markets positive). Small edge: watched, not traded.", "",
            "| Market | Trades | Wins | Net at $7 | Drawdown | Now |", "|---|---|---|---|---|---|"]
    for m in CAP_ORDER:
        p = ledger_path(m, tom.NAME)
        if p.exists():
            st = json.loads(p.read_text()); s = summary(st)
            out.append(f"| {m} | {s['trades']} | {s['wins']} | ${s['net_usd']:,.2f} | ${s['max_drawdown_usd']:,.2f} | {now_text(s)} |")
    hist = load_main(DIR)["history"]
    out += ["", "## Learning rule (fixed 2026-12-19, research/PREREGISTRATION_cycle_010.md)", "",
            "Once a month the versions are compared on paper trades only (both markets pooled). The main version is",
            "replaced by another only if that version has at least 50 closed paper trades, the main one too, and the",
            "other has more net profit, at least the same win rate, and no larger drawdown. Past results are never changed.",
            "The RSI(2) rule is one of the compared versions. The owner can also choose the main version directly.",
            "", "Switches so far: " + ("; ".join(f"{h['date']}: {h['from']} -> {h['to']}" + (" (owner's choice)" if h.get("by") == "owner" else "")
                                               for h in hist) if hist else "none.")]
    out += ["", "Every decision and fill is in the `ledger_<market>*.json` files (append-only logs; `ledger_<market>.json` is",
            "C_calm's). Expect flat spells: both rules buy only in uptrends and stay out of contract-roll weeks. One micro",
            "contract risks several hundred dollars per trade at current prices (RSI(2) with the 1.5x stop, median of the last",
            "two years: about $375 M2K, $419 MYM, $571 MES, $1,154 MNQ), more than 2% of a $10,000 account.",
            "", "Circuit breaker (research/PREREGISTRATION_cycle_018.md): a version stops taking new entries in a market once its",
            "drawdown there reaches 17 times the risk of one trade (its worst since 2015). Only the owner can lift it."]
    (DIR / "STATUS.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    sys.exit(main())
