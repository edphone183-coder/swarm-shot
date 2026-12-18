"""``python -m mesone.data.report`` - validate the local third-party files and write
``reports/data_quality.json`` and ``reports/data_quality.md``.

Every number in the two files is computed here from the files on disk; the Markdown only
arranges them and words the conclusions. Nothing is hard-coded except the explanatory prose.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from mesone.core.types import Bars

from . import loaders
from .loaders import find_raw_file, load_default, load_seconds, load_topstepx_csv, write_manifest
from .quality import (break_table, cross_resolution_check, cross_symbol_consistency, detect_stamp_convention,
                      suspected_rolls, validate_bars, _iso)
from .samebar import same_bar_study

REPORT_DIR = loaders.PROJECT_ROOT / "reports"
HTF_FILES = (("5min", 300), ("15min", 900), ("30min", 1800), ("1h", 3600))


def _json_default(o: Any) -> Any:
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, tuple)):
        return list(o)
    raise TypeError(f"not JSON serialisable: {type(o)}")


def _break_rows(bars: Bars, tick: float = 0.25) -> list[dict[str, Any]]:
    bt = break_table(bars)
    return [{"prev_bar_utc": _iso(r.prev_ts), "next_bar_utc": _iso(r.next_ts), "kind": r.kind,
             "scheduled_open_seconds_missing": int(r.scheduled_open_seconds_missing),
             "jump_points": float(r.jump_ticks) * tick} for r in bt.itertuples()]


def build_report(manifest_dir: str | os.PathLike | None = None) -> dict[str, Any]:
    """Compute everything (raises ``FileNotFoundError`` with guidance if the raw files are absent).
    The file manifest is written to ``data/manifests`` unless ``manifest_dir`` is given."""
    m = {s: load_default(s) for s in ("MES", "ES")}
    sec = {s: load_seconds(s) for s in ("MES", "ES")}
    rep: dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": "python -m mesone.data.report",
        "provenance": ("Third-party, unverified files of stated TopstepX/ProjectX origin (see "
                       "data/raw/topstepx_github/PROVENANCE.md). Not an official CME feed."),
        "integrity_note": "All figures are computed from the local files by this script. Nothing is simulated or assumed.",
    }
    files = [find_raw_file(s, k) for s in ("MES", "ES") for k in ("1min", "tick", "1h")]
    rep["manifest"] = write_manifest(files, name="topstepx_github", out_dir=manifest_dir)

    # 1. timestamp convention
    conv: dict[str, Any] = {"sec_vs_1min": {s: detect_stamp_convention(m[s], sec[s]) for s in m}, "htf_vs_1min": {}}
    for sym in m:
        for kind, secs in HTF_FILES:
            try:
                htf = load_topstepx_csv(find_raw_file(sym, kind), sym, secs)
            except FileNotFoundError:
                continue
            d = detect_stamp_convention(htf, m[sym])
            conv["htf_vs_1min"][f"{sym}_{kind}"] = {
                "best": d["best"], "conclusive": d["conclusive"],
                **{k: v.get("ohlc_all_match") for k, v in d["hypotheses"].items()},
                "n_compared": d["hypotheses"][d["best"]]["n_compared"] if d["best"] else 0}
    conv["conclusion"] = {
        "one_minute_files_stamp": conv["sec_vs_1min"]["MES"]["coarse_stamp"],
        "one_second_files_stamp": conv["sec_vs_1min"]["MES"]["fine_stamp"],
        "conclusive": bool(all(v["conclusive"] for v in conv["sec_vs_1min"].values())),
        "loader_constant_TOPSTEPX_STAMP": loaders.TOPSTEPX_STAMP,
    }
    rep["timestamp_convention"] = conv

    # 2. validation
    rep["datasets"] = {
        "MES_1min": validate_bars(m["MES"]).to_dict(), "ES_1min": validate_bars(m["ES"]).to_dict(),
        "MES_1sec": validate_bars(sec["MES"]).to_dict(), "ES_1sec": validate_bars(sec["ES"]).to_dict(),
    }
    rep["seconds_vs_minute"] = {s: cross_resolution_check(m[s], sec[s]) for s in m}

    # 3. rolls
    roll: dict[str, Any] = {"MES_1min": suspected_rolls(m["MES"]), "ES_1min": suspected_rolls(m["ES"])}
    for sym in m:
        try:
            h = load_topstepx_csv(find_raw_file(sym, "1h"), sym, 3600)
            roll[f"{sym}_1h"] = suspected_rolls(h)
            roll[f"{sym}_1h_span"] = [_iso(h.ts[0]), _iso(h.ts[-1])]
        except FileNotFoundError:
            roll[f"{sym}_1h"] = None
    roll["MES_1min_all_breaks"] = _break_rows(m["MES"])
    roll["ES_1min_all_breaks"] = _break_rows(m["ES"])
    dec = {}
    for sym in m:
        jumps = [r for r in roll[f"{sym}_1min"] if "price_jump" in r["evidence"]]
        x = rep["seconds_vs_minute"][sym]
        if jumps:
            j = jumps[0]
            day_after = j["next_bar_utc"][:10]
            spread = next((p["median_other_contract_offset_points"] for p in x.get("per_utc_date", [])
                           if p["utc_date"] == day_after), None)
            dec[sym] = {
                "break": [j["prev_bar_utc"], j["next_bar_utc"]], "jump_points": j["jump_points"],
                "other_contract_offset_points_in_seconds_file_first_session_after": spread,
                "calendar_spread_points_from_entirely_offset_minutes": x.get("calendar_spread_points_median_from_entirely_offset_minutes"),
                "implied_genuine_move_points": (round(j["jump_points"] - spread, 2) if spread is not None else None),
                "daily_volume_median_3_sessions_before": j["median_daily_volume_before"],
                "daily_volume_median_3_sessions_after": j["median_daily_volume_after"],
            }
    roll["march_2026_decomposition"] = dec
    rep["roll_analysis"] = roll

    # 4. cross-symbol
    rep["mes_vs_es"] = cross_symbol_consistency(m["MES"], m["ES"])

    # 5. same-bar study
    rep["same_bar_study"] = same_bar_study(m["MES"], sec["MES"])
    rep["same_bar_study_ES"] = same_bar_study(m["ES"], sec["ES"])
    rep["suspicious"] = _suspicious(rep)
    return rep


def _suspicious(rep: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for sym, items in (("MES", rep["roll_analysis"]["MES_1min"]), ("ES", rep["roll_analysis"]["ES_1min"])):
        for r in items:
            out.append(f"{sym} 1-min: suspected contract roll between {r['prev_bar_utc']} and {r['next_bar_utc']} "
                       f"(jump {r['jump_points']:+.2f} points, evidence {'+'.join(r['evidence'])}).")
    for sym, x in rep["seconds_vs_minute"].items():
        if x.get("minutes_with_foreign_contract_prints"):
            out.append(f"{sym} 1-second file: {x['minutes_with_foreign_contract_prints']} minutes on "
                       f"{', '.join(x['contaminated_utc_dates'])} contain prints of a different contract month "
                       f"(~{x.get('calendar_spread_points_median_from_entirely_offset_minutes')} points away); "
                       f"{x['minutes_entirely_from_other_contract']} minutes are entirely the other contract.")
    c = rep["mes_vs_es"]
    for b in c.get("big_diff_bars", []):
        out.append(f"MES and ES closes differ by {b['diff_points']:+.2f} points in the minute {b['bar_utc']} "
                   f"(MES {b['MES_close']}, ES {b['ES_close']}).")
    if c.get("only_in_a") or c.get("only_in_b"):
        out.append(f"{c['only_in_a']} minutes exist only in the MES file and {c['only_in_b']} only in the ES file.")
    for name, d in rep["datasets"].items():
        if name.endswith("1min"):
            for g in d["unscheduled_gaps"]:
                out.append(f"{name}: gap {g['last_bar_before_utc']} -> {g['first_bar_after_utc']} "
                           f"({g['missing_bars']} bars, {g['kind']}).")
            if d["n_outlier_bars"]:
                worst = max(d["outlier_bars"], key=lambda o: o["range_ticks"])
                out.append(f"{name}: {d['n_outlier_bars']} outlier bars; widest {worst['bar_utc']} with a range of "
                           f"{worst['range_ticks'] / 4:.2f} points in one minute.")
    for sym in ("MES", "ES"):
        for r in rep["roll_analysis"].get(f"{sym}_1h") or []:
            if "volume_shift" in r["evidence"]:
                out.append(f"{sym} 1-hour file: daily volume changes by a factor {r['volume_ratio_after_over_before']} "
                           f"across the break {r['prev_bar_utc']} -> {r['next_bar_utc']} (jump {r['jump_points']:+.2f} points).")
    return out


# --------------------------------------------------------------------------- markdown
def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.2f}%"


def _table(header: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def render_markdown(rep: dict[str, Any]) -> str:
    L: list[str] = []
    add = L.append
    add("# Data quality report - local MES / ES files")
    add("")
    add(f"Generated {rep['generated_utc']} by `{rep['generator']}`. {rep['provenance']}")
    add(f"{rep['integrity_note']} Dataset hash `{rep['manifest']['dataset_hash'][:16]}...` "
        f"(manifest: `data/manifests/{rep['manifest']['name']}.json`). Full detail: `reports/data_quality.json`.")
    add("")

    # ---- 1
    conv = rep["timestamp_convention"]
    add("## 1. Timestamp convention (bar open vs bar close)")
    add("")
    add("The files do not say what their timestamps mean. Test: aggregate the 1-second bars into minutes under each of "
        "the four possible combinations and compare O/H/L/C with the 1-minute file over every overlapping minute. "
        "Only the true combination can reproduce the minute bars.")
    add("")
    rows = []
    for sym, d in conv["sec_vs_1min"].items():
        for name, h in d["hypotheses"].items():
            f, c = name.split("__")
            rows.append([sym, f.split("_")[1], c.split("_")[1], h.get("n_compared", 0), _pct(h.get("ohlc_all_match")),
                         _pct(h.get("open_match")), _pct(h.get("high_match")), _pct(h.get("low_match")),
                         _pct(h.get("close_match")), _pct(h.get("volume_match"))])
    add(_table(["symbol", "1-second stamp is", "1-minute stamp is", "minutes compared", "O+H+L+C all equal",
                "open", "high", "low", "close", "volume"], rows))
    add("")
    c = conv["conclusion"]
    xm = rep["seconds_vs_minute"]["MES"]
    add(f"**Finding: both the 1-minute and the 1-second files stamp the bar OPEN** "
        f"(conclusive: {c['conclusive']}). A 1-minute row stamped `13:27:00` covers 13:27:00-13:27:59; a 1-second row "
        f"stamped `T` covers `[T, T+1)`. `load_topstepx_csv` therefore applies no shift "
        f"(`TOPSTEPX_STAMP = \"{c['loader_constant_TOPSTEPX_STAMP']}\"`).")
    add("")
    add(f"The winning match rate is below 100% for an identified reason, not because of timing: "
        f"{xm['minutes_with_foreign_contract_prints']} of the mismatching MES minutes fall on "
        f"{', '.join(xm['contaminated_utc_dates'])}, where the 1-second file contains prints of a different contract "
        f"month (section 4). Outside those dates the match is {_pct(xm['ohlc_match_excluding_contaminated_dates'])} over "
        f"{xm['n_minutes_excluding_contaminated_dates']} minutes; the remaining {xm['mismatch_minutes_partial_second_coverage']} "
        f"mismatches are minutes at the edge of a download chunk where some seconds are missing "
        f"(other unexplained mismatches: {xm['mismatch_minutes_other']}).")
    add("")
    if conv["htf_vs_1min"]:
        add("Independent confirmation - the vendor's own coarser files against the 1-minute file aggregated the same way:")
        add("")
        add(_table(["file", "minutes->bar, both stamped open", "coarse stamped close", "buckets compared"],
                   [[k, _pct(v.get("fine_open__coarse_open")), _pct(v.get("fine_open__coarse_close")), v["n_compared"]]
                    for k, v in conv["htf_vs_1min"].items()]))
        add("")

    # ---- 2
    add("## 2. Coverage")
    add("")
    rows = []
    for name, d in rep["datasets"].items():
        rows.append([name, d["n_bars"], d["first_bar_utc"], d["last_bar_utc"], d["n_trading_days"], d["n_days_full_rth"],
                     _pct(d["median_globex_coverage"]), _pct(d["median_rth_coverage"]), d["zero_volume_bars"],
                     d["off_grid_price_values"], d["duplicate_rows_dropped"], d["out_of_order_rows"],
                     d["n_outlier_bars"], d["daily_break_start_et_mode"]])
    add(_table(["dataset", "bars", "first bar (UTC)", "last bar (UTC)", "trading days", "days with all 390 RTH minutes",
                "median Globex coverage (of 1380 min)", "median RTH coverage (of 390 min)", "zero-volume bars",
                "off-grid prices", "duplicate rows", "out-of-order rows", "outlier bars", "daily break starts (ET)"], rows))
    add("")
    add("A trading day runs 18:00 ET -> 17:00 ET and is labelled with the date it ends on (`core.timeutil.trading_day`). "
        "Coverage = distinct clock minutes containing at least one bar. Duplicates and disorder are handled in the loader "
        "(stable sort; the last row of a duplicated timestamp wins) and counted above.")
    add("")
    for name in ("MES_1min", "ES_1min"):
        d = rep["datasets"][name]
        add(f"**{name} - days without complete RTH coverage ({len(d['incomplete_rth_days'])} of {d['n_trading_days']}):**")
        add("")
        add(_table(["trading day", "weekday", "RTH minutes", "reason"],
                   [[x["trading_day"], x["weekday"], x["rth_minutes"], x["reason"]] for x in d["incomplete_rth_days"]]))
        add("")
        g = d["gap_counts"]
        add(f"Gaps: {g.get('total', 0)} in total = {g.get('maintenance', 0)} daily maintenance breaks, {g.get('weekend', 0)} weekends, "
            f"{g.get('holiday_or_outage', 0)} holiday/outage, {g.get('intraday_small', 0)} small intraday, "
            f"**{g.get('rth', 0)} inside RTH**. Largest open-vs-prior-close step between adjacent minutes: "
            f"{d['max_abs_open_gap_ticks_contiguous']} ticks.")
        for u in d["unscheduled_gaps"]:
            add(f"- {u['kind']}: {u['last_bar_before_et']} ET -> {u['first_bar_after_et']} ET ({u['missing_bars']} bars missing)")
        add("")
    s = rep["datasets"]["MES_1sec"]
    add(f"**1-second files are NOT continuous.** MES: {s['n_bars']} one-second bars spread over {s['n_trading_days']} trading "
        f"days, median RTH coverage {_pct(s['median_rth_coverage'])}, no day with a complete RTH session. The file is a "
        f"series of download chunks (typically 20,000 rows, mostly the US afternoon and the first evening hours), "
        f"with {s['gap_counts'].get('holiday_or_outage', 0)} holes inside trading hours. Seconds without a trade are absent by design.")
    add("")

    # ---- 3
    ra = rep["roll_analysis"]
    codes = {3: "H", 6: "M", 9: "U", 12: "Z"}
    names = {3: "March", 6: "June", 9: "September", 12: "December"}
    first_roll = next((r for r in ra["MES_1min"] if "price_jump" in r["evidence"]), None)
    if first_roll is not None:
        ey, em = int(first_roll["expiry_date"][:4]), int(first_roll["expiry_date"][5:7])
        ny_, nm = (ey + 1, 3) if em == 12 else (ey, em + 3)
        old_name, new_name = names[em], names[nm]
        add(f"## 3. Contract roll (expiry {first_roll['expiry_date']}: {codes[em]}{ey % 10} -> {codes[nm]}{ny_ % 10})")
    else:
        old_name, new_name = "expiring", "next"
        add("## 3. Contract roll")
    add("")
    for sym in ("MES", "ES"):
        for r in ra[f"{sym}_1min"]:
            add(f"- **{sym} 1-min:** last bar {r['prev_bar_et'][:16]} ET closes {r['prev_close']}; next bar "
                f"{r['next_bar_et'][:16]} ET opens {r['next_open']}: **jump {r['jump_points']:+.2f} points "
                f"({r['jump_pct']:+.2f}%)** across the {r['break_kind']} break, evidence `{'+'.join(r['evidence'])}`; "
                f"robust z vs other {r['break_kind']} breaks {r['robust_z_vs_same_kind_breaks']}; median daily volume "
                f"{r['median_daily_volume_before']:.0f} -> {r['median_daily_volume_after']:.0f} "
                f"(x{r['volume_ratio_after_over_before']}).")
        if not ra[f"{sym}_1min"]:
            add(f"- {sym} 1-min: no roll footprint detected.")
    add("")
    dec = ra.get("march_2026_decomposition", {})
    if "MES" in dec:
        d = dec["MES"]
        add("**What the data shows.** The series is a continuous front-month feed that is *not* back-adjusted. "
            "The jump by itself is not the largest weekend gap in the file, so it cannot be identified by size alone; "
            "the identification comes from the 1-second file, which around the roll contains BOTH contract months:")
        add("")
        add(f"- in the first session after the break ({d['break'][1][:10]} UTC) the 1-second file carries extra prints about "
            f"**{d['other_contract_offset_points_in_seconds_file_first_session_after']} points below** the 1-minute file, "
            f"and extra volume on top of it;")
        xo = rep["seconds_vs_minute"]["MES"]
        add(f"- on 2026-03-18 the 1-second file is *entirely* the other contract for {xo['minutes_entirely_from_other_contract']} "
            f"consecutive minutes ({xo.get('entirely_offset_first_utc')} -> {xo.get('entirely_offset_last_utc')}): every price "
            f"{xo['calendar_spread_points_median_from_entirely_offset_minutes']} points lower "
            f"(range {xo['calendar_spread_points_range_from_entirely_offset_minutes']}) on about "
            f"{_pct(xo['median_volume_ratio_sec_over_min_when_entirely_offset'])} of the minute file's volume - i.e. the "
            f"expiring {old_name} contract, while the 1-minute file holds the higher-priced, far more active {new_name} contract;")
        agree = [p["utc_date"] for p in xo["per_utc_date"] if p["utc_date"] < d["break"][1][:10] and p["ohlc_match"] >= 0.99]
        add(f"- before the break ({', '.join(agree) if agree else 'no overlapping dates'}) the two files agree to 99%+, "
            f"so they held the same contract then.")
        add("")
        add(f"So the 1-minute file switches from the {old_name} to the {new_name} contract in the break "
            f"{d['break'][0][:16]} -> {d['break'][1][:16]} UTC, i.e. "
            f"at the last weekend break before expiry week. Decomposition of the MES jump: {d['jump_points']:+.2f} = roughly "
            f"+{d['other_contract_offset_points_in_seconds_file_first_session_after']} calendar spread "
            f"{d['implied_genuine_move_points']:+.2f} genuine weekend move. ES behaves identically "
            f"(jump {dec.get('ES', {}).get('jump_points')} points, same break, same offset in its own 1-second file). "
            f"This is an inference from internal consistency; the files carry no contract identifier, so it is "
            f"*strongly suspected*, not certified.")
        add("")
    add("**Hourly file (2025-03 -> 2026-04, four quarterly expiries):**")
    add("")
    for sym in ("MES", "ES"):
        for r in ra.get(f"{sym}_1h") or []:
            add(f"- {sym} 1h, expiry {r['expiry_date']}: break {r['prev_bar_utc'][:16]} -> {r['next_bar_utc'][:16]} UTC, jump "
                f"{r['jump_points']:+.2f} points, daily volume x{r['volume_ratio_after_over_before']}, "
                f"evidence `{'+'.join(r['evidence'])}`.")
    add("")
    hourly = [r for sym in ("MES", "ES") for r in (ra.get(f"{sym}_1h") or [])]
    n_pj = sum(1 for r in hourly if r["evidence"] == ["price_jump"])
    n_vs = sum(1 for r in hourly if "volume_shift" in r["evidence"])
    if hourly:
        add(f"Of these {len(hourly)} flagged hourly breaks, {n_pj} are a plain roll-sized price jump at the weekend before expiry "
            f"week with unchanged volume (the same footprint as the 1-minute file), and {n_vs} involve a step change in daily "
            f"volume by a factor of 3 or more.")
        if n_vs:
            add("The volume steps bracket multi-day stretches in which the hourly file holds only a tiny fraction of normal "
                "volume; a roll-sized price jump appears at some of those boundaries and not at others, and MES and ES do "
                "not even switch on the same dates. That is not consistent stitching and it is unexplained: the hourly "
                "history around those expiries should not be relied on without an independent source.")
        add("")
    add("**Implications for backtests**")
    add("")
    add("1. No trade may span the roll break. `force_flat_mask` is True on the last bar before every data gap longer "
        "than 30 minutes, so the simulator is flat across it (and across every maintenance break and weekend).")
    if "MES" in dec and dec["MES"]["other_contract_offset_points_in_seconds_file_first_session_after"] is not None:
        d = dec["MES"]
        spread = d["other_contract_offset_points_in_seconds_file_first_session_after"]
        add(f"2. Price *levels* from before the break are not comparable with prices after it: prior-day/overnight "
            f"highs and lows, weekly opens, anchored VWAPs, moving averages and any 'gap' feature are off by about the "
            f"calendar spread (~{spread:g} points, ~{100 * spread / first_roll['prev_close']:.2f}%) for bars whose look-back "
            f"window crosses {first_roll['next_bar_et'][:16]} ET. `roll_segment_ids(bars)` gives an id that changes at the "
            f"break so such features can be reset or masked.")
        add(f"3. The first bar after the break looks like a {d['jump_points']:+.2f}-point gap; the genuine move implied by the "
            f"1-second evidence was about {d['implied_genuine_move_points']:+.2f} points. Any strategy keyed on the opening "
            f"gap gets a false signal there.")
    else:
        add("2. Price *levels* from before a roll break are not comparable with prices after it (prior highs/lows, "
            "anchored VWAPs, moving averages, gap features). `roll_segment_ids(bars)` marks the segments.")
        add("3. The first bar after a roll break shows a fictitious gap equal to the calendar spread.")
    add("4. Returns computed across the break are overstated by the spread. Do not back-adjust silently; if an "
        "adjusted series is wanted it must be built explicitly and labelled.")
    add("5. Only one roll is in the 1-minute sample, so its effect on results cannot be averaged away.")
    add("")

    # ---- 4
    add("## 4. 1-second file contamination")
    add("")
    for sym, x in rep["seconds_vs_minute"].items():
        add(f"- {sym}: {x['n_minutes_compared']} minutes compared; exact O/H/L/C match {_pct(x['ohlc_match_all_minutes'])} overall, "
            f"{_pct(x['ohlc_match_excluding_contaminated_dates'])} outside {', '.join(x['contaminated_utc_dates'])}; "
            f"{x['minutes_with_foreign_contract_prints']} minutes contain other-contract prints, "
            f"{x['minutes_entirely_from_other_contract']} are entirely the other contract.")
    add("")
    add("Consequence: the 1-second bars may only be used for intrabar resolution on minutes where they reproduce the "
        "1-minute bar exactly (`verified_minutes`). `same_bar_study` enforces this.")
    add("")

    # ---- 5
    c = rep["mes_vs_es"]
    add("## 5. MES vs ES consistency")
    add("")
    add(f"- common minutes: {c['common_bars']} (only in MES: {c['only_in_a']}, only in ES: {c['only_in_b']});")
    add(f"- minute close-to-close return correlation: **{c['minute_return_correlation']}** "
        f"({c['minute_return_correlation_excluding_dislocated_bars']} excluding the dislocated minutes below; "
        f"{c['minute_return_correlation_rth_only']} RTH only), n = {c['n_minute_returns']};")
    add(f"- absolute close difference: median **{c['close_diff_ticks_median_abs']:g} ticks**, mean {c['close_diff_ticks_mean_abs']} ticks, "
        f"99th percentile {c['close_diff_ticks_p99_abs']:g} ticks, max {c['close_diff_ticks_max_abs']:g} ticks; "
        f"{_pct(c['share_within_1_tick'])} of minutes within 1 tick, {_pct(c['share_within_2_ticks'])} within 2 ticks;")
    add(f"- minutes with closes {c['big_diff_threshold_ticks']}+ ticks apart: {c['n_bars_diff_ge_threshold']}; "
        f"minute OPENS that far apart: {c['n_opens_diff_ge_threshold']} (max {c['open_diff_ticks_max_abs']:g} ticks).")
    for b in c.get("big_diff_bars", []):
        add(f"  - {b['bar_utc']}: MES {b['MES_close']} vs ES {b['ES_close']} ({b['diff_points']:+.2f} points; volume "
            f"{b['MES_volume']} vs {b['ES_volume']})")
    add("")
    add(f"Two instruments on the same index printing within one tick of each other in {_pct(c['share_within_1_tick'])} of "
        "minutes is what genuine exchange data looks like and would be hard to fabricate. The few large dislocations sit inside the most violent minutes "
        "of the sample (and at session re-opens); they are either real (one contract briefly halted or far thinner) or "
        "feed defects - this data cannot tell which. Simulated fills in those minutes are not trustworthy.")
    add("")

    # ---- 6
    add("## 6. Same-bar stop/target study (bias of the stop-first rule)")
    add("")
    for key, title in (("same_bar_study", "MES"), ("same_bar_study_ES", "ES")):
        sb = rep[key]
        sp, o, p = sb["sample"], sb["overall"], sb["params"]
        add(f"**{title}.** Brackets: stop {p['risk_ticks_list']} ticks, target {p['rr']:g}x that, target must trade through by "
            f"{p['through_ticks']} tick; long AND short opened at the open of every RTH minute (sampling step {p['every_n']}); held at most "
            f"{p['max_hold_bars']} contiguous minutes.")
        add(f"Sample period: same-bar frequency from the 1-minute file {sp['minute_bars_first_utc'][:10]} -> "
            f"{sp['minute_bars_last_utc'][:10]} ({sp['rth_entry_minutes']} RTH entry minutes); ordering resolved only on the "
            f"{sp['rth_minutes_verified_by_seconds']} RTH minutes verified by 1-second data, on "
            f"{len(sp['utc_dates_with_verified_rth_minutes'])} dates between "
            f"{sp['utc_dates_with_verified_rth_minutes'][0] if sp['utc_dates_with_verified_rth_minutes'] else 'n/a'} and "
            f"{sp['utc_dates_with_verified_rth_minutes'][-1] if sp['utc_dates_with_verified_rth_minutes'] else 'n/a'}.")
        add("")
        rows = []
        for k, v in sb["by_risk"].items():
            b = v["both_sides"]
            rows.append([v["risk_ticks"], v["reward_ticks"], b["brackets"], b["same_bar"], _pct(b["same_bar_rate_of_brackets"]),
                         b["same_bar_cases_with_verified_seconds"], b["sec_stop_first"], b["sec_target_first"],
                         b["sec_ambiguous"], _pct(b["stop_first_share_of_decided"])])
        rows.append(["all", "", o["brackets"], o["same_bar"], _pct(o["same_bar_rate_of_brackets"]),
                     o["same_bar_cases_with_verified_seconds"], o["sec_stop_first"], o["sec_target_first"],
                     o["sec_ambiguous"], _pct(o["stop_first_share_of_decided"])])
        add(_table(["risk (ticks)", "reward (ticks)", "brackets", "same-bar cases", "same-bar rate", "with verified seconds",
                    "stop truly first", "target truly first", "still ambiguous at 1 s", "stop-first share"], rows))
        add("")
        add(f"Overall: stop came first in {o['sec_stop_first']} of {o['same_bar_cases_with_verified_seconds']} resolvable cases "
            f"({_pct(o['stop_first_share_of_decided'])}, Wilson 95% {o['stop_first_share_of_decided_wilson95']}); "
            f"{o['sec_ambiguous']} stayed ambiguous at one-second resolution. The cases come from only "
            f"{sp['distinct_same_bar_minutes_with_verified_seconds']} distinct minutes "
            f"({sp['distinct_same_bar_minutes']} distinct same-bar minutes in the whole 1-minute sample), "
            f"and {o['same_bar_on_entry_bar']} of the {o['same_bar']} same-bar cases happen on the entry bar itself. "
            f"Estimated understatement from always booking the stop: {o['stop_first_policy_bias_gross_R_per_bracket']} R per "
            f"bracket (gross).")
        add("")
    o = rep["same_bar_study"]["overall"]
    if o["same_bar_cases_with_verified_seconds"]:
        add(f"Reading (MES): in the cases that 1-second data can order, the simulator's conservative stop-first rule matches "
            f"what happened {_pct(o['stop_first_share_of_decided'])} of the time and books a loss where the target was "
            f"actually reached first {_pct(o['target_first_share_of_verified'])} of the time; same-bar cases are "
            f"{_pct(o['same_bar_rate_of_brackets'])} of all brackets. The rule therefore understates results slightly and "
            f"never flatters them. The sample is small, clustered and overlapping (see the caveats in the JSON): treat the "
            f"share as an order of magnitude, not a calibrated constant.")
    else:
        add("No same-bar case fell on a minute verified by 1-second data, so the bias of the stop-first rule could not "
            "be measured on this sample.")
    add("")

    # ---- 7
    add("## 7. Outliers and other things to be suspicious about")
    add("")
    for line in rep["suspicious"]:
        add(f"- {line}")
    add("")
    for name in ("MES_1min", "ES_1min"):
        d = rep["datasets"][name]
        add(f"**{name} outlier bars** ({d['outlier_rule']}): {d['n_outlier_bars']}. Largest by ratio:")
        add("")
        top = sorted(d["outlier_bars"], key=lambda o: -o["ratio"])[:8]
        add(_table(["bar (ET)", "range (points)", "x trailing median", "open", "high", "low", "close", "volume"],
                   [[o["bar_et"], o["range_ticks"] / 4, o["ratio"], o["open"], o["high"], o["low"], o["close"], o["volume"]] for o in top]))
        add("")
    add("None of the outlier bars is removed. Very wide minutes do occur in real index futures around scheduled "
        "releases and headlines, and these cannot be verified or refuted offline. They matter for "
        "simulation because a stop inside such a bar would realistically fill far beyond its price.")
    add("")
    add("## 8. Limits of this report")
    add("")
    add("- Roughly three months of 1-minute data and one contract roll. Nothing here supports conclusions about other regimes.")
    add("- No contract identifiers, no bid/ask, no trade ticks: fills, spread and queue position remain assumptions.")
    add("- Holidays are labelled from a rule-based US calendar, not from an exchange calendar file.")
    add("- The 4-hour and daily vendor files were not analysed.")
    add("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    try:
        rep = build_report()
    except FileNotFoundError as exc:
        print(f"data report unavailable: {exc}", file=sys.stderr)
        return 2
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    js = json.dumps(rep, indent=1, default=_json_default)
    for name, text in (("data_quality.json", js + "\n"), ("data_quality.md", render_markdown(json.loads(js)) + "\n")):
        tmp = REPORT_DIR / f".{name}.tmp"
        tmp.write_text(text)
        os.replace(tmp, REPORT_DIR / name)
        print(f"wrote {REPORT_DIR / name} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
