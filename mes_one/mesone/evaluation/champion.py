"""Champion / challenger promotion rules and a content-addressed model registry.

A challenger replaces the champion ONLY if it passes every one of the 15 rules below on
complete, finite, internally consistent evidence. Missing, ``None``, NaN, infinite, wrongly
typed or inconsistent evidence makes the candidate INELIGIBLE with a
``"missing/invalid evidence: <field>"`` failure -- it is never treated as a pass.

Evidence dictionary (flat; see ``CANDIDATE_FIELDS`` / ``CHAMPION_FIELDS``)::

    net_profit_cents                         number   total net P&L after costs
    completed_trades                         int      >= 0
    wins                                     int      0 <= wins <= completed_trades
    win_rate                                 float    must equal wins / completed_trades
    closed_max_drawdown_cents                number   >= 0
    marked_max_drawdown_cents                number   >= closed drawdown (marked path contains the closed path)
    realised_payoff_ratio                    float    avg win / |avg loss|, > 0
    expectancy_cents                         float    must equal net_profit_cents / completed_trades
    min_planned_rr                           float    smallest planned net reward:risk in the sample
    recent_period_net_cents                  number   net P&L over the agreed recent window
    incremental_net_excl_best3_days_cents    number   candidate only: improvement vs champion without its 3 best days
    tests_passed                             bool     candidate only
    unseen_validation_passed                 bool     candidate only: independent unseen-data validation
    stressed_cost_passed                     bool     candidate only
    delayed_execution_passed                 bool     candidate only
    max_contracts                            int      >= 1
    risk_fraction                            float    in (0, 1]
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import time
from typing import Any, Callable, Iterable, Mapping

import numpy as np

MIN_PLANNED_RR = 3.0
INVALID_PREFIX = "missing/invalid evidence: "

_NUM, _INT, _BOOL = "number", "int", "bool"
CHAMPION_FIELDS: dict[str, str] = {
    "net_profit_cents": _NUM,
    "completed_trades": _INT,
    "wins": _INT,
    "win_rate": _NUM,
    "closed_max_drawdown_cents": _NUM,
    "marked_max_drawdown_cents": _NUM,
    "realised_payoff_ratio": _NUM,
    "recent_period_net_cents": _NUM,
    "max_contracts": _INT,
    "risk_fraction": _NUM,
}
CANDIDATE_FIELDS: dict[str, str] = {
    **CHAMPION_FIELDS,
    "expectancy_cents": _NUM,
    "min_planned_rr": _NUM,
    "incremental_net_excl_best3_days_cents": _NUM,
    "tests_passed": _BOOL,
    "unseen_validation_passed": _BOOL,
    "stressed_cost_passed": _BOOL,
    "delayed_execution_passed": _BOOL,
}
RULES: tuple[str, ...] = (
    "higher_net_profit",
    "higher_win_rate",
    "no_fewer_completed_trades",
    "no_increase_closed_drawdown",
    "no_increase_marked_drawdown",
    "no_deterioration_payoff_ratio",
    "positive_incremental_profit_excl_best3_days",
    "improved_recent_period_profit",
    "positive_expectancy",
    "min_planned_rr_at_least_3",
    "tests_passed",
    "unseen_validation_passed",
    "stressed_cost_passed",
    "delayed_execution_passed",
    "no_hidden_risk_increase",
)

__all__ = ["assess_candidate", "assess_profiles", "evidence_from_metrics", "ModelRegistry", "RegistryError",
           "version_id", "RULES", "CANDIDATE_FIELDS", "CHAMPION_FIELDS", "MIN_PLANNED_RR"]


class RegistryError(RuntimeError):
    """Raised when a registry operation would violate the promotion protocol."""


# --------------------------------------------------------------------------- evidence validation
def _check_value(value: Any, kind: str) -> str | None:
    """Return None if the value has the right type and is finite, else the reason."""
    if value is None:
        return "is None"
    if kind == _BOOL:
        return None if isinstance(value, (bool, np.bool_)) else f"must be bool, got {type(value).__name__}"
    if isinstance(value, (bool, np.bool_)):
        return "must be numeric, got bool"
    if kind == _INT:
        if not isinstance(value, (int, np.integer)):
            return f"must be an integer, got {type(value).__name__}"
        return None
    if not isinstance(value, (int, float, np.integer, np.floating)):
        return f"must be numeric, got {type(value).__name__}"
    if not math.isfinite(float(value)):
        return "is NaN or infinite"
    return None


def _validate(ev: Any, fields: Mapping[str, str], who: str) -> tuple[list[str], set[str]]:
    """Return (failure messages, names of unusable fields)."""
    fails: list[str] = []
    bad: set[str] = set()
    if not isinstance(ev, Mapping):
        return [f"{INVALID_PREFIX}{who} (evidence must be a dict, got {type(ev).__name__})"], set(fields)
    for name, kind in fields.items():
        if name not in ev:
            fails.append(f"{INVALID_PREFIX}{who}.{name} (missing)")
            bad.add(name)
            continue
        why = _check_value(ev[name], kind)
        if why:
            fails.append(f"{INVALID_PREFIX}{who}.{name} ({why})")
            bad.add(name)

    def ok(*names: str) -> bool:
        return all(nm in fields and nm not in bad for nm in names)

    def flag(name: str, why: str) -> None:
        fails.append(f"{INVALID_PREFIX}{who}.{name} ({why})")
        bad.add(name)

    if ok("completed_trades") and ev["completed_trades"] < 0:
        flag("completed_trades", "negative")
    if ok("wins") and ev["wins"] < 0:
        flag("wins", "negative")
    if ok("wins", "completed_trades") and ev["wins"] > ev["completed_trades"]:
        flag("wins", "inconsistent: wins > completed_trades")
    if ok("win_rate") and not (0.0 <= float(ev["win_rate"]) <= 1.0):
        flag("win_rate", "outside [0, 1]")
    if ok("win_rate", "wins", "completed_trades"):
        n = int(ev["completed_trades"])
        expect = (int(ev["wins"]) / n) if n else 0.0
        if abs(float(ev["win_rate"]) - expect) > 1e-9:
            flag("win_rate", f"inconsistent: {float(ev['win_rate'])!r} != wins/completed_trades = {expect!r}")
    for dd in ("closed_max_drawdown_cents", "marked_max_drawdown_cents"):
        if ok(dd) and float(ev[dd]) < 0:
            flag(dd, "negative drawdown")
    if ok("closed_max_drawdown_cents", "marked_max_drawdown_cents") and \
            float(ev["marked_max_drawdown_cents"]) < float(ev["closed_max_drawdown_cents"]):
        flag("marked_max_drawdown_cents", "inconsistent: marked drawdown below closed drawdown")
    if ok("realised_payoff_ratio") and not (float(ev["realised_payoff_ratio"]) > 0):
        flag("realised_payoff_ratio", "must be > 0")
    if ok("expectancy_cents", "net_profit_cents", "completed_trades"):
        n = int(ev["completed_trades"])
        if n == 0:
            flag("expectancy_cents", "undefined with zero completed trades")
        else:
            expect = float(ev["net_profit_cents"]) / n
            if abs(float(ev["expectancy_cents"]) - expect) > max(0.01, 1e-9 * abs(expect)):
                flag("expectancy_cents", f"inconsistent: {float(ev['expectancy_cents'])!r} != net/trades = {expect!r}")
    if ok("min_planned_rr") and not (float(ev["min_planned_rr"]) > 0):
        flag("min_planned_rr", "must be > 0")
    if ok("max_contracts") and ev["max_contracts"] < 1:
        flag("max_contracts", "must be >= 1")
    if ok("risk_fraction") and not (0.0 < float(ev["risk_fraction"]) <= 1.0):
        flag("risk_fraction", "must be in (0, 1]")
    return fails, bad


def _plain(v: Any) -> Any:
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        return f if math.isfinite(f) else None
    if isinstance(v, Mapping):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if v is None or isinstance(v, str):
        return v
    return repr(v)


def assess_candidate(candidate: Mapping[str, Any], champion: Mapping[str, Any]) -> dict[str, Any]:
    """Apply all 15 promotion rules. Returns::

        {"eligible": bool, "failures": [str, ...], "checks": [{"rule", "passed", "detail"}, ...],
         "rules_total": 15, "rules_passed": int, "candidate": {...}, "champion": {...}}

    ``eligible`` is True only if the evidence of both sides is complete and valid AND every rule
    passes. A rule whose inputs are unusable is reported as not passed ("cannot evaluate").
    """
    cf, cbad = _validate(candidate, CANDIDATE_FIELDS, "candidate")
    hf, hbad = _validate(champion, CHAMPION_FIELDS, "champion")
    failures: list[str] = cf + hf
    checks: list[dict[str, Any]] = []
    c = candidate if isinstance(candidate, Mapping) else {}
    h = champion if isinstance(champion, Mapping) else {}

    def rule(name: str, cand_fields: Iterable[str], champ_fields: Iterable[str],
             test: Callable[[], bool], describe: Callable[[], str]) -> None:
        cand_fields, champ_fields = list(cand_fields), list(champ_fields)
        if any(f in cbad for f in cand_fields) or any(f in hbad for f in champ_fields):
            checks.append({"rule": name, "passed": False, "detail": "cannot evaluate: missing/invalid evidence"})
            return
        passed = bool(test())
        detail = describe()
        checks.append({"rule": name, "passed": passed, "detail": detail})
        if not passed:
            failures.append(f"{name}: {detail}")

    def cmp(field: str, op: str, label: str) -> tuple[Callable[[], bool], Callable[[], str]]:
        ops = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
        return (lambda: ops[op](float(c[field]), float(h[field])),
                lambda: f"{label}: candidate {float(c[field]):.6g} must be {op} champion {float(h[field]):.6g}")

    def flag(field: str, label: str) -> tuple[Callable[[], bool], Callable[[], str]]:
        return (lambda: c[field] is True or (isinstance(c[field], np.bool_) and bool(c[field])),
                lambda: f"{label}: {bool(c[field])}")

    rule("higher_net_profit", ["net_profit_cents"], ["net_profit_cents"], *cmp("net_profit_cents", ">", "net profit (cents)"))
    rule("higher_win_rate", ["win_rate", "wins", "completed_trades"], ["win_rate", "wins", "completed_trades"],
         *cmp("win_rate", ">", "win rate"))
    rule("no_fewer_completed_trades", ["completed_trades"], ["completed_trades"],
         *cmp("completed_trades", ">=", "completed trades"))
    rule("no_increase_closed_drawdown", ["closed_max_drawdown_cents"], ["closed_max_drawdown_cents"],
         *cmp("closed_max_drawdown_cents", "<=", "closed max drawdown (cents)"))
    rule("no_increase_marked_drawdown", ["marked_max_drawdown_cents"], ["marked_max_drawdown_cents"],
         *cmp("marked_max_drawdown_cents", "<=", "marked max drawdown (cents)"))
    rule("no_deterioration_payoff_ratio", ["realised_payoff_ratio"], ["realised_payoff_ratio"],
         *cmp("realised_payoff_ratio", ">=", "realised payoff ratio"))
    rule("positive_incremental_profit_excl_best3_days", ["incremental_net_excl_best3_days_cents"], [],
         lambda: float(c["incremental_net_excl_best3_days_cents"]) > 0,
         lambda: f"incremental net excluding the 3 best incremental days = "
                 f"{float(c['incremental_net_excl_best3_days_cents']):.6g} cents, must be > 0")
    rule("improved_recent_period_profit", ["recent_period_net_cents"], ["recent_period_net_cents"],
         *cmp("recent_period_net_cents", ">", "recent-period net (cents)"))
    rule("positive_expectancy", ["expectancy_cents", "net_profit_cents", "completed_trades"], [],
         lambda: float(c["expectancy_cents"]) > 0,
         lambda: f"expectancy = {float(c['expectancy_cents']):.6g} cents per trade, must be > 0")
    rule("min_planned_rr_at_least_3", ["min_planned_rr"], [],
         lambda: float(c["min_planned_rr"]) >= MIN_PLANNED_RR,
         lambda: f"minimum planned RR = {float(c['min_planned_rr']):.6g}, must be >= {MIN_PLANNED_RR}")
    rule("tests_passed", ["tests_passed"], [], *flag("tests_passed", "test suite passed"))
    rule("unseen_validation_passed", ["unseen_validation_passed"], [],
         *flag("unseen_validation_passed", "independent unseen-data validation passed"))
    rule("stressed_cost_passed", ["stressed_cost_passed"], [], *flag("stressed_cost_passed", "stressed-cost profile passed"))
    rule("delayed_execution_passed", ["delayed_execution_passed"], [],
         *flag("delayed_execution_passed", "delayed-execution profile passed"))
    rule("no_hidden_risk_increase", ["max_contracts", "risk_fraction"], ["max_contracts", "risk_fraction"],
         lambda: int(c["max_contracts"]) <= int(h["max_contracts"]) and float(c["risk_fraction"]) <= float(h["risk_fraction"]),
         lambda: f"max contracts {int(c['max_contracts'])} vs {int(h['max_contracts'])}, risk fraction "
                 f"{float(c['risk_fraction']):.6g} vs {float(h['risk_fraction']):.6g}: neither may be higher")

    assert [k["rule"] for k in checks] == list(RULES)
    return {
        "eligible": len(failures) == 0,
        "failures": failures,
        "checks": checks,
        "rules_total": len(RULES),
        "rules_passed": sum(1 for k in checks if k["passed"]),
        "candidate": _plain(dict(c)),
        "champion": _plain(dict(h)),
    }


def assess_profiles(candidate_by_profile: Mapping[str, Mapping[str, Any]],
                    champion_by_profile: Mapping[str, Mapping[str, Any]],
                    required_profiles: Iterable[str] | None = None) -> dict[str, Any]:
    """Require the candidate to pass ``assess_candidate`` under EVERY execution profile
    (cost level x entry delay). Profiles present on one side only, an empty profile set, or a
    missing required profile make the candidate ineligible."""
    failures: list[str] = []
    by_profile: dict[str, Any] = {}
    if not isinstance(candidate_by_profile, Mapping) or not isinstance(champion_by_profile, Mapping):
        return {"eligible": False, "failures": [INVALID_PREFIX + "profiles (must be dicts keyed by profile name)"],
                "by_profile": {}, "profiles": [], "kind": "profiles"}
    names = sorted(set(candidate_by_profile) | set(champion_by_profile) | set(required_profiles or ()))
    if not names:
        failures.append(INVALID_PREFIX + "profiles (no execution profile supplied)")
    for name in names:
        if name not in candidate_by_profile:
            failures.append(f"{INVALID_PREFIX}candidate profile '{name}' (missing)")
            continue
        if name not in champion_by_profile:
            failures.append(f"{INVALID_PREFIX}champion profile '{name}' (missing)")
            continue
        res = assess_candidate(candidate_by_profile[name], champion_by_profile[name])
        by_profile[name] = res
        failures.extend(f"[{name}] {f}" for f in res["failures"])
    return {"eligible": len(failures) == 0, "failures": failures, "by_profile": by_profile,
            "profiles": names, "kind": "profiles"}


def evidence_from_metrics(metrics: Mapping[str, Any], *, recent_period_net_cents: float,
                          max_contracts: int, risk_fraction: float,
                          incremental_net_excl_best3_days_cents: float | None = None,
                          tests_passed: bool | None = None, unseen_validation_passed: bool | None = None,
                          stressed_cost_passed: bool | None = None,
                          delayed_execution_passed: bool | None = None) -> dict[str, Any]:
    """Build an evidence dict from ``compute_metrics`` output plus the facts metrics cannot know.

    Nothing is defaulted to a passing value: anything left as ``None`` stays ``None`` and will
    make ``assess_candidate`` report missing evidence.
    """
    return {
        "net_profit_cents": metrics["pnl"]["net_cents"],
        "completed_trades": metrics["counts"]["completed"],
        "wins": metrics["counts"]["wins"],
        "win_rate": metrics["win_rate"]["value"],
        "closed_max_drawdown_cents": metrics["drawdown"]["closed"]["max_cents"],
        "marked_max_drawdown_cents": metrics["drawdown"]["marked"]["max_cents"],
        "realised_payoff_ratio": metrics["reward_risk"]["realised_payoff_ratio"],
        "expectancy_cents": metrics["expectancy"]["cents_per_trade"],
        "min_planned_rr": metrics["reward_risk"]["planned_rr_min"],
        "recent_period_net_cents": recent_period_net_cents,
        "incremental_net_excl_best3_days_cents": incremental_net_excl_best3_days_cents,
        "tests_passed": tests_passed,
        "unseen_validation_passed": unseen_validation_passed,
        "stressed_cost_passed": stressed_cost_passed,
        "delayed_execution_passed": delayed_execution_passed,
        "max_contracts": max_contracts,
        "risk_fraction": risk_fraction,
    }


# --------------------------------------------------------------------------- registry
def _canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def version_id(config: Mapping[str, Any], code_version: str, dataset_hash: str) -> str:
    """Immutable version id: sha256 of the canonical JSON of (config, code version, dataset hash)."""
    if not isinstance(config, Mapping):
        raise ValueError("config must be a dict")
    if not isinstance(code_version, str) or not code_version:
        raise ValueError("code_version must be a non-empty string")
    if not isinstance(dataset_hash, str) or not dataset_hash:
        raise ValueError("dataset_hash must be a non-empty string")
    payload = _canonical({"config": config, "code_version": code_version, "dataset_hash": dataset_hash})
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def _reassess(assessment: Mapping[str, Any]) -> dict[str, Any]:
    """Recompute an assessment from the evidence it carries (a hand-edited 'eligible' flag is ignored)."""
    if assessment.get("kind") == "profiles":
        byp = assessment.get("by_profile")
        names = assessment.get("profiles")
        if not isinstance(byp, Mapping) or not isinstance(names, list):
            return {"eligible": False, "failures": [INVALID_PREFIX + "assessment.by_profile"]}
        return assess_profiles({k: v.get("candidate") for k, v in byp.items()},
                               {k: v.get("champion") for k, v in byp.items()}, required_profiles=names)
    if "candidate" not in assessment or "champion" not in assessment:
        return {"eligible": False, "failures": [INVALID_PREFIX + "assessment (carries no candidate/champion evidence)"]}
    return assess_candidate(assessment["candidate"], assessment["champion"])


def _summary_point(assessment: Mapping[str, Any]) -> dict[str, float] | None:
    """(net, win rate, marked drawdown) of the candidate, taken from the worst profile if several."""
    cands: list[Mapping[str, Any]] = []
    if assessment.get("kind") == "profiles":
        cands = [v.get("candidate") or {} for v in (assessment.get("by_profile") or {}).values()]
    elif isinstance(assessment.get("candidate"), Mapping):
        cands = [assessment["candidate"]]
    pts = []
    for c in cands:
        try:
            p = {"net_profit_cents": float(c["net_profit_cents"]), "win_rate": float(c["win_rate"]),
                 "marked_max_drawdown_cents": float(c["marked_max_drawdown_cents"])}
        except (KeyError, TypeError, ValueError):
            return None
        if not all(math.isfinite(v) for v in p.values()):
            return None
        pts.append(p)
    if not pts:
        return None
    return {"net_profit_cents": min(p["net_profit_cents"] for p in pts),
            "win_rate": min(p["win_rate"] for p in pts),
            "marked_max_drawdown_cents": max(p["marked_max_drawdown_cents"] for p in pts)}


def _dominates(a: Mapping[str, float], b: Mapping[str, float]) -> bool:
    """a dominates b: at least as good on net, win rate and drawdown, strictly better on one."""
    ge = (a["net_profit_cents"] >= b["net_profit_cents"] and a["win_rate"] >= b["win_rate"]
          and a["marked_max_drawdown_cents"] <= b["marked_max_drawdown_cents"])
    gt = (a["net_profit_cents"] > b["net_profit_cents"] or a["win_rate"] > b["win_rate"]
          or a["marked_max_drawdown_cents"] < b["marked_max_drawdown_cents"])
    return ge and gt


class ModelRegistry:
    """JSON-backed champion/challenger registry with atomic writes and append-only history.

    * version ids are content hashes (``version_id``) -- re-registering identical content is a no-op;
    * ``promote`` requires an eligible assessment and re-derives eligibility from the evidence
      stored inside it; the evidence is kept with the promotion record;
    * the first champion can only be installed through ``bootstrap_first_champion`` and is
      flagged ``provisional: true`` (it never beat anything);
    * ``reject`` stores the failures; a rejected challenger that is not dominated on
      (net profit, win rate, marked drawdown) is kept on ``pareto_frontier`` with its trade-offs;
    * ``rollback`` restores a previous champion; nothing is ever deleted from ``history``.
    """

    SCHEMA = 1

    def __init__(self, path: str | os.PathLike[str], clock: Callable[[], float] = time.time) -> None:
        self.path = os.fspath(path)
        self._clock = clock
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as fh:
                self._state = json.load(fh)
            if self._state.get("schema") != self.SCHEMA:
                raise RegistryError(f"unsupported registry schema in {self.path}")
        else:
            self._state = {"schema": self.SCHEMA, "versions": {}, "champion": None, "history": [],
                           "pareto_frontier": []}
            self._save()

    # ---- persistence ----------------------------------------------------
    def _save(self) -> None:
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".registry-", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._state, fh, indent=2, sort_keys=True, allow_nan=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def _event(self, kind: str, version: str, **extra: Any) -> dict[str, Any]:
        ev = {"seq": len(self._state["history"]) + 1, "ts": float(self._clock()), "event": kind,
              "version_id": version, **_plain(extra)}
        self._state["history"].append(ev)
        return ev

    def _require(self, vid: str) -> dict[str, Any]:
        try:
            return self._state["versions"][vid]
        except KeyError:
            raise RegistryError(f"unknown version {vid!r}; register it first") from None

    # ---- queries --------------------------------------------------------
    def current_champion(self) -> dict[str, Any] | None:
        vid = self._state["champion"]
        return None if vid is None else json.loads(json.dumps(self._state["versions"][vid]))

    def get(self, vid: str) -> dict[str, Any]:
        return json.loads(json.dumps(self._require(vid)))

    def history(self) -> list[dict[str, Any]]:
        return json.loads(json.dumps(self._state["history"]))

    @property
    def pareto_frontier(self) -> list[dict[str, Any]]:
        return json.loads(json.dumps(self._state["pareto_frontier"]))

    # ---- mutations ------------------------------------------------------
    def register_challenger(self, config: Mapping[str, Any], code_version: str, dataset_hash: str,
                            notes: str = "") -> str:
        vid = version_id(config, code_version, dataset_hash)
        if vid in self._state["versions"]:
            return vid
        self._state["versions"][vid] = {
            "version_id": vid, "config": json.loads(_canonical(config)), "code_version": code_version,
            "dataset_hash": dataset_hash, "notes": notes, "status": "challenger", "provisional": False,
            "promotion": None, "rejections": [],
        }
        self._event("register", vid)
        self._save()
        return vid

    def bootstrap_first_champion(self, vid: str, evidence: Mapping[str, Any], reason: str) -> dict[str, Any]:
        """Install the FIRST champion when none exists. Evidence must be complete and valid, but
        it was compared against nothing, so the record is flagged ``provisional: true``."""
        rec = self._require(vid)
        if self._state["champion"] is not None:
            raise RegistryError("a champion already exists; use promote() with an eligible assessment")
        if not isinstance(reason, str) or not reason.strip():
            raise RegistryError("a reason is required to bootstrap the first champion")
        fails, _ = _validate(evidence, CHAMPION_FIELDS, "champion")
        if fails:
            raise RegistryError("cannot bootstrap champion: " + "; ".join(fails))
        rec.update(status="champion", provisional=True,
                   promotion={"kind": "bootstrap_first_champion", "provisional": True, "reason": reason,
                              "evidence": _plain(dict(evidence)), "previous_champion": None})
        self._state["champion"] = vid
        self._event("bootstrap_first_champion", vid, provisional=True, reason=reason)
        self._save()
        return self.get(vid)

    def bootstrap_no_trade_champion(self, vid: str, reason: str, *, max_contracts: int,
                                    risk_fraction: float) -> dict[str, Any]:
        """Install NO-TRADE as the first champion: the honest record when nothing earned promotion.

        A system that does not trade has zero profit, zero trades and zero drawdown, and its payoff
        ratio is undefined, so it is stored as ``None`` rather than invented. Consequence, by design:
        ``assess_candidate`` against this record reports the champion's payoff as missing and a zero
        drawdown cannot be matched by any trading system, so promotion away from NO-TRADE stays
        blocked until the owner explicitly sets the comparison baseline. Nothing is relaxed here.
        """
        rec = self._require(vid)
        if self._state["champion"] is not None:
            raise RegistryError("a champion already exists; use promote() with an eligible assessment")
        if not isinstance(reason, str) or not reason.strip():
            raise RegistryError("a reason is required to bootstrap the first champion")
        if isinstance(max_contracts, bool) or not isinstance(max_contracts, (int, np.integer)) or max_contracts < 1:
            raise RegistryError("max_contracts must be an integer >= 1")
        if not (0.0 < float(risk_fraction) <= 1.0):
            raise RegistryError("risk_fraction must be in (0, 1]")
        evidence = {"net_profit_cents": 0, "completed_trades": 0, "wins": 0, "win_rate": 0.0,
                    "closed_max_drawdown_cents": 0, "marked_max_drawdown_cents": 0,
                    "realised_payoff_ratio": None, "recent_period_net_cents": 0,
                    "max_contracts": int(max_contracts), "risk_fraction": float(risk_fraction)}
        rec.update(status="champion", provisional=True,
                   promotion={"kind": "bootstrap_no_trade_champion", "provisional": True, "no_trade": True,
                              "reason": reason, "evidence": evidence, "previous_champion": None})
        self._state["champion"] = vid
        self._event("bootstrap_no_trade_champion", vid, provisional=True, reason=reason)
        self._save()
        return self.get(vid)

    def promote(self, vid: str, assessment: Mapping[str, Any]) -> dict[str, Any]:
        """Promote a registered challenger. Refused unless ``assessment`` (from ``assess_candidate``
        or ``assess_profiles``) is eligible AND re-deriving it from its own evidence agrees."""
        rec = self._require(vid)
        prev = self._state["champion"]
        if prev is None:
            raise RegistryError("no champion exists yet; use bootstrap_first_champion()")
        if prev == vid:
            raise RegistryError("version is already the champion")
        if not isinstance(assessment, Mapping) or assessment.get("eligible") is not True or assessment.get("failures"):
            raise RegistryError("promotion refused: assessment is not eligible")
        check = _reassess(assessment)
        if check.get("eligible") is not True:
            raise RegistryError("promotion refused: evidence inside the assessment does not support eligibility: "
                                + "; ".join(check.get("failures", [])[:5]))
        self._state["versions"][prev]["status"] = "former_champion"
        rec.update(status="champion", provisional=False,
                   promotion={"kind": "promotion", "provisional": False, "assessment": _plain(dict(assessment)),
                              "previous_champion": prev})
        self._state["champion"] = vid
        pt = _summary_point(assessment)
        if pt is not None:
            self._state["pareto_frontier"] = [e for e in self._state["pareto_frontier"]
                                              if e["version_id"] != vid and not _dominates(pt, e["point"])]
        self._event("promote", vid, previous_champion=prev)
        self._save()
        return self.get(vid)

    def reject(self, vid: str, assessment: Mapping[str, Any], reason: str = "") -> dict[str, Any]:
        """Record a failed challenge. ``assessment`` must carry a non-empty ``failures`` list."""
        rec = self._require(vid)
        if vid == self._state["champion"]:
            raise RegistryError("cannot reject the current champion; use rollback()")
        failures = list(assessment.get("failures") or []) if isinstance(assessment, Mapping) else []
        if not failures:
            raise RegistryError("reject() needs an assessment with at least one failure")
        rec["status"] = "rejected"
        rec["rejections"].append({"failures": failures, "reason": reason, "assessment": _plain(dict(assessment))})
        on_frontier = False
        pt = _summary_point(assessment)
        champ_pt = None
        if pt is not None:
            src = assessment.get("champion") if assessment.get("kind") != "profiles" else None
            if isinstance(src, Mapping):
                champ_pt = _summary_point({"candidate": src})
            elif assessment.get("kind") == "profiles":
                champ_pt = _summary_point({"kind": "profiles", "by_profile": {
                    k: {"candidate": v.get("champion")} for k, v in (assessment.get("by_profile") or {}).items()}})
            # for the champion the conservative summary is its WORST profile too
            frontier = [e for e in self._state["pareto_frontier"] if e["version_id"] != vid]
            dominated = (champ_pt is not None and (_dominates(champ_pt, pt) or champ_pt == pt)) or \
                any(_dominates(e["point"], pt) or e["point"] == pt for e in frontier)
            if not dominated:
                frontier = [e for e in frontier if not _dominates(pt, e["point"])]
                trade = None
                if champ_pt is not None:
                    trade = {k: pt[k] - champ_pt[k] for k in pt}
                frontier.append({"version_id": vid, "point": pt, "tradeoffs_vs_champion": trade,
                                 "failures": failures})
                on_frontier = True
            self._state["pareto_frontier"] = frontier
        self._event("reject", vid, failures=failures, reason=reason, on_pareto_frontier=on_frontier)
        self._save()
        return self.get(vid)

    def rollback(self, to_version: str, reason: str) -> dict[str, Any]:
        """Make a PREVIOUS champion the champion again (history is kept, nothing is erased)."""
        rec = self._require(to_version)
        if not isinstance(reason, str) or not reason.strip():
            raise RegistryError("rollback requires a reason")
        cur = self._state["champion"]
        if cur == to_version:
            raise RegistryError("version is already the champion")
        was_champion = any(e["version_id"] == to_version and e["event"] in ("promote", "bootstrap_first_champion", "rollback")
                           for e in self._state["history"])
        if not was_champion:
            raise RegistryError("rollback target was never a champion")
        if cur is not None:
            self._state["versions"][cur]["status"] = "rolled_back"
        rec["status"] = "champion"
        self._state["champion"] = to_version
        self._event("rollback", to_version, from_version=cur, reason=reason)
        self._save()
        return self.get(to_version)
