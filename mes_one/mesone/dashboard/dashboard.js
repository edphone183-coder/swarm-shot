/* MES One dashboard — page script (vanilla JS, no dependencies, no network).
 *
 * Integrity contract:
 *   - every figure shown is read from the embedded JSON block;
 *   - a missing / null / non-finite value is rendered as the word "unavailable";
 *   - data strings are only ever inserted as text nodes (never parsed as markup);
 *   - nothing here polls, ticks or animates: this is a static report, not a feed.
 *
 * Sections: 1 data + DOM helpers · 2 formatters · 3 components · 4 tables ·
 *           5 canvas charts · 6 tab renderers · 7 router.
 */
(function () {
  'use strict';

  /* ================= 1. data + DOM helpers ================= */

  var DATA = {};
  var DATA_ERROR = null;
  try {
    var parsed = JSON.parse(document.getElementById('mesone-data').textContent);
    if (parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed)) DATA = parsed;
    else DATA_ERROR = 'embedded data is not a JSON object';
  } catch (err) {
    DATA_ERROR = 'embedded data could not be parsed';
  }

  function isNum(v) { return typeof v === 'number' && isFinite(v); }
  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function obj(v) { return isObj(v) ? v : {}; }
  function arr(v) { return Array.isArray(v) ? v : null; }
  function isStr(v) { return typeof v === 'string' && v.trim() !== ''; }

  /** Create an element. attrs: class / style / on* handlers / plain attributes. Children are text or nodes. */
  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === 'class') el.className = v;
        else if (k.slice(0, 2) === 'on' && typeof v === 'function') el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? '' : String(v));
      });
    }
    for (var i = 2; i < arguments.length; i++) append(el, arguments[i]);
    return el;
  }
  function append(el, kid) {
    if (kid === null || kid === undefined || kid === false) return;
    if (Array.isArray(kid)) { kid.forEach(function (k) { append(el, k); }); return; }
    el.appendChild(typeof kid === 'object' && kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); return el; }

  var CSS_CACHE = {};
  function cssVar(name) {
    if (!(name in CSS_CACHE)) CSS_CACHE[name] = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return CSS_CACHE[name];
  }

  /* ================= 2. formatters ================= */
  /* S.* return a string, or null when the value is unavailable. Node helpers wrap them. */

  var MINUS = '\u2212';
  var UNAVAILABLE = 'unavailable';

  function group(intStr) { return intStr.replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function absFixed(v, d) {
    var p = Math.abs(v).toFixed(d).split('.');
    return group(p[0]) + (p.length > 1 ? '.' + p[1] : '');
  }
  function roundsToZero(v, d) { return Number(Math.abs(v).toFixed(d)) === 0; }
  function pad2(n) { return n < 10 ? '0' + n : String(n); }

  var S = {
    num: function (v, d) {
      if (!isNum(v)) return null;
      return (v < 0 && !roundsToZero(v, d) ? MINUS : '') + absFixed(v, d);
    },
    int: function (v) {
      if (!isNum(v)) return null;
      return Number.isInteger(v) ? S.num(v, 0) : S.num(v, 2);
    },
    money: function (v, d) {
      if (!isNum(v)) return null;
      d = d === undefined ? 2 : d;
      return (v < 0 && !roundsToZero(v, d) ? MINUS : '') + '$' + absFixed(v, d);
    },
    /** signed money: "+$40.00", "−$31.25", "$0.00" */
    pnl: function (v, d) {
      if (!isNum(v)) return null;
      d = d === undefined ? 2 : d;
      if (roundsToZero(v, d)) return '$' + absFixed(0, d);
      return (v < 0 ? MINUS : '+') + '$' + absFixed(v, d);
    },
    signed: function (v, d, suffix) {
      if (!isNum(v)) return null;
      var body = absFixed(v, d) + (suffix || '');
      if (roundsToZero(v, d)) return body;
      return (v < 0 ? MINUS : '+') + body;
    },
    pct: function (v, d) {
      if (!isNum(v)) return null;
      return S.num(v * 100, d === undefined ? 1 : d) + '%';
    },
    price: function (v) { return S.num(v, 2); },
    text: function (v) {
      if (typeof v === 'string') return v.trim() === '' ? null : v;
      if (isNum(v)) return S.generic(v);
      if (typeof v === 'boolean') return v ? 'yes' : 'no';
      return null;
    },
    bool: function (v) { return typeof v === 'boolean' ? (v ? 'yes' : 'no') : null; },
    /** UTC epoch seconds -> "2026-01-20 14:35 UTC" */
    ts: function (sec) {
      if (!isNum(sec)) return null;
      var d = new Date(sec * 1000);
      if (isNaN(d.getTime())) return null;
      var s = d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate()) +
        ' ' + pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes());
      if (d.getUTCSeconds() !== 0) s += ':' + pad2(d.getUTCSeconds());
      return s + ' UTC';
    },
    /** trading day int 20260121 -> "2026-01-21" */
    day: function (v) {
      if (isNum(v) && Number.isInteger(v) && v >= 10000101 && v <= 99991231) {
        var s = String(v);
        return s.slice(0, 4) + '-' + s.slice(4, 6) + '-' + s.slice(6, 8);
      }
      return S.text(v);
    },
    side: function (v) {
      if (v === 1) return 'Long';
      if (v === -1) return 'Short';
      return S.text(v);
    },
    /** number of unknown meaning: integers grouped, others trimmed to 6 decimals */
    generic: function (v) {
      if (v === null || v === undefined) return null;
      if (typeof v === 'boolean') return v ? 'yes' : 'no';
      if (typeof v === 'number') {
        if (!isFinite(v)) return null;
        if (Number.isInteger(v)) return S.num(v, 0);
        var t = Math.abs(v).toFixed(6).replace(/0+$/, '').replace(/\.$/, '');
        var p = t.split('.');
        return (v < 0 && Number(t) !== 0 ? MINUS : '') + group(p[0]) + (p.length > 1 ? '.' + p[1] : '');
      }
      if (typeof v === 'string') return v.trim() === '' ? null : v;
      if (Array.isArray(v)) {
        if (!v.length) return '(empty list)';
        return v.map(function (x) { var s = S.generic(x); return s === null ? UNAVAILABLE : s; }).join(', ');
      }
      if (isObj(v)) {
        var keys = Object.keys(v);
        if (!keys.length) return '(empty)';
        return keys.map(function (k) { var s = S.generic(v[k]); return k + ': ' + (s === null ? UNAVAILABLE : s); }).join('; ');
      }
      return null;
    }
  };

  function na() { return h('span', { class: 'na' }, UNAVAILABLE); }
  function orNa(s) { return s === null || s === undefined ? UNAVAILABLE : s; }
  /** text node for a formatted string, or the muted "unavailable" span */
  function N(s, cls) {
    if (s === null || s === undefined) return na();
    return cls ? h('span', { class: cls }, s) : document.createTextNode(s);
  }
  function signClass(v, d) {
    if (!isNum(v) || roundsToZero(v, d === undefined ? 2 : d)) return null;
    return v > 0 ? 'pos' : 'neg';
  }
  var F = {
    int: function (v) { return N(S.int(v)); },
    num: function (v, d) { return N(S.num(v, d === undefined ? 2 : d)); },
    money: function (v) { return N(S.money(v)); },
    /** P&L: sign glyph always present; colour is redundant with the sign */
    pnl: function (v) { return N(S.pnl(v), signClass(v)); },
    r: function (v) { return N(S.signed(v, 2, 'R'), signClass(v)); },
    rAbs: function (v) { return N(isNum(v) ? S.num(v, 2) + 'R' : null); },
    pct: function (v, d) { return N(S.pct(v, d)); },
    price: function (v) { return N(S.price(v)); },
    text: function (v) { return N(S.text(v)); },
    bool: function (v) { return N(S.bool(v)); },
    ts: function (v) { return N(S.ts(v)); },
    generic: function (v) { return N(S.generic(v)); },
    /** "41.7% (5 / 12)" — the rate always travels with its counts */
    rate: function (rate, wins, n) {
      var f = document.createDocumentFragment();
      f.appendChild(N(S.pct(rate, 1)));
      if (isNum(wins) || isNum(n)) {
        f.appendChild(h('span', { class: 'sub nowrap' }, ' (', N(S.int(wins)), ' / ', N(S.int(n)), ')'));
      } else {
        f.appendChild(h('span', { class: 'sub nowrap' }, ' (counts ', na(), ')'));
      }
      return f;
    },
    /** rate where only the sample size is given: "57.6% (n = 231)" */
    rateN: function (rate, n) {
      var f = document.createDocumentFragment();
      f.appendChild(N(S.pct(rate, 1)));
      f.appendChild(h('span', { class: 'sub nowrap' }, ' (n = ', N(S.int(n)), ')'));
      return f;
    },
    /** generic interval [lo, hi] */
    range: function (pair, fmt) {
      var p = arr(pair) || [];
      var lo = fmt(p[0]), hi = fmt(p[1]);
      if (lo === null && hi === null) return na();
      return h('span', { class: 'nowrap' }, N(lo), ' \u2013 ', N(hi));
    },
    wilson: function (pair) { return F.range(pair, function (v) { return S.pct(v, 1); }); }
  };

  /* ================= 3. components ================= */

  function panel(title, note) {
    var head = h('div', { class: 'panel-head' }, h('h2', { class: 'panel-title' }, title),
      note ? h('span', { class: 'panel-note' }, note) : null);
    var el = h('section', { class: 'panel' }, head);
    for (var i = 2; i < arguments.length; i++) append(el, arguments[i]);
    return el;
  }
  function tile(label, valueNode, sub, textual) {
    return h('div', { class: 'tile' },
      h('div', { class: 'tile-label' }, label),
      h('div', { class: 'tile-value' + (textual ? ' text' : '') }, valueNode),
      sub ? h('div', { class: 'tile-sub' }, sub) : null);
  }
  function tiles(list, wide) { return h('div', { class: 'tiles' + (wide ? ' wide' : '') }, list); }
  function badge(text, kind, glyph) {
    if (!isStr(text)) return na();
    return h('span', { class: 'badge' + (kind ? ' ' + kind : '') },
      glyph ? h('span', { 'aria-hidden': 'true' }, glyph) : null, text);
  }
  function resultBadge(result) {
    if (!isStr(result)) return na();
    var r = result.trim().toLowerCase();
    if (r === 'supported') return badge(result, 'b-solid', '\u25CF');
    if (r === 'not supported' || r === 'rejected' || r === 'refuted') return badge(result, 'b-hollow', '\u25CB');
    if (r === 'inconclusive') return badge(result, 'b-dashed', '?');
    return badge(result, '');
  }
  /** bullet list. null/undefined -> unavailable; [] -> "none listed" */
  function bullets(list, ordered) {
    var a = arr(list);
    if (!a) return h('p', null, na());
    if (!a.length) return h('p', { class: 'sub' }, 'none listed');
    return h(ordered ? 'ol' : 'ul', { class: 'bullets' }, a.map(function (item) { return h('li', null, F.generic(item)); }));
  }
  function kv(pairs) {
    var dl = h('dl', { class: 'kv' });
    pairs.forEach(function (p) { dl.appendChild(h('dt', null, p[0])); dl.appendChild(h('dd', null, p[1])); });
    return dl;
  }
  /** key/value rows for an object of unknown shape (flattened one level deep with dotted keys) */
  function flatten(o, prefix, out) {
    Object.keys(o).forEach(function (k) {
      var v = o[k], key = prefix ? prefix + '.' + k : k;
      if (isObj(v) && Object.keys(v).length) flatten(v, key, out); else out.push([key, v]);
    });
    return out;
  }
  function genericKv(o) {
    if (!isObj(o)) return h('p', null, na());
    var rows = flatten(o, '', []);
    if (!rows.length) return h('p', { class: 'sub' }, 'no entries');
    return kv(rows.map(function (r) { return [h('span', { class: 'mono' }, r[0]), F.generic(r[1])]; }));
  }
  /** horizontal progress meter; fraction null -> no bar claim, text says unavailable */
  function meter(label, fraction, valueNode, sub) {
    var ok = isNum(fraction);
    var f = ok ? Math.max(0, Math.min(1, fraction)) : 0;
    var track = h('div', { class: 'meter-track' }, h('div', { class: 'meter-fill', style: 'width:' + (f * 100).toFixed(4) + '%' }));
    if (ok) {
      track.setAttribute('role', 'progressbar');
      track.setAttribute('aria-label', label);
      track.setAttribute('aria-valuemin', '0');
      track.setAttribute('aria-valuemax', '100');
      track.setAttribute('aria-valuenow', (f * 100).toFixed(2));
    }
    return h('div', { class: 'meter' },
      h('div', { class: 'meter-head' }, h('span', { class: 'meter-label' }, label), h('span', null, valueNode)),
      track, sub ? h('div', { class: 'sub' }, sub) : null);
  }
  function pctOfTarget(frac) {
    if (!isNum(frac)) return null;
    return S.num(frac * 100, Math.abs(frac) < 0.001 && frac !== 0 ? 4 : 2) + '%';
  }
  function simLabel() { return h('span', { class: 'sim-label' }, 'Resampled simulation \u2014 not independent evidence'); }
  function field(label, control) { return h('label', { class: 'field' }, h('span', null, label), control); }
  function select(options, value, onChange) {
    var el = h('select', { onchange: function () { onChange(el.value); } },
      options.map(function (o) { return h('option', { value: o[0] }, o[1]); }));
    if (value !== undefined && value !== null) el.value = value;
    return el;
  }
  function uniqueSorted(values) {
    var seen = {}, out = [];
    values.forEach(function (v) { var k = String(v); if (!seen[k]) { seen[k] = true; out.push(v); } });
    return out.sort(function (a, b) {
      if (typeof a === 'number' && typeof b === 'number') return a - b;
      return String(a) < String(b) ? -1 : String(a) > String(b) ? 1 : 0;
    });
  }

  /* ================= 4. tables ================= */

  /** null / undefined sort last in both directions */
  function compareValues(a, b, dir) {
    var an = a === null || a === undefined || (typeof a === 'number' && !isFinite(a));
    var bn = b === null || b === undefined || (typeof b === 'number' && !isFinite(b));
    if (an && bn) return 0;
    if (an) return 1;
    if (bn) return -1;
    if (typeof a === 'number' && typeof b === 'number') return (a - b) * dir;
    a = String(a).toLowerCase(); b = String(b).toLowerCase();
    return (a < b ? -1 : a > b ? 1 : 0) * dir;
  }
  function stableSort(rows, valueOf, dir) {
    return rows.map(function (r, i) { return { r: r, i: i }; }).sort(function (x, y) {
      return compareValues(valueOf(x.r), valueOf(y.r), dir) || (x.i - y.i);
    }).map(function (x) { return x.r; });
  }
  function headerCell(col, sortable, onSort) {
    var th = h('th', { class: (col.num ? 'num ' : '') + (col.rowhead ? 'rowhead' : ''), scope: 'col', title: col.title || null });
    if (sortable && col.sort) {
      th.appendChild(h('button', { class: 'sort-btn', type: 'button', onclick: onSort },
        col.label, h('span', { class: 'arrow', 'aria-hidden': 'true' }, '\u2195')));
    } else th.appendChild(document.createTextNode(col.label));
    return th;
  }
  function markSort(ths, idx, dir) {
    ths.forEach(function (th, i) {
      var arrow = th.querySelector('.arrow');
      if (i === idx) { th.setAttribute('aria-sort', dir > 0 ? 'ascending' : 'descending'); if (arrow) arrow.textContent = dir > 0 ? '\u25B2' : '\u25BC'; }
      else { th.removeAttribute('aria-sort'); if (arrow) arrow.textContent = '\u2195'; }
    });
  }
  function emptyRow(colCount, rowsGiven) {
    return h('tr', { class: 'empty-row' }, h('td', { colspan: colCount }, rowsGiven ? 'no rows in data' : UNAVAILABLE));
  }

  /**
   * Generic table.
   * cfg: { label, columns:[{label, num, rowhead, wrap, cell(row), sort(row)}], rows (null = unavailable),
   *        sortable, tall, selectable: { key(row), onSelect(row) } }
   * Returns { el, setRows(rows), select(key) }.
   */
  function makeTable(cfg) {
    var rows = arr(cfg.rows);
    var given = rows !== null;
    var sortIdx = -1, dir = 1, selectedKey = null;
    var tbody = h('tbody');
    var ths = cfg.columns.map(function (col, i) {
      return headerCell(col, cfg.sortable, function () {
        if (sortIdx === i) dir = -dir; else { sortIdx = i; dir = col.num ? -1 : 1; }
        markSort(ths, sortIdx, dir); renderBody();
      });
    });
    var table = h('table', null, h('thead', null, h('tr', null, ths)), tbody);
    var wrap = h('div', { class: 'table-wrap' + (cfg.tall ? ' tall' : ''), role: 'region', 'aria-label': cfg.label, tabindex: '0' }, table);

    function renderBody() {
      clear(tbody);
      var list = (rows || []).filter(isObj);
      if (sortIdx >= 0) list = stableSort(list, cfg.columns[sortIdx].sort, dir);
      if (!list.length) { tbody.appendChild(emptyRow(cfg.columns.length, given)); return; }
      list.forEach(function (row) {
        var tr = h('tr', null, cfg.columns.map(function (col) {
          var cls = (col.num ? 'num ' : '') + (col.rowhead ? 'rowhead ' : '') + (col.wrap ? 'wrap' : '');
          return h(col.rowhead ? 'th' : 'td', { class: cls.trim() || null, scope: col.rowhead ? 'row' : null }, col.cell(row));
        }));
        if (cfg.selectable) {
          var key = cfg.selectable.key(row);
          tr.className = 'selectable';
          tr.setAttribute('tabindex', '0');
          tr.setAttribute('aria-selected', String(key === selectedKey));
          tr.addEventListener('click', function () { choose(row, true); });
          tr.addEventListener('keydown', function (ev) {
            if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); choose(row, true); }
            else if (ev.key === 'ArrowDown' && tr.nextElementSibling) { ev.preventDefault(); tr.nextElementSibling.focus(); }
            else if (ev.key === 'ArrowUp' && tr.previousElementSibling) { ev.preventDefault(); tr.previousElementSibling.focus(); }
          });
          tr._key = key;
        }
        tbody.appendChild(tr);
      });
    }
    function choose(row, byUser) {
      selectedKey = row === null ? null : cfg.selectable.key(row);
      Array.prototype.forEach.call(tbody.children, function (tr) {
        if (tr._key !== undefined) tr.setAttribute('aria-selected', String(tr._key === selectedKey));
      });
      cfg.selectable.onSelect(row, byUser);
    }
    renderBody();
    return {
      el: wrap,
      setRows: function (next) { rows = arr(next); given = rows !== null; renderBody(); },
      select: function (row) { choose(row, false); },
      selectedKey: function () { return selectedKey; }
    };
  }

  /* ================= 5. canvas charts ================= */

  var FONT_STACK = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
  var CHART_FONT = '11px ' + FONT_STACK;
  var tipEl = document.getElementById('tip');

  function showTip(content, clientX, clientY) {
    clear(tipEl).appendChild(content);
    tipEl.hidden = false;
    var r = tipEl.getBoundingClientRect();
    var vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    var x = clientX + 14, y = clientY + 14;
    if (x + r.width > vw - 8) x = clientX - r.width - 14;
    if (x < 8) x = 8;
    if (y + r.height > vh - 8) y = clientY - r.height - 14;
    if (y < 8) y = 8;
    tipEl.style.left = Math.round(x) + 'px';
    tipEl.style.top = Math.round(y) + 'px';
  }
  function hideTip() { tipEl.hidden = true; }
  /** tooltip body: title line + rows {name, value, color?, dashed?} — values lead visually */
  function tipBox(title, rows) {
    var box = h('div', null, title ? h('div', { class: 'tip-title' }, title) : null);
    rows.forEach(function (r) {
      var key = r.color ? h('span', { class: 'linekey' + (r.dashed ? ' dashed' : ''), style: 'color:' + r.color }) : null;
      box.appendChild(h('div', { class: 'tip-row' },
        h('span', { class: 'tip-name' }, key, r.name),
        h('span', { class: 'tip-val' }, r.value === null || r.value === undefined ? UNAVAILABLE : r.value)));
    });
    return box;
  }

  function decimalsFor(step) {
    for (var d = 0; d <= 6; d++) { var x = step * Math.pow(10, d); if (Math.abs(x - Math.round(x)) < 1e-7) return d; }
    return 6;
  }
  function niceTicks(lo, hi, target) {
    if (!(hi > lo)) { var p = Math.abs(lo) * 0.01 || 1; lo -= p; hi += p; }
    var raw = (hi - lo) / Math.max(1, target);
    var mag = Math.pow(10, Math.floor(Math.log(raw) / Math.LN10));
    var n = raw / mag;
    var step = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * mag;
    var a = Math.floor(lo / step + 1e-9) * step, b = Math.ceil(hi / step - 1e-9) * step;
    var d = decimalsFor(step), ticks = [];
    for (var i = 0; a + i * step <= b + step * 1e-6 && i < 200; i++) ticks.push(Number((a + i * step).toFixed(d)));
    return { lo: a, hi: b, step: step, ticks: ticks, decimals: d };
  }
  var TIME_STEPS = [60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800, 1209600, 2592000, 7776000, 15552000, 31536000];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function timeTicks(lo, hi, target) {
    var span = Math.max(1, hi - lo), step = TIME_STEPS[TIME_STEPS.length - 1];
    for (var i = 0; i < TIME_STEPS.length; i++) { if (span / TIME_STEPS[i] <= target) { step = TIME_STEPS[i]; break; } }
    var ticks = [];
    for (var t = Math.ceil(lo / step) * step; t <= hi && ticks.length < 50; t += step) ticks.push(t);
    return { step: step, ticks: ticks };
  }
  function timeLabel(sec, step, withYear) {
    var d = new Date(sec * 1000);
    if (step >= 86400) return MONTHS[d.getUTCMonth()] + ' ' + d.getUTCDate() + (withYear ? ' \u2019' + pad2(d.getUTCFullYear() % 100) : '');
    return pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes());
  }
  function moneyTick(signed) {
    return function (v, ticks) {
      var maxAbs = Math.max(Math.abs(ticks.lo), Math.abs(ticks.hi));
      var body, sign = v < 0 ? MINUS : (signed && v > 0 ? '+' : '');
      if (maxAbs >= 10000) body = '$' + absFixed(v / 1000, decimalsFor(ticks.step / 1000)) + 'K';
      else body = '$' + absFixed(v, ticks.decimals);
      return sign + body;
    };
  }
  function plainTick(v, ticks) { return S.num(v, ticks.decimals); }

  function line(ctx, x1, y1, x2, y2) { ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); }
  function crisp(v) { return Math.round(v) + 0.5; }
  /** shared frame: y gridlines + labels, returns plot rect and y scale */
  function drawFrame(ctx, w, ht, yTicks, yFmt, margin) {
    ctx.font = CHART_FONT;
    var labels = yTicks.ticks.map(function (v) { return yFmt(v, yTicks); });
    var maxW = 0;
    labels.forEach(function (s) { maxW = Math.max(maxW, ctx.measureText(s).width); });
    var m = { l: Math.ceil(maxW) + 12, r: margin.r, t: margin.t, b: margin.b };
    var plot = { x: m.l, y: m.t, w: Math.max(10, w - m.l - m.r), h: Math.max(10, ht - m.t - m.b) };
    var yOf = function (v) { return plot.y + plot.h - (v - yTicks.lo) / (yTicks.hi - yTicks.lo) * plot.h; };
    ctx.lineWidth = 1; ctx.setLineDash([]);
    ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
    yTicks.ticks.forEach(function (v, i) {
      var y = crisp(yOf(v));
      ctx.strokeStyle = cssVar('--grid'); line(ctx, plot.x, y, plot.x + plot.w, y);
      ctx.fillStyle = cssVar('--text-2'); ctx.fillText(labels[i], plot.x - 8, y);
    });
    return { plot: plot, yOf: yOf };
  }
  function drawXAxis(ctx, plot) {
    ctx.strokeStyle = cssVar('--axis'); ctx.lineWidth = 1; ctx.setLineDash([]);
    var y = crisp(plot.y + plot.h);
    line(ctx, plot.x, y, plot.x + plot.w, y);
  }
  /** dashed reference line with its name and number, in the secondary ink */
  function drawRefLine(ctx, plot, y, label, alignLeft) {
    ctx.save();
    ctx.strokeStyle = cssVar('--text-2'); ctx.lineWidth = 1.5; ctx.setLineDash([6, 4]);
    line(ctx, plot.x, y, plot.x + plot.w, y);
    ctx.restore();
    if (!label) return;
    ctx.font = CHART_FONT; ctx.textBaseline = 'bottom';
    var tw = ctx.measureText(label).width;
    var tx = alignLeft ? plot.x + 6 : plot.x + plot.w - tw - 6;
    var ty = y - 3 < plot.y + 14 ? y + 16 : y - 3;
    ctx.fillStyle = 'rgba(20,23,28,0.86)'; ctx.fillRect(tx - 3, ty - 13, tw + 6, 14);
    ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'left'; ctx.fillText(label, tx, ty);
  }
  function ringDot(ctx, x, y, r, color) {
    ctx.beginPath(); ctx.arc(x, y, r + 2, 0, Math.PI * 2); ctx.fillStyle = cssVar('--surface'); ctx.fill();
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fillStyle = color; ctx.fill();
  }

  /**
   * Chart shell: canvas with device-pixel-ratio scaling, resize handling, pointer + keyboard hover,
   * and a DOM "no data" state. spec: { height, label, emptyText, hasData(), draw(ctx,w,h,hover) -> layout, tip(i) }
   * layout: { count, locate(x,y) -> index|null, anchor(i) -> {x,y} }
   */
  function createChart(spec) {
    var wrap = h('div', { class: 'chart' + (spec.cls ? ' ' + spec.cls : ''), style: 'height:' + spec.height + 'px' });
    var canvas = h('canvas', { tabindex: '0', role: 'img', 'aria-label': spec.label });
    var empty = h('div', { class: 'chart-empty' }, spec.emptyText || 'no data \u2014 ' + UNAVAILABLE);
    wrap.appendChild(canvas); wrap.appendChild(empty);
    var hover = null, layout = null;

    function render() {
      var ok = !!spec.hasData();
      empty.hidden = ok; canvas.hidden = !ok;
      if (!ok) { layout = null; return; }
      var w = wrap.clientWidth, ht = wrap.clientHeight;
      if (w < 40 || ht < 40) return;
      var dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
      var pw = Math.round(w * dpr), ph = Math.round(ht * dpr);
      if (canvas.width !== pw || canvas.height !== ph) { canvas.width = pw; canvas.height = ph; }
      var ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, ht);
      layout = spec.draw(ctx, w, ht, hover);
      if (layout && hover !== null && hover >= layout.count) hover = null;
    }
    function setHover(i, clientX, clientY) {
      if (i === null || !layout) { if (hover !== null) { hover = null; render(); } hideTip(); return; }
      if (i !== hover) { hover = i; render(); }
      showTip(spec.tip(i), clientX, clientY);
    }
    canvas.addEventListener('pointermove', function (ev) {
      if (!layout) return;
      var r = canvas.getBoundingClientRect();
      setHover(layout.locate(ev.clientX - r.left, ev.clientY - r.top), ev.clientX, ev.clientY);
    });
    canvas.addEventListener('pointerdown', function (ev) {
      if (!layout) return;
      var r = canvas.getBoundingClientRect();
      setHover(layout.locate(ev.clientX - r.left, ev.clientY - r.top), ev.clientX, ev.clientY);
    });
    canvas.addEventListener('pointerleave', function () { setHover(null); });
    canvas.addEventListener('blur', function () { setHover(null); });
    canvas.addEventListener('keydown', function (ev) {
      if (!layout || !layout.count) return;
      var next = null;
      if (ev.key === 'ArrowRight') next = hover === null ? 0 : Math.min(layout.count - 1, hover + 1);
      else if (ev.key === 'ArrowLeft') next = hover === null ? layout.count - 1 : Math.max(0, hover - 1);
      else if (ev.key === 'Home') next = 0;
      else if (ev.key === 'End') next = layout.count - 1;
      else if (ev.key === 'Escape') { setHover(null); return; }
      if (next === null) return;
      ev.preventDefault();
      hover = next; render();
      var r = canvas.getBoundingClientRect(), a = layout.anchor(next);
      showTip(spec.tip(next), r.left + a.x, r.top + a.y);
    });
    if (typeof ResizeObserver === 'function') new ResizeObserver(function () { render(); }).observe(wrap);
    else window.addEventListener('resize', render);
    return { el: wrap, redraw: function () { hover = null; hideTip(); render(); } };
  }

  function validPoints(list) {
    return (arr(list) || []).filter(function (p) { return Array.isArray(p) && isNum(p[0]) && isNum(p[1]); });
  }

  /** multi-series time line chart. getSeries() -> [{label,color,dashed,points:[[tsSec,value]]}] */
  function lineChart(opts) {
    var st = { series: [], xs: [] };
    function asOf(points, x) { // last point at or before x (points sorted by x)
      var lo = 0, hi = points.length - 1, ans = -1;
      while (lo <= hi) { var mid = (lo + hi) >> 1; if (points[mid][0] <= x) { ans = mid; lo = mid + 1; } else hi = mid - 1; }
      return ans < 0 ? null : points[ans];
    }
    function collect() {
      st.series = opts.getSeries().map(function (s) {
        return { label: s.label, color: s.color, dashed: s.dashed, points: validPoints(s.points).slice().sort(function (a, b) { return a[0] - b[0]; }) };
      }).filter(function (s) { return s.points.length > 0; });
      var all = [];
      st.series.forEach(function (s) { s.points.forEach(function (p) { all.push(p[0]); }); });
      st.xs = uniqueSorted(all);
    }
    return createChart({
      height: opts.height, label: opts.label, emptyText: opts.emptyText,
      hasData: function () { collect(); return st.series.length > 0; },
      draw: function (ctx, w, ht, hover) {
        var xs = st.xs, xmin = xs[0], xmax = xs[xs.length - 1];
        if (xmin === xmax) { xmin -= 1; xmax += 1; }
        var ylo = Infinity, yhi = -Infinity;
        st.series.forEach(function (s) { s.points.forEach(function (p) { if (p[1] < ylo) ylo = p[1]; if (p[1] > yhi) yhi = p[1]; }); });
        var ref = opts.refLine ? opts.refLine() : null;
        if (ref && isNum(ref.value)) { ylo = Math.min(ylo, ref.value); yhi = Math.max(yhi, ref.value); } else ref = null;
        var yT = niceTicks(ylo, yhi, ht < 220 ? 4 : 5);
        var fr = drawFrame(ctx, w, ht, yT, opts.yTick, { r: 16, t: 12, b: 26 });
        var plot = fr.plot, yOf = fr.yOf;
        var xOf = function (x) { return plot.x + (x - xmin) / (xmax - xmin) * plot.w; };
        // x ticks
        var tT = timeTicks(xmin, xmax, Math.max(2, Math.floor(plot.w / 84)));
        var years = new Date(xmin * 1000).getUTCFullYear() !== new Date(xmax * 1000).getUTCFullYear();
        ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'center'; ctx.textBaseline = 'top'; ctx.font = CHART_FONT;
        tT.ticks.forEach(function (t) {
          var x = xOf(t);
          if (x < plot.x + 14 || x > plot.x + plot.w - 14) return;
          ctx.fillText(timeLabel(t, tT.step, years), x, plot.y + plot.h + 7);
        });
        drawXAxis(ctx, plot);
        if (ref) drawRefLine(ctx, plot, crisp(yOf(ref.value)), ref.label, true);
        // crosshair under the data lines
        var hx = hover !== null && hover < xs.length ? xs[hover] : null;
        if (hx !== null) { ctx.strokeStyle = cssVar('--axis'); ctx.lineWidth = 1; ctx.setLineDash([]); line(ctx, crisp(xOf(hx)), plot.y, crisp(xOf(hx)), plot.y + plot.h); }
        st.series.forEach(function (s) {
          ctx.strokeStyle = s.color; ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
          ctx.setLineDash(s.dashed ? [6, 4] : []);
          ctx.beginPath();
          s.points.forEach(function (p, i) { if (i) ctx.lineTo(xOf(p[0]), yOf(p[1])); else ctx.moveTo(xOf(p[0]), yOf(p[1])); });
          ctx.stroke(); ctx.setLineDash([]);
          var last = s.points[s.points.length - 1];
          ringDot(ctx, xOf(last[0]), yOf(last[1]), 3, s.color);
        });
        if (hx !== null) st.series.forEach(function (s) {
          var p = asOf(s.points, hx);
          if (p) ringDot(ctx, xOf(p[0]), yOf(p[1]), 4, s.color);
        });
        return {
          count: xs.length,
          locate: function (x, y) {
            if (x < plot.x - 12 || x > plot.x + plot.w + 12 || y < 0 || y > ht) return null;
            var t = xmin + (x - plot.x) / plot.w * (xmax - xmin), best = 0, bd = Infinity;
            var lo = 0, hi = xs.length - 1;
            while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (xs[mid] < t) lo = mid; else hi = mid; }
            [lo, hi].forEach(function (i) { var d = Math.abs(xs[i] - t); if (d < bd) { bd = d; best = i; } });
            return best;
          },
          anchor: function (i) { return { x: xOf(xs[i]), y: plot.y + 10 }; }
        };
      },
      tip: function (i) {
        var x = st.xs[i];
        return tipBox(S.ts(x), st.series.map(function (s) {
          var p = asOf(s.points, x);
          return { name: s.label, color: s.color, dashed: s.dashed, value: p ? opts.valueFmt(p[1]) : 'no point yet' };
        }));
      }
    });
  }

  function barPath(ctx, x, y0, y1, bw) { // bar from baseline y0 to value y1, rounded at the data end only
    var top = Math.min(y0, y1), hgt = Math.abs(y1 - y0), r = Math.min(4, bw / 2, hgt);
    ctx.beginPath();
    if (y1 <= y0) { // upward
      ctx.moveTo(x, y0); ctx.lineTo(x, top + r); ctx.quadraticCurveTo(x, top, x + r, top);
      ctx.lineTo(x + bw - r, top); ctx.quadraticCurveTo(x + bw, top, x + bw, top + r); ctx.lineTo(x + bw, y0);
    } else {
      ctx.moveTo(x, y0); ctx.lineTo(x, y1 - r); ctx.quadraticCurveTo(x, y1, x + r, y1);
      ctx.lineTo(x + bw - r, y1); ctx.quadraticCurveTo(x + bw, y1, x + bw, y1 - r); ctx.lineTo(x + bw, y0);
    }
    ctx.closePath();
  }

  /** signed bar chart on a zero baseline. getPoints() -> [[dayInt, value]] */
  function signedBarChart(opts) {
    var st = { pts: [] };
    return createChart({
      height: opts.height, label: opts.label, emptyText: opts.emptyText,
      hasData: function () { st.pts = validPoints(opts.getPoints()); return st.pts.length > 0; },
      draw: function (ctx, w, ht, hover) {
        var pts = st.pts, lo = 0, hi = 0;
        pts.forEach(function (p) { if (p[1] < lo) lo = p[1]; if (p[1] > hi) hi = p[1]; });
        var yT = niceTicks(lo, hi, ht < 220 ? 4 : 5);
        var fr = drawFrame(ctx, w, ht, yT, opts.yTick, { r: 12, t: 12, b: 26 });
        var plot = fr.plot, yOf = fr.yOf, n = pts.length, band = plot.w / n;
        var bw = band >= 4 ? Math.min(24, band - 2) : Math.max(1, band * 0.7);
        var y0 = yOf(0);
        if (hover !== null && hover < n) { ctx.fillStyle = 'rgba(255,255,255,0.07)'; ctx.fillRect(plot.x + hover * band, plot.y, band, plot.h); }
        pts.forEach(function (p, i) {
          if (p[1] === 0) return;
          var x = plot.x + i * band + (band - bw) / 2;
          ctx.fillStyle = cssVar(p[1] > 0 ? '--pos-fill' : '--neg-fill');
          barPath(ctx, x, y0, yOf(p[1]), bw); ctx.fill();
        });
        ctx.strokeStyle = cssVar('--axis'); ctx.lineWidth = 1; ctx.setLineDash([]);
        line(ctx, plot.x, crisp(y0), plot.x + plot.w, crisp(y0));
        // x labels: as many as fit
        ctx.font = CHART_FONT; ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        var every = Math.max(1, Math.ceil(48 / band));
        for (var i = 0; i < n; i += every) {
          var lab = opts.xTick(pts[i][0]);
          var cx = plot.x + (i + 0.5) * band, half = ctx.measureText(lab).width / 2;
          if (cx - half < plot.x - 20 || cx + half > w - 2) continue;
          ctx.fillText(lab, cx, plot.y + plot.h + 7);
        }
        return {
          count: n,
          locate: function (x, y) {
            if (x < plot.x || x > plot.x + plot.w || y < 0 || y > ht) return null;
            return Math.max(0, Math.min(n - 1, Math.floor((x - plot.x) / band)));
          },
          anchor: function (i) { return { x: plot.x + (i + 0.5) * band, y: Math.min(y0, yOf(pts[i][1])) }; }
        };
      },
      tip: function (i) { var p = st.pts[i]; return tipBox(opts.xFull(p[0]), [{ name: opts.valueName, value: opts.valueFmt(p[1]) }]); }
    });
  }

  /** candlestick chart for one trade's bar window. getTrade() -> trade object or null */
  function candleChart(opts) {
    var st = { bars: [], trade: null };
    function barIndexAt(ts) { // index of the bar containing ts, or null when outside the window
      var b = st.bars;
      if (!isNum(ts) || !b.length || ts < b[0][0]) return null;
      var step = b.length > 1 ? b[b.length - 1][0] - b[b.length - 2][0] : 60;
      if (ts >= b[b.length - 1][0] + Math.max(1, step)) return null;
      var idx = 0;
      for (var i = 0; i < b.length; i++) { if (b[i][0] <= ts) idx = i; else break; }
      return idx;
    }
    function decisionPos(ts) { // fractional band position: a decision at a bar's close sits on the bar boundary
      var i = barIndexAt(ts), b = st.bars;
      if (i === null) return null;
      var next = i + 1 < b.length ? b[i + 1][0] : b[i][0] + (b.length > 1 ? b[i][0] - b[i - 1][0] : 60);
      var frac = next > b[i][0] ? (ts - b[i][0]) / (next - b[i][0]) : 0;
      return i + Math.max(0, Math.min(1, frac));
    }
    var chart = createChart({
      height: opts.height, label: opts.label,
      emptyText: opts.emptyText,
      hasData: function () {
        st.trade = opts.getTrade();
        st.bars = st.trade ? (arr(st.trade.bars) || []).filter(function (b) {
          return Array.isArray(b) && b.length >= 5 && isNum(b[0]) && isNum(b[1]) && isNum(b[2]) && isNum(b[3]) && isNum(b[4]);
        }).slice().sort(function (a, b) { return a[0] - b[0]; }) : [];
        return st.bars.length > 0;
      },
      draw: function (ctx, w, ht, hover) {
        var bars = st.bars, t = st.trade, lo = Infinity, hi = -Infinity;
        bars.forEach(function (b) { lo = Math.min(lo, b[3], b[2], b[1], b[4]); hi = Math.max(hi, b[2], b[3], b[1], b[4]); });
        [t.entry, t.stop, t.target, t.exit].forEach(function (v) { if (isNum(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } });
        var padY = (hi - lo) * 0.06 || 1;
        var yT = niceTicks(lo - padY, hi + padY, ht < 240 ? 4 : 6);
        var wide = w >= 560;
        var fr = drawFrame(ctx, w, ht, yT, plainTick, { r: wide ? 104 : 12, t: 18, b: 26 });
        var plot = fr.plot, yOf = fr.yOf, n = bars.length, band = plot.w / n;
        var cx = function (i) { return plot.x + (i + 0.5) * band; };
        // x labels
        ctx.font = CHART_FONT; ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        var every = Math.max(1, Math.ceil(56 / band));
        for (var i = 0; i < n; i += every) {
          if (cx(i) < plot.x + 14 || cx(i) > plot.x + plot.w - 14) continue;
          ctx.fillText(timeLabel(bars[i][0], 60, false), cx(i), plot.y + plot.h + 7);
        }
        drawXAxis(ctx, plot);
        if (hover !== null && hover < n) { ctx.fillStyle = 'rgba(255,255,255,0.07)'; ctx.fillRect(plot.x + hover * band, plot.y, band, plot.h); }
        // decision time
        var dp = decisionPos(t.decision_ts);
        if (dp !== null) {
          var dx = crisp(plot.x + dp * band);
          ctx.save(); ctx.strokeStyle = cssVar('--text-2'); ctx.lineWidth = 1.5; ctx.setLineDash([2, 3]);
          line(ctx, dx, plot.y, dx, plot.y + plot.h); ctx.restore();
          ctx.fillStyle = cssVar('--text-2'); ctx.textBaseline = 'bottom';
          var lab = 'decision', lw = ctx.measureText(lab).width;
          ctx.textAlign = 'left';
          ctx.fillText(lab, Math.max(plot.x, Math.min(plot.x + plot.w - lw, dx - lw / 2)), plot.y - 4);
        }
        // candles: hollow = close at or above open, filled = close below open (direction is not colour-coded)
        var bw = Math.max(1, Math.min(11, Math.floor(band * 0.62)));
        var ink = cssVar('--text-2');
        bars.forEach(function (b, i) {
          var x = Math.round(cx(i) - bw / 2), yo = yOf(b[1]), yc = yOf(b[4]);
          ctx.strokeStyle = ink; ctx.lineWidth = 1; ctx.setLineDash([]);
          line(ctx, crisp(cx(i) - 0.5), yOf(b[2]), crisp(cx(i) - 0.5), yOf(b[3]));
          var top = Math.min(yo, yc), bh = Math.max(1, Math.abs(yc - yo));
          if (b[4] >= b[1] && bw >= 3 && bh >= 2) {
            ctx.fillStyle = cssVar('--surface'); ctx.fillRect(x, top, bw, bh);
            ctx.strokeRect(x + 0.5, top + 0.5, bw - 1, bh - 1);
          } else { ctx.fillStyle = ink; ctx.fillRect(x, top, bw, bh); }
        });
        // stop / target reference lines, each ending in its name and number
        [['Stop', t.stop], ['Target', t.target]].forEach(function (pair) {
          if (!isNum(pair[1])) return;
          var y = crisp(yOf(pair[1])), label = pair[0] + ' ' + S.price(pair[1]);
          if (wide) {
            drawRefLine(ctx, plot, y, null, false);
            ctx.font = CHART_FONT; ctx.fillStyle = cssVar('--text'); ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
            ctx.fillText(label, plot.x + plot.w + 8, y);
          } else drawRefLine(ctx, plot, y, label, true);
        });
        // entry / exit markers
        var ei = barIndexAt(t.entry_ts), xi = barIndexAt(t.exit_ts);
        if (ei !== null && isNum(t.entry)) {
          var ex = cx(ei), ey = yOf(t.entry);
          ctx.beginPath(); ctx.moveTo(ex + 7, ey); ctx.lineTo(ex - 6, ey - 7.5); ctx.lineTo(ex - 6, ey + 7.5); ctx.closePath();
          ctx.fillStyle = cssVar('--surface'); ctx.fill();
          ctx.beginPath(); ctx.moveTo(ex + 4.5, ey); ctx.lineTo(ex - 4.5, ey - 5); ctx.lineTo(ex - 4.5, ey + 5); ctx.closePath();
          ctx.fillStyle = cssVar('--accent'); ctx.fill();
        }
        if (xi !== null && isNum(t.exit)) {
          var qx = cx(xi), qy = yOf(t.exit);
          ctx.beginPath(); ctx.moveTo(qx, qy - 7.5); ctx.lineTo(qx + 7.5, qy); ctx.lineTo(qx, qy + 7.5); ctx.lineTo(qx - 7.5, qy); ctx.closePath();
          ctx.fillStyle = cssVar('--surface'); ctx.fill();
          ctx.beginPath(); ctx.moveTo(qx, qy - 5); ctx.lineTo(qx + 5, qy); ctx.lineTo(qx, qy + 5); ctx.lineTo(qx - 5, qy); ctx.closePath();
          ctx.fillStyle = cssVar('--text'); ctx.fill();
        }
        return {
          count: n,
          locate: function (x, y) {
            if (x < plot.x || x > plot.x + plot.w || y < 0 || y > ht) return null;
            return Math.max(0, Math.min(n - 1, Math.floor((x - plot.x) / band)));
          },
          anchor: function (i) { return { x: cx(i), y: yOf(bars[i][2]) }; }
        };
      },
      tip: function (i) {
        var b = st.bars[i], t = st.trade;
        var rows = [
          { name: 'Open', value: S.price(b[1]) }, { name: 'High', value: S.price(b[2]) },
          { name: 'Low', value: S.price(b[3]) }, { name: 'Close', value: S.price(b[4]) }
        ];
        if (barIndexAt(t.entry_ts) === i && isNum(t.entry)) rows.push({ name: 'Entry fill', value: S.price(t.entry) });
        if (barIndexAt(t.exit_ts) === i && isNum(t.exit)) rows.push({ name: 'Exit fill', value: S.price(t.exit) });
        return tipBox('Bar open ' + orNa(S.ts(b[0])), rows);
      }
    });
    chart.markerStatus = function (trade) { // which markers cannot be drawn for this trade
      st.trade = trade; st.bars = [];
      if (!trade) return [];
      st.bars = (arr(trade.bars) || []).filter(function (b) { return Array.isArray(b) && b.length >= 5 && isNum(b[0]); })
        .slice().sort(function (a, b) { return a[0] - b[0]; });
      var out = [];
      if (!st.bars.length) return out;
      if (barIndexAt(trade.decision_ts) === null) out.push('decision time');
      if (barIndexAt(trade.entry_ts) === null || !isNum(trade.entry)) out.push('entry');
      if (barIndexAt(trade.exit_ts) === null || !isNum(trade.exit)) out.push('exit');
      if (!isNum(trade.stop)) out.push('stop');
      if (!isNum(trade.target)) out.push('target');
      return out;
    };
    return chart;
  }

  /** reliability diagram: predicted vs observed frequency with the diagonal of perfect calibration */
  function reliabilityChart(opts) {
    var st = { pts: [] };
    return createChart({
      height: opts.height, label: opts.label, cls: 'chart-square',
      hasData: function () {
        st.pts = (arr(opts.getBins()) || []).filter(function (b) { return isObj(b) && isNum(b.predicted) && isNum(b.observed); })
          .slice().sort(function (a, b) { return a.predicted - b.predicted; });
        return st.pts.length > 0;
      },
      draw: function (ctx, w, ht, hover) {
        var yT = { lo: 0, hi: 1, step: 0.2, decimals: 1, ticks: [0, 0.2, 0.4, 0.6, 0.8, 1] };
        var fr = drawFrame(ctx, w, ht, yT, plainTick, { r: 14, t: 26, b: 40 });
        var plot = fr.plot, yOf = fr.yOf;
        var xOf = function (v) { return plot.x + v * plot.w; };
        ctx.font = CHART_FONT; ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        yT.ticks.forEach(function (v) {
          ctx.strokeStyle = cssVar('--grid'); ctx.lineWidth = 1; line(ctx, crisp(xOf(v)), plot.y, crisp(xOf(v)), plot.y + plot.h);
          ctx.fillText(S.num(v, 1), xOf(v), plot.y + plot.h + 7);
        });
        ctx.fillText('predicted probability', plot.x + plot.w / 2, plot.y + plot.h + 23);
        ctx.textAlign = 'left'; ctx.fillText('observed win frequency', 2, 4);
        drawXAxis(ctx, plot);
        // diagonal = perfect calibration
        ctx.save(); ctx.strokeStyle = cssVar('--text-2'); ctx.lineWidth = 1.5; ctx.setLineDash([6, 4]);
        line(ctx, xOf(0), yOf(0), xOf(1), yOf(1)); ctx.restore();
        ctx.save(); ctx.translate(xOf(0.80), yOf(0.80)); ctx.rotate(-Math.atan2(plot.h, plot.w));
        ctx.fillStyle = cssVar('--text-2'); ctx.textAlign = 'right'; ctx.textBaseline = 'bottom';
        ctx.fillText('perfect calibration', 0, -4); ctx.restore();
        var clamp = function (v) { return Math.max(0, Math.min(1, v)); };
        var px = function (p) { return xOf(clamp(p.predicted)); }, py = function (p) { return yOf(clamp(p.observed)); };
        ctx.strokeStyle = cssVar('--accent'); ctx.lineWidth = 2; ctx.lineJoin = 'round'; ctx.setLineDash([]);
        ctx.beginPath();
        st.pts.forEach(function (p, i) { if (i) ctx.lineTo(px(p), py(p)); else ctx.moveTo(px(p), py(p)); });
        ctx.stroke();
        st.pts.forEach(function (p, i) { ringDot(ctx, px(p), py(p), i === hover ? 6 : 4.5, cssVar('--accent')); });
        return {
          count: st.pts.length,
          locate: function (x, y) {
            if (x < plot.x - 16 || x > plot.x + plot.w + 16 || y < plot.y - 16 || y > plot.y + plot.h + 16) return null;
            var best = null, bd = Infinity;
            st.pts.forEach(function (p, i) { var d = Math.pow(px(p) - x, 2) + Math.pow(py(p) - y, 2); if (d < bd) { bd = d; best = i; } });
            return best;
          },
          anchor: function (i) { return { x: px(st.pts[i]), y: py(st.pts[i]) }; }
        };
      },
      tip: function (i) {
        var p = st.pts[i];
        return tipBox('Bin ' + orNa(S.text(p.bin)), [
          { name: 'Observed win frequency', value: S.num(p.observed, 3) },
          { name: 'Predicted probability', value: S.num(p.predicted, 3) },
          { name: 'Examples (n)', value: orNa(S.int(p.n)) }
        ]);
      }
    });
  }

  /* ================= 6. tab renderers ================= */

  var SERIES_SLOTS = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6'];
  function splitKey(key) {
    var i = String(key).indexOf('|');
    return i < 0 ? { strategy: String(key), split: null } : { strategy: String(key).slice(0, i), split: String(key).slice(i + 1) };
  }
  /** colour follows the strategy (entity), in a fixed order; splits share the hue and differ by dash */
  var STRATEGY_NAMES = (function () {
    var names = [];
    (arr(DATA.strategies) || []).forEach(function (r) { if (isObj(r) && isStr(r.name)) names.push(r.name); });
    [DATA.equity_curves, DATA.daily_pnl, DATA.exit_reasons].forEach(function (o) {
      Object.keys(obj(o)).forEach(function (k) { names.push(splitKey(k).strategy); });
    });
    return uniqueSorted(names);
  })();
  function strategyColor(name) {
    var i = STRATEGY_NAMES.indexOf(name);
    return cssVar(i >= 0 && i < SERIES_SLOTS.length ? SERIES_SLOTS[i] : '--s-other');
  }
  function splitOrder(a, b) {
    var rank = function (s) { return s === 'research' ? 0 : s === 'holdout' ? 1 : 2; };
    return rank(a) - rank(b) || (String(a) < String(b) ? -1 : String(a) > String(b) ? 1 : 0);
  }

  /** simulated equity under the champion: read from the data, never assumed */
  function championEquity() {
    var acct = obj(DATA.account), champ = obj(DATA.champion), hl = obj(DATA.headline);
    var noTrade = hl.completed === 0 || (isStr(champ.name) && /^no[-_ ]?trades?$/i.test(champ.name.trim()));
    if (noTrade) return { kind: 'none' };
    if (isStr(champ.name) && isStr(hl.split)) {
      var key = champ.name + '|' + hl.split, pts = validPoints(obj(DATA.equity_curves)[key]);
      if (pts.length) {
        var last = pts.slice().sort(function (a, b) { return a[0] - b[0]; })[pts.length - 1];
        return { kind: 'value', value: last[1], source: 'last point of equity curve \u201C' + key + '\u201D' };
      }
    }
    if (isNum(acct.start_equity) && isNum(hl.net)) return { kind: 'value', value: acct.start_equity + hl.net, source: 'start equity + headline net' };
    return { kind: 'na' };
  }

  function renderOverview(root) {
    var acct = obj(DATA.account), champ = obj(DATA.champion), hl = obj(DATA.headline), meta = obj(DATA.data);
    var rc = obj(DATA.research_counts), risk = obj(DATA.risk), news = obj(DATA.news), splits = obj(DATA.splits);
    var eq = championEquity();

    var eqTile;
    if (eq.kind === 'none') eqTile = tile('Simulated equity (champion)', 'no trades', 'champion has no completed trades', true);
    else if (eq.kind === 'value') eqTile = tile('Simulated equity (champion)', F.money(eq.value), eq.source);
    else eqTile = tile('Simulated equity (champion)', na());

    root.appendChild(panel('Account', 'simulated \u2014 no real funds',
      tiles([
        tile('Start equity', F.money(acct.start_equity)),
        eqTile,
        tile('Target equity', F.money(acct.target_equity)),
        tile('Official trades target', F.int(acct.official_trades_target))
      ], true)));

    // champion + headline
    var champPanel = panel('Champion', null,
      h('div', { class: 'detail-head' },
        h('span', { class: 'detail-title' }, F.text(champ.name)),
        h('span', null, h('span', { class: 'k' }, 'Status '), isStr(champ.status) ? badge(champ.status, 'b-hollow') : na())),
      h('div', null, h('div', { class: 'k' }, 'Reason'), h('p', { class: 'prose' }, F.text(champ.reason))));

    var hlNote = h('span', null, F.text(hl.label), ' \u00B7 split: ', F.text(hl.split));
    var headPanel = panel('Headline metrics', null,
      h('p', { class: 'panel-note' }, hlNote),
      tiles([
        tile('Completed trades', F.int(hl.completed)),
        tile('Win rate (wins / trades)', F.rate(hl.win_rate, hl.wins, hl.completed), h('span', null, 'Wilson interval ', F.wilson(hl.wilson))),
        tile('Net P&L', F.pnl(hl.net)),
        tile('Expectancy / trade', F.pnl(hl.expectancy)),
        tile('Profit factor', F.num(hl.profit_factor)),
        tile('Payoff ratio', F.num(hl.payoff)),
        tile('Planned reward : risk', F.num(hl.planned_rr)),
        tile('Max drawdown', F.money(hl.max_dd), 'closed-trade basis'),
        tile('Marked drawdown', F.money(hl.marked_dd), 'marked-to-market basis'),
        tile('Official 120k win rate', F.pct(hl.official_120k_win_rate, 4), 'as reported by the pipeline')
      ]));
    root.appendChild(h('div', { class: 'grid cols-1-2' }, champPanel, headPanel));

    // progress
    var tDone = hl.completed, tGoal = acct.official_trades_target;
    var tFrac = isNum(tDone) && isNum(tGoal) && tGoal > 0 ? tDone / tGoal : null;
    var tradesMeter = meter('Completed trades toward official target', tFrac,
      h('span', null, F.int(tDone), ' / ', F.int(tGoal), ' ', h('span', { class: 'sub' }, '(', N(pctOfTarget(tFrac)), ')')),
      'Count is the headline row\u2019s completed trades.');
    var eFrac = null, eText, eSub;
    if (eq.kind === 'value' && isNum(acct.target_equity)) {
      if (isNum(acct.start_equity) && acct.target_equity > acct.start_equity) {
        eFrac = (eq.value - acct.start_equity) / (acct.target_equity - acct.start_equity);
        eSub = 'Share of the distance from start equity to target; a loss shows as an empty bar.';
      } else if (acct.target_equity > 0) { eFrac = eq.value / acct.target_equity; eSub = 'Share of target equity (start equity unavailable).'; }
      eText = h('span', null, F.money(eq.value), ' of ', F.money(acct.target_equity), ' ', h('span', { class: 'sub' }, '(', N(pctOfTarget(eFrac)), ')'));
    } else if (eq.kind === 'none') {
      eText = h('span', null, 'no trades \u00B7 target ', F.money(acct.target_equity));
      eSub = 'No completed trades under the champion, so no equity progress is claimed.';
    } else eText = na();
    root.appendChild(panel('Progress toward stated targets', 'honest scale \u2014 bars start at zero',
      h('div', { class: 'grid cols-2' }, tradesMeter, meter('Simulated equity toward target', eFrac, eText, eSub))));

    // research counts: historical vs resampled, fenced apart
    root.appendChild(panel('Research counts', null,
      h('div', { class: 'grid cols-2' },
        h('div', { class: 'grid' },
          h('h3', { class: 'sub-title' }, 'Historical \u2014 unique observations'),
          tiles([
            tile('Unique market dates', F.int(rc.unique_market_dates)),
            tile('Unique signals', F.int(rc.unique_signals)),
            tile('Unique trades', F.int(rc.unique_trades)),
            tile('Training examples', F.int(rc.training_examples))
          ])),
        h('div', { class: 'sim-block' }, simLabel(),
          tiles([
            tile('Simulated scenarios', F.int(rc.simulated_scenarios), 're-runs of the same history'),
            tile('Bootstrap paths', F.int(rc.bootstrap_paths), 'resamples of the same trades')
          ])))));

    // data + quality
    var splitRows = Object.keys(splits).sort(splitOrder).map(function (k) { var s = obj(splits[k]); return { split: k, first: s.first, last: s.last, days: s.days }; });
    var flags = arr(meta.quality_flags);
    var dataPanel = panel('Data', null,
      kv([
        ['Symbol', F.text(meta.symbol)], ['Source', F.text(meta.source)],
        ['First day', F.text(meta.first)], ['Last day', F.text(meta.last)],
        ['Trading days', F.int(meta.trading_days)], ['Bars', F.int(meta.bars)],
        ['Synthetic', F.bool(meta.synthetic)]
      ]),
      h('h3', { class: 'sub-title' }, 'Splits'),
      makeTable({
        label: 'Data splits', rows: isObj(DATA.splits) ? splitRows : null,
        columns: [
          { label: 'Split', rowhead: true, cell: function (r) { return F.text(r.split); } },
          { label: 'First', cell: function (r) { return F.text(r.first); } },
          { label: 'Last', cell: function (r) { return F.text(r.last); } },
          { label: 'Days', num: true, cell: function (r) { return F.int(r.days); } }
        ]
      }).el);
    var flagsNode = !flags ? h('p', null, na())
      : !flags.length ? h('p', { class: 'sub' }, 'no flags listed')
        : h('ul', { class: 'flags' }, flags.map(function (f) { return h('li', { class: 'flag' }, F.generic(f)); }));
    var sidePanel = h('div', { class: 'grid' },
      panel('Data quality flags', flags ? S.int(flags.length) + ' listed' : null, flagsNode),
      panel('Risk status', null, kv([
        ['Status', isStr(risk.status) ? badge(risk.status, 'b-hollow') : na()],
        ['Risk events', F.int(risk.events)]
      ]), h('p', { class: 'sub' }, 'Full risk configuration is on the Risk & System tab.')),
      panel('News status', null, kv([
        ['Feed available', F.bool(news.available)],
        ['Note', F.text(news.note)]
      ])));
    root.appendChild(h('div', { class: 'grid cols-2' }, dataPanel, sidePanel));
  }

  /* ---------- strategies ---------- */

  var STRAT_COLS = [
    { key: 'completed', label: 'Trades', cell: function (r) { return F.int(r.completed); } },
    { key: 'win_rate', label: 'Win rate (wins / trades)', cell: function (r) { return F.rate(r.win_rate, r.wins, r.completed); } },
    { key: 'wilson', label: 'Wilson interval', cell: function (r) { return F.wilson(r.wilson); }, sort: function (r) { var w = arr(r.wilson); return w ? w[0] : null; } },
    { key: 'net', label: 'Net P&L', cell: function (r) { return F.pnl(r.net); } },
    { key: 'expectancy', label: 'Expectancy', cell: function (r) { return F.pnl(r.expectancy); } },
    { key: 'profit_factor', label: 'Profit factor', cell: function (r) { return F.num(r.profit_factor); } },
    { key: 'payoff', label: 'Payoff', cell: function (r) { return F.num(r.payoff); } },
    { key: 'planned_rr', label: 'Plan R:R', cell: function (r) { return F.num(r.planned_rr); } },
    { key: 'mean_r', label: 'Mean R', cell: function (r) { return F.r(r.mean_r); } },
    { key: 'max_dd', label: 'Max DD', cell: function (r) { return F.money(r.max_dd); } },
    { key: 'marked_dd', label: 'Marked DD', cell: function (r) { return F.money(r.marked_dd); } },
    { key: 'excl_best3', label: 'Net excl. best 3', cell: function (r) { return F.pnl(r.excl_best3); } },
    { key: 'target_hit_rate', label: 'Target hit rate', cell: function (r) { return F.pct(r.target_hit_rate, 1); } },
    { key: 'signals', label: 'Signals', cell: function (r) { return F.int(r.signals); } },
    { key: 'rejected', label: 'Rejected', cell: function (r) { return F.int(r.rejected); } }
  ];

  /** one group per strategy; its split rows sit directly under each other so every metric compares column-wise */
  function strategiesTable() {
    var rows = arr(DATA.strategies);
    var list = (rows || []).filter(isObj);
    var splitsPresent = uniqueSorted(list.map(function (r) { return isStr(r.split) ? r.split : '(no split)'; })).sort(splitOrder);
    var sortSplit = splitsPresent[0] || null, sortIdx = -2, dir = 1; // -2 none, -1 name
    var cols = [{ label: 'Strategy', rowhead: true, sort: true }, { label: 'Split', sort: false }].concat(STRAT_COLS.map(function (c) {
      return { label: c.label, num: true, sort: true };
    }));
    var table = h('table');
    var ths = cols.map(function (col, i) {
      return headerCell(col, true, function () {
        var idx = i === 0 ? -1 : i - 2;
        if (sortIdx === idx) dir = -dir; else { sortIdx = idx; dir = idx === -1 ? 1 : -1; }
        markSort(ths, i, dir); renderBody();
      });
    });
    table.appendChild(h('thead', null, h('tr', null, ths)));
    function groups() {
      var order = [], by = {};
      list.forEach(function (r) {
        var name = isStr(r.name) ? r.name : '(unnamed)';
        if (!by[name]) { by[name] = []; order.push(name); }
        by[name].push(r);
      });
      var gs = order.map(function (name) {
        return { name: name, rows: by[name].slice().sort(function (a, b) { return splitOrder(a.split, b.split); }) };
      });
      if (sortIdx === -1) return stableSort(gs, function (g) { return g.name; }, dir);
      if (sortIdx >= 0) {
        var col = STRAT_COLS[sortIdx];
        return stableSort(gs, function (g) {
          var row = g.rows.filter(function (r) { return (isStr(r.split) ? r.split : '(no split)') === sortSplit; })[0];
          if (!row) return null;
          return col.sort ? col.sort(row) : row[col.key];
        }, dir);
      }
      return gs;
    }
    function renderBody() {
      Array.prototype.slice.call(table.tBodies).forEach(function (tb) { table.removeChild(tb); });
      var gs = groups();
      if (!gs.length) { table.appendChild(h('tbody', null, emptyRow(cols.length, rows !== null))); return; }
      gs.forEach(function (g) {
        var tb = h('tbody', { class: 'group' });
        g.rows.forEach(function (r, i) {
          var tr = h('tr');
          if (i === 0) tr.appendChild(h('th', { class: 'rowhead', scope: 'rowgroup', rowspan: g.rows.length },
            h('span', { class: 'legend-item' }, h('span', { class: 'swatch', style: 'background:' + strategyColor(g.name) }), g.name)));
          tr.appendChild(h('td', null, isStr(r.split) ? badge(r.split, r.split === 'holdout' ? 'b-solid' : 'b-hollow') : na()));
          STRAT_COLS.forEach(function (c) { tr.appendChild(h('td', { class: 'num' }, c.cell(r))); });
          tb.appendChild(tr);
        });
        table.appendChild(tb);
      });
    }
    renderBody();
    var sortSel = select(splitsPresent.map(function (s) { return [s, s]; }), sortSplit, function (v) { sortSplit = v; renderBody(); });
    return h('div', { class: 'grid' },
      splitsPresent.length > 1 ? h('div', { class: 'controls' }, field('Column sort uses split', sortSel)) : null,
      h('div', { class: 'table-wrap', role: 'region', 'aria-label': 'Strategy results by split', tabindex: '0' }, table));
  }

  function scenarioMatrix() {
    var rows = arr(DATA.scenario_matrix);
    if (!rows) return h('p', null, na());
    var list = rows.filter(isObj);
    if (!list.length) return h('p', { class: 'sub' }, 'no scenarios in data');
    var maxAbs = 0;
    list.forEach(function (r) { if (isNum(r.net)) maxAbs = Math.max(maxAbs, Math.abs(r.net)); });
    var keys = [], by = {};
    list.forEach(function (r) {
      var k = orNa(S.text(r.strategy)) + '|' + orNa(S.text(r.split));
      if (!by[k]) { by[k] = []; keys.push(k); }
      by[k].push(r);
    });
    keys.sort(function (a, b) {
      var x = splitKey(a), y = splitKey(b);
      return x.strategy < y.strategy ? -1 : x.strategy > y.strategy ? 1 : splitOrder(x.split, y.split);
    });
    var grid = h('div', { class: 'heat-grid' });
    keys.forEach(function (k) {
      var g = by[k], sk = splitKey(k);
      var costs = uniqueSorted(g.filter(function (r) { return isNum(r.cost); }).map(function (r) { return r.cost; }));
      var delays = uniqueSorted(g.filter(function (r) { return isNum(r.delay); }).map(function (r) { return r.delay; }));
      var table = h('table');
      table.appendChild(h('thead', null, h('tr', null,
        h('th', { class: 'rowhead', scope: 'col' }, 'Cost \\ delay'),
        delays.map(function (d) { return h('th', { class: 'num', scope: 'col' }, S.generic(d) + '-bar delay'); }))));
      var tb = h('tbody');
      costs.forEach(function (c) {
        var tr = h('tr', null, h('th', { class: 'rowhead', scope: 'row' }, S.money(c) + ' cost'));
        delays.forEach(function (d) {
          var cell = g.filter(function (r) { return r.cost === c && r.delay === d; })[0];
          var td = h('td', { class: 'cell' });
          if (!cell) td.appendChild(na());
          else {
            if (isNum(cell.net) && maxAbs > 0 && cell.net !== 0) {
              var a = 0.05 + 0.27 * Math.abs(cell.net) / maxAbs;
              td.style.background = (cell.net > 0 ? 'rgba(10,172,35,' : 'rgba(229,72,77,') + a.toFixed(3) + ')';
            }
            td.appendChild(h('span', { class: 'cell-net' }, F.pnl(cell.net)));
            td.appendChild(h('span', { class: 'cell-sub' }, 'win ', F.rateN(cell.win_rate, cell.completed)));
          }
          tr.appendChild(td);
        });
        tb.appendChild(tr);
      });
      if (!costs.length || !delays.length) tb.appendChild(emptyRow(1 + delays.length, false));
      table.appendChild(tb);
      grid.appendChild(h('div', { class: 'heat' },
        h('div', { class: 'legend-item' }, h('span', { class: 'swatch', style: 'background:' + strategyColor(sk.strategy) }),
          h('strong', null, sk.strategy), h('span', { class: 'sub' }, '\u00B7 ' + orNa(sk.split))),
        h('div', { class: 'table-wrap', role: 'region', 'aria-label': 'Scenario matrix ' + k, tabindex: '0' }, table)));
    });
    return h('div', { class: 'grid' }, grid,
      h('p', { class: 'sub' }, 'Each cell: net P&L (sign shown as + / \u2212), then win rate with its trade count. ' +
        'Cell tint follows the sign of net and deepens with its size relative to the largest |net| in the matrix.'));
  }

  var REASON_ORDER = ['target', 'stop', 'session_flat', 'time'];
  function exitReasons() {
    var src = DATA.exit_reasons;
    if (!isObj(src)) return h('p', null, na());
    var keys = Object.keys(src).filter(function (k) { return isObj(src[k]); });
    if (!keys.length) return h('p', { class: 'sub' }, 'no exit-reason counts in data');
    keys.sort(function (a, b) { var x = splitKey(a), y = splitKey(b); return x.strategy < y.strategy ? -1 : x.strategy > y.strategy ? 1 : splitOrder(x.split, y.split); });
    var extra = [];
    keys.forEach(function (k) { Object.keys(src[k]).forEach(function (r) { if (REASON_ORDER.indexOf(r) < 0) extra.push(r); }); });
    var present = {};
    keys.forEach(function (k) { Object.keys(src[k]).forEach(function (r) { present[r] = true; }); });
    var reasons = REASON_ORDER.concat(uniqueSorted(extra)).filter(function (r) { return present[r]; });
    // colour follows the reason: known reasons keep their slot whether or not the others are present
    var slotOf = function (r) { var i = REASON_ORDER.concat(uniqueSorted(extra)).indexOf(r); return cssVar(i < SERIES_SLOTS.length ? SERIES_SLOTS[i] : '--s-other'); };
    var rows = keys.map(function (k) {
      var counts = src[k], total = 0, ok = true;
      reasons.forEach(function (r) { var c = counts[r]; if (isNum(c) && c >= 0) total += c; else if (c !== undefined) ok = false; });
      return { key: k, counts: counts, total: ok ? total : null, sk: splitKey(k) };
    });
    var cols = [
      { label: 'Series', rowhead: true, sort: function (r) { return r.key; }, cell: function (r) { return h('span', null, r.sk.strategy, ' ', h('span', { class: 'sub' }, '\u00B7 ' + orNa(r.sk.split))); } },
      {
        label: 'Share of exits', cell: function (r) {
          if (!isNum(r.total) || r.total <= 0) return na();
          var bar = h('div', { class: 'seg', role: 'img', 'aria-label': 'Exit reasons for ' + r.key });
          reasons.forEach(function (name) {
            var c = r.counts[name];
            if (!isNum(c) || c <= 0) return;
            var part = h('div', { class: 'seg-part', style: 'flex:' + c + ' 1 0;background:' + slotOf(name) });
            var tipFor = function (ev) {
              var b = part.getBoundingClientRect();
              showTip(tipBox(r.key, [{ name: name, value: S.int(c) + ' of ' + S.int(r.total) + ' (' + S.pct(c / r.total, 1) + ')' }]),
                ev && ev.clientX !== undefined ? ev.clientX : b.left, ev && ev.clientY !== undefined ? ev.clientY : b.bottom);
            };
            part.addEventListener('pointermove', tipFor);
            part.addEventListener('pointerleave', hideTip);
            bar.appendChild(part);
          });
          return bar;
        }
      }
    ].concat(reasons.map(function (name) {
      return {
        label: name, num: true, sort: function (r) { return r.counts[name]; },
        cell: function (r) {
          var c = r.counts[name];
          if (c === undefined) return h('span', { class: 'sub' }, '\u2014');
          if (!isNum(c)) return na();
          return h('span', null, S.int(c), isNum(r.total) && r.total > 0 ? h('span', { class: 'sub' }, ' (' + S.pct(c / r.total, 0) + ')') : null);
        }
      };
    })).concat([{ label: 'Total exits', num: true, sort: function (r) { return r.total; }, cell: function (r) { return F.int(r.total); } }]);
    var legend = h('div', { class: 'legend', 'aria-label': 'Exit reason colours' }, reasons.map(function (name) {
      return h('span', { class: 'legend-item' }, h('span', { class: 'swatch', style: 'background:' + slotOf(name) }), name);
    }));
    return h('div', { class: 'grid' }, legend,
      makeTable({ label: 'Exit reasons by series', rows: rows, columns: cols, sortable: true }).el,
      h('p', { class: 'sub' }, 'Counts are from the data; percentages are each count \u00F7 that row\u2019s total. \u201C\u2014\u201D means the reason is not listed for that series.'));
  }

  function curvesSection() {
    var curves = obj(DATA.equity_curves), daily = obj(DATA.daily_pnl), acct = obj(DATA.account);
    var ckeys = Object.keys(curves).sort(), dkeys = Object.keys(daily).sort();
    var visible = {};
    ckeys.forEach(function (k, i) { visible[k] = ckeys.length <= 6 || i < 4; });
    var champKey = isStr(obj(DATA.champion).name) && isStr(obj(DATA.headline).split) ? DATA.champion.name + '|' + DATA.headline.split : null;
    var dailyKey = champKey && daily[champKey] ? champKey : (dkeys[0] || null);
    function seriesFor(k) { var sk = splitKey(k); return { label: k, color: strategyColor(sk.strategy), dashed: sk.split !== null && sk.split !== 'research', points: curves[k] }; }

    var eqChart = lineChart({
      height: 300, label: 'Equity curves for the selected series, in dollars over time (UTC)',
      emptyText: ckeys.length ? 'no series selected' : 'no equity curves in data \u2014 ' + UNAVAILABLE,
      getSeries: function () { return ckeys.filter(function (k) { return visible[k]; }).map(seriesFor); },
      refLine: function () { return isNum(acct.start_equity) ? { value: acct.start_equity, label: 'Start equity ' + S.money(acct.start_equity) } : null; },
      yTick: moneyTick(false), valueFmt: function (v) { return S.money(v); }
    });
    var dayChart = signedBarChart({
      height: 240, label: 'Daily P&L bars for the selected series',
      emptyText: dkeys.length ? 'no daily P&L for this series' : 'no daily P&L in data \u2014 ' + UNAVAILABLE,
      getPoints: function () { return dailyKey ? daily[dailyKey] : []; },
      yTick: moneyTick(true), valueName: 'Daily P&L', valueFmt: function (v) { return S.pnl(v); },
      xTick: function (d) { var s = S.day(d) || String(d); return s.length === 10 ? s.slice(5) : s; },
      xFull: function (d) { return 'Trading day ' + orNa(S.day(d)); }
    });

    var chips = h('div', { class: 'chips', role: 'group', 'aria-label': 'Equity curve series' }, ckeys.map(function (k) {
      var s = seriesFor(k);
      var btn = h('button', { class: 'chip', type: 'button', 'aria-pressed': String(!!visible[k]) },
        h('span', { class: 'linekey' + (s.dashed ? ' dashed' : ''), style: 'color:' + s.color }), k);
      btn.addEventListener('click', function () { visible[k] = !visible[k]; btn.setAttribute('aria-pressed', String(visible[k])); eqChart.redraw(); });
      return btn;
    }));
    var daySel = select(dkeys.map(function (k) { return [k, k]; }), dailyKey, function (v) { dailyKey = v; dayChart.redraw(); dayTitle.textContent = v; });
    var dayTitle = h('span', null, dailyKey || '');

    function summaryRows(src, keys) {
      return keys.map(function (k) {
        var pts = validPoints(src[k]).slice().sort(function (a, b) { return a[0] - b[0]; });
        var lo = null, hi = null;
        pts.forEach(function (p) { if (lo === null || p[1] < lo[1]) lo = p; if (hi === null || p[1] > hi[1]) hi = p; });
        return { key: k, n: pts.length, first: pts[0] || null, last: pts[pts.length - 1] || null, lo: lo, hi: hi };
      });
    }
    function pointCell(fmtX, fmtY) {
      return function (p) { return p ? h('span', null, fmtY(p[1]), h('span', { class: 'sub' }, ' \u00B7 ' + orNa(fmtX(p[0])))) : na(); };
    }
    var eqPt = pointCell(S.ts, F.money), dayPt = pointCell(S.day, F.pnl);
    var eqTable = makeTable({
      label: 'Equity curve summary', rows: isObj(DATA.equity_curves) ? summaryRows(curves, ckeys) : null, sortable: true,
      columns: [
        { label: 'Series', rowhead: true, sort: function (r) { return r.key; }, cell: function (r) { return r.key; } },
        { label: 'Points', num: true, sort: function (r) { return r.n; }, cell: function (r) { return F.int(r.n); } },
        { label: 'First point', num: true, sort: function (r) { return r.first && r.first[1]; }, cell: function (r) { return eqPt(r.first); } },
        { label: 'Last point', num: true, sort: function (r) { return r.last && r.last[1]; }, cell: function (r) { return eqPt(r.last); } },
        { label: 'Lowest point', num: true, sort: function (r) { return r.lo && r.lo[1]; }, cell: function (r) { return eqPt(r.lo); } },
        { label: 'Highest point', num: true, sort: function (r) { return r.hi && r.hi[1]; }, cell: function (r) { return eqPt(r.hi); } }
      ]
    });
    var dayTable = makeTable({
      label: 'Daily P&L summary', rows: isObj(DATA.daily_pnl) ? summaryRows(daily, dkeys) : null, sortable: true,
      columns: [
        { label: 'Series', rowhead: true, sort: function (r) { return r.key; }, cell: function (r) { return r.key; } },
        { label: 'Days', num: true, sort: function (r) { return r.n; }, cell: function (r) { return F.int(r.n); } },
        { label: 'First day', num: true, sort: function (r) { return r.first && r.first[0]; }, cell: function (r) { return dayPt(r.first); } },
        { label: 'Last day', num: true, sort: function (r) { return r.last && r.last[0]; }, cell: function (r) { return dayPt(r.last); } },
        { label: 'Worst day', num: true, sort: function (r) { return r.lo && r.lo[1]; }, cell: function (r) { return dayPt(r.lo); } },
        { label: 'Best day', num: true, sort: function (r) { return r.hi && r.hi[1]; }, cell: function (r) { return dayPt(r.hi); } }
      ]
    });

    var controls = h('div', { class: 'controls' },
      h('div', { class: 'field' }, h('span', null, 'Equity curve series (toggle)'), ckeys.length ? chips : h('span', null, na())),
      dkeys.length ? field('Daily P&L series', daySel) : null);
    return panel('Equity curves and daily P&L', 'simulated fills \u00B7 times in UTC',
      controls,
      h('div', { class: 'grid cols-2' },
        h('div', { class: 'grid' },
          h('h3', { class: 'sub-title' }, 'Equity curves'), eqChart.el,
          h('p', { class: 'chart-cap' }, 'Colour = strategy; solid line = research split, dashed = any other split. Hover or focus the chart and use \u2190 \u2192 to read values.'),
          h('details', { class: 'data-view' }, h('summary', null, 'Table view: curve summary'), eqTable.el)),
        h('div', { class: 'grid' },
          h('h3', { class: 'sub-title' }, 'Daily P&L \u00B7 ', dayTitle), dayChart.el,
          h('p', { class: 'chart-cap' }, 'Bars rise for gains (+) and fall for losses (\u2212) from a zero baseline.'),
          h('details', { class: 'data-view' }, h('summary', null, 'Table view: daily P&L summary'), dayTable.el))));
  }

  function renderStrategies(root) {
    root.appendChild(panel('Strategies \u2014 research vs holdout', 'standard profile \u00B7 one row per strategy \u00D7 split', strategiesTable()));
    root.appendChild(panel('Scenario matrix', 'cost per round trip \u00D7 entry delay', scenarioMatrix()));
    root.appendChild(panel('Exit reasons', null, exitReasons()));
    root.appendChild(curvesSection());
  }

  /* ---------- decision & learning ---------- */

  function renderLearning(root) {
    var learning = obj(DATA.learning), ml = obj(DATA.ml), gate = obj(ml.gate);
    root.appendChild(panel('Hypotheses', null, makeTable({
      label: 'Hypotheses', rows: DATA.hypotheses, sortable: true,
      columns: [
        { label: 'ID', rowhead: true, sort: function (r) { return r.id; }, cell: function (r) { return F.text(r.id); } },
        { label: 'Statement', wrap: true, cell: function (r) { return F.text(r.statement); } },
        { label: 'Result', sort: function (r) { return r.result; }, cell: function (r) { return resultBadge(r.result); } },
        { label: 'Evidence', wrap: true, cell: function (r) { return F.text(r.evidence); } }
      ]
    }).el));

    root.appendChild(h('div', { class: 'grid cols-2' },
      panel('What was learned', 'plain-English notes from the pipeline', bullets(learning.notes)),
      panel('Mistake categories', null, makeTable({
        label: 'Mistake categories', rows: learning.mistakes, sortable: true,
        columns: [
          { label: 'Category', rowhead: true, sort: function (r) { return r.category; }, cell: function (r) { return F.text(r.category); } },
          { label: 'Trades', num: true, sort: function (r) { return r.count; }, cell: function (r) { return F.int(r.count); } },
          { label: 'Net P&L', num: true, sort: function (r) { return r.net; }, cell: function (r) { return F.pnl(r.net); } }
        ]
      }).el)));

    var relChart = reliabilityChart({ height: 320, label: 'Reliability diagram: predicted probability against observed win frequency per bin', getBins: function () { return ml.reliability; } });
    var relTable = makeTable({
      label: 'Reliability bins', rows: ml.reliability, sortable: true,
      columns: [
        { label: 'Bin', rowhead: true, sort: function (r) { return r.predicted; }, cell: function (r) { return F.text(r.bin); } },
        { label: 'n', num: true, sort: function (r) { return r.n; }, cell: function (r) { return F.int(r.n); } },
        { label: 'Predicted', num: true, sort: function (r) { return r.predicted; }, cell: function (r) { return F.num(r.predicted, 3); } },
        { label: 'Observed', num: true, sort: function (r) { return r.observed; }, cell: function (r) { return F.num(r.observed, 3); } }
      ]
    });
    root.appendChild(panel('Machine-learning filter', 'evaluated on simulated trades',
      tiles([
        tile('Verdict', F.text(ml.verdict), null, true),
        tile('Examples (n)', F.int(ml.n)),
        tile('AUC', F.num(ml.auc, 3), h('span', null, 'interval ', F.range(ml.auc_ci, function (v) { return S.num(v, 3); }))),
        tile('Brier score', F.num(ml.brier, 3)),
        tile('Brier skill', N(S.signed(ml.brier_skill, 3)), 'above 0 = better than base rate')
      ], true),
      h('div', { class: 'grid cols-2' },
        h('div', { class: 'grid' },
          h('h3', { class: 'sub-title' }, 'Reliability diagram'), relChart.el,
          h('p', { class: 'chart-cap' }, 'Points on the dashed diagonal would be perfectly calibrated. Bin sizes are in the table.')),
        h('div', { class: 'grid' },
          h('h3', { class: 'sub-title' }, 'Reliability bins'), relTable.el,
          h('h3', { class: 'sub-title' }, 'Gate comparison'),
          tiles([
            tile('Ungated total R', F.r(gate.ungated_total_r)),
            tile('Gated total R', F.r(gate.gated_total_r)),
            tile('Difference interval', F.range(gate.diff_ci, function (v) { return S.signed(v, 2, 'R'); }), 'gated \u2212 ungated, as reported')
          ], true),
          h('div', null, h('div', { class: 'k' }, 'Gate verdict'), h('p', { class: 'prose' }, F.text(gate.verdict)))))));

    root.appendChild(panel('Session statistics', null, makeTable({
      label: 'Session statistics', rows: DATA.session_stats, sortable: true,
      columns: [
        { label: 'Session', rowhead: true, sort: function (r) { return r.session; }, cell: function (r) { return F.text(r.session); } },
        { label: 'Bars', num: true, sort: function (r) { return r.bars; }, cell: function (r) { return F.int(r.bars); } },
        { label: 'Mean range (ticks)', num: true, sort: function (r) { return r.mean_range_ticks; }, cell: function (r) { return F.num(r.mean_range_ticks, 2); } },
        { label: 'Mean volume', num: true, sort: function (r) { return r.mean_volume; }, cell: function (r) { return F.int(r.mean_volume); } }
      ]
    }).el));
  }

  /* ---------- trade journal ---------- */

  function renderJournal(root) {
    var all = arr(DATA.trades);
    var trades = (all || []).filter(isObj);
    var filt = { strategy: '', split: '', side: '', reason: '', outcome: '', ambiguous: false, q: '' };
    var current = null;

    var detail = h('div', { class: 'grid' });
    var chart = candleChart({
      height: 320, label: 'Candlestick chart of the bars around the selected trade, with entry, exit, stop, target and decision time',
      emptyText: 'no bars for this trade \u2014 ' + UNAVAILABLE,
      getTrade: function () { return current; }
    });
    var detailPanel = panel('Selected trade', 'before / after bar window', detail);
    detailPanel.id = 'trade-detail';

    function fact(label, node) { return h('div', { class: 'fact' }, h('span', { class: 'k' }, label), h('span', null, node)); }
    function showDetail(t, byUser) {
      current = t;
      clear(detail);
      if (!t) {
        detail.appendChild(h('p', { class: 'sub' }, trades.length ? 'Select a trade row to see its bars, markers and lesson.' : 'No trades to show.'));
        hideTip();
        return;
      }
      var missing = chart.markerStatus(t);
      detail.appendChild(h('div', { class: 'detail-head' },
        h('span', { class: 'detail-title' }, 'Trade #', F.generic(t.id)),
        h('span', null, F.text(t.strategy), ' \u00B7 ', F.text(t.split)),
        badge(S.side(t.side) || UNAVAILABLE, 'b-hollow'),
        h('span', null, 'Net ', F.pnl(t.net), ' \u00B7 ', F.r(t.r))));
      detail.appendChild(chart.el);
      detail.appendChild(h('div', { class: 'legend' },
        h('span', { class: 'legend-item' }, h('span', { style: 'color:' + cssVar('--accent'), 'aria-hidden': 'true' }, '\u25B6'), 'entry'),
        h('span', { class: 'legend-item' }, h('span', { 'aria-hidden': 'true' }, '\u25C6'), 'exit'),
        h('span', { class: 'legend-item' }, h('span', { class: 'linekey dashed' }), 'stop / target'),
        h('span', { class: 'legend-item' }, h('span', { 'aria-hidden': 'true' }, '\u250A'), 'decision time'),
        h('span', { class: 'legend-item' }, 'hollow candle = close \u2265 open \u00B7 filled = close < open')));
      if (missing.length) detail.appendChild(h('p', { class: 'chart-cap' }, 'Not drawn (missing or outside the bar window): ' + missing.join(', ') + '.'));
      detail.appendChild(h('div', { class: 'facts' },
        fact('Decision time', F.ts(t.decision_ts)), fact('Entry time', F.ts(t.entry_ts)), fact('Exit time', F.ts(t.exit_ts)),
        fact('Entry', F.price(t.entry)), fact('Stop', F.price(t.stop)), fact('Target', F.price(t.target)),
        fact('Exit', F.price(t.exit)), fact('Exit reason', F.text(t.exit_reason)), fact('Quantity', F.int(t.qty)),
        fact('Net P&L', F.pnl(t.net)), fact('R multiple', F.r(t.r)), fact('Planned R:R', F.num(t.planned_rr)),
        fact('Max favourable', F.rAbs(t.mfe_r)), fact('Max adverse', F.rAbs(t.mae_r)),
        fact('Same-bar ambiguous', F.bool(t.ambiguous)), fact('Avoidable', F.bool(t.avoidable)),
        fact('Category', F.text(t.category))));
      detail.appendChild(h('div', { class: 'lesson' }, h('div', { class: 'k' }, 'Lesson'), h('p', { class: 'prose' }, F.text(t.lesson))));
      chart.redraw();
      if (byUser) {
        var r = detailPanel.getBoundingClientRect();
        if (r.top > window.innerHeight - 120 || r.bottom < 80) detailPanel.scrollIntoView({ block: 'start', behavior: 'auto' });
      }
    }

    var keyOf = function (t) { return trades.indexOf(t); };
    var table = makeTable({
      label: 'Trade journal', rows: all === null ? null : trades, sortable: true, tall: true,
      selectable: { key: keyOf, onSelect: showDetail },
      columns: [
        { label: '#', rowhead: true, num: true, sort: function (t) { return t.id; }, cell: function (t) { return F.generic(t.id); } },
        { label: 'Strategy', sort: function (t) { return t.strategy; }, cell: function (t) { return F.text(t.strategy); } },
        { label: 'Split', sort: function (t) { return t.split; }, cell: function (t) { return F.text(t.split); } },
        { label: 'Side', sort: function (t) { return t.side; }, cell: function (t) { return N(S.side(t.side)); } },
        { label: 'Net P&L', num: true, sort: function (t) { return t.net; }, cell: function (t) { return F.pnl(t.net); } },
        { label: 'R', num: true, sort: function (t) { return t.r; }, cell: function (t) { return F.r(t.r); } },
        { label: 'Entry time (UTC)', sort: function (t) { return t.entry_ts; }, cell: function (t) { var s = S.ts(t.entry_ts); return N(s ? s.replace(' UTC', '') : null, 'nowrap'); } },
        { label: 'Entry', num: true, sort: function (t) { return t.entry; }, cell: function (t) { return F.price(t.entry); } },
        { label: 'Exit', num: true, sort: function (t) { return t.exit; }, cell: function (t) { return F.price(t.exit); } },
        { label: 'Exit reason', sort: function (t) { return t.exit_reason; }, cell: function (t) { return F.text(t.exit_reason); } },
        { label: 'MFE', num: true, sort: function (t) { return t.mfe_r; }, cell: function (t) { return F.rAbs(t.mfe_r); } },
        { label: 'MAE', num: true, sort: function (t) { return t.mae_r; }, cell: function (t) { return F.rAbs(t.mae_r); } },
        { label: 'Stop', num: true, sort: function (t) { return t.stop; }, cell: function (t) { return F.price(t.stop); } },
        { label: 'Target', num: true, sort: function (t) { return t.target; }, cell: function (t) { return F.price(t.target); } },
        { label: 'Plan R:R', num: true, sort: function (t) { return t.planned_rr; }, cell: function (t) { return F.num(t.planned_rr); } },
        { label: 'Qty', num: true, sort: function (t) { return t.qty; }, cell: function (t) { return F.int(t.qty); } },
        { label: 'Ambiguous', sort: function (t) { return t.ambiguous === true ? 1 : t.ambiguous === false ? 0 : null; }, cell: function (t) { return F.bool(t.ambiguous); } },
        { label: 'Avoidable', sort: function (t) { return t.avoidable === true ? 1 : t.avoidable === false ? 0 : null; }, cell: function (t) { return F.bool(t.avoidable); } },
        { label: 'Category', sort: function (t) { return t.category; }, cell: function (t) { return F.text(t.category); } }
      ]
    });

    var countNote = h('p', { class: 'count-note', 'aria-live': 'polite' });
    function matches(t) {
      if (filt.strategy && t.strategy !== filt.strategy) return false;
      if (filt.split && t.split !== filt.split) return false;
      if (filt.side && String(t.side) !== filt.side) return false;
      if (filt.reason && t.exit_reason !== filt.reason) return false;
      if (filt.outcome) {
        if (!isNum(t.net)) return false;
        if (filt.outcome === 'win' && !(t.net > 0)) return false;
        if (filt.outcome === 'loss' && !(t.net < 0)) return false;
        if (filt.outcome === 'flat' && t.net !== 0) return false;
      }
      if (filt.ambiguous && t.ambiguous !== true) return false;
      if (filt.q) {
        var hay = [t.id, t.strategy, t.split, t.exit_reason, t.category, t.lesson].map(function (v) { return v === null || v === undefined ? '' : String(v); }).join(' ').toLowerCase();
        if (hay.indexOf(filt.q) < 0) return false;
      }
      return true;
    }
    function apply() {
      var list = trades.filter(matches);
      table.setRows(all === null ? null : list);
      clear(countNote);
      if (all === null) countNote.appendChild(h('span', null, 'Trade journal: ', na()));
      else countNote.appendChild(document.createTextNode('Showing ' + S.int(list.length) + ' of ' + S.int(trades.length) +
        ' trades in the journal sample. The journal is a capped sample, not the full trade list.'));
      if (current && list.indexOf(current) < 0) table.select(list[0] || null);
      else if (current) table.select(current);
      else table.select(list[0] || null);
    }
    function opts(values, labelFn) {
      return [['', 'All']].concat(uniqueSorted(values.filter(function (v) { return v !== null && v !== undefined && v !== ''; }))
        .map(function (v) { return [String(v), labelFn ? labelFn(v) : String(v)]; }));
    }
    var search = h('input', { type: 'search', placeholder: 'category, lesson, id\u2026', 'aria-label': 'Search trades' });
    search.addEventListener('input', function () { filt.q = search.value.trim().toLowerCase(); apply(); });
    var amb = h('input', { type: 'checkbox' });
    amb.addEventListener('change', function () { filt.ambiguous = amb.checked; apply(); });
    var controls = h('div', { class: 'controls' },
      field('Strategy', select(opts(trades.map(function (t) { return t.strategy; })), '', function (v) { filt.strategy = v; apply(); })),
      field('Split', select(opts(trades.map(function (t) { return t.split; })), '', function (v) { filt.split = v; apply(); })),
      field('Side', select(opts(trades.map(function (t) { return t.side; }), function (v) { return S.side(v) || String(v); }), '', function (v) { filt.side = v; apply(); })),
      field('Exit reason', select(opts(trades.map(function (t) { return t.exit_reason; })), '', function (v) { filt.reason = v; apply(); })),
      field('Outcome', select([['', 'All'], ['win', '+ net gain'], ['loss', '\u2212 net loss'], ['flat', 'zero net']], '', function (v) { filt.outcome = v; apply(); })),
      field('Search', search),
      h('label', { class: 'check' }, amb, 'same-bar ambiguous only'));

    var listPanel = panel('Trade journal', 'simulated trades \u00B7 click a row or focus it and press Enter', controls, countNote, table.el);
    root.appendChild(h('div', { class: 'journal' }, listPanel, detailPanel));
    apply();
  }

  /* ---------- research lab ---------- */

  function percentileBars(mc) {
    var src = mc.ending_equity_percentiles;
    if (!isObj(src)) return h('p', null, na());
    var rows = Object.keys(src).map(function (k) { return { p: Number(k), label: k, v: src[k] }; })
      .sort(function (a, b) { return compareValues(isNaN(a.p) ? null : a.p, isNaN(b.p) ? null : b.p, 1); });
    if (!rows.length) return h('p', { class: 'sub' }, 'no percentiles in data');
    var start = obj(DATA.account).start_equity;
    var vals = rows.filter(function (r) { return isNum(r.v); }).map(function (r) { return r.v; });
    var useStart = isNum(start) && vals.length > 0;
    var lo = Math.min.apply(null, vals.concat(useStart ? [start] : [0]));
    var hi = Math.max.apply(null, vals.concat(useStart ? [start] : [0]));
    var span = hi - lo;
    var basePos = useStart ? start : 0;
    var grid = h('div', { class: 'pbars' });
    rows.forEach(function (r) {
      var track = h('div', { class: 'pbar-track' });
      if (isNum(r.v) && span > 0) {
        var a = (Math.min(r.v, basePos) - lo) / span * 100, b = (Math.max(r.v, basePos) - lo) / span * 100;
        track.appendChild(h('div', { class: 'pbar-fill', style: 'left:' + a.toFixed(3) + '%;width:' + (b - a).toFixed(3) + '%' }));
      }
      if (span > 0) track.appendChild(h('div', { class: 'pbar-base', style: 'left:' + ((basePos - lo) / span * 100).toFixed(3) + '%' }));
      grid.appendChild(h('span', { class: 'nowrap' }, 'P' + r.label));
      grid.appendChild(track);
      grid.appendChild(h('span', { class: 'num' }, F.money(r.v),
        useStart && isNum(r.v) ? h('span', { class: 'sub' }, ' (' + S.pnl(r.v - start) + ' vs start)') : null));
    });
    return h('div', { class: 'grid' }, grid,
      h('p', { class: 'sub' }, useStart
        ? 'Bars run from the dashed start-equity line (' + S.money(start) + ') to each resampled percentile of ending equity.'
        : 'Bars run from a zero baseline (dashed) to each resampled percentile of ending equity; start equity is unavailable.'));
  }

  function renderLab(root) {
    var ba = obj(DATA.benchmark_audit), mc = obj(DATA.monte_carlo), sb = obj(DATA.same_bar), audit = obj(DATA.audit), kn = obj(DATA.knowledge);

    root.appendChild(panel('Benchmark audit', 'historical re-check of the reference models',
      h('h3', { class: 'sub-title' }, 'Findings'), bullets(ba.summary),
      makeTable({
        label: 'Benchmark audit rows', rows: ba.rows, sortable: true,
        columns: [
          { label: 'Model', rowhead: true, sort: function (r) { return r.model; }, cell: function (r) { return F.text(r.model); } },
          { label: 'Delay (bars)', num: true, sort: function (r) { return r.delay; }, cell: function (r) { return F.int(r.delay); } },
          { label: 'Trades', num: true, sort: function (r) { return r.trades; }, cell: function (r) { return F.int(r.trades); } },
          { label: 'Win rate (n)', num: true, sort: function (r) { return r.win_rate; }, cell: function (r) { return F.rateN(r.win_rate, r.trades); } },
          { label: 'Wilson interval', num: true, sort: function (r) { var w = arr(r.wilson); return w ? w[0] : null; }, cell: function (r) { return F.wilson(r.wilson); } },
          { label: 'Net P&L', num: true, sort: function (r) { return r.net; }, cell: function (r) { return F.pnl(r.net); } }
        ]
      }).el));

    var mcPanel = panel('Monte Carlo', isStr(mc.category) ? 'category: ' + mc.category : null,
      simLabel(),
      tiles([
        tile('Bootstrap paths', F.int(mc.bootstrap_paths), 'resampled, not observed'),
        tile('Unique historical days', F.int(mc.unique_historical_days), 'the only real sample'),
        tile('Unique historical trades', F.int(mc.unique_historical_trades), 'the only real sample'),
        tile('P(reach target)', F.pct(mc.p_target, 2), 'share of resampled paths'),
        tile('P(ruin)', F.pct(mc.p_ruin, 2), 'share of resampled paths')
      ]),
      h('h3', { class: 'sub-title' }, 'Ending equity percentiles (resampled)'), percentileBars(mc),
      h('div', null, h('div', { class: 'k' }, 'Note'), h('p', { class: 'prose' }, F.text(mc.note))));
    mcPanel.className += ' sim';

    var sbPanel = panel('Same-bar ambiguity', 'stop and target inside one bar',
      tiles([
        tile('Ambiguous trades', F.int(sb.ambiguous_trades)),
        tile('Net if stop first', F.pnl(sb.net_stop_first)),
        tile('Net if target first', F.pnl(sb.net_target_first))
      ]),
      h('h3', { class: 'sub-title' }, 'One-second study'), genericKv(sb.one_second_study));
    root.appendChild(h('div', { class: 'grid cols-2' }, mcPanel, sbPanel));

    var failed = audit.failed;
    root.appendChild(h('div', { class: 'grid cols-2' },
      panel('Independent audit', null,
        tiles([
          tile('Checks run', F.int(audit.checked)),
          tile('Failed', isNum(failed) && failed > 0 ? h('span', null, badge(S.int(failed), 'b-caution', '\u26A0')) : F.int(failed)),
          tile('Warnings', F.int(audit.warnings))
        ]),
        h('h3', { class: 'sub-title' }, 'Findings'), bullets(audit.findings)),
      panel('Knowledge vault', null,
        tiles([tile('Notes', F.int(kn.notes)), tile('Hypotheses', F.int(kn.hypotheses))]),
        h('h3', { class: 'sub-title' }, 'Notes by evidence grade'), gradeBars(kn.by_grade))));

    root.appendChild(h('div', { class: 'grid cols-2' },
      panel('Known weaknesses', null, bullets(DATA.weaknesses)),
      panel('Next steps', null, bullets(DATA.next_steps, true))));
  }
  function gradeBars(by) {
    if (!isObj(by)) return h('p', null, na());
    var keys = Object.keys(by).sort();
    if (!keys.length) return h('p', { class: 'sub' }, 'no grades in data');
    var max = 0;
    keys.forEach(function (k) { if (isNum(by[k])) max = Math.max(max, by[k]); });
    var grid = h('div', { class: 'meter-list' });
    keys.forEach(function (k) {
      var v = by[k], f = isNum(v) && max > 0 ? Math.max(0, v) / max : 0;
      grid.appendChild(h('span', null, 'Grade ' + k));
      grid.appendChild(h('div', { class: 'meter-track' }, h('div', { class: 'meter-fill', style: 'width:' + (f * 100).toFixed(3) + '%' })));
      grid.appendChild(h('span', { class: 'num' }, F.int(v)));
    });
    return grid;
  }

  /* ---------- risk & system ---------- */

  function renderSystem(root) {
    var risk = obj(DATA.risk), sys = obj(DATA.system);
    var cfgRows = isObj(risk.config) ? flatten(risk.config, '', []).map(function (r) { return { k: r[0], v: r[1] }; }) : null;
    root.appendChild(h('div', { class: 'grid cols-2' },
      panel('Risk', 'simulation risk gate',
        tiles([
          tile('Status', isStr(risk.status) ? badge(risk.status, 'b-hollow') : na(), null, true),
          tile('Risk events', F.int(risk.events))
        ]),
        h('h3', { class: 'sub-title' }, 'Configuration'),
        makeTable({
          label: 'Risk configuration', rows: cfgRows, sortable: true,
          columns: [
            { label: 'Parameter', rowhead: true, sort: function (r) { return r.k; }, cell: function (r) { return h('span', { class: 'mono' }, r.k); } },
            { label: 'Value', num: true, cell: function (r) { return F.generic(r.v); } }
          ]
        }).el),
      (function () {
        var passed = sys.tests_passed, failed = sys.tests_failed, la = arr(sys.load_avg);
        var total = isNum(passed) && isNum(failed) ? passed + failed : null;
        var load = la && la.length ? h('span', null, la.map(function (v, i) { return [i ? ' / ' : null, F.num(v, 2)]; })) : na();
        return panel('System', 'snapshot at build time \u2014 not live',
          tiles([
            tile('Tests passed', F.int(passed)),
            tile('Tests failed', isNum(failed) && failed > 0 ? badge(S.int(failed), 'b-caution', '\u26A0') : F.int(failed)),
            tile('CPU count', F.int(sys.cpu_count)),
            tile('Load average', load, '1 / 5 / 15 min'),
            tile('Database size', isNum(sys.db_size_mb) ? S.generic(sys.db_size_mb) + ' MB' : na()),
            tile('Pipeline runtime', isNum(sys.runtime_seconds) ? S.generic(sys.runtime_seconds) + ' s' : na())
          ]),
          meter('Tests passed of tests run', total !== null && total > 0 ? passed / total : null,
            total !== null ? h('span', null, S.int(passed) + ' / ' + S.int(total)) : na()),
          kv([
            ['Generated at', F.text(DATA.generated_at)],
            ['Cycle', F.text(DATA.cycle)],
            ['Connection', 'Simulation only \u2014 no broker connection']
          ]));
      })()));
  }

  /* ================= 7. router ================= */

  var TABS = [
    { id: 'overview', label: 'Overview', render: renderOverview },
    { id: 'strategies', label: 'Strategies', render: renderStrategies },
    { id: 'learning', label: 'Decision & Learning', render: renderLearning },
    { id: 'journal', label: 'Trade Journal', render: renderJournal },
    { id: 'lab', label: 'Research Lab', render: renderLab },
    { id: 'system', label: 'Risk & System', render: renderSystem }
  ];
  var app = document.getElementById('app');
  var tabBar = document.getElementById('tabs');
  var rendered = {}, tabEls = {}, panelEls = {}, activeId = null;

  function activate(id, focusTab) {
    if (!panelEls[id]) id = TABS[0].id;
    if (id === activeId) { if (focusTab) tabEls[id].focus(); return; }
    activeId = id;
    hideTip();
    TABS.forEach(function (t) {
      var on = t.id === id;
      tabEls[t.id].setAttribute('aria-selected', String(on));
      tabEls[t.id].setAttribute('tabindex', on ? '0' : '-1');
      panelEls[t.id].hidden = !on;
    });
    if (!rendered[id]) {
      rendered[id] = true;
      var tab = TABS.filter(function (t) { return t.id === id; })[0];
      try { tab.render(panelEls[id]); }
      catch (err) {
        panelEls[id].appendChild(panel('This section could not be rendered', null,
          h('p', null, 'The section failed to render, so its figures are ', na(), '. Error: ' + String(err && err.message || err))));
        if (window.console && console.error) console.error(err);
      }
    }
    if (focusTab) tabEls[id].focus();
    if (tabEls[id].scrollIntoView) tabEls[id].scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  function go(id, focusTab) {
    activate(id, focusTab);
    try { if (window.location.hash !== '#' + id) window.location.hash = id; } catch (err) { /* sandboxed frame: stay in-memory */ }
  }
  function fromHash() {
    var id = '';
    try { id = decodeURIComponent(window.location.hash.replace(/^#/, '')); } catch (err) { id = ''; }
    return panelEls[id] ? id : TABS[0].id;
  }

  TABS.forEach(function (t, i) {
    var a = h('a', { class: 'tab', role: 'tab', id: 'tab-' + t.id, href: '#' + t.id, 'aria-controls': 'panel-' + t.id, 'aria-selected': 'false', tabindex: '-1' },
      h('span', { class: 'tab-n', 'aria-hidden': 'true' }, String(i + 1)), t.label);
    a.addEventListener('click', function (ev) { ev.preventDefault(); go(t.id, false); });
    a.addEventListener('keydown', function (ev) {
      var next = null;
      if (ev.key === 'ArrowRight') next = TABS[(i + 1) % TABS.length];
      else if (ev.key === 'ArrowLeft') next = TABS[(i + TABS.length - 1) % TABS.length];
      else if (ev.key === 'Home') next = TABS[0];
      else if (ev.key === 'End') next = TABS[TABS.length - 1];
      else if (ev.key === ' ') { ev.preventDefault(); go(t.id, true); return; }
      if (next) { ev.preventDefault(); go(next.id, true); }
    });
    tabEls[t.id] = a; tabBar.appendChild(a);
    var p = h('section', { class: 'tabpanel', role: 'tabpanel', id: 'panel-' + t.id, 'aria-labelledby': 'tab-' + t.id, hidden: true });
    panelEls[t.id] = p; app.appendChild(p);
  });

  if (DATA_ERROR) {
    app.insertBefore(panel('Embedded data could not be read', null,
      h('p', null, DATA_ERROR + '. Every figure below is therefore ', na(), '.')), app.firstChild);
  }
  window.addEventListener('hashchange', function () { activate(fromHash(), false); });
  window.addEventListener('scroll', hideTip, { passive: true });
  activate(fromHash(), false);
})();
