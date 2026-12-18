"""Writes experiment results back into the Obsidian vault (folders 35, 39, 43, 45).

Notes written here are generated from recorded results only. They are marked
``status: experimental`` -- never ``validated`` -- until a result survives independent data.
"""
from __future__ import annotations

from pathlib import Path

from .index import VAULT_DEFAULT


def _fm(title: str, tags: list[str], date: str, hypothesis: str = "n/a") -> str:
    return (f"---\ntitle: {title}\ntype: method\ntags: [{', '.join(tags)}]\nevidence_grade: C\nstatus: experimental\n"
            f"available_from: {date}\nsources:\n  - reports/dashboard_data.json\nrelated: []\n"
            f"testable_hypothesis: {hypothesis}\n---\n")


def _f(x, p=2, pct=False):
    if x is None:
        return "unavailable"
    return f"{x * 100:.1f}%" if pct else f"{x:,.{p}f}"


def write_cycle_notes(d: dict, cycle: str, vault: Path | str = VAULT_DEFAULT) -> list[Path]:
    vault = Path(vault)
    date = d["generated_at"][:10]
    out: list[Path] = []
    banner = f"> **{d['banner']}** — {d['data']['provenance_note']}\n\n"

    rows = "\n".join(
        f"| {r['name']} | {r['split']} | {r['completed']} | {_f(r['win_rate'], pct=True)} | {_f(r['net'])} | "
        f"{_f(r['before_costs'])} | {_f(r['payoff'])} | {_f(r['target_hit_rate'], pct=True)} | {_f(r['max_dd'])} |"
        for r in d["strategies"])
    hyp = "\n".join(f"- **{h['id']} — {h['result']}.** {h['statement']} *Evidence:* {h['evidence']}" for h in d["hypotheses"])
    p = vault / "35 Strategy Experiments" / f"Cycle {cycle} - Baseline Strategies.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_fm(f"Cycle {cycle} - Baseline Strategies", ["experiment", "cycle-" + cycle], date) + banner +
                 f"## Setup\nMES 1-minute bars {d['data']['first']} to {d['data']['last']} ({d['data']['trading_days']} tradable days). "
                 f"Research {d['splits']['research']['days']} days, holdout {d['splits']['holdout']['days']} days. "
                 "Standard profile: $7 round trip, 1-bar entry and exit delay, stop-first on ambiguity, 3:1 minimum net reward-to-risk.\n\n"
                 "## Results (one contract per trade)\n| Strategy | Split | Trades | Win rate | Net $ | Before costs $ | Payoff | Target hit | Max DD $ |\n"
                 "|---|---|---|---|---|---|---|---|---|\n" + rows +
                 f"\n\n## Champion\n**{d['champion']['name']}** ({d['champion']['status']}). {d['champion']['reason']}\n\n"
                 "## Hypotheses\n" + hyp + "\n", encoding="utf-8")
    out.append(p)

    p = vault / "43 Daily Learning Reports" / f"{date} Cycle {cycle}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    mist = "\n".join(f"| {m['category']} | {m['count']} | {_f(m['net'])} |" for m in d["learning"]["mistakes"])
    p.write_text(_fm(f"{date} Cycle {cycle} learning report", ["learning-report"], date) + banner +
                 "## What the system learned\n" + "\n".join(f"- {n}" for n in d["learning"]["notes"]) +
                 "\n\n## Trade outcome categories (hindsight analysis, never used for decisions)\n| Category | Trades | Net $ |\n|---|---|---|\n" +
                 mist + "\n", encoding="utf-8")
    out.append(p)

    p = vault / "44 Independent Audits" / f"Cycle {cycle} - Replay Audit.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    a = d["audit"]
    p.write_text(_fm(f"Cycle {cycle} - Replay Audit", ["audit"], date) +
                 f"An independent auditor that shares no code with the simulator re-derived {a['checked']:,} trade records "
                 f"from raw bars. Failed: **{a['failed']}**. Heuristic warnings: {a['warnings']}. "
                 f"Tamper-evident audit chain intact: {a.get('audit_chain_ok')}.\n", encoding="utf-8")
    out.append(p)
    return out
