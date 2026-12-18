"""Vectorised, path-dependent Monte Carlo of an ACCOUNT trading a fixed set of historical trades.

Input: one array per HISTORICAL trading day (empty days included), each row a trade as
``(risk_per_contract_cents, net_pnl_per_contract_cents)`` in the order the trades happened.
Each simulated path draws a sequence of days with the stationary block bootstrap (blocks of
consecutive historical days, geometric length with mean ``mean_block_days``; within-day order
is always preserved) and replays the account rules trade by trade:

* contracts = ``floor(equity * risk_fraction / risk_per_contract)``, capped by ``max_contracts``
  and by ``floor(equity / margin_per_contract)`` -- always a whole number, never forced to 1;
* 0 contracts -> the trade is SKIPPED and counted;
* optional daily loss limit (no further trades that day once breached);
* RUIN when equity cannot fund one contract: below the margin for one contract, or the risk
  budget ``equity * risk_fraction`` is below the smallest per-contract risk in the whole history;
* stop at the target equity; optional stop after ``horizon_trades`` executed trades.

Bootstrap paths re-use the same historical trades; they are not independent evidence. A million
paths over 200 historical trades are still 200 trades of evidence. Counters are therefore kept
strictly separate: ``unique_historical_days``, ``unique_historical_trades``, ``bootstrap_paths``,
``simulated_trade_events``.

numpy across paths (Python loop only over days x max trades per day); paths are processed in
chunks with one deterministic seed per chunk (``SeedSequence([seed, chunk_index])``), so memory
is bounded and a run resumed from its checkpoint (``<base>.npz`` + ``<base>.json``) is
bit-identical to an uninterrupted one. ``max_seconds`` stops gracefully between chunks (a chunk
that cannot finish in time is discarded) and the result reports how many paths actually ran.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import resource
import shutil
import tempfile
import time
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import numpy as np

from mesone.core.timeutil import trading_day
from mesone.core.types import Trade
from mesone.evaluation.stats import wilson_interval

CATEGORY = "monte_carlo"
DISCLAIMER = "Bootstrap paths re-use the same historical trades; they are not independent evidence."
PERCENTILES = (5, 25, 50, 75, 95)

OUT_HORIZON_DAYS = 0      # ran out of simulated days (or of data, for no-wrap replays)
OUT_TARGET = 1
OUT_RUIN_MARGIN = 2       # equity below the margin for one contract
OUT_RUIN_RISK = 3         # risk budget below the smallest per-contract risk in the history
OUT_HORIZON_TRADES = 4    # executed the requested number of trades
OUT_DD_HALT = 5           # drawdown limit breached and halt_on_drawdown_breach=True
OUTCOME_NAMES = {OUT_HORIZON_DAYS: "horizon_days", OUT_TARGET: "target", OUT_RUIN_MARGIN: "ruin_margin",
                 OUT_RUIN_RISK: "ruin_risk_budget", OUT_HORIZON_TRADES: "horizon_trades",
                 OUT_DD_HALT: "drawdown_halt"}
_PPM = 1_000_000
_ARRAYS = {"ending_equity": np.int64, "max_dd_cents": np.int64, "max_dd_pct": np.float64, "trades": np.int64,
           "skipped": np.int64, "days": np.int64, "outcome": np.int8, "dd_breach": np.bool_,
           "trades_to_target": np.int64}

__all__ = ["run_account_paths", "days_from_trades", "describe_days", "resource_snapshot", "CATEGORY", "DISCLAIMER"]


# --------------------------------------------------------------------------- input handling
def days_from_trades(trades: Sequence[Trade], trading_days: Iterable[int]) -> list[np.ndarray]:
    """Build the engine input from ``Trade`` objects.

    Returns one ``int64`` array of shape ``(k, 2)`` per entry of ``trading_days`` (YYYYMMDD ints,
    every session of the sample INCLUDING zero-trade days), columns
    ``(risk_per_contract_cents, net_pnl_per_contract_cents)``, trades in entry order.
    A trade belongs to the trading day on which it was CLOSED (same rule as ``daily_pnl``).
    Per-contract values divide the trade totals by ``plan.qty``; if that is not exact the risk
    is rounded up and the P&L rounded down (conservative). A trade closing on a day missing
    from ``trading_days`` raises ``ValueError`` -- trades are never dropped.
    """
    days = [int(d) for d in trading_days]
    if len(set(days)) != len(days):
        raise ValueError("trading_days contains duplicates")
    days = sorted(days)
    pos = {d: i for i, d in enumerate(days)}
    buckets: list[list[tuple[int, int, int]]] = [[] for _ in days]
    if trades:
        td = trading_day(np.array([t.exit_ts for t in trades], dtype=np.int64))
        for t, d in zip(trades, td.tolist()):
            if d not in pos:
                raise ValueError(f"trade closed on trading day {d}, which is not in trading_days")
            q = int(t.plan.qty)
            if q < 1 or t.plan.net_risk_cents <= 0:
                raise ValueError("trade with non-positive quantity or planned risk")
            risk = -(-int(t.plan.net_risk_cents) // q)          # ceil
            net = int(t.net_pnl_cents) // q                      # floor
            buckets[pos[d]].append((int(t.entry_ts), risk, net))
    out = []
    for b in buckets:
        b.sort(key=lambda z: z[0])
        out.append(np.array([(r, n) for _, r, n in b], dtype=np.int64).reshape(-1, 2))
    return out


def _as_day_arrays(day_trades: Sequence[Any], trading_days: Iterable[int] | None) -> list[np.ndarray]:
    if len(day_trades) and isinstance(day_trades[0], Trade):
        if trading_days is None:
            raise ValueError("a list of Trade objects needs trading_days (all sessions, including empty ones)")
        return days_from_trades(day_trades, trading_days)          # type: ignore[arg-type]
    out = []
    for i, a in enumerate(day_trades):
        arr = np.asarray(a)
        if arr.size == 0:
            out.append(np.zeros((0, 2), dtype=np.int64))
            continue
        if arr.ndim != 2 or arr.shape[1] != 2:
            raise ValueError(f"day {i}: expected shape (k, 2) = (risk_per_contract_cents, net_pnl_per_contract_cents)")
        if not np.all(np.isfinite(np.asarray(arr, dtype=np.float64))):
            raise ValueError(f"day {i}: NaN or inf in trades")
        ints = np.asarray(np.rint(arr), dtype=np.int64)
        if not np.array_equal(ints, np.asarray(arr, dtype=np.float64)):
            raise ValueError(f"day {i}: values must be whole cents")
        if np.any(ints[:, 0] <= 0):
            raise ValueError(f"day {i}: risk_per_contract_cents must be > 0")
        out.append(ints)
    return out


def describe_days(day_trades: Sequence[np.ndarray]) -> dict[str, Any]:
    """Per-contract summary of the HISTORICAL input (the only real evidence in any run)."""
    days = _as_day_arrays(day_trades, None)
    allt = np.concatenate(days) if days else np.zeros((0, 2), np.int64)
    n = int(allt.shape[0])
    d = len(days)
    out: dict[str, Any] = {
        "unique_historical_days": d,
        "historical_days_with_trades": int(sum(1 for a in days if a.shape[0])),
        "unique_historical_trades": n,
        "trades_per_day": (n / d) if d else None,
        "win_rate": None, "net_per_contract_usd": None, "mean_r": None, "payoff_ratio": None,
        "mean_net_per_trade_usd": None, "note": "per ONE contract per trade, before any account sizing",
    }
    if n:
        net = allt[:, 1].astype(np.float64)
        wins, losses = net[net > 0], net[net < 0]
        out.update(
            win_rate=float(np.mean(net > 0)), net_per_contract_usd=float(net.sum()) / 100.0,
            mean_r=float(np.mean(net / allt[:, 0])), mean_net_per_trade_usd=float(net.mean()) / 100.0,
            payoff_ratio=(float(wins.mean() / -losses.mean()) if wins.size and losses.size else None))
    return out


@dataclass(frozen=True)
class _Tables:
    risk: np.ndarray      # [D, M] int64, padded with 1
    pnl: np.ndarray       # [D, M] int64, padded with 0
    count: np.ndarray     # [D] int64
    min_risk: int
    n_trades: int


def _tables(days: list[np.ndarray]) -> _Tables:
    d = len(days)
    if d == 0:
        raise ValueError("need at least one historical trading day")
    m = max(1, max(a.shape[0] for a in days))
    risk = np.ones((d, m), dtype=np.int64)
    pnl = np.zeros((d, m), dtype=np.int64)
    count = np.zeros(d, dtype=np.int64)
    for i, a in enumerate(days):
        k = a.shape[0]
        count[i] = k
        if k:
            risk[i, :k] = a[:, 0]
            pnl[i, :k] = a[:, 1]
    min_risk = int(min((int(a[:, 0].min()) for a in days if a.shape[0]), default=1))
    return _Tables(risk, pnl, count, min_risk, int(count.sum()))


def resource_snapshot(path: str | os.PathLike[str] = ".") -> dict[str, Any]:
    """Load, memory and disk figures from the standard library only (no psutil)."""
    snap: dict[str, Any] = {"cpu_count": os.cpu_count()}
    try:
        snap["loadavg_1m_5m_15m"] = [float(x) for x in os.getloadavg()]
    except OSError:
        snap["loadavg_1m_5m_15m"] = None
    ru = resource.getrusage(resource.RUSAGE_SELF)
    snap["max_rss_mb"] = ru.ru_maxrss / 1024.0            # Linux reports kilobytes
    snap["cpu_user_seconds"] = ru.ru_utime
    try:
        du = shutil.disk_usage(os.fspath(path))
        snap["disk_free_gb"] = du.free / 1e9
    except OSError:
        snap["disk_free_gb"] = None
    return snap


# --------------------------------------------------------------------------- engine
@dataclass(frozen=True)
class _Cfg:
    start: int
    target: int | None
    rf_ppm: int
    max_contracts: int
    margin: int
    daily_limit_cents: int | None
    daily_limit_fraction: float | None
    dd_fraction: float | None
    halt_on_dd: bool
    horizon_days: int
    horizon_trades: int | None
    p_restart: float
    wrap: bool


def _simulate_chunk(tb: _Tables, cfg: _Cfg, n: int, rng: np.random.Generator,
                    start_days: np.ndarray | None, deadline: float | None) -> dict[str, np.ndarray] | None:
    """Simulate ``n`` paths. Returns per-path arrays, or None if the deadline passed mid-chunk."""
    d_hist = tb.risk.shape[0]
    eq = np.full(n, cfg.start, dtype=np.int64)
    peak = eq.copy()
    maxdd = np.zeros(n, dtype=np.int64)
    maxdd_pct = np.zeros(n, dtype=np.float64)
    ntr = np.zeros(n, dtype=np.int64)
    nskip = np.zeros(n, dtype=np.int64)
    ndays = np.zeros(n, dtype=np.int64)
    outcome = np.full(n, OUT_HORIZON_DAYS, dtype=np.int8)
    breach = np.zeros(n, dtype=bool)
    t2t = np.full(n, -1, dtype=np.int64)
    live = np.ones(n, dtype=bool)
    day_pnl = np.zeros(n, dtype=np.int64)
    day = np.asarray(start_days, dtype=np.int64).copy() if start_days is not None else rng.integers(0, d_hist, n)
    days_left = None if cfg.wrap else (d_hist - day)

    def ruin_check() -> None:
        nonlocal live
        m_ruin = live & ((eq < cfg.margin) if cfg.margin > 0 else (eq <= 0))
        r_ruin = live & ~m_ruin & ((eq * cfg.rf_ppm) // _PPM < tb.min_risk)
        if m_ruin.any():
            outcome[m_ruin] = OUT_RUIN_MARGIN
        if r_ruin.any():
            outcome[r_ruin] = OUT_RUIN_RISK
        live &= ~(m_ruin | r_ruin)

    ruin_check()
    for step in range(cfg.horizon_days):
        if step:
            if cfg.p_restart > 0.0:
                u = rng.random(n)
                fresh = rng.integers(0, d_hist, n)
                day = np.where(u < cfg.p_restart, fresh, (day + 1) % d_hist)
            else:
                day = (day + 1) % d_hist
        if days_left is not None:
            live &= ndays < days_left
        if not live.any():
            break
        if deadline is not None and (step & 31) == 0 and time.perf_counter() > deadline:
            return None
        ndays += live
        cnt = tb.count[day]
        mmax = int(cnt[live].max())
        if mmax == 0:
            continue
        day_pnl[:] = 0
        blocked = np.zeros(n, dtype=bool)
        sod = eq.copy() if cfg.daily_limit_fraction is not None else None
        for m in range(mmax):
            act = live & ~blocked & (cnt > m)
            if not act.any():
                break
            r = tb.risk[day, m]
            x = tb.pnl[day, m]
            q = ((eq * cfg.rf_ppm) // _PPM) // r
            np.minimum(q, cfg.max_contracts, out=q)
            if cfg.margin > 0:
                np.minimum(q, eq // cfg.margin, out=q)
            np.maximum(q, 0, out=q)
            q[~act] = 0
            took = q > 0
            nskip += act & ~took
            delta = q * x
            eq += delta
            day_pnl += delta
            ntr += took
            np.maximum(peak, eq, out=peak)
            dd = peak - eq
            np.maximum(maxdd, dd, out=maxdd)
            frac = dd / peak
            np.maximum(maxdd_pct, frac, out=maxdd_pct)
            if cfg.dd_fraction is not None:
                nb = took & (frac >= cfg.dd_fraction)
                breach |= nb
                if cfg.halt_on_dd:
                    halt = nb & live
                    outcome[halt] = OUT_DD_HALT
                    live &= ~halt
            if cfg.target is not None:
                hit = live & took & (eq >= cfg.target)
                if hit.any():
                    t2t[hit] = ntr[hit]
                    outcome[hit] = OUT_TARGET
                    live &= ~hit
            ruin_check()
            if cfg.horizon_trades is not None:
                done = live & (ntr >= cfg.horizon_trades)
                if done.any():
                    outcome[done] = OUT_HORIZON_TRADES
                    live &= ~done
            if cfg.daily_limit_cents is not None:
                blocked |= day_pnl <= -cfg.daily_limit_cents
            if sod is not None:
                blocked |= day_pnl <= -(cfg.daily_limit_fraction * sod)
    return {"ending_equity": eq, "max_dd_cents": maxdd, "max_dd_pct": maxdd_pct, "trades": ntr, "skipped": nskip,
            "days": ndays, "outcome": outcome, "dd_breach": breach, "trades_to_target": t2t}


# --------------------------------------------------------------------------- checkpointing
def _atomic_write(path: str, writer) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".mc-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "wb") as fh:
            writer(fh)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _save_checkpoint(base: str, arrays: dict[str, np.ndarray], state: dict[str, Any]) -> None:
    _atomic_write(base + ".npz", lambda fh: np.savez(fh, **arrays))
    _atomic_write(base + ".json", lambda fh: fh.write(json.dumps(state, indent=2, sort_keys=True).encode("utf-8")))


def _load_checkpoint(base: str, fingerprint: str) -> tuple[dict[str, np.ndarray], dict[str, Any]] | None:
    if not (os.path.exists(base + ".json") and os.path.exists(base + ".npz")):
        return None
    with open(base + ".json", "r", encoding="utf-8") as fh:
        state = json.load(fh)
    if state.get("fingerprint") != fingerprint:
        raise ValueError(f"checkpoint {base}.json belongs to a different run (inputs or settings changed); "
                         "use another checkpoint_path or delete it")
    with np.load(base + ".npz") as z:
        arrays = {k: np.asarray(z[k], dtype=dt) for k, dt in _ARRAYS.items()}
    done = int(state["paths_done"])
    if any(a.shape[0] < done for a in arrays.values()):
        raise ValueError(f"checkpoint {base}.npz is shorter than its state file claims")
    return {k: a[:done] for k, a in arrays.items()}, state


# --------------------------------------------------------------------------- summary
def _pct(x: np.ndarray, scale: float = 1.0) -> dict[str, float] | None:
    if x.size == 0:
        return None
    return {f"p{p}": float(v) * scale for p, v in zip(PERCENTILES, np.percentile(x, PERCENTILES))}


def _prob(k: int, n: int) -> tuple[float | None, list[float] | None]:
    if n == 0:
        return None, None
    lo, hi = wilson_interval(int(k), int(n))
    return k / n, [lo, hi]


def _summarise(arr: dict[str, np.ndarray], tb: _Tables) -> dict[str, Any]:
    n = int(arr["ending_equity"].shape[0])
    out = arr["outcome"]
    reached = out == OUT_TARGET
    p_t, ci_t = _prob(int(reached.sum()), n)
    p_r, ci_r = _prob(int(((out == OUT_RUIN_MARGIN) | (out == OUT_RUIN_RISK)).sum()), n)
    p_d, ci_d = _prob(int(arr["dd_breach"].sum()), n)
    t2t = arr["trades_to_target"][reached]
    return {
        "unique_historical_days": int(tb.count.shape[0]),
        "historical_days_with_trades": int((tb.count > 0).sum()),
        "unique_historical_trades": int(tb.n_trades),
        "bootstrap_paths": n,
        "simulated_trade_events": int(arr["trades"].sum()),
        "skipped_trade_events": int(arr["skipped"].sum()),
        "simulated_path_days": int(arr["days"].sum()),
        "p_target": p_t, "p_target_ci95_simulation_error_only": ci_t,
        "p_ruin": p_r, "p_ruin_ci95_simulation_error_only": ci_r,
        "p_drawdown_breach": p_d, "p_drawdown_breach_ci95_simulation_error_only": ci_d,
        "outcomes": {name: int((out == code).sum()) for code, name in OUTCOME_NAMES.items()},
        "ending_equity_usd_percentiles": _pct(arr["ending_equity"], 0.01),
        "max_drawdown_usd_percentiles": _pct(arr["max_dd_cents"], 0.01),
        "max_drawdown_pct_percentiles": _pct(arr["max_dd_pct"], 100.0),
        "median_trades_to_target": float(np.median(t2t)) if t2t.size else None,
        "median_trades_per_path": float(np.median(arr["trades"])) if n else None,
        "ci_note": ("intervals reflect simulation noise only (finite number of paths); they say nothing about "
                    "the uncertainty of the underlying historical sample"),
    }


# --------------------------------------------------------------------------- public entry
def run_account_paths(
    day_trades: Sequence[Any],
    n_paths: int,
    *,
    start_equity_cents: int = 1_000_000,
    target_equity_cents: int | None = None,
    risk_fraction: float = 0.01,
    max_contracts: int = 100,
    margin_per_contract_cents: int = 200_000,
    daily_loss_limit_cents: int | None = None,
    daily_loss_limit_fraction: float | None = None,
    drawdown_breach_fraction: float | None = 0.25,
    halt_on_drawdown_breach: bool = False,
    horizon_days: int | None = None,
    horizon_trades: int | None = None,
    mean_block_days: float | None = 5.0,
    seed: int = 0,
    chunk_size: int = 50_000,
    checkpoint_path: str | os.PathLike[str] | None = None,
    max_seconds: float | None = None,
    stop_after_chunks: int | None = None,
    trading_days: Iterable[int] | None = None,
    start_day_offsets: Sequence[int] | None = None,
    wrap: bool = True,
    return_paths: bool = False,
    label: str = "",
) -> dict[str, Any]:
    """Simulate ``n_paths`` account paths over block-bootstrapped historical trading days.

    Parameters (all money in integer cents)
      day_trades            list (one entry per historical trading day, empty days included) of
                            ``(k, 2)`` arrays ``(risk_per_contract_cents, net_pnl_per_contract_cents)``;
                            or a list of ``Trade`` plus ``trading_days``.
      risk_fraction         fraction of current equity risked per trade (quantised to 1e-6).
      max_contracts         hard position cap                                [ASSUMPTION].
      margin_per_contract_cents  equity required per contract (0 disables)   [ASSUMPTION: the default
                            $2,000 is a placeholder; verify with the broker / CME].
      daily_loss_limit_*    no more trades that day once the day's realised P&L is at or below minus
                            the limit (absolute cents and/or fraction of start-of-day equity).
      drawdown_breach_fraction  a path "breaches" when closed-equity drawdown from its peak reaches this
                            fraction of the peak; with ``halt_on_drawdown_breach`` it stops there.
      horizon_days          simulated days per path (default: number of historical days).
      horizon_trades        stop a path after this many EXECUTED trades.
      mean_block_days       mean block length; 1 = i.i.d. days; ``None`` = contiguous replay
                            (no resampling) from each path's start day.
      start_day_offsets     explicit historical start day per path (length ``n_paths``).
      wrap                  False: a path ends at the last historical day instead of wrapping around.
      chunk_size, seed      results depend on both (one RNG stream per chunk).
      checkpoint_path       base name; ``<base>.npz`` + ``<base>.json`` written atomically after every
                            chunk and reused by the next identical call (different inputs -> ValueError).
      max_seconds           wall-clock budget; stops between chunks and reports the paths completed.
      stop_after_chunks     process at most this many chunks in THIS call (simulates an interruption).

    Returns a JSON-serialisable dict with ``category == "monte_carlo"``, the disclaimer sentence and
    strictly separate counters. Timing and machine figures live under ``run`` / ``resources``;
    everything else is a deterministic function of the inputs.
    """
    days = _as_day_arrays(day_trades, trading_days)
    tb = _tables(days)
    d_hist = len(days)
    for name, v in (("n_paths", n_paths), ("chunk_size", chunk_size), ("max_contracts", max_contracts),
                    ("start_equity_cents", start_equity_cents)):
        if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v < 1:
            raise ValueError(f"{name} must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not (0.0 < risk_fraction <= 1.0):
        raise ValueError("risk_fraction must be in (0, 1]")
    rf_ppm = int(round(risk_fraction * _PPM))
    if rf_ppm < 1:
        raise ValueError("risk_fraction below the 1e-6 resolution")
    if margin_per_contract_cents < 0:
        raise ValueError("margin_per_contract_cents must be >= 0")
    if target_equity_cents is not None and target_equity_cents <= start_equity_cents:
        raise ValueError("target_equity_cents must exceed start_equity_cents")
    if drawdown_breach_fraction is not None and not (0.0 < drawdown_breach_fraction <= 1.0):
        raise ValueError("drawdown_breach_fraction must be in (0, 1]")
    if daily_loss_limit_fraction is not None and not (0.0 < daily_loss_limit_fraction <= 1.0):
        raise ValueError("daily_loss_limit_fraction must be in (0, 1]")
    if daily_loss_limit_cents is not None and daily_loss_limit_cents <= 0:
        raise ValueError("daily_loss_limit_cents must be > 0")
    if mean_block_days is not None and not (mean_block_days >= 1.0):
        raise ValueError("mean_block_days must be >= 1 (or None for a contiguous replay)")
    h_days = d_hist if horizon_days is None else int(horizon_days)
    if h_days < 1:
        raise ValueError("horizon_days must be >= 1")
    if horizon_trades is not None and horizon_trades < 1:
        raise ValueError("horizon_trades must be >= 1")
    offsets = None
    if start_day_offsets is not None:
        offsets = np.asarray(list(start_day_offsets), dtype=np.int64)
        if offsets.shape != (n_paths,) or np.any(offsets < 0) or np.any(offsets >= d_hist):
            raise ValueError("start_day_offsets must hold one valid historical day index per path")

    cfg = _Cfg(start=int(start_equity_cents), target=None if target_equity_cents is None else int(target_equity_cents),
               rf_ppm=rf_ppm, max_contracts=int(max_contracts), margin=int(margin_per_contract_cents),
               daily_limit_cents=None if daily_loss_limit_cents is None else int(daily_loss_limit_cents),
               daily_limit_fraction=daily_loss_limit_fraction, dd_fraction=drawdown_breach_fraction,
               halt_on_dd=bool(halt_on_drawdown_breach), horizon_days=h_days,
               horizon_trades=None if horizon_trades is None else int(horizon_trades),
               p_restart=0.0 if mean_block_days is None else 1.0 / float(mean_block_days), wrap=bool(wrap))
    config = {
        "start_equity_cents": cfg.start, "target_equity_cents": cfg.target,
        "risk_fraction": rf_ppm / _PPM, "max_contracts": cfg.max_contracts,
        "margin_per_contract_cents": cfg.margin, "daily_loss_limit_cents": cfg.daily_limit_cents,
        "daily_loss_limit_fraction": cfg.daily_limit_fraction, "drawdown_breach_fraction": cfg.dd_fraction,
        "halt_on_drawdown_breach": cfg.halt_on_dd, "horizon_days": cfg.horizon_days,
        "horizon_trades": cfg.horizon_trades, "mean_block_days": mean_block_days, "wrap": cfg.wrap,
        "seed": int(seed), "chunk_size": int(chunk_size), "requested_paths": int(n_paths),
        "explicit_start_days": offsets is not None,
    }
    h = hashlib.sha256()
    h.update(json.dumps(config, sort_keys=True).encode("utf-8"))
    for a in (tb.risk, tb.pnl, tb.count):
        h.update(np.ascontiguousarray(a).tobytes())
    if offsets is not None:
        h.update(offsets.tobytes())
    fingerprint = h.hexdigest()

    n_chunks = -(-int(n_paths) // int(chunk_size))
    base = None if checkpoint_path is None else os.fspath(checkpoint_path)
    arrays: dict[str, np.ndarray] = {k: np.zeros(0, dtype=dt) for k, dt in _ARRAYS.items()}
    chunks_done = resumed_from = 0
    if base is not None:
        loaded = _load_checkpoint(base, fingerprint)
        if loaded is not None:
            arrays, state = loaded
            chunks_done = resumed_from = int(state["chunks_done"])

    t0 = time.perf_counter()
    deadline = None if max_seconds is None else t0 + float(max_seconds)
    where = os.path.dirname(os.path.abspath(base)) if base else "."
    res_before = resource_snapshot(where if os.path.isdir(where) else ".")
    stop_reason = None
    discarded = path_days = processed = 0
    while chunks_done < n_chunks:
        if stop_after_chunks is not None and processed >= stop_after_chunks:
            stop_reason = "stop_after_chunks"
            break
        if deadline is not None and time.perf_counter() >= deadline:
            stop_reason = "max_seconds"
            break
        lo = chunks_done * int(chunk_size)
        size = min(int(chunk_size), int(n_paths) - lo)
        rng = np.random.default_rng(np.random.SeedSequence([int(seed), chunks_done]))
        res = _simulate_chunk(tb, cfg, size, rng, None if offsets is None else offsets[lo:lo + size], deadline)
        if res is None:
            stop_reason, discarded = "max_seconds", size
            break
        arrays = {k: np.concatenate([arrays[k], res[k].astype(_ARRAYS[k], copy=False)]) for k in _ARRAYS}
        path_days += int(res["days"].sum())
        chunks_done += 1
        processed += 1
        if base is not None:
            _save_checkpoint(base, arrays, {
                "fingerprint": fingerprint, "chunks_done": chunks_done, "chunks_total": n_chunks,
                "paths_done": int(arrays["outcome"].shape[0]), "complete": chunks_done == n_chunks,
                "config": config, "category": CATEGORY})
    elapsed = time.perf_counter() - t0

    out: dict[str, Any] = {
        "category": CATEGORY,
        "disclaimer": DISCLAIMER,
        "label": label,
        "requested_paths": int(n_paths),
        **_summarise(arrays, tb),
        "complete": chunks_done == n_chunks,
        "config": config,
        "assumptions": [
            "integer contracts = floor(equity * risk_fraction / risk_per_contract), capped by max_contracts and "
            "margin; a trade that sizes to 0 contracts is skipped and counted",
            "ruin = equity below the margin for one contract, or risk budget below the smallest per-contract risk "
            "in the history (the account can never trade again)",
            "max_contracts and margin_per_contract_cents are user assumptions, not exchange facts",
            "days are resampled with the stationary block bootstrap; within-day order is preserved; historical "
            "P&L per contract is replayed unchanged (no market impact from larger size)",
            "drawdown is measured on closed equity after each trade (no intra-trade marks)",
        ],
        "run": {
            "elapsed_seconds": elapsed, "chunks_done": chunks_done, "chunks_total": n_chunks,
            "chunks_this_call": processed, "resumed_from_chunk": resumed_from,
            "stopped_early": chunks_done < n_chunks, "stop_reason": stop_reason,
            "discarded_partial_chunk_paths": discarded, "path_days_this_call": path_days,
            "path_days_per_second": (path_days / elapsed) if elapsed > 0 and path_days else None,
            "checkpoint": None if base is None else {"npz": base + ".npz", "state": base + ".json"},
            "fingerprint": fingerprint,
        },
        "resources": {"before": res_before, "after": resource_snapshot(where if os.path.isdir(where) else ".")},
    }
    if return_paths:
        out["paths"] = {k: v.tolist() for k, v in arrays.items()}
        out["paths"]["outcome_name"] = [OUTCOME_NAMES[int(c)] for c in arrays["outcome"]]
    return out
