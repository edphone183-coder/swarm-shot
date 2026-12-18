"""Static tests for the dashboard generator, plus the SYNTHETIC sample fixture.

``synthetic_sample_data()`` builds a small, deterministic, clearly labelled SYNTHETIC
data set (seeded random-walk bars, never market data) used only to exercise the layout.
Regenerate the reviewable sample page with::

    python -m tests.test_dashboard --write-sample
"""

from __future__ import annotations

import json
import math
import random
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

from mesone.dashboard.build import (
    SIM_ONLY_NOTICE,
    SYNTHETIC_LABEL,
    build_dashboard,
    embed_json,
    main,
    render_html,
)

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_REPORT = ROOT / "reports" / "dashboard_sample.html"
SAMPLE_BANNER = "SAMPLE — SYNTHETIC LAYOUT FIXTURE — NOT RESULTS"

_POINT_VALUE = 5.0  # dollars per index point (micro contract), used only by this fixture
_T0 = 1_768_919_400  # arbitrary fixed epoch second for the first synthetic day


def _wilson(wins: int, n: int) -> list[float | None]:
    if n <= 0:
        return [None, None]
    z, p = 1.96, wins / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(mid - half, 4), round(mid + half, 4)]


def _q(price: float) -> float:
    return round(price * 4) / 4


def _synthetic_trade(rng: random.Random, tid: int, strategy: str, split: str, day: int, delay: int, cost: float) -> dict[str, Any]:
    """Simulate one bracket trade on a SYNTHETIC seeded random walk of one-minute bars."""
    ts0 = _T0 + day * 86_400 + rng.randrange(0, 180) * 60
    price = _q(6800 + rng.uniform(-60, 60))
    bars: list[list[float]] = []
    for i in range(96):
        o = price
        c = _q(o + rng.gauss(0, 1.1))
        hi = _q(max(o, c) + abs(rng.gauss(0, 0.5)))
        lo = _q(min(o, c) - abs(rng.gauss(0, 0.5)))
        bars.append([ts0 + 60 * i, o, hi, lo, c])
        price = c
    side = 1 if rng.random() < 0.5 else -1
    dec = 20
    ei = dec + 1 + delay
    entry = bars[ei][1]
    stop = entry - side * 4.0
    target = entry + side * 13.0
    exit_px, reason, xi, ambiguous = bars[ei + 45][4], "time", ei + 45, False
    flat_at = ei + 30 if rng.random() < 0.2 else None
    mfe = mae = 0.0
    for i in range(ei, ei + 46):
        _, _, hi, lo, c = bars[i]
        fav = (hi - entry) if side == 1 else (entry - lo)
        adv = (entry - lo) if side == 1 else (hi - entry)
        hit_stop, hit_target = adv >= 4.0, fav >= 13.0
        mfe, mae = max(mfe, min(fav, 13.0)), max(mae, min(adv, 4.0))
        if hit_stop:
            exit_px, reason, xi, ambiguous = stop, "stop", i, hit_target
            break
        if hit_target:
            exit_px, reason, xi = target, "target", i
            break
        if flat_at is not None and i == flat_at:
            exit_px, reason, xi = c, "session_flat", i
            break
    risk = 4.0 * _POINT_VALUE + cost
    gross = (exit_px - entry) * side * _POINT_VALUE
    net = round(gross - cost, 2)
    category = {
        "target": "plan_followed", "time": "stalled", "session_flat": "session_end",
        "stop": "target_never_threatened" if mfe < 2.0 else "gave_back_open_profit",
    }[reason]
    return {
        "id": tid, "strategy": strategy, "split": split, "side": side,
        "decision_ts": bars[dec][0] + 60, "entry_ts": bars[ei][0], "exit_ts": bars[xi][0],
        "entry": entry, "stop": stop, "target": target, "exit": exit_px, "exit_reason": reason, "qty": 1,
        "net": net, "r": round(net / risk, 3), "mfe_r": round(mfe / 4.0, 2), "mae_r": round(mae / 4.0, 2),
        "planned_rr": round((13.0 * _POINT_VALUE - cost) / risk, 2), "ambiguous": ambiguous,
        "category": category, "lesson": f"SAMPLE lesson text for a synthetic {reason} exit ({category}).",
        "avoidable": category == "gave_back_open_profit",
        "bars": bars[: min(len(bars), xi + 9)], "_day": day, "_gross": round(gross, 2),
    }


def _summary(name: str, split: str, trades: list[dict[str, Any]], signals: int) -> dict[str, Any]:
    n = len(trades)
    wins = sum(1 for t in trades if t["net"] > 0)
    nets = [t["net"] for t in trades]
    gains = sum(x for x in nets if x > 0)
    losses = -sum(x for x in nets if x < 0)
    eq, peak, dd = 0.0, 0.0, 0.0
    for x in nets:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    avg_win = gains / wins if wins else None
    avg_loss = losses / (n - wins) if n - wins else None
    return {
        "name": name, "split": split, "completed": n, "wins": wins,
        "win_rate": round(wins / n, 4) if n else None, "wilson": _wilson(wins, n),
        "net": round(sum(nets), 2), "expectancy": round(sum(nets) / n, 2) if n else None,
        "profit_factor": round(gains / losses, 2) if n and losses > 0 else None,
        "payoff": round(avg_win / avg_loss, 2) if avg_win and avg_loss else None,
        "planned_rr": trades[0]["planned_rr"] if n else None,
        "mean_r": round(sum(t["r"] for t in trades) / n, 3) if n else None,
        "max_dd": round(dd, 2) if n else None, "marked_dd": None,
        "excl_best3": round(sum(sorted(nets)[:-3]), 2) if n > 3 else None,
        "target_hit_rate": round(sum(1 for t in trades if t["exit_reason"] == "target") / n, 4) if n else None,
        "signals": signals, "rejected": signals - n,
    }


def synthetic_sample_data() -> dict[str, Any]:
    """Deterministic SYNTHETIC fixture covering every block of docs/DASHBOARD_DATA.md."""
    plan = {("trend_retest", "research"): 14, ("trend_retest", "holdout"): 9,
            ("opening_range", "research"): 11, ("opening_range", "holdout"): 7,
            ("vwap_reversion", "research"): 8, ("vwap_reversion", "holdout"): 0}
    costs, delays = [3.0, 7.0, 11.0], [0, 1, 2]
    strategies, matrix, curves, daily, exits, journal = [], [], {}, {}, {}, []
    tid = 0
    for (name, split), n in plan.items():
        key = f"{name}|{split}"
        base_day = 0 if split == "research" else 40
        seeds = [hash_seed(name, split, i) for i in range(n)]
        days = sorted(random.Random(hash_seed(name, split, 999)).sample(range(base_day, base_day + 30), n))
        for cost in costs:
            for delay in delays:
                ts = [_synthetic_trade(random.Random(s), 0, name, split, d, delay, cost) for s, d in zip(seeds, days)]
                wins = sum(1 for t in ts if t["net"] > 0)
                matrix.append({"strategy": name, "split": split, "cost": cost, "delay": delay, "completed": n,
                               "win_rate": round(wins / n, 4) if n else None, "net": round(sum(t["net"] for t in ts), 2)})
        trades = []
        for s, d in zip(seeds, days):
            tid += 1
            trades.append(_synthetic_trade(random.Random(s), tid, name, split, d, 1, 7.0))
        strategies.append(_summary(name, split, trades, signals=n * 3 + 4))
        eq, curve, per_day = 10_000.0, [[_T0 + base_day * 86_400, 10_000.0]], {}
        for t in trades:
            eq = round(eq + t["net"], 2)
            curve.append([t["exit_ts"], eq])
            day_int = 20260120 + t["_day"] if t["_day"] < 12 else 20260201 + (t["_day"] - 12) % 28 + 100 * ((t["_day"] - 12) // 28)
            per_day[day_int] = round(per_day.get(day_int, 0.0) + t["net"], 2)
        if n:
            curves[key] = curve
            daily[key] = [[d, v] for d, v in sorted(per_day.items())]
            exits[key] = {r: sum(1 for t in trades if t["exit_reason"] == r) for r in ("target", "stop", "session_flat", "time")
                          if any(t["exit_reason"] == r for t in trades)}
        journal.extend(trades)
    research = [t for t in journal if t["split"] == "research"]
    for t in journal:
        t.pop("_day"), t.pop("_gross")
    journal[3]["lesson"] = None  # exercise "unavailable"
    head = next(s for s in strategies if s["name"] == "trend_retest" and s["split"] == "holdout")

    rng = random.Random(4242)
    nets = [t["net"] for t in research]
    paths = sorted(10_000.0 + sum(rng.choice(nets) for _ in range(len(nets))) for _ in range(2000))
    pct = {str(p): round(paths[min(len(paths) - 1, int(len(paths) * p / 100))], 2) for p in (5, 25, 50, 75, 95)}
    mistakes: dict[str, list[float]] = {}
    for t in journal:
        if t["net"] < 0:
            mistakes.setdefault(t["category"], []).append(t["net"])

    return {
        "generated_at": "2026-12-18T20:00:00Z", "cycle": "SAMPLE", "banner": SAMPLE_BANNER,
        "data": {"symbol": "MES", "source": "SYNTHETIC seeded random walk (tests/test_dashboard.py)",
                 "provenance_note": "SAMPLE fixture: every number on this page comes from a seeded synthetic generator "
                                    "written for layout review. Nothing here is market data or a research result.",
                 "first": "2026-01-20", "last": "2026-04-15", "trading_days": 61, "bars": 84075,
                 "quality_flags": ["SYNTHETIC sample — not market data", "sample flag: short history"], "synthetic": True},
        "account": {"start_equity": 10000.0, "target_equity": 500000.0, "official_trades_target": 120000},
        "champion": {"name": "trend_retest", "status": "provisional (sample)",
                     "reason": "SAMPLE text: chosen only so the layout shows a champion with trades."},
        "headline": {"label": "trend_retest, standard profile ($7, 1-bar delay)", "split": "holdout",
                     **{k: head[k] for k in ("completed", "wins", "win_rate", "wilson", "net", "expectancy",
                                               "profit_factor", "payoff", "planned_rr", "max_dd", "marked_dd")},
                     "official_120k_win_rate": round(head["wins"] / 120000, 8)},
        "splits": {"research": {"first": "2026-01-20", "last": "2026-03-10", "days": 36},
                   "holdout": {"first": "2026-03-11", "last": "2026-04-15", "days": 24}},
        "strategies": strategies, "scenario_matrix": matrix, "equity_curves": curves, "daily_pnl": daily,
        "exit_reasons": exits, "trades": journal[:30],
        "ml": {"verdict": "no detectable skill (sample)", "n": 300, "auc": 0.512, "auc_ci": [0.441, 0.583], "brier": 0.203,
               "brier_skill": -0.012,
               "reliability": [{"bin": "0.1-0.2", "n": 62, "predicted": 0.16, "observed": 0.21},
                               {"bin": "0.2-0.3", "n": 118, "predicted": 0.25, "observed": 0.22},
                               {"bin": "0.3-0.4", "n": 84, "predicted": 0.34, "observed": 0.31},
                               {"bin": "0.4-0.5", "n": 36, "predicted": 0.44, "observed": None}],
               "gate": {"ungated_total_r": -4.1, "gated_total_r": -2.3, "diff_ci": [-6.0, 9.2],
                        "verdict": "SAMPLE text: interval spans zero, so the gate is not shown to help."}},
        "hypotheses": [
            {"id": "H1", "statement": "SAMPLE: retests after a trend day have positive expectancy.", "result": "not supported", "evidence": "SAMPLE evidence text."},
            {"id": "H2", "statement": "SAMPLE: a one-bar delay does not change the sign of net.", "result": "supported", "evidence": "SAMPLE evidence text."},
            {"id": "H3", "statement": "SAMPLE: the ML gate improves total R.", "result": "inconclusive", "evidence": None}],
        "benchmark_audit": {"summary": ["SAMPLE finding: benchmark rows below are synthetic placeholders for layout only.",
                                        "SAMPLE finding: a second bullet to check list spacing."],
                            "rows": [{"model": "SAMPLE-A", "delay": 0, "trades": 231, "win_rate": 0.5758, "wilson": _wilson(133, 231), "net": 3984.25},
                                     {"model": "SAMPLE-A", "delay": 1, "trades": 229, "win_rate": 0.4585, "wilson": _wilson(105, 229), "net": -412.5}]},
        "monte_carlo": {"category": "monte_carlo", "bootstrap_paths": len(paths), "unique_historical_days": 36,
                        "unique_historical_trades": len(nets), "p_target": 0.0,
                        "p_ruin": round(sum(1 for p in paths if p <= 0) / len(paths), 4),
                        "ending_equity_percentiles": pct,
                        "note": "SAMPLE: bootstrap of the synthetic research trades above; resampling adds no new evidence."},
        "same_bar": {"ambiguous_trades": sum(1 for t in journal if t["ambiguous"]), "net_stop_first": -120.5, "net_target_first": None,
                     "one_second_study": {"available": False, "reason": "SAMPLE: no one-second data in the fixture"}},
        "audit": {"checked": 42, "failed": 0, "warnings": 2, "findings": ["SAMPLE finding: nothing audited in a fixture."]},
        "risk": {"status": "active", "config": {"risk_fraction": 0.005, "max_contracts": 1, "daily_loss_limit": 150.0,
                                                "flatten_before_close": True}, "events": 0},
        "research_counts": {"unique_market_dates": 61, "unique_signals": sum(s["signals"] for s in strategies),
                            "unique_trades": len(journal), "training_examples": 300,
                            "simulated_scenarios": len(matrix), "bootstrap_paths": len(paths)},
        "learning": {"notes": ["SAMPLE note: stops dominate exits in a driftless random walk, as expected.",
                               "SAMPLE note: results do not survive higher costs."],
                     "mistakes": [{"category": c, "count": len(v), "net": round(sum(v), 2)} for c, v in sorted(mistakes.items())]},
        "session_stats": [{"session": "overnight", "bars": 52000, "mean_range_ticks": 4.2, "mean_volume": 310},
                          {"session": "rth_open", "bars": 3600, "mean_range_ticks": 9.1, "mean_volume": 2100},
                          {"session": "rth_close", "bars": 3600, "mean_range_ticks": 7.4, "mean_volume": None}],
        "weaknesses": ["SAMPLE: fixture data is synthetic.", "SAMPLE: sample size is tiny."],
        "next_steps": ["SAMPLE: replace this fixture with reports/dashboard_data.json.", "SAMPLE: review layout on a phone."],
        "knowledge": {"notes": 50, "by_grade": {"A": 10, "B": 22, "C": 18}, "hypotheses": 30},
        "news": {"available": False, "note": "No live news feed. Offline FOMC schedule only."},
        "system": {"cpu_count": 4, "load_avg": [0.5, 0.4, 0.3], "db_size_mb": 1.2, "tests_passed": 300, "tests_failed": 0,
                   "runtime_seconds": 120},
    }


def hash_seed(name: str, split: str, i: int) -> int:
    """Stable (process-independent) seed for the synthetic generator."""
    return sum((j + 1) * ord(ch) for j, ch in enumerate(f"{name}/{split}")) * 1000 + i


class _Scripts(HTMLParser):
    """Collect script blocks and any attribute that could load a resource."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: list[tuple[dict[str, str | None], str]] = []
        self.resource_attrs: list[tuple[str, str, str | None]] = []
        self._in: dict[str, str | None] | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        for a in ("src", "srcset", "poster", "data", "action"):
            if a in d:
                self.resource_attrs.append((tag, a, d[a]))
        if tag == "link" or (tag == "a" and not (d.get("href") or "").startswith("#")):
            self.resource_attrs.append((tag, "href", d.get("href")))
        if tag == "script":
            self._in, self._buf = d, []

    def handle_data(self, data: str) -> None:
        if self._in is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in is not None:
            self.scripts.append((self._in, "".join(self._buf)))
            self._in = None


def _parse(document: str) -> _Scripts:
    p = _Scripts()
    p.feed(document)
    p.close()
    return p


def _embedded(document: str) -> Any:
    blocks = [body for attrs, body in _parse(document).scripts if attrs.get("type") == "application/json"]
    assert len(blocks) == 1
    return json.loads(blocks[0])


def _build(tmp_path: Path, data: Any, name: str = "d") -> str:
    src = tmp_path / f"{name}.json"
    src.write_text(json.dumps(data), encoding="utf-8")
    out = build_dashboard(src, tmp_path / f"{name}.html")
    assert out == tmp_path / f"{name}.html"
    return out.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def sample() -> dict[str, Any]:
    return synthetic_sample_data()


def test_sample_fixture_is_deterministic_and_labelled(sample: dict[str, Any]) -> None:
    assert sample == synthetic_sample_data()
    assert "SAMPLE" in sample["banner"] and sample["data"]["synthetic"] is True


@pytest.mark.parametrize("which", ["sample", "empty"])
def test_no_external_resources(tmp_path: Path, sample: dict[str, Any], which: str) -> None:
    doc = _build(tmp_path, sample if which == "sample" else {})
    low = doc.lower()
    for needle in ("http://", "https://", "//cdn", "@import", "url(", "<link", "<iframe", "<img", "fetch(", "xmlhttprequest", "websocket", "sendbeacon", "import("):
        assert needle not in low, needle
    parsed = _parse(doc)
    assert parsed.resource_attrs == []
    assert all("src" not in attrs for attrs, _ in parsed.scripts)
    assert "default-src 'none'" in doc


def test_banner_provenance_and_synthetic_label(tmp_path: Path, sample: dict[str, Any]) -> None:
    doc = _build(tmp_path, sample)
    static = doc.split('<script type="application/json"')[0]
    assert SAMPLE_BANNER in static
    assert SYNTHETIC_LABEL in static
    assert SIM_ONLY_NOTICE in static
    assert "SAMPLE fixture: every number on this page" in static
    assert static.index(SAMPLE_BANNER) < static.index('id="app"')
    not_synth = dict(sample, data=dict(sample["data"], synthetic=False))
    assert 'id="synthetic-label"' not in _build(tmp_path, not_synth, "ns")


def test_empty_json_renders_unavailable_not_numbers(tmp_path: Path) -> None:
    doc = _build(tmp_path, {})
    static = doc.split('<script type="application/json"')[0]
    assert 'id="banner"' not in static and 'id="synthetic-label"' not in static
    assert static.count('<span class="na">unavailable</span>') >= 6  # cycle, generated, note, symbol, source, range...
    assert SIM_ONLY_NOTICE in static
    assert _embedded(doc) == {}
    assert not re.search(r"lorem|placeholder=\"\d", doc, re.I)


def test_embedded_data_cannot_break_out(tmp_path: Path, sample: dict[str, Any]) -> None:
    evil = '</script><script>window.__pwned=1</script><!-- <img src=x onerror=alert(1)> & \u2028'
    data = dict(sample, banner=evil, champion={"name": evil, "status": "</ScRiPt>", "reason": "{{JS}} {{DATA_JSON}}"})
    data["data"] = dict(sample["data"], provenance_note=evil)
    doc = _build(tmp_path, data)
    assert doc.lower().count("</script") == 2  # exactly the data block and the page script
    assert doc.lower().count("<script") == 2
    assert "&lt;/script&gt;&lt;script&gt;window.__pwned=1" in doc  # header copy is HTML-escaped
    assert _embedded(doc) == data  # a real HTML parser sees one intact JSON block that round-trips
    assert doc.count("(function () {\n  'use strict';") == 1  # placeholder text in data was not expanded


def test_non_finite_numbers_become_null() -> None:
    text = embed_json({"a": float("nan"), "b": [float("inf"), 1.5], "c": {"d": float("-inf")}})
    assert json.loads(text) == {"a": None, "b": [None, 1.5], "c": {"d": None}}
    assert "NaN" not in text and "Infinity" not in text


def test_build_is_deterministic(tmp_path: Path, sample: dict[str, Any]) -> None:
    a = _build(tmp_path, sample, "a")
    b = _build(tmp_path, sample, "b")
    assert a == b == render_html(sample)
    assert a.startswith("<!DOCTYPE html>")


def test_cli_and_errors(tmp_path: Path, sample: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "in.json"
    src.write_text(json.dumps(sample), encoding="utf-8")
    assert main([str(src), str(tmp_path / "sub" / "out.html")]) == 0
    assert (tmp_path / "sub" / "out.html").read_text(encoding="utf-8") == render_html(sample)
    assert main([str(tmp_path / "missing.json"), str(tmp_path / "x.html")]) == 1
    assert not (tmp_path / "x.html").exists()  # nothing is invented when the data file is absent
    (tmp_path / "list.json").write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError):
        build_dashboard(tmp_path / "list.json", tmp_path / "y.html")
    capsys.readouterr()


def test_committed_sample_report_matches_fixture(sample: dict[str, Any]) -> None:
    assert SAMPLE_REPORT.exists(), "run: python -m tests.test_dashboard --write-sample"
    assert SAMPLE_REPORT.read_text(encoding="utf-8") == render_html(sample), (
        "reports/dashboard_sample.html is stale; run: python -m tests.test_dashboard --write-sample"
    )


if __name__ == "__main__":
    if "--write-sample" in sys.argv:
        SAMPLE_REPORT.parent.mkdir(parents=True, exist_ok=True)
        SAMPLE_REPORT.write_text(render_html(synthetic_sample_data()), encoding="utf-8", newline="\n")
        print(f"wrote {SAMPLE_REPORT} (SYNTHETIC sample)")
    else:
        print("usage: python -m tests.test_dashboard --write-sample")
