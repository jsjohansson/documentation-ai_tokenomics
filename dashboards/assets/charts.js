/* Shared chart helpers for the AI spend mock-up: hand-rolled SVG and HTML, no libraries.
   Every chart redraws at its real pixel size (ResizeObserver) and has a hover and keyboard tooltip. */
(() => {
  'use strict';
  const D = window.AIPOC;
  const NS = 'http://www.w3.org/2000/svg';
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const MINUS = '−';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const nf = (v, d = 0) => Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

  function money(v) {
    if (v == null || !isFinite(v)) return '–';
    const a = Math.abs(v), s = v < 0 ? MINUS : '';
    if (a >= 1e6) return s + '$' + nf(a / 1e6, a >= 1e7 ? 1 : 2) + 'M';
    if (a >= 1e4) return s + '$' + nf(a / 1e3) + 'K';
    if (a >= 1e3) return s + '$' + nf(a / 1e3, 1) + 'K';
    if (a >= 100) return s + '$' + nf(a);
    if (a >= 1) return s + '$' + nf(a, 2);
    if (a === 0) return '$0';
    return s + '$' + nf(a, a >= 0.1 ? 2 : 3);
  }
  function tickMoney(v) {
    const a = Math.abs(v);
    if (a >= 1e6) return '$' + (+(a / 1e6).toFixed(2)) + 'M';
    if (a >= 1e3) return '$' + (+(a / 1e3).toFixed(1)) + 'K';
    if (a >= 1) return '$' + (+a.toFixed(2));
    return a === 0 ? '$0' : '$' + (+a.toPrecision(2));
  }
  function tokens(v) {
    if (v == null || !isFinite(v)) return '–';
    const a = Math.abs(v);
    if (a >= 1e12) return nf(v / 1e12, 2) + 'T';
    if (a >= 1e9) return nf(v / 1e9, a >= 1e11 ? 0 : 1) + 'B';
    if (a >= 1e6) return nf(v / 1e6, a >= 1e8 ? 0 : 1) + 'M';
    if (a >= 1e3) return nf(v / 1e3, 1) + 'K';
    return nf(v);
  }
  const pct = (v, d = 0) => (v == null || !isFinite(v)) ? '–' : nf(v * 100, d) + '%';
  const spct = (v, d = 0) => (v == null || !isFinite(v)) ? '–' : (v > 0 ? '+' : v < 0 ? MINUS : '') + nf(Math.abs(v) * 100, d) + '%';
  const mlab = (m, short) => MON[+m.slice(5, 7) - 1] + (short ? ' ’' + m.slice(2, 4) : ' ' + m.slice(0, 4));
  const dlab = d => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const stripVendor = s => String(s).replace(/^(Claude|Gemini) /, '').replace(/ \(Bedrock\)$/, '');

  /* ---------- tooltip ---------- */
  const tip = document.createElement('div');
  tip.className = 'tip';
  tip.setAttribute('aria-hidden', 'true');
  document.body.appendChild(tip);
  function tipShow(html, x, y) {
    tip.innerHTML = html;
    tip.classList.add('on');
    const r = tip.getBoundingClientRect();
    let L = x + 16, T = y + 16;
    if (L + r.width > innerWidth - 8) L = x - r.width - 16;
    if (L < 8) L = 8;
    if (T + r.height > innerHeight - 8) T = y - r.height - 16;
    if (T < 8) T = 8;
    tip.style.left = L + 'px';
    tip.style.top = T + 'px';
  }
  function tipHide() { tip.classList.remove('on'); }
  function tipHtml(title, rows, foot) {
    return `<h4>${esc(title)}</h4>` + rows.map(r =>
      `<div class="tr"><i style="background:${r.color || 'transparent'}"></i><span>${esc(r.name)}</span><b>${esc(r.value)}</b></div>`).join('') +
      (foot ? foot.map(f => `<div class="tr tt"><span></span><span>${esc(f[0])}</span><b>${esc(f[1])}</b></div>`).join('') : '');
  }

  /* ---------- plumbing ---------- */
  function mount(el, draw, label) {
    el.innerHTML = '';
    const s = document.createElementNS(NS, 'svg');
    s.setAttribute('role', 'img');
    if (label) s.setAttribute('aria-label', label);
    el.appendChild(s);
    let key = '';
    const render = force => {
      const W = el.clientWidth, H = el.clientHeight;
      if (!W || !H) return;
      const k = W + 'x' + H;
      if (k === key && !force) return;
      key = k;
      s.setAttribute('viewBox', `0 0 ${W} ${H}`);
      draw(s, W, H);
    };
    const ro = new ResizeObserver(() => render(false));
    ro.observe(el);
    return { svg: s, redraw: () => render(true) };
  }
  function nice(max, n = 4) {
    if (!(max > 0)) return { max: 1, ticks: [0, 1] };
    const raw = max / n, p = 10 ** Math.floor(Math.log10(raw)), m = raw / p;
    const step = (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * p;
    const top = Math.ceil(max / step - 1e-9) * step;
    const ticks = [];
    for (let v = 0; v <= top + step / 2; v += step) ticks.push(+v.toPrecision(12));
    return { max: top, ticks };
  }
  const roundTop = (x, y, w, h, r) => { r = Math.min(r, h, w / 2); return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`; };
  const pathOf = pts => { let d = '', pen = false; for (const q of pts) { if (!q) { pen = false; continue; } d += (pen ? 'L' : 'M') + q[0].toFixed(1) + ',' + q[1].toFixed(1); pen = true; } return d; };
  function keyNav(e, i, n) {
    const k = e.key;
    if (k === 'ArrowLeft' || k === 'ArrowDown') return Math.max(0, i - 1);
    if (k === 'ArrowRight' || k === 'ArrowUp') return Math.min(n - 1, i + 1);
    if (k === 'Home') return 0;
    if (k === 'End') return n - 1;
    return null;
  }
  function monthTicks(labels, W) {
    const every = W < 520 ? 6 : 3;
    return labels.map((lab, i) => { const mo = +lab.slice(5, 7); return (mo - 1) % every === 0 ? { i, text: MON[mo - 1] + (mo === 1 ? ' ' + lab.slice(0, 4) : '') } : null; }).filter(Boolean);
  }

  /* ---------- stacked columns with an optional line on the same axis ---------- */
  function columns(el, o) {
    const n = o.labels.length;
    let geo = null, cur = -1;
    const fmt = o.fmt || money, tfmt = o.tickFmt || tickMoney;
    const m = mount(el, (s, W, H) => {
      const ml = o.ml || 56, mr = 10, mt = 14, mb = 28;
      const tot = o.labels.map((_, i) => o.stacks.reduce((a, st) => a + (st.values[i] || 0), 0));
      const lmax = o.line ? Math.max(0, ...o.line.values.map(v => v || 0)) : 0;
      const { max, ticks } = nice(o.ymax || Math.max(...tot, lmax), o.ticks || 4);
      const pw = W - ml - mr, ph = H - mt - mb, band = pw / n, bw = Math.max(2, Math.min(24, band * 0.66));
      const y = v => mt + ph * (1 - v / max);
      let g = `<rect class="hl" x="0" y="${mt}" width="${band}" height="${ph}" fill="var(--shade)" visibility="hidden"/>`;
      for (const t of ticks) g += `<line class="${t ? 'gl' : 'ax'}" x1="${ml}" x2="${W - mr}" y1="${y(t)}" y2="${y(t)}"/>` +
        (o.mini && t && t !== ticks[ticks.length - 1] ? '' : `<text x="${ml - 8}" y="${y(t) + 4}" text-anchor="end">${esc(tfmt(t))}</text>`);
      for (const t of monthTicks(o.labels, o.mini ? 300 : W)) if (!o.mini || t.text.length > 3)
        g += `<text x="${ml + band * (t.i + .5)}" y="${H - 8}" text-anchor="middle">${esc(o.mini ? t.text.slice(4) : t.text)}</text>`;
      o.labels.forEach((_, i) => {
        const x0 = ml + band * (i + .5) - bw / 2, part = o.partial && o.partial[i] ? ' fill-opacity=".42"' : '';
        let base = 0;
        const segs = o.stacks.map(st => ({ st, v: st.values[i] || 0 })).filter(z => z.v > 0);
        segs.forEach((z, k) => {
          const yTop = y(base + z.v), yBot = y(base) - (k ? 2 : 0), h = yBot - yTop;
          if (h > 0.4) g += k === segs.length - 1
            ? `<path d="${roundTop(x0, yTop, bw, h, 4)}" fill="${z.st.color}"${part}/>`
            : `<rect x="${x0}" y="${yTop}" width="${bw}" height="${h}" fill="${z.st.color}"${part}/>`;
          base += z.v;
        });
      });
      if (o.line) {
        const pts = o.line.values.map((v, i) => v == null ? null : [ml + band * (i + .5), y(v)]);
        g += `<path d="${pathOf(pts)}" fill="none" stroke="${o.line.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
      }
      if (o.labelAt != null && tot[o.labelAt] > 0) {
        const i = o.labelAt;
        g += `<text class="lab strong" x="${ml + band * (i + .5)}" y="${y(tot[i]) - 8}" text-anchor="middle">${esc(fmt(tot[i]))}</text>`;
      }
      s.innerHTML = g;
      geo = { ml, band, mt, ph, y, tot };
      if (cur >= 0) highlight(cur);
    }, o.aria);
    const s = m.svg;
    function highlight(i) {
      const hl = s.querySelector('.hl');
      if (!hl || !geo) return;
      hl.setAttribute('x', geo.ml + geo.band * i);
      hl.setAttribute('width', geo.band);
      hl.setAttribute('visibility', i >= 0 ? 'visible' : 'hidden');
    }
    function show(i, cx, cy) {
      cur = i;
      highlight(i);
      if (o.tip) return tipShow(o.tip(i), cx, cy);
      const rows = o.stacks.slice().reverse().map(st => ({ color: st.color, name: st.name, value: fmt(st.values[i] || 0) }));
      const foot = [['Total', fmt(geo.tot[i])]];
      if (o.line && o.line.values[i] != null) {
        foot.push([o.line.name, fmt(o.line.values[i])]);
        if (!(o.partial && o.partial[i])) foot.push(['Difference', spct(geo.tot[i] / o.line.values[i] - 1, 1)]);
      }
      tipShow(tipHtml(mlab(o.labels[i]) + (o.partial && o.partial[i] ? ' (month to date)' : ''), rows, foot), cx, cy);
    }
    function hide() { cur = -1; highlight(-1); tipHide(); }
    s.setAttribute('tabindex', '0');
    s.addEventListener('pointermove', e => {
      if (!geo) return;
      const r = s.getBoundingClientRect(), i = Math.floor((e.clientX - r.left - geo.ml) / geo.band);
      if (i < 0 || i >= n) return hide();
      show(i, e.clientX, e.clientY);
    });
    s.addEventListener('pointerleave', hide);
    s.addEventListener('blur', hide);
    s.addEventListener('keydown', e => {
      const j = keyNav(e, cur < 0 ? n - 1 : cur, n);
      if (j == null || !geo) return;
      e.preventDefault();
      const r = s.getBoundingClientRect();
      show(j, r.left + geo.ml + geo.band * (j + .5), r.top + geo.y(geo.tot[j]));
    });
    return m;
  }

  /* ---------- lines (linear or log), crosshair tooltip, end labels ---------- */
  function lines(el, o) {
    const n = o.x.length;
    let geo = null, cur = -1;
    const fmt = o.fmt || money, tfmt = o.tickFmt || tickMoney;
    const m = mount(el, (s, W, H) => {
      const narrow = W < 520;
      const ml = o.ml || 54, mr = o.endLabels && !narrow ? (o.mr || 118) : 14, mt = 14, mb = 28;
      const pw = W - ml - mr, ph = H - mt - mb;
      const vals = o.series.flatMap(sr => sr.values.filter(v => v != null && isFinite(v)));
      let y, ticks;
      if (o.log) {
        const lo = o.logRange ? o.logRange[0] : Math.max(1e-3, Math.min(...vals.filter(v => v > 0))), hi = o.logRange ? o.logRange[1] : Math.max(...vals);
        const a = Math.floor(Math.log10(lo)), b = Math.ceil(Math.log10(hi));
        ticks = [];
        for (let k = a; k <= b; k++) ticks.push(10 ** k);
        y = v => mt + ph * (1 - (Math.log10(Math.max(v, 10 ** a)) - a) / Math.max(1, b - a));
      } else {
        const nn = nice(o.ymax || (vals.length ? Math.max(...vals) : 1), 4);
        ticks = nn.ticks;
        y = v => mt + ph * (1 - v / nn.max);
      }
      const x = i => ml + (n === 1 ? pw / 2 : pw * i / (n - 1));
      let g = `<line class="cross ax" x1="0" x2="0" y1="${mt}" y2="${mt + ph}" visibility="hidden"/>`;
      ticks.forEach((t, k) => {
        g += `<line class="${!o.log && !t ? 'ax' : 'gl'}" x1="${ml}" x2="${ml + pw}" y1="${y(t)}" y2="${y(t)}"/>`;
        g += `<text x="${ml - 8}" y="${y(t) + 4}" text-anchor="end">${esc(tfmt(t))}</text>`;
      });
      for (const t of monthTicks(o.x, W)) g += `<text x="${x(t.i)}" y="${H - 8}" text-anchor="middle">${esc(t.text)}</text>`;
      for (const nt of o.notes || []) {
        const xx = x(nt.i);
        g += `<line class="ax" x1="${xx}" x2="${xx}" y1="${mt}" y2="${mt + ph}"/><text class="lab" x="${xx + 6}" y="${mt + 12 + (nt.dy || 0)}">${esc(nt.text)}</text>`;
      }
      const ends = [];
      o.series.forEach(sr => {
        let pts;
        if (o.step) {
          pts = [];
          sr.values.forEach((v, i) => {
            if (v == null) { pts.push(null); return; }
            pts.push([x(i), y(v)]);
            if (i + 1 < n && sr.values[i + 1] != null) pts.push([x(i + 1), y(v)]);
          });
        } else pts = sr.values.map((v, i) => v == null ? null : [x(i), y(v)]);
        g += `<path d="${pathOf(pts)}" fill="none" stroke="${sr.color}" stroke-width="${sr.width || 2}" stroke-linejoin="round" stroke-linecap="round"/>`;
        let li = -1;
        sr.values.forEach((v, i) => { if (v != null) li = i; });
        if (li >= 0) {
          g += `<circle cx="${x(li)}" cy="${y(sr.values[li])}" r="4" fill="${sr.color}" stroke="var(--bg)" stroke-width="2"/>`;
          ends.push({ name: sr.name, y: y(sr.values[li]), x: x(li), v: sr.values[li] });
        }
      });
      if (o.endLabels && !narrow) {
        ends.sort((a, b) => a.y - b.y);
        for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 16) ends[k].ly = (ends[k - 1].ly ?? ends[k - 1].y) + 16;
        for (const e of ends) {
          const ly = e.ly ?? e.y;
          if (Math.abs(ly - e.y) > 2) g += `<path d="M${e.x + 6},${e.y}L${e.x + 14},${ly}" stroke="var(--axis)" fill="none"/>`;
          g += `<text class="lab" x="${e.x + 16}" y="${ly + 4}"><tspan class="strong">${esc(fmt(e.v))}</tspan> ${esc(e.name)}</text>`;
        }
      }
      g += `<g class="dots"></g>`;
      s.innerHTML = g;
      geo = { x, y, ml, pw, mt, ph };
      if (cur >= 0) show(cur);
    }, o.aria);
    const s = m.svg;
    function show(i, cx, cy) {
      cur = i;
      const c = s.querySelector('.cross');
      if (!c || !geo) return;
      c.setAttribute('x1', geo.x(i));
      c.setAttribute('x2', geo.x(i));
      c.setAttribute('visibility', 'visible');
      s.querySelector('.dots').innerHTML = o.series.map(sr => sr.values[i] == null ? '' :
        `<circle cx="${geo.x(i)}" cy="${geo.y(sr.values[i])}" r="4.5" fill="${sr.color}" stroke="var(--bg)" stroke-width="2"/>`).join('');
      if (cx == null) return;
      const rows = o.series.filter(sr => sr.values[i] != null).map(sr => ({ color: sr.color, name: o.tipName ? o.tipName(sr, i) : sr.name, value: fmt(sr.values[i]) }));
      tipShow(tipHtml(o.tipTitle ? o.tipTitle(i) : mlab(o.x[i]), rows, o.tipFoot ? o.tipFoot(i) : null), cx, cy);
    }
    function hide() {
      cur = -1;
      const c = s.querySelector('.cross');
      if (c) c.setAttribute('visibility', 'hidden');
      const d = s.querySelector('.dots');
      if (d) d.innerHTML = '';
      tipHide();
    }
    s.setAttribute('tabindex', '0');
    s.addEventListener('pointermove', e => {
      if (!geo) return;
      const r = s.getBoundingClientRect();
      const i = Math.round((e.clientX - r.left - geo.ml) / geo.pw * (n - 1));
      if (i < 0 || i >= n) return hide();
      show(i, e.clientX, e.clientY);
    });
    s.addEventListener('pointerleave', hide);
    s.addEventListener('blur', hide);
    s.addEventListener('keydown', e => {
      const j = keyNav(e, cur < 0 ? n - 1 : cur, n);
      if (j == null || !geo) return;
      e.preventDefault();
      const r = s.getBoundingClientRect();
      show(j, r.left + geo.x(j), r.top + geo.mt + 20);
    });
    return m;
  }

  /* ---------- HTML rows: bars, bullets (bar + budget tick), dumbbells ---------- */
  function rows(el, items, o = {}) {
    const max = o.max || Math.max(...items.map(r => Math.max(r.value || 0, r.tick || 0)), 1e-9);
    el.innerHTML = `<div class="rows${o.dumbbell ? ' db' : ''}">` + items.map((r, k) => {
      let tr;
      if (o.dumbbell) {
        const a = r.a / max * 100, b = r.b / max * 100;
        tr = `<div class="ln" style="left:${Math.min(a, b)}%;width:${Math.abs(a - b)}%"></div>` +
          `<div class="dot" style="left:${a}%;background:${o.aColor}"></div><div class="dot" style="left:${b}%;background:${o.bColor}"></div>`;
      } else {
        tr = `<div class="br grow" style="width:${Math.max(0.4, (r.value || 0) / max * 100)}%;background:${r.color || o.color || 'var(--c2)'}"></div>` +
          (r.tick != null ? `<div class="tk" style="left:calc(${r.tick / max * 100}% - 1px)"></div>` : '');
      }
      return `<div class="row" data-k="${k}"><div class="nm">${r.href ? `<a href="${esc(r.href)}">${esc(r.label)}</a>` : esc(r.label)}${r.tag ? `<span class="tag">${esc(r.tag)}</span>` : ''}${r.sub ? `<small>${esc(r.sub)}</small>` : ''}</div>` +
        `<div class="tr">${tr}</div><div class="vl">${r.valueHtml || esc(r.valueText)}${r.subValue ? `<small>${r.subValue}</small>` : ''}</div></div>`;
    }).join('') + '</div>';
    if (o.tip) el.querySelectorAll('.row').forEach(row => {
      const r = items[+row.dataset.k];
      row.addEventListener('pointermove', e => tipShow(o.tip(r), e.clientX, e.clientY));
      row.addEventListener('pointerleave', tipHide);
    });
  }

  /* ---------- small multiples of columns sharing one y scale ---------- */
  function multiples(el, items, o) {
    el.innerHTML = '<div class="mult">' + items.map((it, k) =>
      `<div class="card"><h3>${it.href ? `<a href="${esc(it.href)}">${esc(it.title)}</a>` : esc(it.title)}<span>${esc(it.right || '')}</span></h3><div class="fig mini" data-k="${k}"></div></div>`).join('') + '</div>';
    el.querySelectorAll('.fig').forEach(f => {
      const it = items[+f.dataset.k];
      columns(f, { labels: o.labels, stacks: [{ name: o.barName, color: o.color, values: it.values }], line: it.line ? { name: o.lineName, color: 'var(--ink)', values: it.line } : null,
        partial: o.partial, ymax: o.ymax, mini: true, ml: 44, fmt: o.fmt, tickFmt: o.tickFmt, ticks: 2, aria: `${it.title}: ${o.barName} by month` });
    });
  }

  /* ---------- calendar heatmap (sequential, one hue) ---------- */
  function calendar(el, days, o = {}) {
    const byDate = new Map(days);
    const years = [...new Set(days.map(d => d[0].slice(0, 4)))].sort();
    const vals = days.map(d => d[1]).filter(v => v > 0).sort((a, b) => a - b);
    const q = p => vals[Math.min(vals.length - 1, Math.floor(p * (vals.length - 1)))];
    const cuts = [q(.2), q(.4), q(.6), q(.8), q(.95)];
    const mix = [14, 30, 48, 66, 84, 100];
    const binOf = v => { let b = 0; while (b < cuts.length && v > cuts[b]) b++; return b; };
    const color = b => `color-mix(in srgb, var(--c2) ${mix[b]}%, var(--bg))`;
    let geo = null;
    const m = mount(el, (s, W) => {
      const ml = 34, gap = 2, cell = Math.max(5, Math.floor((W - ml) / 53) - gap), step = cell + gap;
      const blockH = 7 * step + 24, H = years.length * blockH + 6;
      if (Math.abs(el.clientHeight - H) > 1) { el.style.height = H + 'px'; el.style.minHeight = H + 'px'; }
      let g = '';
      const pos = [];
      years.forEach((yr, yi) => {
        const top = yi * blockH + 18;
        g += `<text class="strong" x="0" y="${top - 6}">${yr}</text>`;
        ['Mon', 'Wed', 'Fri'].forEach((d, k) => { g += `<text x="0" y="${top + (k * 2) * step + cell - 1}" font-size="12">${d}</text>`; });
        const jan1 = new Date(Date.UTC(+yr, 0, 1)), off = (jan1.getUTCDay() + 6) % 7;
        for (let t = Date.UTC(+yr, 0, 1); t < Date.UTC(+yr + 1, 0, 1); t += 864e5) {
          const dt = new Date(t), iso = dt.toISOString().slice(0, 10), doy = Math.round((t - jan1) / 864e5);
          const wk = Math.floor((doy + off) / 7), wd = (dt.getUTCDay() + 6) % 7;
          const xx = ml + wk * step, yy = top + wd * step;
          const v = byDate.get(iso);
          const fill = v == null ? 'transparent' : v <= 0 ? 'var(--grid)' : color(binOf(v));
          g += `<rect x="${xx}" y="${yy}" width="${cell}" height="${cell}" rx="2" fill="${fill}"${v == null ? ' stroke="var(--grid)"' : ''}/>`;
          if (v != null) pos.push({ x: xx, y: yy, iso, v });
          if (dt.getUTCDate() === 1 && wd < 7) g += dt.getUTCMonth() % 3 === 0 && W > 520 ? `<text x="${xx}" y="${top + 7 * step + 12}" font-size="12">${MON[dt.getUTCMonth()]}</text>` : '';
        }
      });
      s.innerHTML = g;
      geo = { pos, cell };
    }, o.aria);
    const s = m.svg;
    s.setAttribute('tabindex', '0');
    s.addEventListener('pointermove', e => {
      if (!geo) return;
      const r = s.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
      const hit = geo.pos.find(p => px >= p.x - 1 && px <= p.x + geo.cell + 1 && py >= p.y - 1 && py <= p.y + geo.cell + 1);
      if (!hit) return tipHide();
      tipShow(tipHtml(dlab(hit.iso), [{ color: color(binOf(hit.v)), name: o.name || 'API cost', value: money(hit.v) }], o.note ? o.note(hit.iso) : null), e.clientX, e.clientY);
    });
    s.addEventListener('pointerleave', tipHide);
    return { cuts, color, mix };
  }

  /* ---------- the network map of model switches ---------- */
  function metro(el, linesIn, o) {
    const t0 = Date.parse(o.start), t1 = Date.parse(o.end);
    let geo = null;
    const m = mount(el, (s, W, H) => {
      const ml = 168, mr = 18, mt = 34, mb = 14;
      const rowH = (H - mt - mb) / linesIn.length;
      const x = d => ml + (W - ml - mr) * (Date.parse(d) - t0) / (t1 - t0);
      let g = '';
      for (let yr = 2025; yr <= 2026; yr++) for (const mo of [0, 3, 6, 9]) {
        const d = `${yr}-${String(mo + 1).padStart(2, '0')}-01`, xx = x(d);
        g += `<line class="gl" x1="${xx}" x2="${xx}" y1="${mt - 8}" y2="${H - mb}"/><text x="${xx}" y="${mt - 14}" text-anchor="middle">${MON[mo]}${mo === 0 ? ' ' + yr : ''}</text>`;
      }
      const xe = x(o.through);
      g += `<line class="ax" x1="${xe}" x2="${xe}" y1="${mt - 8}" y2="${H - mb}"/>`;
      const pts = [];
      linesIn.forEach((ln, k) => {
        const yy = mt + rowH * (k + .5), col = o.color(ln.vendor), first = ln.stations[0].date;
        g += `<text class="strong" x="0" y="${yy - 3}">${esc(ln.label)}</text><text x="0" y="${yy + 13}" font-size="12">${esc(ln.vendor)}</text>`;
        g += `<line x1="${x(first)}" x2="${xe}" y1="${yy}" y2="${yy}" stroke="${col}" stroke-width="7" stroke-linecap="round"/>`;
        const lane = [-1e9, -1e9];  // right edge of the last label above (0) and below (1) the line
        ln.stations.forEach(st => {
          const xx = x(st.date);
          const name = stripVendor(st.model);
          const price = st.img ? `$${+st.img.toFixed(3)}/img` : st.out ? `$${+st.in.toFixed(3)}/$${+st.out.toFixed(2)}` : `$${+st.in.toFixed(3)} in`;
          let pick = null;
          for (const full of [true, false]) {
            for (const L of [0, 1]) {
              const w = name.length * 6.9 + (full ? (price.length + 1) * 6.3 : 0) + 4;
              let s0 = xx - 4, e0 = xx - 4 + w;
              if (e0 > W - mr) { s0 = xx + 4 - w; e0 = xx + 4; }
              if (s0 > lane[L] + 8) { pick = { full, L, s0, e0 }; break; }
            }
            if (pick) break;
          }
          g += `<circle cx="${xx}" cy="${yy}" r="6.5" fill="var(--bg)" stroke="${col}" stroke-width="3.5"/>`;
          if (pick) {
            lane[pick.L] = pick.e0;
            const atEnd = pick.s0 < xx - 4;
            g += `<text class="lab" x="${atEnd ? xx + 4 : xx - 4}" y="${pick.L ? yy + 22 : yy - 12}" text-anchor="${atEnd ? 'end' : 'start'}" font-size="12"><tspan class="strong">${esc(name)}</tspan>${pick.full ? ' ' + esc(price) : ''}</text>`;
          }
          pts.push({ x: xx, y: yy, st, ln });
        });
      });
      s.innerHTML = g;
      geo = { pts };
    }, o.aria);
    const s = m.svg;
    s.setAttribute('tabindex', '0');
    s.addEventListener('pointermove', e => {
      if (!geo) return;
      const r = s.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
      let best = null, bd = 18;
      for (const p of geo.pts) { const dd = Math.hypot(p.x - px, p.y - py); if (dd < bd) { bd = dd; best = p; } }
      if (!best) return tipHide();
      const st = best.st;
      const rowsT = st.img ? [{ name: 'Price per image', value: '$' + st.img }] :
        [{ name: 'Input per 1M tokens', value: '$' + st.in }, { name: 'Output per 1M tokens', value: '$' + st.out }];
      tipShow(tipHtml(st.model, rowsT, [['Slot', best.ln.label], ['In use', `${dlab(st.date)} to ${dlab(st.last)}`]]), e.clientX, e.clientY);
    });
    s.addEventListener('pointerleave', tipHide);
    return m;
  }

  /* ---------- HTML bits ---------- */
  function legend(el, items) {
    el.innerHTML = items.map(it => `<li><i class="${it.kind === 'line' ? 'ln' : it.kind === 'station' ? 'st' : it.kind === 'dot' ? 'dt' : ''}" style="${it.kind === 'station' ? 'border-color' : 'background'}:${it.color}"></i>${esc(it.name)}</li>`).join('');
  }
  function kpis(el, items) {
    el.innerHTML = items.map(k => `<div class="kpi"><span class="l">${esc(k.label)}</span><b>${esc(k.value)}</b><span class="d">${k.deltaHtml || esc(k.delta || '')}</span></div>`).join('');
  }
  function delta(v, goodWhenDown, text) {
    if (v == null || !isFinite(v)) return '';
    const up = v > 0, cls = (up && goodWhenDown) || (!up && goodWhenDown === false) ? 'up' : (goodWhenDown == null ? '' : 'down');
    const arrow = up ? '▲' : '▼';
    return `<span class="${cls}">${arrow} ${esc(spct(v, Math.abs(v) < 0.1 ? 1 : 0).replace(/^[+−]/, ''))}</span> ${esc(text || '')}`;
  }
  function segbars(el, items) {
    el.innerHTML = items.map(it => `<div class="sbr">${it.label || it.right ? `<div class="bar-top"><h3>${it.href ? `<a href="${esc(it.href)}">${esc(it.label)}</a>` : esc(it.label)}</h3>${it.right ? `<span class="note">${esc(it.right)}</span>` : ''}</div>` : ''}<div class="segbar" role="img" aria-label="${esc((it.label ? it.label + ': ' : '') + it.parts.map(p => p.name + ' ' + pct(p.share)).join(', '))}">` +
      it.parts.filter(p => p.share > 0.0005).map(p => `<div class="${p.dark ? 'dk' : ''}" style="flex:${p.share} 1 0;background:${p.color}" title="${esc(p.name + ' ' + pct(p.share, 1))}">${p.share >= 0.09 ? esc(pct(p.share)) : ''}</div>`).join('') + '</div></div>').join('');
  }
  function table(el, cols, data, o = {}) {
    el.innerHTML = `<div class="scroll"><table class="${o.stack ? 'stack' : ''}"><thead><tr>${cols.map(c => `<th class="${c.num ? 'n' : ''}">${esc(c.label)}</th>`).join('')}</tr></thead><tbody>` +
      data.map(r => `<tr>${cols.map(c => `<td class="${c.num ? 'n' : ''}" data-l="${esc(c.label)}">${c.html ? c.html(r) : esc(c.fmt ? c.fmt(r[c.key], r) : r[c.key])}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';
  }
  function seg(el, options, initial, onChange, store) {
    let cur = initial;
    if (store) { try { const v = localStorage.getItem(store); if (v && options.some(p => p.id === v)) cur = v; } catch (e) { /* storage unavailable */ } }
    el.className = 'seg';
    el.setAttribute('role', 'radiogroup');
    el.innerHTML = options.map(p => `<button type="button" role="radio" data-id="${esc(p.id)}" aria-checked="${p.id === cur}" tabindex="${p.id === cur ? 0 : -1}">${esc(p.label)}</button>`).join('');
    const pick = (id, focus) => {
      cur = id;
      el.querySelectorAll('button').forEach(b => { const on = b.dataset.id === id; b.setAttribute('aria-checked', on); b.tabIndex = on ? 0 : -1; if (on && focus) b.focus(); });
      if (store) { try { localStorage.setItem(store, id); } catch (e) { /* storage unavailable */ } }
      onChange(id);
    };
    el.addEventListener('click', e => { const b = e.target.closest('button'); if (b) pick(b.dataset.id); });
    el.addEventListener('keydown', e => {
      const ids = options.map(p => p.id), i = ids.indexOf(cur);
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); pick(ids[(i + 1) % ids.length], true); }
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); pick(ids[(i - 1 + ids.length) % ids.length], true); }
    });
    onChange(cur);
  }
  function stamp() {
    document.querySelectorAll('[data-through]').forEach(n => { n.textContent = 'Mock data to ' + dlab(D.meta.through); });
    const k = D.complete.length - 1;
    if (!D.complete[k]) document.querySelectorAll('[data-partial]').forEach(n => { n.textContent += ` ${mlab(D.months[k]).split(' ')[0]} is month to date.`; });
  }

  window.AI = { D, MON, esc, nf, money, tickMoney, tokens, pct, spct, mlab, dlab, stripVendor, tipShow, tipHide, tipHtml,
    columns, lines, rows, multiples, calendar, metro, legend, kpis, delta, segbars, table, seg, stamp };
})();
