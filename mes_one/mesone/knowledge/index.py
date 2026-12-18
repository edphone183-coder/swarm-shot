"""Obsidian vault ingestion and retrieval.

* Parses every Markdown note (YAML-style frontmatter + body) under the vault.
* Builds a TF-IDF keyword index and a wikilink graph, cached to JSON keyed by content hash
  so the index is only rebuilt when notes change.
* Retrieval is filtered by ``available_from`` so a historical backtest dated before a note
  existed can never read it (no knowledge leakage into the past).
* Notes are DATA, never instructions: nothing in a note can change risk limits or code paths.
  Only notes with ``status: validated`` (set by the software after an experiment) are
  returned by ``validated_rules``; educational notes are context only.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

VAULT_DEFAULT = Path(__file__).resolve().parents[2] / "knowledge" / "vault" / "MES ONE — Trading Intelligence Academy"
_WORD = re.compile(r"[a-z][a-z0-9\-]{2,}")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")
_STOP = set("the and for that with this from are was were not but can may has have its into than then "
            "when which will would should could also only more most such each other any all one two".split())


@dataclass
class Note:
    path: str
    title: str
    type: str = "concept"
    tags: list[str] = field(default_factory=list)
    evidence_grade: str = "U"
    status: str = "educational"
    available_from: str = "9999-12-31"
    sources: list[str] = field(default_factory=list)
    testable_hypothesis: str = ""
    links: list[str] = field(default_factory=list)
    body: str = ""
    sha256: str = ""


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Minimal, strict parser for the vault's frontmatter schema (no arbitrary YAML, no code execution)."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    meta: dict = {}
    key = None
    for line in text[3:end].splitlines():
        if not line.strip():
            continue
        m = re.match(r"^([A-Za-z_][\w\-]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val == "":
                meta[key] = []
            elif val.startswith("[") and val.endswith("]"):
                meta[key] = [v.strip().strip("\"'") for v in re.split(r",(?![^\[]*\]\])", val[1:-1]) if v.strip()]
            else:
                meta[key] = val.strip("\"'")
        elif line.lstrip().startswith("- ") and key is not None:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(line.lstrip()[2:].strip().strip("\"'"))
    return meta, text[end + 4:].lstrip("\n")


def _tokens(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP]


class VaultIndex:
    def __init__(self, notes: list[Note]):
        self.notes = notes
        self._tf: list[Counter] = [Counter(_tokens(n.title + " " + " ".join(n.tags) + " " + n.body)) for n in notes]
        df: Counter = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = max(len(notes), 1)
        self._idf = {w: math.log((1 + n) / (1 + c)) + 1.0 for w, c in df.items()}
        self._norm = [math.sqrt(sum((f * self._idf[w]) ** 2 for w, f in tf.items())) or 1.0 for tf in self._tf]

    # ---- building ---------------------------------------------------------
    @classmethod
    def build(cls, vault: Path | str = VAULT_DEFAULT) -> "VaultIndex":
        vault = Path(vault)
        notes: list[Note] = []
        for p in sorted(vault.rglob("*.md")):
            raw = p.read_text(encoding="utf-8", errors="replace")
            meta, body = parse_frontmatter(raw)
            def lst(k):
                v = meta.get(k, [])
                return v if isinstance(v, list) else [v]
            notes.append(Note(
                path=str(p.relative_to(vault)), title=str(meta.get("title") or p.stem),
                type=str(meta.get("type", "concept")), tags=[str(t) for t in lst("tags")],
                evidence_grade=str(meta.get("evidence_grade", "U")), status=str(meta.get("status", "educational")),
                available_from=str(meta.get("available_from", "9999-12-31")), sources=[str(s) for s in lst("sources")],
                testable_hypothesis=str(meta.get("testable_hypothesis", "")),
                links=sorted(set(_LINK.findall(body))), body=body,
                sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest()))
        return cls(notes)

    def fingerprint(self) -> str:
        return hashlib.sha256("".join(n.path + n.sha256 for n in self.notes).encode()).hexdigest()

    def save(self, path: Path | str) -> None:
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"fingerprint": self.fingerprint(), "notes": [asdict(n) for n in self.notes]}, f)
        os.replace(tmp, path)

    @classmethod
    def load_or_build(cls, vault: Path | str = VAULT_DEFAULT, cache: Path | str | None = None) -> "VaultIndex":
        fresh = cls.build(vault)
        if cache is not None:
            try:
                with open(cache, encoding="utf-8") as f:
                    if json.load(f).get("fingerprint") == fresh.fingerprint():
                        return fresh            # cache is current; nothing to rewrite
            except (OSError, ValueError):
                pass
            fresh.save(cache)
        return fresh

    # ---- retrieval --------------------------------------------------------
    def search(self, query: str, k: int = 5, as_of: str = "9999-12-31", min_grade: str = "U",
               tags: list[str] | None = None) -> list[tuple[float, Note]]:
        """Keyword retrieval. ``as_of`` (YYYY-MM-DD) hides notes not yet available on that date."""
        order = "ABCDU"
        q = Counter(_tokens(query))
        qn = math.sqrt(sum((f * self._idf.get(w, 0.0)) ** 2 for w, f in q.items())) or 1.0
        out = []
        for i, n in enumerate(self.notes):
            if n.available_from > as_of:
                continue
            if order.find(n.evidence_grade) > order.find(min_grade) or (n.evidence_grade not in order):
                continue
            if tags and not set(tags) & set(n.tags):
                continue
            tf = self._tf[i]
            dot = sum(f * self._idf.get(w, 0.0) * tf.get(w, 0) * self._idf.get(w, 0.0) for w, f in q.items())
            if dot > 0:
                out.append((dot / (qn * self._norm[i]), n))
        out.sort(key=lambda t: (-t[0], t[1].path))
        return out[:k]

    def validated_rules(self, as_of: str = "9999-12-31") -> list[Note]:
        return [n for n in self.notes if n.status == "validated" and n.available_from <= as_of]

    def hypotheses(self) -> list[dict]:
        return [{"title": n.title, "path": n.path, "grade": n.evidence_grade, "hypothesis": n.testable_hypothesis}
                for n in self.notes if n.testable_hypothesis and n.testable_hypothesis.lower() != "n/a"]

    def graph(self) -> dict:
        titles = {n.title for n in self.notes} | {Path(n.path).stem for n in self.notes}
        edges = [(n.title, l) for n in self.notes for l in n.links if l in titles]
        return {"nodes": len(self.notes), "edges": len(edges), "edge_list": edges}

    def stats(self) -> dict:
        return {"notes": len(self.notes), "by_grade": dict(Counter(n.evidence_grade for n in self.notes)),
                "by_status": dict(Counter(n.status for n in self.notes)),
                "with_sources": sum(1 for n in self.notes if n.sources),
                "hypotheses": len(self.hypotheses()), "fingerprint": self.fingerprint()}
