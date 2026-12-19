"""The research loop: generate rules, test them on the search part, remember failures, mutate the best, repeat.

Procedure fixed in research/PREREGISTRATION_cycle_015.md. A rule = (side, conditions); a condition = (indicator, band)
where band is (lo_quintile, hi_quintile) inclusive, quintile edges taken from the search part only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import stats as sps

from mesone.autoresearch import engine as E

BANDS = [(q, q) for q in range(5)] + [(0, 1), (3, 4)]
MAX_CONDITIONS = 3
PARENTS, CHILDREN = 15, 12
MAX_GENERATIONS, PATIENCE, MIN_GAIN = 20, 4, 0.05
TOP_FOR_CHECK = 10
SEED = 2026


def min_trades(name: str) -> int:
    return 100 if name.startswith("NQ_") else (20 if name.endswith("_1w") else 40)


Rule = tuple  # (side, frozenset((indicator, lo, hi), ...))


def describe(rule: Rule) -> str:
    side, conds = rule
    names = ["bottom fifth", "2nd fifth", "middle fifth", "4th fifth", "top fifth"]
    def band(lo, hi):
        return names[lo] if lo == hi else ("bottom two fifths" if (lo, hi) == (0, 1) else "top two fifths" if (lo, hi) == (3, 4) else f"fifths {lo + 1}-{hi + 1}")
    return ("BUY" if side > 0 else "SELL") + " when " + " and ".join(f"{k} in its {band(lo, hi)}" for k, lo, hi in sorted(conds))


@dataclass
class Memory:
    tried: dict[str, int] = field(default_factory=dict)
    good: dict[str, int] = field(default_factory=dict)

    def record(self, rule: Rule, ok: bool) -> None:
        for k, _, _ in rule[1]:
            self.tried[k] = self.tried.get(k, 0) + 1
            self.good[k] = self.good.get(k, 0) + int(ok)

    def weight(self, k: str) -> float:
        return (self.good.get(k, 0) + 1) / (self.tried.get(k, 0) + 2)


class Lab:
    """Evaluates rules for one series on one part, with caching."""

    def __init__(self, name: str, feats: dict[str, np.ndarray], oc: E.Outcomes, min_win: float | None = None):
        self.name, self.oc, self.min_win = name, oc, min_win
        n = len(next(iter(feats.values())))
        a, _ = E.part_bounds(n)
        self.indicators = sorted(feats)
        self.bins: dict[str, np.ndarray] = {}
        for k, x in feats.items():
            dev = x[:a][np.isfinite(x[:a])]
            if len(dev) < 50 or np.unique(dev).size < 5:
                continue
            edges = np.quantile(dev, [0.2, 0.4, 0.6, 0.8])
            q = np.full(n, -1, dtype=np.int8)
            ok = np.isfinite(x)
            q[ok] = np.searchsorted(edges, x[ok], side="right")
            self.bins[k] = q
        self.indicators = sorted(self.bins)
        self.cache: dict[tuple, dict] = {}

    def mask(self, rule: Rule) -> np.ndarray:
        m = np.ones(len(self.oc.part), dtype=bool)
        for k, lo, hi in rule[1]:
            q = self.bins[k]
            m &= (q >= lo) & (q <= hi)
        return m

    def evaluate(self, rule: Rule, part: int) -> dict:
        key = (rule, part)
        if key not in self.cache:
            idx = E.take(self.mask(rule), rule[0], self.oc, part)
            self.cache[key] = E.stats(idx, rule[0], self.oc)
        return self.cache[key]

    def fitness(self, rule: Rule) -> float:
        s = self.evaluate(rule, 0)
        if s["trades"] < min_trades(self.name) or s["net_usd"] <= 0 or not math.isfinite(s["t"]):
            return -math.inf
        if self.min_win is not None and s["win_pct"] < self.min_win:
            return -math.inf
        return s["t"]


def mutate(rule: Rule, lab: Lab, mem: Memory, rng: np.random.Generator) -> Rule:
    side, conds = rule
    conds = set(conds)
    ops = ["add", "shift", "widen_narrow", "drop"]
    op = ops[rng.integers(len(ops))]
    if op == "add" and len(conds) < MAX_CONDITIONS:
        used = {c[0] for c in conds}
        cand = [k for k in lab.indicators if k not in used]
        w = np.array([mem.weight(k) for k in cand]); w /= w.sum()
        k = cand[rng.choice(len(cand), p=w)]
        lo, hi = BANDS[rng.integers(len(BANDS))]
        conds.add((k, lo, hi))
    elif op == "drop" and len(conds) > 1:
        conds.remove(sorted(conds)[rng.integers(len(conds))])
    else:
        c = sorted(conds)[rng.integers(len(conds))]
        conds.remove(c)
        k, lo, hi = c
        if op == "shift":
            d = 1 if rng.random() < 0.5 else -1
            lo, hi = min(4, max(0, lo + d)), min(4, max(0, hi + d))
        else:
            lo, hi = ((0, 1) if lo <= 1 else (3, 4)) if lo == hi and lo in (0, 1, 3, 4) else ((lo, lo) if lo != hi else (lo, hi))
        conds.add((k, lo, hi))
    return (side, frozenset(conds))


def run(lab: Lab, log=print) -> dict:
    rng = np.random.default_rng(SEED)
    mem = Memory()
    scored: dict[Rule, float] = {}

    def score(rule: Rule) -> None:
        if rule in scored:
            return
        f = lab.fitness(rule)
        scored[rule] = f
        mem.record(rule, math.isfinite(f) and f > 1.0)

    for side in (1, -1):
        for k in lab.indicators:
            for lo, hi in BANDS:
                score((side, frozenset({(k, lo, hi)})))
    history = []
    best = max(scored.values())
    history.append({"generation": 0, "rules_tried": len(scored), "best_fitness": round(best, 3)})
    log(f"{lab.name} gen 0: {len(scored)} rules, best t {best:.2f}")
    stale = 0
    for g in range(1, MAX_GENERATIONS + 1):
        parents = [r for r, f in sorted(scored.items(), key=lambda x: -x[1]) if math.isfinite(f)][:PARENTS]
        before = len(scored)
        for p in parents:
            for _ in range(CHILDREN):
                for _attempt in range(10):
                    child = mutate(p, lab, mem, rng)
                    if child not in scored:
                        score(child); break
        nb = max(scored.values())
        history.append({"generation": g, "rules_tried": len(scored), "new_rules": len(scored) - before, "best_fitness": round(nb, 3)})
        log(f"{lab.name} gen {g}: +{len(scored) - before} rules, best t {nb:.2f}")
        stale = stale + 1 if nb < best + MIN_GAIN else 0
        best = max(best, nb)
        if stale >= PATIENCE:
            break
    top = [r for r, f in sorted(scored.items(), key=lambda x: -x[1]) if math.isfinite(f)][:TOP_FOR_CHECK]
    lessons = sorted(((k, mem.tried[k], mem.good.get(k, 0)) for k in mem.tried), key=lambda x: (x[2] + 1) / (x[1] + 2))
    return {"history": history, "rules_tried": len(scored), "top": top, "memory": mem, "lessons": lessons}


def p_value(rule: Rule, lab: Lab, part: int) -> float:
    idx = E.take(lab.mask(rule), rule[0], lab.oc, part)
    if len(idx) < 3:
        return 1.0
    r = lab.oc.net[rule[0]][idx] / lab.oc.risk[rule[0]][idx]
    return float(sps.ttest_1samp(r, 0.0, alternative="greater").pvalue)
