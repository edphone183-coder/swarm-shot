"""Browser test for the dashboard (Chromium via the pre-installed Node Playwright package).

Loads the SYNTHETIC sample page and an empty-data page at desktop and phone sizes, clicks
through every tab, selects a trade row by mouse and keyboard, and checks for console
errors, network requests and horizontal page overflow. Skips cleanly when Playwright is
not available. Set ``DASHBOARD_SHOTS=/some/dir`` to keep the screenshots for review.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from mesone.dashboard.build import build_dashboard
from tests.test_dashboard import SAMPLE_BANNER, synthetic_sample_data

_DRIVER = r"""
const { chromium } = require('playwright');
const [samplePath, emptyPath, shotDir] = process.argv.slice(2);
const TABS = ['overview', 'strategies', 'learning', 'journal', 'lab', 'system'];
const SIZES = { desktop: { width: 1440, height: 900 }, phone: { width: 390, height: 844 } };
const BAD = /\bNaN\b|\bundefined\b|\bnull\b|Infinity|\[object /;

(async () => {
  const out = { errors: [], requests: [], overflow: [], problems: [], checks: {} };
  const browser = await chromium.launch();
  for (const [which, file] of [['sample', samplePath], ['empty', emptyPath]]) {
    for (const [size, viewport] of Object.entries(SIZES)) {
      const tag = which + '-' + size;
      const context = await browser.newContext({ viewport, deviceScaleFactor: size === 'phone' ? 2 : 1 });
      const page = await context.newPage();
      page.on('console', m => { if (m.type() === 'error') out.errors.push(tag + ': ' + m.text()); });
      page.on('pageerror', e => out.errors.push(tag + ': ' + e.message));
      page.on('request', r => { if (!r.url().startsWith('file://')) out.requests.push(tag + ': ' + r.url()); });
      await page.goto('file://' + file);
      for (const id of TABS) {
        await page.click('#tab-' + id);
        await page.waitForSelector('#panel-' + id + ':not([hidden])');
        const state = await page.evaluate(() => ({
          hash: location.hash,
          visible: Array.from(document.querySelectorAll('.tabpanel:not([hidden])')).map(p => p.id),
          sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
          text: document.querySelector('.tabpanel:not([hidden])').innerText,
          kids: document.querySelector('.tabpanel:not([hidden])').children.length,
        }));
        if (state.hash !== '#' + id || state.visible.join() !== 'panel-' + id) out.problems.push(tag + ' routing ' + id);
        if (state.sw > state.cw) out.overflow.push(tag + ' ' + id + ' ' + state.sw + '>' + state.cw);
        if (BAD.test(state.text)) out.problems.push(tag + ' bad text in ' + id + ': ' + state.text.match(BAD)[0]);
        if (!state.kids) out.problems.push(tag + ' empty panel ' + id);
        if (which === 'empty' && !/unavailable/.test(state.text)) out.problems.push(tag + ' no "unavailable" in ' + id);
        if (/could not be rendered/.test(state.text)) out.problems.push(tag + ' render failure in ' + id);

        if (id === 'strategies' && which === 'sample') {
          const c = page.locator('#panel-strategies canvas').first();
          await c.scrollIntoViewIfNeeded();
          await page.waitForTimeout(150);  // let the scroll event (which hides tooltips) settle
          const box = await c.boundingBox();
          await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.5);
          const tip = await page.evaluate(() => { const t = document.getElementById('tip'); return t.hidden ? '' : t.innerText; });
          if (!/UTC/.test(tip) || !/\$/.test(tip)) out.problems.push(tag + ' equity tooltip missing: ' + tip);
          const inked = await c.evaluate(cv => { const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; });
          if (inked < 500) out.problems.push(tag + ' equity canvas looks blank');
          await page.mouse.move(2, 2);
          await page.locator('#panel-strategies .sort-btn').nth(3).click();
        }
        if (id === 'journal' && which === 'sample') {
          const rows = page.locator('#panel-journal tr.selectable');
          const n = await rows.count();
          await rows.nth(1).click();
          const first = await page.evaluate(() => ({
            sel: document.querySelectorAll('#panel-journal tr[aria-selected="true"]').length,
            title: document.querySelector('#trade-detail .detail-title').innerText,
            id: document.querySelector('#panel-journal tr[aria-selected="true"] th').innerText,
            canvas: !!document.querySelector('#trade-detail canvas:not([hidden])'),
          }));
          if (first.sel !== 1 || !first.canvas || first.title !== 'Trade #' + first.id) out.problems.push(tag + ' click select ' + JSON.stringify(first));
          await rows.nth(2).focus();
          await page.keyboard.press('Enter');
          const second = await page.evaluate(() => ({
            title: document.querySelector('#trade-detail .detail-title').innerText,
            id: document.querySelector('#panel-journal tr[aria-selected="true"] th').innerText,
            lesson: document.querySelector('#trade-detail .lesson').innerText,
          }));
          if (second.title !== 'Trade #' + second.id || second.id === first.id || !/lesson/i.test(second.lesson)) out.problems.push(tag + ' keyboard select ' + JSON.stringify(second));
          await page.selectOption('#panel-journal select >> nth=3', { index: 1 });
          const filtered = await rows.count();
          if (!(filtered > 0 && filtered < n)) out.problems.push(tag + ' filter did not narrow rows ' + filtered + '/' + n);
          out.checks[tag + ' journal rows'] = n;
          const sw = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
          if (sw[0] > sw[1]) out.overflow.push(tag + ' journal-after-select ' + sw);
        }
        if (shotDir) await page.screenshot({ path: shotDir + '/' + tag + '-' + id + '.png', fullPage: true });
      }
      const head = await page.evaluate(() => ({
        banner: (document.getElementById('banner') || {}).innerText || '',
        synthetic: !!document.getElementById('synthetic-label'),
        top: document.body.innerText.slice(0, 600),
      }));
      out.checks[tag + ' banner'] = head.banner;
      out.checks[tag + ' synthetic'] = head.synthetic;
      out.checks[tag + ' sim'] = /Simulation only/.test(head.top);
      await page.goto('file://' + file + '#lab');
      await page.reload();
      if (!(await page.isVisible('#panel-lab'))) out.problems.push(tag + ' deep link #lab');
      await context.close();
    }
  }
  await browser.close();
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({ fatal: String(e && e.stack || e) })); process.exit(0); });
"""


def _node_playwright() -> str | None:
    node = shutil.which("node")
    if not node:
        return None
    try:
        probe = subprocess.run([node, "-e", "require('playwright')"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return node if probe.returncode == 0 else None


def test_dashboard_in_browser(tmp_path: Path) -> None:
    node = _node_playwright()
    if node is None:
        pytest.skip("Playwright (Node) is not importable in this environment")
    sample_json, empty_json = tmp_path / "sample.json", tmp_path / "empty.json"
    sample_json.write_text(json.dumps(synthetic_sample_data()), encoding="utf-8")
    empty_json.write_text("{}", encoding="utf-8")
    sample_html = build_dashboard(sample_json, tmp_path / "sample.html")
    empty_html = build_dashboard(empty_json, tmp_path / "empty.html")
    shots = os.environ.get("DASHBOARD_SHOTS", "")
    if shots:
        Path(shots).mkdir(parents=True, exist_ok=True)
    driver = tmp_path / "driver.js"
    driver.write_text(_DRIVER, encoding="utf-8")
    env = dict(os.environ)
    node_path = subprocess.run([node, "-e", "console.log(require('path').dirname(require.resolve('playwright/package.json')))"],
                               capture_output=True, text=True, timeout=60).stdout.strip()
    if node_path:  # the driver lives in tmp_path, so make the package resolvable from there
        env["NODE_PATH"] = os.pathsep.join(filter(None, [str(Path(node_path).parent), env.get("NODE_PATH", "")]))
    run = subprocess.run([node, str(driver), str(sample_html), str(empty_html), shots],
                         capture_output=True, text=True, timeout=300, env=env)
    assert run.stdout.strip(), f"driver produced no output: {run.stderr[-2000:]}"
    result = json.loads(run.stdout.strip().splitlines()[-1])
    if "fatal" in result and "Executable doesn't exist" in result["fatal"]:
        pytest.skip("Playwright is installed but its Chromium build is missing")
    assert "fatal" not in result, result.get("fatal")
    assert result["errors"] == []
    assert result["requests"] == []
    assert result["overflow"] == []
    assert result["problems"] == []
    checks = result["checks"]
    for size in ("desktop", "phone"):
        assert checks[f"sample-{size} banner"].endswith(SAMPLE_BANNER)
        assert checks[f"sample-{size} synthetic"] is True
        assert checks[f"empty-{size} banner"] == ""
        assert checks[f"empty-{size} synthetic"] is False
        assert checks[f"sample-{size} sim"] and checks[f"empty-{size} sim"]
        assert checks[f"sample-{size} journal rows"] == 30
