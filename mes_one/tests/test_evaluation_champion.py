"""Champion/challenger rule and registry tests. Evidence values are SYNTHETIC fixtures."""
import copy
import json
import os

import numpy as np
import pytest

from mesone.evaluation.champion import (CANDIDATE_FIELDS, CHAMPION_FIELDS, RULES, ModelRegistry, RegistryError,
                                        assess_candidate, assess_profiles, evidence_from_metrics, version_id)
from mesone.evaluation.metrics import compute_metrics
from mesone.evaluation.synthetic_trades import make_trade_series


def champion():
    return {"net_profit_cents": 400_000, "completed_trades": 300, "wins": 150, "win_rate": 0.5,
            "closed_max_drawdown_cents": 40_000, "marked_max_drawdown_cents": 45_000,
            "realised_payoff_ratio": 1.4, "recent_period_net_cents": 50_000, "max_contracts": 2,
            "risk_fraction": 0.01}


def candidate():
    return {"net_profit_cents": 480_000, "completed_trades": 320, "wins": 176, "win_rate": 0.55,
            "closed_max_drawdown_cents": 38_000, "marked_max_drawdown_cents": 44_000,
            "realised_payoff_ratio": 1.5, "recent_period_net_cents": 60_000, "max_contracts": 2,
            "risk_fraction": 0.01, "expectancy_cents": 1500.0, "min_planned_rr": 3.02,
            "incremental_net_excl_best3_days_cents": 20_000, "tests_passed": True,
            "unseen_validation_passed": True, "stressed_cost_passed": True, "delayed_execution_passed": True}


def test_a_genuinely_better_candidate_is_eligible_under_all_15_rules():
    r = assess_candidate(candidate(), champion())
    assert r["eligible"] is True and r["failures"] == []
    assert r["rules_total"] == 15 == len(RULES) == r["rules_passed"]
    assert [c["rule"] for c in r["checks"]] == list(RULES)
    json.dumps(r, allow_nan=False)


RULE_BREAKERS = [
    ("higher_net_profit", {"net_profit_cents": 400_000, "expectancy_cents": 1250.0}),
    ("higher_win_rate", {"wins": 160, "win_rate": 0.5}),
    ("no_fewer_completed_trades", {"completed_trades": 299, "wins": 165, "win_rate": 165 / 299,
                                   "expectancy_cents": 480_000 / 299}),
    ("no_increase_closed_drawdown", {"closed_max_drawdown_cents": 40_001}),
    ("no_increase_marked_drawdown", {"marked_max_drawdown_cents": 45_001}),
    ("no_deterioration_payoff_ratio", {"realised_payoff_ratio": 1.39}),
    ("positive_incremental_profit_excl_best3_days", {"incremental_net_excl_best3_days_cents": 0}),
    ("improved_recent_period_profit", {"recent_period_net_cents": 50_000}),
    ("min_planned_rr_at_least_3", {"min_planned_rr": 2.99}),
    ("tests_passed", {"tests_passed": False}),
    ("unseen_validation_passed", {"unseen_validation_passed": False}),
    ("stressed_cost_passed", {"stressed_cost_passed": False}),
    ("delayed_execution_passed", {"delayed_execution_passed": False}),
    ("no_hidden_risk_increase", {"max_contracts": 3}),
    ("no_hidden_risk_increase", {"risk_fraction": 0.0101}),
]


@pytest.mark.parametrize("rule,change", RULE_BREAKERS)
def test_each_rule_fails_by_name_and_only_that_rule(rule, change):
    c = candidate()
    c.update(change)
    r = assess_candidate(c, champion())
    assert r["eligible"] is False
    assert [f.split(":")[0] for f in r["failures"]] == [rule]
    assert [k["rule"] for k in r["checks"] if not k["passed"]] == [rule]


def test_positive_expectancy_rule_against_a_losing_champion():
    champ = champion()
    champ.update(net_profit_cents=-50_000, recent_period_net_cents=-9_000)
    c = candidate()
    c.update(net_profit_cents=-10_000, expectancy_cents=-10_000 / 320)        # better than the champion, still losing
    r = assess_candidate(c, champ)
    assert not r["eligible"] and [f.split(":")[0] for f in r["failures"]] == ["positive_expectancy"]


def test_equal_is_not_better_and_ties_on_risk_are_allowed():
    c = candidate()
    c.update(closed_max_drawdown_cents=40_000, marked_max_drawdown_cents=45_000, realised_payoff_ratio=1.4,
             completed_trades=300, wins=165, win_rate=0.55, expectancy_cents=1600.0)
    assert assess_candidate(c, champion())["eligible"] is True               # "no worse" rules accept equality
    assert assess_candidate(champion() | {k: candidate()[k] for k in set(CANDIDATE_FIELDS) - set(CHAMPION_FIELDS)}
                            | {"expectancy_cents": 400_000 / 300}, champion())["eligible"] is False


@pytest.mark.parametrize("field", sorted(CANDIDATE_FIELDS))
def test_every_missing_candidate_field_makes_it_ineligible(field):
    c = candidate()
    del c[field]
    r = assess_candidate(c, champion())
    assert r["eligible"] is False
    assert any(f.startswith(f"missing/invalid evidence: candidate.{field}") for f in r["failures"])


@pytest.mark.parametrize("field", sorted(CHAMPION_FIELDS))
def test_every_missing_champion_field_makes_it_ineligible(field):
    h = champion()
    del h[field]
    r = assess_candidate(candidate(), h)
    assert r["eligible"] is False
    assert any(f.startswith(f"missing/invalid evidence: champion.{field}") for f in r["failures"])


@pytest.mark.parametrize("field,value", [
    ("net_profit_cents", None), ("net_profit_cents", float("nan")), ("net_profit_cents", float("inf")),
    ("net_profit_cents", "480000"), ("net_profit_cents", True), ("win_rate", np.float64("nan")),
    ("completed_trades", 320.0), ("wins", 400), ("wins", -1), ("win_rate", 0.99), ("win_rate", 1.5),
    ("marked_max_drawdown_cents", 10_000), ("closed_max_drawdown_cents", -5), ("realised_payoff_ratio", 0.0),
    ("expectancy_cents", 9999.0), ("min_planned_rr", -3.0), ("tests_passed", 1), ("tests_passed", "yes"),
    ("unseen_validation_passed", None), ("max_contracts", 0), ("risk_fraction", 0.0), ("risk_fraction", 1.5),
    ("incremental_net_excl_best3_days_cents", float("-inf")),
])
def test_invalid_or_inconsistent_evidence_never_passes(field, value):
    c = candidate()
    c[field] = value
    r = assess_candidate(c, champion())
    assert r["eligible"] is False
    assert any(f.startswith("missing/invalid evidence: candidate.") for f in r["failures"])
    json.dumps(r, allow_nan=False)                                          # NaN/inf never leak into the record


def test_non_dict_and_empty_evidence():
    assert assess_candidate(None, champion())["eligible"] is False
    assert assess_candidate({}, {})["eligible"] is False
    r = assess_candidate(candidate(), "champion")
    assert r["eligible"] is False and any("champion" in f for f in r["failures"])
    zero = candidate() | {"completed_trades": 0, "wins": 0, "win_rate": 0.0, "expectancy_cents": 0.0}
    assert any("expectancy_cents" in f for f in assess_candidate(zero, champion())["failures"])


def test_numpy_scalars_are_accepted():
    c = candidate()
    c.update(net_profit_cents=np.int64(480_000), win_rate=np.float64(0.55), tests_passed=np.bool_(True))
    assert assess_candidate(c, champion())["eligible"] is True
    c["tests_passed"] = np.bool_(False)
    assert assess_candidate(c, champion())["eligible"] is False


PROFILES = ["base_cost_delay0", "base_cost_delay1", "stressed_cost_delay0", "stressed_cost_delay1"]


def test_assess_profiles_requires_every_profile_to_pass():
    cands = {p: candidate() for p in PROFILES}
    champs = {p: champion() for p in PROFILES}
    ok = assess_profiles(cands, champs)
    assert ok["eligible"] is True and ok["profiles"] == sorted(PROFILES) and len(ok["by_profile"]) == 4
    cands["stressed_cost_delay1"] = candidate() | {"net_profit_cents": 100_000, "expectancy_cents": 312.5}
    bad = assess_profiles(cands, champs)
    assert bad["eligible"] is False
    assert bad["failures"] == [f for f in bad["failures"] if f.startswith("[stressed_cost_delay1] higher_net_profit")]
    assert bad["by_profile"]["base_cost_delay0"]["eligible"] is True


def test_assess_profiles_missing_profiles_are_failures():
    cands = {p: candidate() for p in PROFILES[:3]}
    champs = {p: champion() for p in PROFILES}
    r = assess_profiles(cands, champs)
    assert r["eligible"] is False and any("candidate profile 'stressed_cost_delay1'" in f for f in r["failures"])
    assert assess_profiles({}, {})["eligible"] is False
    need = assess_profiles({"a": candidate()}, {"a": champion()}, required_profiles=["a", "b"])
    assert need["eligible"] is False and any("'b'" in f for f in need["failures"])


def test_evidence_from_metrics_defaults_nothing_to_pass():
    trades, days = make_trade_series(12, [["target"], ["stop"], ["stop"], [8]])       # SYNTHETIC
    m = compute_metrics(trades, 1_000_000, "syn", "synthetic", days)
    ev = evidence_from_metrics(m, recent_period_net_cents=1000, max_contracts=1, risk_fraction=0.01)
    assert ev["net_profit_cents"] == m["pnl"]["net_cents"] and ev["wins"] == 6 and ev["tests_passed"] is None
    r = assess_candidate(ev, champion())
    assert r["eligible"] is False and any("candidate.tests_passed" in f for f in r["failures"])
    full = evidence_from_metrics(m, recent_period_net_cents=1000, max_contracts=1, risk_fraction=0.01,
                                 incremental_net_excl_best3_days_cents=5.0, tests_passed=True,
                                 unseen_validation_passed=True, stressed_cost_passed=True,
                                 delayed_execution_passed=True)
    assert not any(f.startswith("missing/invalid") for f in assess_candidate(full, champion())["failures"])


# ------------------------------------------------------------------ registry
CFG = {"strategy": "orb", "params": {"a": 1, "b": [1, 2]}}


def test_version_id_is_a_stable_content_hash():
    a = version_id(CFG, "code-1", "data-abc")
    assert a == version_id({"params": {"b": [1, 2], "a": 1}, "strategy": "orb"}, "code-1", "data-abc")
    assert len(a) == 64 and len({a, version_id(CFG, "code-2", "data-abc"), version_id(CFG, "code-1", "data-xyz"),
                                 version_id(CFG | {"x": 1}, "code-1", "data-abc")}) == 4
    with pytest.raises(ValueError):
        version_id({"a": float("nan")}, "c", "d")
    with pytest.raises(ValueError):
        version_id(CFG, "", "d")


def _registry(tmp_path):
    ticks = iter(range(1, 10_000))
    return ModelRegistry(tmp_path / "registry.json", clock=lambda: float(next(ticks)))


def test_registry_bootstrap_promote_reject_rollback_and_history(tmp_path):
    reg = _registry(tmp_path)
    assert reg.current_champion() is None
    v1 = reg.register_challenger(CFG, "code-1", "data-abc")
    assert reg.register_challenger(CFG, "code-1", "data-abc") == v1 == version_id(CFG, "code-1", "data-abc")
    assert len(reg.history()) == 1                                           # idempotent registration
    ok = assess_candidate(candidate(), champion())
    with pytest.raises(RegistryError, match="bootstrap_first_champion"):
        reg.promote(v1, ok)                                                  # nothing to beat yet
    with pytest.raises(RegistryError):
        reg.bootstrap_first_champion(v1, champion() | {"wins": 999}, "first")    # invalid evidence refused
    first = reg.bootstrap_first_champion(v1, champion(), "first baseline")
    assert first["provisional"] is True and first["promotion"]["provisional"] is True
    assert reg.current_champion()["version_id"] == v1
    with pytest.raises(RegistryError):
        reg.bootstrap_first_champion(v1, champion(), "again")

    v2 = reg.register_challenger(CFG | {"v": 2}, "code-1", "data-abc")
    bad = assess_candidate(candidate() | {"tests_passed": False}, champion())
    with pytest.raises(RegistryError, match="not eligible"):
        reg.promote(v2, bad)
    forged = copy.deepcopy(bad)
    forged.update(eligible=True, failures=[])
    with pytest.raises(RegistryError, match="does not support eligibility"):
        reg.promote(v2, forged)                                              # flipping the flag is not enough
    with pytest.raises(RegistryError):
        reg.promote(v2, {"eligible": True, "failures": []})                  # no evidence attached
    with pytest.raises(RegistryError):
        reg.promote("deadbeef", ok)
    assert reg.current_champion()["version_id"] == v1

    promoted = reg.promote(v2, ok)
    assert promoted["status"] == "champion" and promoted["provisional"] is False
    assert promoted["promotion"]["assessment"]["candidate"]["net_profit_cents"] == 480_000     # evidence stored
    assert promoted["promotion"]["previous_champion"] == v1
    assert reg.get(v1)["status"] == "former_champion" and reg.current_champion()["version_id"] == v2

    v3 = reg.register_challenger(CFG | {"v": 3}, "code-1", "data-abc")
    rej = reg.reject(v3, bad, "tests failed")
    assert rej["status"] == "rejected" and rej["rejections"][0]["failures"] == bad["failures"]
    with pytest.raises(RegistryError):
        reg.reject(v3, ok)                                                   # nothing to reject on
    with pytest.raises(RegistryError):
        reg.rollback(v3, "never was champion")
    with pytest.raises(RegistryError):
        reg.rollback(v1, "")
    back = reg.rollback(v1, "v2 failed live shadow comparison")
    assert back["status"] == "champion" and reg.current_champion()["version_id"] == v1
    assert reg.get(v2)["status"] == "rolled_back"

    events = [e["event"] for e in reg.history()]
    assert events == ["register", "bootstrap_first_champion", "register", "promote", "register", "reject", "rollback"]
    assert [e["seq"] for e in reg.history()] == list(range(1, 8))            # append-only, nothing rewritten

    again = ModelRegistry(tmp_path / "registry.json")                        # persisted and reloadable
    assert again.current_champion()["version_id"] == v1 and again.history() == reg.history()
    assert again.get(v2)["promotion"]["assessment"]["eligible"] is True
    assert [f for f in os.listdir(tmp_path) if f.endswith(".tmp")] == []     # atomic writes leave no debris
    json.loads((tmp_path / "registry.json").read_text())


def test_registry_records_are_immutable_copies(tmp_path):
    reg = _registry(tmp_path)
    v1 = reg.register_challenger(CFG, "c", "d")
    rec = reg.get(v1)
    rec["config"]["strategy"] = "tampered"
    assert reg.get(v1)["config"]["strategy"] == "orb"
    reg.history().append({"fake": True})
    assert len(reg.history()) == 1


def test_pareto_frontier_keeps_only_non_dominated_rejects(tmp_path):
    reg = _registry(tmp_path)
    v1 = reg.register_challenger(CFG, "c", "d")
    reg.bootstrap_first_champion(v1, champion(), "baseline")
    # A: more profit but lower win rate and deeper drawdown -> a genuine trade-off, stays on the frontier
    a = candidate() | {"net_profit_cents": 600_000, "expectancy_cents": 1875.0, "wins": 144, "win_rate": 0.45,
                       "marked_max_drawdown_cents": 60_000}
    va = reg.register_challenger(CFG | {"v": "a"}, "c", "d")
    reg.reject(va, assess_candidate(a, champion()))
    # B: worse than the champion on everything -> dominated, not kept
    b = candidate() | {"net_profit_cents": 300_000, "expectancy_cents": 937.5, "wins": 128, "win_rate": 0.4,
                       "marked_max_drawdown_cents": 70_000}
    vb = reg.register_challenger(CFG | {"v": "b"}, "c", "d")
    reg.reject(vb, assess_candidate(b, champion()))
    front = reg.pareto_frontier
    assert [e["version_id"] for e in front] == [va]
    assert front[0]["tradeoffs_vs_champion"] == {"net_profit_cents": 200_000.0, "win_rate": pytest.approx(-0.05),
                                                 "marked_max_drawdown_cents": 15_000.0}
    assert front[0]["failures"]
    ev = [e for e in reg.history() if e["event"] == "reject"]
    assert [e["on_pareto_frontier"] for e in ev] == [True, False]
    # C dominates A (more profit, same win rate, smaller drawdown) -> replaces it on the frontier
    c = a | {"net_profit_cents": 640_000, "expectancy_cents": 2000.0, "marked_max_drawdown_cents": 55_000}
    vc = reg.register_challenger(CFG | {"v": "c"}, "c", "d")
    reg.reject(vc, assess_candidate(c, champion()))
    assert [e["version_id"] for e in reg.pareto_frontier] == [vc]
    assert reg.get(va)["status"] == "rejected"                               # history keeps A


def test_no_trade_champion_is_recorded_honestly_and_blocks_promotion(tmp_path):
    """NO-TRADE is stored with true zeros and an undefined payoff, and nothing can be promoted over
    it until the owner sets a comparison baseline (the rules are not relaxed for it)."""
    from mesone.evaluation.champion import ModelRegistry, RegistryError, assess_candidate
    reg = ModelRegistry(tmp_path / "registry.json")
    vid = reg.register_challenger({"strategy": "NO-TRADE"}, "test", "hash")
    with pytest.raises(RegistryError):
        reg.bootstrap_no_trade_champion(vid, "", max_contracts=5, risk_fraction=0.005)
    with pytest.raises(RegistryError):
        reg.bootstrap_no_trade_champion(vid, "why", max_contracts=0, risk_fraction=0.005)
    rec = reg.bootstrap_no_trade_champion(vid, "nothing earned promotion", max_contracts=5, risk_fraction=0.005)
    ev = rec["promotion"]["evidence"]
    assert rec["status"] == "champion" and rec["provisional"] is True and rec["promotion"]["no_trade"] is True
    assert ev["completed_trades"] == 0 and ev["net_profit_cents"] == 0 and ev["realised_payoff_ratio"] is None
    assert reg.current_champion()["version_id"] == vid
    with pytest.raises(RegistryError):
        reg.bootstrap_no_trade_champion(vid, "again", max_contracts=5, risk_fraction=0.005)
    strong = dict(net_profit_cents=100000, completed_trades=200, wins=120, win_rate=0.6,
                  closed_max_drawdown_cents=20000, marked_max_drawdown_cents=25000, realised_payoff_ratio=3.0,
                  recent_period_net_cents=1000, max_contracts=1, risk_fraction=0.005, expectancy_cents=500.0,
                  min_planned_rr=3.0, incremental_net_excl_best3_days_cents=50000, tests_passed=True,
                  unseen_validation_passed=True, stressed_cost_passed=True, delayed_execution_passed=True)
    assert assess_candidate(strong, ev)["eligible"] is False
