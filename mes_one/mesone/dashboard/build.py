"""Build the MES One research dashboard: one self-contained, offline HTML file.

Usage::

    python -m mesone.dashboard.build reports/dashboard_data.json reports/dashboard.html

Integrity rules enforced here (see docs/DASHBOARD_DATA.md and docs/INTERFACES.md):

* The dashboard only *reads* the JSON written by the research pipeline. It computes no
  performance figures. Missing / ``null`` / non-finite values are rendered as the word
  "unavailable" by the page script — never as zero.
* The output makes no network requests: CSS and JS are inlined, there are no external
  fonts, images or CDNs, and a Content-Security-Policy of ``default-src 'none'`` is set.
* The banner, the synthetic-data label, the provenance note and the "Simulation only"
  notice are rendered as static HTML by this module, so they are present even when the
  page script does not run.
* The build is deterministic: the same input bytes produce the same output bytes.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_TEMPLATE = "template.html"
_CSS = "dashboard.css"
_JS = "dashboard.js"

UNAVAILABLE = "unavailable"
SIM_ONLY_NOTICE = "Simulation only — no broker connection"
SYNTHETIC_LABEL = "SYNTHETIC DATA — NOT MARKET EVIDENCE"

_PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")


def _sanitize(value: Any) -> Any:
    """Return ``value`` with non-finite floats replaced by ``None``.

    ``NaN`` / ``Infinity`` are not valid JSON for a browser and are not numbers a reader
    can use, so they are downgraded to "unavailable" rather than shown or guessed.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): _sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(v) for v in value]
    return value


def embed_json(data: Any) -> str:
    """Serialise ``data`` for a ``<script type="application/json">`` block.

    ``<``, ``>`` and ``&`` are written as ``\\uXXXX`` escapes so that no string in the
    data (for example one containing ``</script>`` or ``<!--``) can terminate the script
    element or open a comment. The escapes are valid JSON and decode to the same text.
    """
    text = json.dumps(_sanitize(data), ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _text(value: Any) -> str | None:
    """Return a displayable string for a scalar, or ``None`` when it is missing."""
    if value is None or isinstance(value, (dict, list, tuple)):
        return None
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float) and not math.isfinite(value):
        return None
    s = str(value).strip()
    return s or None


def _span(value: Any, cls: str = "v") -> str:
    """HTML for one header value; missing values become a muted "unavailable"."""
    s = _text(value)
    if s is None:
        return f'<span class="na">{UNAVAILABLE}</span>'
    return f'<span class="{cls}">{html.escape(s)}</span>'


def _header_html(data: dict[str, Any]) -> str:
    """Static header: title, simulation notice, banner, synthetic label, provenance."""
    meta = data.get("data")
    meta = meta if isinstance(meta, dict) else {}
    banner = _text(data.get("banner"))
    synthetic = meta.get("synthetic")

    parts: list[str] = []
    parts.append('<header class="top">')
    parts.append(
        '<div class="brand"><span class="brand-name">MES One</span>'
        '<span class="brand-sub">Futures research dashboard</span></div>'
    )
    parts.append('<div class="top-meta">')
    parts.append(f'<span class="pill pill-sim">{html.escape(SIM_ONLY_NOTICE)}</span>')
    parts.append(f'<span class="meta-item"><span class="k">Cycle</span> {_span(data.get("cycle"))}</span>')
    parts.append(
        f'<span class="meta-item"><span class="k">Generated</span> {_span(data.get("generated_at"))}</span>'
    )
    parts.append("</div></header>")

    if banner is not None or synthetic is True:
        parts.append('<div class="integrity" role="region" aria-label="Result integrity notices">')
        if banner is not None:
            parts.append(
                '<p class="banner" id="banner"><span class="glyph" aria-hidden="true">&#9888;</span> '
                f"{html.escape(banner)}</p>"
            )
        if synthetic is True:
            parts.append(f'<p class="synthetic" id="synthetic-label">{html.escape(SYNTHETIC_LABEL)}</p>')
        parts.append("</div>")

    if synthetic is True:
        synth_html = '<span class="v">yes</span>'
    elif synthetic is False:
        synth_html = '<span class="v">no</span>'
    else:
        synth_html = f'<span class="na">{UNAVAILABLE}</span>'

    parts.append('<section class="provenance" aria-label="Data provenance">')
    parts.append(
        f'<p class="prov-note"><span class="k">Data provenance</span> {_span(meta.get("provenance_note"))}</p>'
    )
    parts.append('<p class="prov-facts">')
    parts.append(f'<span class="meta-item"><span class="k">Symbol</span> {_span(meta.get("symbol"))}</span>')
    parts.append(f'<span class="meta-item"><span class="k">Source</span> {_span(meta.get("source"))}</span>')
    parts.append(
        f'<span class="meta-item"><span class="k">Range</span> {_span(meta.get("first"))}'
        f' <span class="k">to</span> {_span(meta.get("last"))}</span>'
    )
    parts.append(f'<span class="meta-item"><span class="k">Synthetic</span> {synth_html}</span>')
    parts.append("</p></section>")
    return "\n".join(parts)


def render_html(data: dict[str, Any]) -> str:
    """Render the full dashboard HTML document for the given data dictionary."""
    if not isinstance(data, dict):
        raise ValueError("dashboard data must be a JSON object at the top level")
    parts = {
        "TITLE": "MES One — research dashboard (simulation only)",
        "CSS": (_HERE / _CSS).read_text(encoding="utf-8").rstrip("\n"),
        "JS": (_HERE / _JS).read_text(encoding="utf-8").rstrip("\n"),
        "HEADER": _header_html(data),
        "DATA_JSON": embed_json(data),
    }
    for name in ("CSS", "JS"):
        if "</script" in parts[name].lower() or "</style" in parts[name].lower():
            raise RuntimeError(f"inlined {name} asset contains a closing tag sequence")
    template = (_HERE / _TEMPLATE).read_text(encoding="utf-8")
    # Single pass over the template only, so placeholder-like text inside the data or
    # the assets is never substituted.
    return _PLACEHOLDER.sub(lambda m: parts[m.group(1)], template)


def build_dashboard(data_path: str | Path, out_path: str | Path) -> Path:
    """Read ``data_path`` (dashboard JSON) and write the self-contained HTML to ``out_path``.

    Returns the output path. Raises ``FileNotFoundError`` if the data file does not
    exist and ``ValueError`` if it is not a JSON object — the dashboard never invents
    data to fill a gap.
    """
    data_path = Path(data_path)
    out_path = Path(out_path)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    document = render_html(data)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(document, encoding="utf-8", newline="\n")
    return out_path


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(
        prog="python -m mesone.dashboard.build",
        description="Build the offline MES One research dashboard (simulation only).",
    )
    parser.add_argument("data", help="path to dashboard_data.json")
    parser.add_argument("out", help="path of the HTML file to write")
    args = parser.parse_args(argv)
    try:
        out = build_dashboard(args.data, args.out)
    except (OSError, ValueError) as exc:
        print(f"dashboard build failed: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
