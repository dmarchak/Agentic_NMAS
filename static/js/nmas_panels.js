/* NMAS panel island (the spike, NSOT_GUI_BRIEF 9b): draws a device page's
 * Grafana panels from /v2/device/<name>/panel/<uid>/<id>, with uPlot for a
 * series and the DOM (textContent, never innerHTML with data) for a stat or a
 * table. ES5 on purpose: the pure helpers below are executed in duktape by
 * tests/test_device_v2.py, which has no event loop and no ES2015.
 *
 * A panel says what it could not do: a failed read keeps the last chart and
 * names the error with its time; an empty answer says it is empty, never a
 * blank box. Refreshes run only while the page is visible, at the rate the
 * panel grid declares (data-refresh, seconds).
 */
(function (root) {
  'use strict';

  var COLOURS = ['#1E5E8C', '#D97706', '#0B6B45', '#6B4C9A', '#4A5260', '#0E7490'];

  /* PURE: one number in the panel's unit, short enough for an axis. */
  function formatValue(v, unit) {
    if (v === null || v === undefined || v !== v) return '-';
    var n = Number(v);
    if (unit === 'percent') return trim(n) + '%';
    if (unit === 'percentunit') return trim(n * 100) + '%';
    var scaled = scale(n);
    if (unit === 'bps') return scaled + 'b/s';
    if (unit === 'Bps' || unit === 'binBps') return scaled + 'B/s';
    if (unit === 'pps') return scaled + ' p/s';
    if (unit === 'bytes' || unit === 'decbytes') return scaled + 'B';
    if (unit === 's') return trim(n) + ' s';
    if (unit === 'dtdurations') return duration(n);
    if (unit === 'ms') return trim(n) + ' ms';
    return scaled;
  }

  function trim(n) {
    var a = Math.abs(n);
    if (a >= 100 || a === 0) return String(Math.round(n));
    if (a >= 10) return (Math.round(n * 10) / 10).toString();
    return (Math.round(n * 100) / 100).toString();
  }

  function scale(n) {
    var a = Math.abs(n), units = [[1e12, 'T'], [1e9, 'G'], [1e6, 'M'], [1e3, 'k']];
    for (var i = 0; i < units.length; i++) {
      if (a >= units[i][0]) return trim(n / units[i][0]) + ' ' + units[i][1];
    }
    return trim(n);
  }

  /* PURE: uPlot's aligned data from the payload's series. Every series of
     one query shares its times; series from different queries are aligned on
     the union of times, a missing point left null (a gap, never a zero). */
  function alignSeries(series) {
    var seen = {}, times = [], i, j;
    for (i = 0; i < series.length; i++) {
      for (j = 0; j < series[i].times.length; j++) {
        var t = series[i].times[j];
        if (!seen[t]) { seen[t] = true; times.push(t); }
      }
    }
    times.sort(function (a, b) { return a - b; });
    var index = {};
    for (i = 0; i < times.length; i++) index[times[i]] = i;
    var data = [times];
    for (i = 0; i < series.length; i++) {
      var col = [];
      for (j = 0; j < times.length; j++) col.push(null);
      for (j = 0; j < series[i].times.length; j++) {
        var v = series[i].values[j];
        col[index[series[i].times[j]]] = (v === undefined ? null : v);
      }
      data.push(col);
    }
    return data;
  }

  /* PURE: which kind a stat's value is, from Grafana's threshold steps: the
     last step whose value the number reaches (the first step's null is the
     base). Named colours map onto the page's three kinds. */
  /* PURE: seconds as the two largest units ("7 d 19 h", "3 h 4 min"). */
  function duration(s) {
    s = Math.max(0, Math.floor(Number(s)));
    var parts = [[86400, 'd'], [3600, 'h'], [60, 'min'], [1, 's']], out = [];
    for (var i = 0; i < parts.length && out.length < 2; i++) {
      var q = Math.floor(s / parts[i][0]);
      if (q || out.length) { out.push(q + ' ' + parts[i][1]); s -= q * parts[i][0]; }
    }
    return out.length ? out.join(' ') : '0 s';
  }

  /* PURE: a Grafana colour name as a kind the page draws. */
  function colourKind(colour) {
    colour = String(colour || '').toLowerCase();
    if (colour.indexOf('green') >= 0) return 'ok';
    if (colour.indexOf('red') >= 0) return 'danger';
    if (colour.indexOf('orange') >= 0 || colour.indexOf('yellow') >= 0) return 'warn';
    return '';
  }

  function thresholdKind(value, steps) {
    if (value === null || value === undefined || !steps || !steps.length) return '';
    var colour = '';
    for (var i = 0; i < steps.length; i++) {
      var s = steps[i];
      if (s.value === null || s.value === undefined || value >= s.value) colour = s.color || '';
    }
    return colourKind(colour);
  }

  /* PURE: a value through the panel's VALUE MAPPINGS (Grafana's value, range
   * and special kinds), as {text, kind}, or null when none applies. The
   * operator (2026-09-30): "Yes" and "up", never a bare 1. */
  function mapValue(v, mappings) {
    if (!mappings || !mappings.length) return null;
    var isNull = v === null || v === undefined || v === '';
    var n = isNull ? NaN : Number(v);
    for (var i = 0; i < mappings.length; i++) {
      var m = mappings[i] || {}, o = m.options || {}, r = null;
      if (m.type === 'value' && !isNull) {
        r = o[String(v)] || (n === n ? o[String(n)] : null);
      } else if (m.type === 'range' && n === n) {
        var from = o.from === null || o.from === undefined ? -Infinity : Number(o.from);
        var to = o.to === null || o.to === undefined ? Infinity : Number(o.to);
        if (n >= from && n <= to) r = o.result;
      } else if (m.type === 'special') {
        var match = o.match;
        if ((match === 'null' && isNull) || (match === 'nan' && !isNull && n !== n)
            || (match === 'null+nan' && (isNull || n !== n))) r = o.result;
      }
      if (r && (r.text !== undefined && r.text !== null && r.text !== '' || r.color)) {
        return {text: (r.text === undefined || r.text === null || r.text === '') ? String(v) : String(r.text),
                kind: colourKind(r.color)};
      }
    }
    return null;
  }

  /* PURE: a chart's height in pixels from the panel's gridPos h (Grafana's
     30 px rows, less the panel's title and legend), never below 120. */
  function chartHeight(h) {
    var n = parseInt(h, 10);
    if (!(n > 0)) n = 8;
    return Math.max(120, n * 30 - 70);
  }

  /* PURE: the words under a panel: the range, the step and any cut. */
  function footWords(p) {
    var words = [p.range + ', step ' + p.step + ' s'];
    // A range past the live store's retention is read from the history store (C406): said.
    if (p.store) words.push(p.store);
    if (p.note) words.push(p.note);
    return words.join(' · ');
  }

  /* PURE: what an empty answer says. */
  function askedWords(p) {
    return 'No series matched ' + p.asked.join(' or ') + ' in the last ' + p.range + '.';
  }

  function emptyHover(p) {
    if (p.no_value_kind === 'danger' || !(p.asked && p.asked.length)) return '';
    // A known platform limit leads with its reason; what was asked goes one level down (C429).
    if (p.limit && p.no_value) return askedWords(p);
    // The panel's own sentence, one level down, when the line says what was measured (C412).
    if (p.no_value) return 'The dashboard says: ' + p.no_value;
    return '';
  }

  // The device a panel's data address names (`device_v2.panel`, /v2/device/<name>/panel/...),
  // or '' for a panel about no one device (the fleet's, History's metric).
  function panelDevice(src) {
    var m = /^\/v2\/device\/([^\/?#]+)\/panel\//.exec(src || '');
    if (!m) return '';
    try { return decodeURIComponent(m[1]); } catch (e) { return m[1]; }
  }

  function emptyWords(p) {
    // A stopped stream is the failure itself, in the server's words.
    if (p.no_value_kind === 'danger') return p.no_value;
    // A declared platform limit (the page marks its cell, panels.known_limit): its reason.
    if (p.limit && p.no_value) return p.no_value;
    // What was measured, never a cause guessed from an empty answer (C412: "No interface
    // counters from telemetry or SNMP" claimed an absence nobody measured): the selectors
    // asked and the range. The panel's own sentence goes on hover (emptyHover).
    if (p.asked && p.asked.length) {
      return askedWords(p);
    }
    // The panel's own words for no value (Grafana's noValue), when it has
    // them: it knows why its query can be empty for a device (the operator:
    // a panel says what it means, never a bare blank).
    if (p.no_value) return p.no_value;
    // The device a panel is about, when it is one device's (its address names it, C338); a
    // fleet's or History's panel is about none, so it names none.
    return 'Grafana answered with no data' + (p.device ? ' for ' + p.device : '') + ' over '
      + p.range + '. The query ran; nothing matched it.';
  }

  // ----------------------------------------------------------------- DOM

  function el(tag, cls, text) {
    var e = root.document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }

  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }

  function clock(iso) {
    var t = (iso ? new Date(iso) : new Date()).getTime() / 1000;
    var d = new Date((Math.floor(t) + viewerOffset(t) * 60) * 1000);
    function pad(n) { return (n < 10 ? '0' : '') + n; }
    return pad(d.getUTCHours()) + ':' + pad(d.getUTCMinutes()) + ':' + pad(d.getUTCSeconds());
  }

  /* The chart's colours are the page's tokens (nmas-v2.css), so a chart is
   * drawn in the theme on screen; the constants are the light theme's, for a
   * page with no stylesheet (and the duktape tests). */
  function token(name, fallback) {
    try {
      var v = root.getComputedStyle(root.document.documentElement).getPropertyValue(name);
      v = v && String(v).replace(/^\s+|\s+$/g, '');
      return v || fallback;
    } catch (e) { return fallback; }
  }

  function palette() {
    var series = [];
    for (var i = 0; i < COLOURS.length; i++) series.push(token('--series-' + i, COLOURS[i]));
    return {series: series, axis: token('--ink-2', '#4A5260'), grid: token('--line-2', '#EEF0EC'),
            ticks: token('--line', '#DADDE2')};
  }

  /* PURE (C707): what the hover readout says at point *idx* of uPlot's aligned *data*: the
     time (epoch seconds) and each series that has a value there, largest first, as Grafana's
     tooltip lists them: [{i, label, text}]. A series with no value at that point is left out. */
  function hoverRows(data, idx, labels, unit, mappings) {
    if (!data || idx === null || idx === undefined || !data[0] || data[0][idx] === undefined) {
      return null;
    }
    var rows = [];
    for (var s = 1; s < data.length; s++) {
      var v = data[s][idx];
      if (v === null || v === undefined || isNaN(v)) continue;
      var m = mapValue(v, mappings);
      rows.push({i: s - 1, label: labels[s - 1], value: v, text: m ? m.text : formatValue(v, unit)});
    }
    rows.sort(function (a, b) { return b.value - a.value; });
    return {time: data[0][idx], rows: rows};
  }

  /* PURE (the operator's walk of History › Query, 2026-10-26): a count per window drawn over
     the window it counts. A point at t CLOSES its window (count_over_time(…[w]) at t counts
     (t − w, t]); a step drawn from each point to the next (`stepped`, align 1) put it over
     (t, t + w], one window late. So each time moves back to its window's start, and one
     closing time is added holding the last values, so the last window is drawn to its close.
     uPlot's aligned *data* in, the same shape out; *step* in seconds. */
  function windowData(data, step) {
    var times = data[0], out = [[]], i, s;
    for (i = 0; i < times.length; i++) out[0].push(times[i] - step);
    if (times.length) out[0].push(times[times.length - 1]);
    for (s = 1; s < data.length; s++) {
      var col = data[s].slice(0);
      if (times.length) col.push(col[col.length - 1]);
      out.push(col);
    }
    return out;
  }

  /* PURE: whether a payload is counts per window, each point its window's close: stepped,
     `window_close` and a step (the logs builder's counts; a metrics answer is none of them). */
  function windowed(p) {
    return (p.type === 'state-timeline' || p.stepped === true) && p.window_close === true && p.step > 0;
  }

  /* PURE: the data a series payload is drawn from: its series aligned on their times, and,
     for counts per window, each count moved over the window it counts (`windowData`); any other
     series is drawn at its own instants. */
  function drawnData(p) {
    var data = alignSeries(p.series);
    return windowed(p) ? windowData(data, p.step) : data;
  }

  /* PURE: which window the pointer is in, over `windowData`'s times: the last start at or
     before *x*, never the closing time added after the last window. */
  function windowIdx(times, x) {
    var best = 0;
    for (var i = 0; i < times.length - 1; i++) if (times[i] <= x) best = i;
    return best;
  }

  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  /* PURE (one zone per view, the operator, 2026-10-26): an instant in the zone *offsetMin*
     minutes east of UTC, as History › Query writes one: *fmt* 'dt' "22 Oct 00:00", 't'
     "00:00", 'dts' "22 Oct 00:00:05", 'dty' "22 Oct 2026 00:00". */
  function whenWords(epoch, offsetMin, fmt) {
    var d = new Date((epoch + offsetMin * 60) * 1000);
    var hm = pad2(d.getUTCHours()) + ':' + pad2(d.getUTCMinutes());
    var day = d.getUTCDate() + ' ' + MONTHS[d.getUTCMonth()];
    if (fmt === 't') return hm;
    if (fmt === 'dts') return day + ' ' + hm + ':' + pad2(d.getUTCSeconds());
    if (fmt === 'dty') return day + ' ' + d.getUTCFullYear() + ' ' + hm;
    return day + ' ' + hm;
  }

  /* PURE: two instants as one span, the end's date written when it falls on another day in
     that zone: "22 Oct 08:00 to 09:00", "22 Oct 00:00 to 23 Oct 00:00". */
  function spanWords(a, b, offA, offB) {
    var same = whenWords(a, offA, 'dty').split(' ').slice(0, 3).join(' ') ===
      whenWords(b, offB, 'dty').split(' ').slice(0, 3).join(' ');
    return whenWords(a, offA, 'dt') + ' to ' + whenWords(b, offB, same ? 't' : 'dt');
  }

  /* PURE: an offset east of UTC in minutes as words, "UTC−6", "UTC+5:30", "UTC". */
  function offsetWords(offsetMin) {
    if (!offsetMin) return 'UTC';
    var h = Math.floor(Math.abs(offsetMin) / 60), m = Math.abs(offsetMin) % 60;
    return 'UTC' + (offsetMin < 0 ? '−' : '+') + h + (m ? ':' + pad2(m) : '');
  }

  /* C4539: the zone the viewer reads times in, as the server draws every page's: their kept
     zone (`data-tz-kept` on the body, routes/v2.py `viewer_zone_name`), or '' where none is
     kept, the browser's own then. */
  function keptZone() {
    var b = root.document && root.document.body;
    return (b && b.getAttribute('data-tz-kept')) || '';
  }

  /* The offset east of UTC in minutes of the IANA *zone* at an instant, from the wall time
     Intl gives there; null where Intl cannot say (no Intl, a zone it does not know). */
  function zoneOffset(epoch, zone) {
    try {
      var f = new Intl.DateTimeFormat('en-US', {timeZone: zone, hour12: false, year: 'numeric',
        month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric'});
      var p = {}, parts = f.formatToParts(new Date(epoch * 1000));
      for (var i = 0; i < parts.length; i++) p[parts[i].type] = parts[i].value;
      var wall = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour % 24, +p.minute, +p.second);
      return Math.round((wall - Math.floor(epoch) * 1000) / 60000);
    } catch (e) { return null; }
  }

  /* The viewer's zone at an instant: its offset east of UTC, and its short name ("MDT"), or
     the offset in words where the browser names none. */
  function viewerOffset(epoch) {
    var z = keptZone(), off = z ? zoneOffset(epoch, z) : null;
    return off === null ? -new Date(epoch * 1000).getTimezoneOffset() : off;
  }
  function viewerZone(epoch) {
    try {
      var z = keptZone(), o = {timeZoneName: 'short'};
      if (z) o.timeZone = z;
      var parts = new Intl.DateTimeFormat('en-US', o).formatToParts(new Date(epoch * 1000));
      for (var i = 0; i < parts.length; i++) if (parts[i].type === 'timeZoneName') return parts[i].value;
    } catch (e) { /* no Intl, or a zone it does not know: the offset in words */ }
    return offsetWords(viewerOffset(epoch));
  }

  /* The hover readout's time: the date and minute in the viewer's time, as the axis draws. */
  function tipTime(epoch) {
    var d = new Date((Math.floor(epoch) + viewerOffset(epoch) * 60) * 1000);
    function pad(n) { return (n < 10 ? '0' : '') + n; }
    return d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate()) + ' ' +
      pad(d.getUTCHours()) + ':' + pad(d.getUTCMinutes());
  }

  /* PURE: the hover readout's time lines, [the viewer's, UTC's or null]. A History › Query
     answer (`hover_utc`) names the viewer's zone and gives UTC under it (one zone per view, the
     other on hover, the operator, 2026-10-26); a count per window (`window_close`, its *t* the
     window's start once `windowData` has moved it) names the whole window it counts. Any other
     panel keeps its one line. *offOf(t)* is the zone's offset east of UTC in minutes at t,
     *zoneOf(t)* its name. */
  function tipWhen(t, p, offOf, zoneOf) {
    if (windowed(p)) {
      var e = t + p.step;
      return [spanWords(t, e, offOf(t), offOf(e)) + ' ' + zoneOf(e),
              spanWords(t, e, 0, 0) + ' UTC'];
    }
    if (p.hover_utc === true) {
      return [whenWords(t, offOf(t), 'dt') + ' ' + zoneOf(t), whenWords(t, 0, 'dt') + ' UTC'];
    }
    return [tipTime(t), null];
  }

  /* C707: the readout under the cursor, redrawn as it moves, hidden when it leaves the chart. */
  function hoverTip(holder, p, unit, data) {
    var tip = el('div', 'chart-tip');
    tip.hidden = true;
    holder.appendChild(tip);
    var labels = p.series.map(function (s) { return s.label; });
    return function (u) {
      // The chart's own data, so a chart updated in place (`update`) reads its new points.
      var got = hoverRows(u.data || data, u.cursor.idx, labels, unit, p.mappings);
      if (!got || !got.rows.length || u.cursor.left === undefined || u.cursor.left < 0) {
        tip.hidden = true;
        return;
      }
      clear(tip);
      var when = tipWhen(got.time, p, viewerOffset, viewerZone);
      tip.appendChild(el('div', 'chart-tip-time', when[0]));
      if (when[1]) tip.appendChild(el('div', 'chart-tip-utc', when[1]));
      for (var r = 0; r < got.rows.length && r < 12; r++) {
        var row = el('div', 'chart-tip-row');
        row.appendChild(el('span', 'swatch s' + (got.rows[r].i % COLOURS.length)));
        row.appendChild(el('span', 'chart-tip-label', got.rows[r].label));
        row.appendChild(el('span', 'chart-tip-value', got.rows[r].text));
        tip.appendChild(row);
      }
      if (got.rows.length > 12) tip.appendChild(el('div', 'chart-tip-more', '+' + (got.rows.length - 12) + ' more'));
      tip.hidden = false;
      // Beside the cursor, on whichever side has room; set through the CSSOM (no inline markup).
      var left = u.over.offsetLeft + u.cursor.left + 14;
      if (left + tip.offsetWidth > holder.clientWidth) left = u.over.offsetLeft + u.cursor.left - tip.offsetWidth - 14;
      tip.style.left = Math.max(0, left) + 'px';
      tip.style.top = (u.over.offsetTop + 4) + 'px';
    };
  }

  function drawSeries(section, body, p) {
    var pal = palette();
    var unit = section.getAttribute('data-panel-unit') || p.unit || '';
    // A count per window is drawn stepped too (History › Query's logs builder, `stepped`).
    var stepped = p.type === 'state-timeline' || p.stepped === true;
    var width = Math.max(200, body.clientWidth || section.clientWidth - 24);
    var opts = {
      width: width, height: chartHeight(section.getAttribute('data-panel-h')), legend: {show: false}, cursor: {drag: {x: false, y: false}},
      scales: {x: {time: true}},
      axes: [{stroke: pal.axis, grid: {stroke: pal.grid}, ticks: {stroke: pal.ticks}},
             {stroke: pal.axis, grid: {stroke: pal.grid}, ticks: {stroke: pal.ticks}, size: 64,
              values: function (u, vals) {
                return vals.map(function (v) { var m = mapValue(v, p.mappings); return m ? m.text : formatValue(v, unit); });
              }}],
      series: [{}]
    };
    // C4539: the axis in the viewer's kept zone, as the page's own times; the browser's where
    // none is kept (uPlot's default).
    var kept = keptZone();
    if (kept && root.uPlot.tzDate && zoneOffset(0, kept) !== null) {
      opts.tzDate = function (ts) { return root.uPlot.tzDate(new Date(ts * 1e3), kept); };
    }
    for (var i = 0; i < p.series.length; i++) {
      var s = {label: p.series[i].label, stroke: pal.series[i % pal.series.length], width: 1.5, spanGaps: false};
      if (stepped && root.uPlot.paths && root.uPlot.paths.stepped) s.paths = root.uPlot.paths.stepped({align: 1});
      opts.series.push(s);
    }
    var holder = el('div', 'chart');
    body.appendChild(holder);
    var data = drawnData(p);
    // A count per window is drawn over the window it counts, and the pointer reads the window
    // it is in (`windowData`, `windowIdx`).
    if (windowed(p)) {
      opts.cursor.dataIdx = function (u, seriesIdx, closest, x) { return windowIdx(u.data[0], x); };
    }
    opts.hooks = {setCursor: [hoverTip(holder, p, unit, data)]};
    var chart = new root.uPlot(opts, data, holder);
    section.__nmasChart = chart;
    // A page that draws its own legend table beside the chart (the logs builder's, with each
    // series' numbers) asks for none here (`legend_off`).
    if (p.legend_off === true) return;
    var foot = el('div', 'panel-foot');
    for (i = 0; i < p.series.length && i < 12; i++) {
      var item = el('span', 'legend-item');
      item.appendChild(el('span', 'swatch s' + (i % COLOURS.length)));
      item.appendChild(el('span', '', p.series[i].label));
      foot.appendChild(item);
    }
    if (p.series.length > 12) foot.appendChild(el('span', '', '+' + (p.series.length - 12) + ' more'));
    body.appendChild(foot);
  }

  /* PURE: what a stat shows, {text, cls}. A reading outside the panel's
     valid range is drawn as words, never as a number (the server decides,
     sending `implausible`; the operator, 2026-10-01: a clock rate of -2475%). */
  function statText(p, unit) {
    if (p.implausible) {
      return {text: p.implausible.words || 'Not a valid reading: measuring', cls: 'stat-value stat-measuring'};
    }
    var mapped = mapValue(p.value, p.mappings);
    var kind = mapped && mapped.kind ? mapped.kind : thresholdKind(p.value, p.thresholds);
    return {text: mapped ? mapped.text : formatValue(p.value, unit),
            cls: 'stat-value' + (kind ? ' stat-' + kind : '')};
  }

  function drawStat(body, p, unit) {
    var box = el('div', 'stat');
    var shown = statText(p, unit);
    box.appendChild(el('span', shown.cls, shown.text));
    // Which source the value came from, when the panel says (its legend):
    // "via gRPC telemetry" or "via SNMP", so two devices' values from two
    // collectors are never compared unawares (the operator, 2026-09-30).
    if (p.label) box.appendChild(el('span', 'stat-caption', p.label));
    body.appendChild(box);
  }

  function drawTable(body, p, unit) {
    var wrap = el('div', 'table-wrap'), table = el('table', 'table');
    var head = el('thead'), tr = el('tr'), i, j;
    for (i = 0; i < p.columns.length; i++) tr.appendChild(el('th', '', p.columns[i]));
    head.appendChild(tr);
    table.appendChild(head);
    var tb = el('tbody');
    for (i = 0; i < p.rows.length; i++) {
      tr = el('tr');
      for (j = 0; j < p.rows[i].length; j++) {
        var last = j === p.rows[i].length - 1;
        var mapped = mapValue(p.rows[i][j], (p.column_mappings || [])[j]);
        if (mapped) {
          tr.appendChild(el('td', mapped.kind ? 'stat-' + mapped.kind : '', mapped.text));
        } else {
          tr.appendChild(el('td', last ? 'mono' : '', last ? formatValue(p.rows[i][j], unit) : p.rows[i][j]));
        }
      }
      tb.appendChild(tr);
    }
    table.appendChild(tb);
    wrap.appendChild(table);
    body.appendChild(wrap);
  }

  function draw(section, p) {
    var body = section.querySelector('.panel-body');
    var unit = section.getAttribute('data-panel-unit') || p.unit || '';
    if (section.__nmasChart) { section.__nmasChart.destroy(); section.__nmasChart = null; }
    section.__nmasLast = p;
    // The page marks a panel a declared platform limit explains (C429).
    p.limit = section.getAttribute('data-panel-limit') === '1';
    p.device = panelDevice(section.getAttribute('data-panel-src'));
    clear(body);
    var empty = p.series ? p.series.length === 0 : (p.rows ? p.rows.length === 0 : p.value === null);
    if (p.errors && p.errors.length) body.appendChild(el('p', 'panel-error', p.errors.join('; ')));
    if (empty) {
      // A stopped stream on a device that should stream is the failure,
      // drawn as one (the operator: visible and red), never neutral.
      var note = el('p', p.no_value_kind === 'danger' ? 'panel-error' : 'panel-note', emptyWords(p));
      var hover = emptyHover(p);
      if (hover) note.title = hover;
      body.appendChild(note);
    } else if (p.rows) {
      drawTable(body, p, unit);
    } else if (p.series) {
      drawSeries(section, body, p);
    } else {
      drawStat(body, p, unit);
    }
    var read = el('p', 'panel-note', footWords(p) + ' · read ' + clock(p.read_at));
    read.setAttribute('data-read', '1');
    body.appendChild(read);
  }

  /* PURE (C2827): whether answer *b* draws as the chart answer *a* drew, so the chart can take
     its new points in place: both series with no errors, the same series in the same order,
     and the same way of drawing them (type, stepping, windows, unit, value mappings, legend).
     Anything else is drawn afresh. */
  function sameShape(a, b) {
    if (!a || !b || !a.series || !b.series) return false;
    if ((a.errors && a.errors.length) || (b.errors && b.errors.length)) return false;
    if (!a.series.length || a.series.length !== b.series.length) return false;
    for (var i = 0; i < a.series.length; i++) {
      if (a.series[i].label !== b.series[i].label) return false;
    }
    var keys = ['type', 'stepped', 'window_close', 'step', 'unit', 'legend_off'];
    for (var k = 0; k < keys.length; k++) {
      if (a[keys[k]] !== b[keys[k]]) return false;
    }
    return JSON.stringify(a.mappings || null) === JSON.stringify(b.mappings || null);
  }

  /* C2827: a refreshed series of the same shape updates the chart drawn, never destroying it:
     its new points (`setData`), its read time, and a failed read's note gone. The person's
     hover stays where it is; the chart never flashes empty. */
  function update(section, p) {
    var body = section.querySelector('.panel-body');
    p.limit = section.getAttribute('data-panel-limit') === '1';
    p.device = panelDevice(section.getAttribute('data-panel-src'));
    section.__nmasChart.setData(drawnData(p));
    section.__nmasLast = p;
    var old = body.querySelector('.panel-error[data-fetch]');
    if (old) old.parentNode.removeChild(old);
    var read = body.querySelector('.panel-note[data-read]');
    if (read) read.textContent = footWords(p) + ' · read ' + clock(p.read_at);
  }

  function fail(section, why) {
    var body = section.querySelector('.panel-body');
    var old = body.querySelector('.panel-error[data-fetch]');
    if (old) old.parentNode.removeChild(old);
    var msg = el('p', 'panel-error', 'Could not read this panel at ' + clock() + ': ' + why
      + (section.__nmasLoaded ? '. The chart below is the last good read.' : '.'));
    msg.setAttribute('data-fetch', '1');
    body.insertBefore(msg, body.firstChild);
    var wait = body.querySelector('.panel-wait');
    if (wait) wait.parentNode.removeChild(wait);
  }

  // Whether *body* is the answer *section* last drew from its source, byte for byte as JSON;
  // kept as fetched (before `draw` adds its own keys), so the next poll compares like with like.
  function unchanged(section, body) {
    var text = JSON.stringify(body);
    var same = section.__nmasFetched === text && !!section.__nmasChart;
    section.__nmasFetched = text;
    return same;
  }

  function load(section) {
    var src = section.getAttribute('data-panel-src');
    // An answer the page already holds (the logs builder's counts, asked once with the page)
    // arrives in `data-panel-json` and is drawn once, never fetched.
    var inline = section.getAttribute('data-panel-json');
    // What it is drawn from (`scanNew`): its source as it is now.
    section.__nmasDrawnFrom = (src || '') + '|' + (inline || '');
    if (!src && inline) {
      if (section.__nmasLoaded) return;
      var p = null;
      try { p = JSON.parse(inline); } catch (e) { p = null; }
      if (!p || p.ok === false) { fail(section, (p && p.error) || 'the answer could not be read'); return; }
      draw(section, p);
      section.__nmasLoaded = true;
      return;
    }
    if (!src || section.__nmasBusy) return;
    section.__nmasBusy = true;
    root.fetch(src, {headers: {Accept: 'application/json'}, credentials: 'same-origin'})
      .then(function (r) {
        return r.json().then(function (body) { return {status: r.status, body: body}; },
                             function () { return {status: r.status, body: null}; });
      })
      .then(function (got) {
        section.__nmasBusy = false;
        if (!got.body || got.body.ok === false) {
          fail(section, (got.body && got.body.error) || ('HTTP ' + got.status));
          return;
        }
        // An answer equal to the one drawn draws nothing: the chart, its zoom and its open
        // hover stay as the person left them (the refresh audit's cause 7, C4230).
        if (unchanged(section, got.body)) { section.__nmasLoaded = true; return; }
        // A changed answer of the same shape updates the chart in place (C2827): the timer is
        // the panel grid's stated rate (a metric has no sender to announce it), and its
        // refresh never rebuilds the chart.
        if (section.__nmasChart && sameShape(section.__nmasLast, got.body)) update(section, got.body);
        else draw(section, got.body);
        section.__nmasLoaded = true;
      }, function (e) {
        section.__nmasBusy = false;
        fail(section, String(e && e.message || e));
      });
  }

  function scan(scope) {
    var list = (scope || root.document).querySelectorAll('[data-panel-src],[data-panel-json]');
    for (var i = 0; i < list.length; i++) load(list[i]);
  }

  /* After a swap settles: only the panels not yet drawn from their own source. A live redraw
     merges into its region (C2810, nmas_v2.js `mergeInto`), so a panel the server left alone
     is the same element, its chart drawn: drawing it again cleared its body and destroyed its
     chart on every announcement, a flash and a lost hover read-out. A panel whose source moved
     (a new range, a new device) is drawn again. */
  function scanNew(scope) {
    var list = (scope || root.document).querySelectorAll('[data-panel-src],[data-panel-json]');
    for (var i = 0; i < list.length; i++) {
      var s = list[i];
      if (s.__nmasLoaded && s.__nmasDrawnFrom === (s.getAttribute('data-panel-src') || '') +
                                                  '|' + (s.getAttribute('data-panel-json') || '')) continue;
      s.__nmasLoaded = false;
      load(s);
    }
  }

  function refreshVisible() {
    if (root.document.visibilityState && root.document.visibilityState !== 'visible') return;
    scan(root.document);
  }

  var timer = null;
  function schedule() {
    if (timer) root.clearInterval(timer);
    var grid = root.document.querySelector('.panels[data-refresh]');
    if (!grid) { timer = null; return; }
    var secs = parseInt(grid.getAttribute('data-refresh'), 10) || 30;
    timer = root.setInterval(refreshVisible, Math.max(10, secs) * 1000);
  }

  function resize() {
    var list = root.document.querySelectorAll('[data-panel-src],[data-panel-json]');
    for (var i = 0; i < list.length; i++) {
      var s = list[i], body = s.querySelector('.panel-body');
      if (s.__nmasChart && body) {
        s.__nmasChart.setSize({width: Math.max(200, body.clientWidth),
                               height: chartHeight(s.getAttribute('data-panel-h'))});
      }
    }
  }

  if (root.document && root.document.addEventListener) {
    root.document.addEventListener('DOMContentLoaded', function () { scan(); schedule(); });
    root.document.addEventListener('htmx:afterSettle', function (e) { scanNew(e.target); schedule(); });
    root.document.addEventListener('visibilitychange', refreshVisible);
    // A theme change redraws each drawn panel from its last answer, in the
    // new colours: nothing is fetched again.
    root.document.addEventListener('nmas:theme', function () {
      var list = root.document.querySelectorAll('[data-panel-src],[data-panel-json]');
      for (var i = 0; i < list.length; i++) if (list[i].__nmasLast) draw(list[i], list[i].__nmasLast);
    });
    var pending = null;
    root.addEventListener('resize', function () {
      if (pending) root.clearTimeout(pending);
      pending = root.setTimeout(resize, 150);
    });
  }

  root.NMAS_PANELS = {statText: statText, palette: palette, duration: duration, emptyWords: emptyWords, panelDevice: panelDevice, mapValue: mapValue, colourKind: colourKind, formatValue: formatValue, alignSeries: alignSeries, thresholdKind: thresholdKind,
                      chartHeight: chartHeight, hoverRows: hoverRows,
                      windowData: windowData, windowIdx: windowIdx, whenWords: whenWords,
                      windowed: windowed, drawnData: drawnData,
                      spanWords: spanWords, offsetWords: offsetWords, tipWhen: tipWhen,
                      viewerOffset: viewerOffset, viewerZone: viewerZone, keptZone: keptZone,
                      zoneOffset: zoneOffset, tipTime: tipTime, clock: clock,
                      footWords: footWords, emptyWords: emptyWords, emptyHover: emptyHover, scan: scan,
                      unchanged: unchanged, sameShape: sameShape, update: update};
})(typeof window !== 'undefined' ? window : this);
