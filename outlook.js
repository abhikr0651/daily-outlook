(() => {
// Each part is saved as one text table: a header line, then rows, with | between cells.
for (const [id, title, description] of [
  ['quotes', 'Market figures', 'Closes, yields and rates. The source column names where each came from.'],
  ['history', 'Chart history', 'Daily closes behind the two charts.'],
  ['macro', 'Economic indicators', 'Latest two months of each indicator, from MoSPI.'],
  ['news', 'Headlines and outlook', 'Headlines from the linked publishers, policy summaries and the outlook.'],
  ['radar', 'Macro and rates', 'Rates, credit, liquidity, funds and metals. The source column names where each came from.'],
  ['trend', 'Trends over a year', 'Credit yields once a week, Gold and Silver every day, behind the Macro and rates charts.'],
  ['moves', 'Policy rate moves', 'RBI repo and Fed target changes, behind the policy rate chart.']]) dash.calc(id, {inputs: ['saved_' + id], title, description, fn: (saved) => {
    const [head, ...body] = (saved[0]?.table ?? '').split('\n').map(line => line.split('|'));
    return body.map(cells => Object.fromEntries(head.map((k, i) => [k, cells[i] || null])));
  }});
const day = d3.utcParse('%Y-%m-%d'), dm = d3.utcFormat('%-d %b'), my = d3.utcFormat('%b %y');
const num = (v, p) => (+v).toLocaleString('en-IN', {minimumFractionDigits: p, maximumFractionDigits: p});
const signed = v => (+v > 0 ? '+' : +v < 0 ? '−' : '') + Math.abs(+v).toFixed(2);
// Working days: weekends and the exchange holidays saved with the chart history are left out. Shared with the other scripts.
window.DAYS = (() => {
  const iso = d => d.toISOString().slice(0, 10), next = d => new Date(+d + 864e5), read = d3.utcParse('%Y-%m-%d'), ist = o => new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Kolkata', ...o}).format(new Date());
  const today = () => ist({year: 'numeric', month: '2-digit', day: '2-digit'});
  const closed = () => { const h = dash.data('history'); return new Set(h.status === 'ok' ? h.data.filter(r => r.series === 'Market holiday').map(r => r.date) : []); };
  const work = (d, off) => d.getUTCDay() % 6 > 0 && !off.has(iso(d));
  // Working days that have ended since a date.
  const missed = s => { const off = closed(), end = today(); let n = 0; for (let d = next(read(s)); iso(d) < end; d = next(d)) n += work(d, off); return n; };
  // The first refresh of the day is due before 10:00.
  const late = run => { const off = closed(), now = today(), day = iso(new Date(+new Date(run) + 198e5)); return day < now && work(read(now), off) && +ist({hour: '2-digit', hour12: false}) % 24 > 9 ? 'today' : missed(day) > 0 ? 'before' : ''; };
  const stale = r => !!r.asof && missed(r.asof) > +r.max_missed;
  // The previous close: the date that most market figures carry. A figure from another day says so under its name.
  const basis = () => { const q = dash.data('quotes'), n = {}; if (q.status !== 'ok') return ''; for (const r of q.data) if (r.value && r.asof) n[r.asof] = (n[r.asof] || 0) + 1; return Object.keys(n).sort((a, b) => n[b] - n[a] || (a < b ? 1 : -1))[0] || ''; };
  const off = r => r.value && r.asof && r.asof !== basis() ? `as of ${d3.utcFormat('%-d %b')(read(r.asof))}${stale(r) ? ', stale' : ''}` : '';
  return {missed, late, stale, basis, off};
})();
const full = d3.utcFormat('%-d %B %Y');
dash.draw('basis', el => { const d = day(window.DAYS.basis()); el.textContent = d ? full(d) : '—'; });
for (const id of ['asof', 'asof-liquidity', 'asof-debt', 'asof-precious']) dash.draw(id, el => { const d = dash.data('quotes').status === 'ok' && day(window.DAYS.basis()); el.textContent = d ? `(as of previous close, ${full(d)})` : ''; });
dash.draw('refreshed', el => {
  const q = dash.data('quotes'), s = q.status === 'ok' && q.data[0] && q.data[0].run_at;
  if (!s) { el.textContent = '—'; return; }
  const late = window.DAYS.late(s);
  el.style.color = late ? '#ffd48a' : '';
  el.textContent = (late === 'today' ? 'Not refreshed yet today. Last refreshed ' : late ? 'A daily refresh was missed. Last refreshed ' : 'Page refreshed ') + new Intl.DateTimeFormat('en-IN', {timeZone: 'Asia/Kolkata', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false}).format(new Date(s)) + ' IST';
});
const cell = (tr, t, c) => { const td = tr.insertCell(); td.textContent = t; if (c) td.className = c; return td; };
const failRow = (tb, n, status) => { tb.replaceChildren(); if (status === 'loading') return; const td = tb.insertRow().insertCell(); td.colSpan = n; td.textContent = 'This data could not be loaded.'; };
for (const block of ['gsec', 'yields', 'india', 'global', 'commodities']) dash.draw('t-' + block, tb => {
  const q = dash.data('quotes');
  if (q.status !== 'ok') return failRow(tb, 3, q.status);
  tb.replaceChildren();
  for (const r of q.data.filter(r => r.block === block)) {
    const tr = tb.insertRow(); tr.dataset.key = r.name;
    const a = cell(tr, r.name), late = window.DAYS.off(r);
    for (const [t, c] of [[r.value ? r.detail : r.note], [late, 'do-stale']]) if (t) { const s = document.createElement('small'); s.textContent = t; if (c && window.DAYS.stale(r)) s.className = c; a.append(s); }
    cell(tr, r.value ? num(r.value, block === 'global' ? 0 : 2) : '—');
    const c = r.change === null || r.change === '' ? null : +r.change;
    cell(tr, c === null ? '—' : signed(c), c && r.change_unit === '%' ? (c > 0 ? 'do-up' : 'do-down') : '');
  }
});
dash.draw('t-macro', tb => {
  const q = dash.data('macro');
  if (q.status !== 'ok') return failRow(tb, 3, q.status);
  tb.replaceChildren();
  for (const r of q.data) {
    const tr = tb.insertRow(); tr.dataset.key = r.indicator; cell(tr, r.indicator);
    for (const k of ['prior', 'latest']) {
      const td = cell(tr, r[k] ? (+r[k]).toFixed(2) + '%' : '—'), d = day(r[k + '_month'] || '');
      if (d) { const s = document.createElement('small'); s.textContent = my(d); td.append(s); }
    }
  }
});
for (const kind of ['debt', 'domestic', 'international', 'core', 'reit', 'rbi', 'fed']) dash.draw('n-' + kind, el => {
  const q = dash.data('news'); el.replaceChildren();
  if (q.status === 'loading') return;
  const rows = q.status === 'ok' ? q.data.filter(r => r.kind === kind) : [];
  if (!rows.length) { const p = document.createElement('p'); p.textContent = q.status === 'ok' ? (kind === 'reit' ? 'No new REIT or InvIT news since the last outlook.' : 'No items to show at the moment.') : 'This text could not be loaded.'; el.append(p); return; }
  for (const r of rows) {
    const a = document.createElement('article');
    if (r.headline) { const h = document.createElement('h3'); h.textContent = r.headline; a.append(h); }
    const p = document.createElement('p'); p.textContent = r.body; a.append(p);
    const ok = /^https?:\/\//.test(r.link || ''), l = document.createElement(ok ? 'a' : 'span');
    if (ok) { l.href = r.link; l.target = '_blank'; l.rel = 'noopener'; }
    l.textContent = r.source; a.append(l); el.append(a);
  }
});
const series = n => { const h = dash.data('history'); return h.status === 'ok' ? h.data.filter(r => r.series === n && r.value).map(r => ({d: day(r.date), v: +r.value, l: r.label})) : []; };
dash.draw('gsecnote', el => { const p = series('India 10 yr'), w = p.filter(q => q.l === 'weekly').pop(); el.textContent = w ? `: weekly to ${dm(w.d)}, daily closes after that` : ', daily closes'; });
const chart = (name, s, dp, label) => dash.draw(name, el => {
  const h = dash.data('history');
  if (h.status === 'loading') return;
  el.classList.remove('dash-skeleton'); el.replaceChildren();
  const pts = series(s);
  if (pts.length < 2) { const p = document.createElement('p'); p.textContent = 'This chart has no data in the latest refresh.'; el.append(p); return; }
  const W = Math.max(240, el.clientWidth - 28), H = 218, fmt = v => v.toLocaleString('en-IN', {minimumFractionDigits: dp, maximumFractionDigits: dp});
  const last = pts[pts.length - 1];
  const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img')
    .attr('aria-label', `${label}, ${full(pts[0].d)} to ${full(last.d)}, from ${fmt(pts[0].v)} to ${fmt(last.v)}`);
  const y = d3.scaleLinear().domain(d3.extent(pts, p => p.v)).nice(4).range([H - 28, 26]);
  const ticks = y.ticks(4), probe = svg.append('text'); let left = 0;
  for (const t of ticks) { probe.text(fmt(t)); left = Math.max(left, probe.node().getComputedTextLength()); }
  probe.text(fmt(last.v)); const right = probe.node().getComputedTextLength() * 1.08 + 12; probe.remove(); left += 10;
  const x = d3.scaleUtc().domain(d3.extent(pts, p => p.d)).range([left, W - right]);
  for (const t of ticks) {
    svg.append('line').attr('x1', left).attr('x2', W - right).attr('y1', y(t)).attr('y2', y(t)).style('stroke', 'var(--cds-chart-grid)');
    svg.append('text').attr('x', left - 8).attr('y', y(t) + 4).attr('text-anchor', 'end').text(fmt(t));
  }
  for (const t of x.ticks(W < 420 ? 3 : 6)) if (x(t) > left + 14 && x(t) < W - right + 4) svg.append('text').attr('x', x(t)).attr('y', H - 6).attr('text-anchor', 'middle').text(my(t));
  svg.append('path').attr('d', d3.line().x(p => x(p.d)).y(p => y(p.v))(pts)).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 2).style('stroke-linejoin', 'round');
  svg.append('circle').attr('cx', x(last.d)).attr('cy', y(last.v)).attr('r', 4).style('fill', dash.colors[0]);
  svg.append('text').attr('x', x(last.d) + 8).attr('y', y(last.v) + 4).style('fill', 'var(--color-fg)').style('font-weight', 600).text(fmt(last.v));
  const rule = svg.append('line').attr('y1', 20).attr('y2', H - 28).style('stroke', 'var(--cds-chart-reference)').style('display', 'none');
  const dot = svg.append('circle').attr('r', 4).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 2).style('display', 'none');
  const tip = document.createElement('div'); tip.className = 'do-tip'; tip.hidden = true; el.append(tip);
  svg.on('pointermove pointerdown', e => {
    const mx = d3.pointer(e)[0], p = d3.least(pts, q => Math.abs(x(q.d) - mx));
    rule.style('display', null).attr('x1', x(p.d)).attr('x2', x(p.d)); dot.style('display', null).attr('cx', x(p.d)).attr('cy', y(p.v));
    tip.hidden = false; tip.textContent = `${d3.utcFormat('%-d %b %Y')(p.d)}: ${fmt(p.v)}${p.l ? ' (' + p.l + ')' : ''}`;
    tip.style.left = Math.max(4, Math.min(x(p.d) + 24, el.clientWidth - tip.offsetWidth - 4)) + 'px';
  }).on('pointerleave', () => { tip.hidden = true; rule.style('display', 'none'); dot.style('display', 'none'); });
});
chart('chartgsec', 'India 10 yr', 2, 'India 10-year benchmark yield in percent');
chart('chartnifty', 'Nifty 50', 0, 'Nifty 50 daily close');
})();
