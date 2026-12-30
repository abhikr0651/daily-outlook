(() => {
// Each part is saved as one text table: a header line, then rows, with | between cells.
for (const [id, title, description] of [
  ['quotes', 'Market figures', 'Closes, yields and rates. The source column names where each came from.'],
  ['history', 'Chart history', 'Daily closes behind the two charts.'],
  ['macro', 'Economic indicators', 'Latest two months of each indicator, from MoSPI.'],
  ['news', 'Headlines and outlook', 'Headlines from the linked publishers, policy summaries and the outlook.'],
  ['radar', 'Macro and rates', 'Rates, credit, liquidity, funds and metals. The source column names where each came from.'],
  ['trend', 'Weekly trends', 'One value a week for a year, behind the Macro and rates charts.'],
  ['moves', 'Policy rate moves', 'RBI repo and Fed target changes, behind the policy rate chart.']]) dash.calc(id, {inputs: ['saved_' + id], title, description, fn: (saved) => {
    const [head, ...body] = (saved[0]?.table ?? '').split('\n').map(line => line.split('|'));
    return body.map(cells => Object.fromEntries(head.map((k, i) => [k, cells[i] || null])));
  }});
const day = d3.utcParse('%Y-%m-%d'), dm = d3.utcFormat('%-d %b'), my = d3.utcFormat('%b %y');
const show = s => { const d = day(s || ''); return d ? dm(d) : '—'; };
const num = (v, p) => v === null || v === '' || v === undefined ? null : (+v).toLocaleString('en-IN', {minimumFractionDigits: p, maximumFractionDigits: 4});
const signed = v => (+v > 0 ? '+' : +v < 0 ? '−' : '') + Math.abs(+v);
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
  return {missed, late, stale: r => !!r.asof && missed(r.asof) > +r.max_missed};
})();
const quote = n => { const q = dash.data('quotes'); return q.status === 'ok' ? q.data.find(r => r.name === n) : null; };
const say = (name, n, f) => dash.draw(name, el => { const r = quote(n); el.textContent = r && r.value ? f(r) : '—'; });
say('niftyverb', 'Nifty 50', r => r.detail ? 'was at' : 'closed at'); say('nifty', 'Nifty 50', r => num(r.value, 2)); say('niftychg', 'Nifty 50', r => signed(r.change));
say('in10', 'India 10 yr benchmark', r => num(r.value, 2)); say('us10', 'United States', r => num(r.value, 2));
const onDay = d3.utcFormat('%-d %B');
for (const [id, n] of [['niftyon', 'Nifty 50'], ['in10on', 'India 10 yr benchmark'], ['us10on', 'United States']]) say(id, n, r => r.asof ? onDay(day(r.asof)) : '—');
dash.draw('refreshed', el => {
  const q = dash.data('quotes'), s = q.status === 'ok' && q.data[0] && q.data[0].run_at;
  if (!s) { el.textContent = '—'; return; }
  const late = window.DAYS.late(s), n = quote('Nifty 50');
  el.style.color = late ? '#ffd48a' : '';
  el.textContent = (late === 'today' ? 'Not refreshed yet today. Last refreshed ' : late ? 'A daily refresh was missed. Last refreshed ' : 'Page refreshed ') + new Intl.DateTimeFormat('en-IN', {timeZone: 'Asia/Kolkata', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false}).format(new Date(s)) + ' IST' + (n && n.asof && !n.detail ? `. Last market close: ${onDay(day(n.asof))}` : '');
});
const cell = (tr, t, c) => { const td = tr.insertCell(); td.textContent = t; if (c) td.className = c; return td; };
const failRow = (tb, n, status) => { tb.replaceChildren(); if (status === 'loading') return; const td = tb.insertRow().insertCell(); td.colSpan = n; td.textContent = 'This data could not be loaded.'; };
for (const block of ['gsec', 'yields', 'india', 'global']) dash.draw('t-' + block, tb => {
  const q = dash.data('quotes');
  if (q.status !== 'ok') return failRow(tb, 4, q.status);
  tb.replaceChildren();
  for (const r of q.data.filter(r => r.block === block)) {
    const tr = tb.insertRow(); tr.dataset.key = r.name;
    const a = cell(tr, r.name), sub = r.value ? r.detail : r.note;
    if (sub) { const s = document.createElement('small'); s.textContent = sub; a.append(s); }
    cell(tr, r.value ? num(r.value, 2) : '—');
    const c = r.change === null || r.change === '' ? null : +r.change;
    cell(tr, c === null ? '—' : signed(c), c && r.change_unit === '%' ? (c > 0 ? 'do-up' : 'do-down') : '');
    const stale = window.DAYS.stale(r);
    const td = cell(tr, show(r.asof));
    if (stale) { const s = document.createElement('small'); s.className = 'do-stale'; s.textContent = 'Stale'; td.append(s); }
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
for (const kind of ['debt', 'domestic', 'international', 'core', 'reit', 'rbi', 'fed', 'view_fi', 'view_gold', 'view_silver']) dash.draw('n-' + kind, el => {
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
for (const [name, s] of [['gsecdate', 'India 10 yr'], ['niftydate', 'Nifty 50']]) dash.draw(name, el => { const p = series(s); el.textContent = p.length ? dm(p[p.length - 1].d) : '—'; });
const chart = (name, s, dp, label) => dash.draw(name, el => {
  const h = dash.data('history');
  if (h.status === 'loading') return;
  el.classList.remove('dash-skeleton'); el.replaceChildren();
  const pts = series(s);
  if (pts.length < 2) { const p = document.createElement('p'); p.textContent = 'This chart has no data in the latest refresh.'; el.append(p); return; }
  const W = Math.max(240, el.clientWidth - 28), H = 218, fmt = v => v.toLocaleString('en-IN', {minimumFractionDigits: dp, maximumFractionDigits: dp});
  const last = pts[pts.length - 1];
  const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img')
    .attr('aria-label', `${label}, ${dm(pts[0].d)} to ${dm(last.d)}, from ${fmt(pts[0].v)} to ${fmt(last.v)}`);
  const y = d3.scaleLinear().domain(d3.extent(pts, p => p.v)).nice(4).range([H - 28, 26]);
  const ticks = y.ticks(4), probe = svg.append('text'); let left = 0;
  for (const t of ticks) { probe.text(fmt(t)); left = Math.max(left, probe.node().getComputedTextLength()); }
  probe.remove(); left += 10;
  const x = d3.scaleUtc().domain(d3.extent(pts, p => p.d)).range([left, W - 26]);
  for (const t of ticks) {
    svg.append('line').attr('x1', left).attr('x2', W).attr('y1', y(t)).attr('y2', y(t)).style('stroke', 'var(--cds-chart-grid)');
    svg.append('text').attr('x', left - 8).attr('y', y(t) + 4).attr('text-anchor', 'end').text(fmt(t));
  }
  const n = W < 420 ? 3 : 5;
  for (let i = 0; i < n; i++) { const p = pts[Math.round(i * (pts.length - 1) / (n - 1))]; svg.append('text').attr('x', x(p.d)).attr('y', H - 6).attr('text-anchor', i ? 'middle' : 'start').text(dm(p.d)); }
  svg.append('path').attr('d', d3.line().x(p => x(p.d)).y(p => y(p.v))(pts)).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 2).style('stroke-linejoin', 'round');
  svg.append('circle').attr('cx', x(last.d)).attr('cy', y(last.v)).attr('r', 4).style('fill', dash.colors[0]);
  svg.append('text').attr('x', W - 2).attr('y', Math.max(14, y(last.v) - 11)).attr('text-anchor', 'end').style('fill', 'var(--color-fg)').style('font-weight', 600).text(fmt(last.v));
  const rule = svg.append('line').attr('y1', 20).attr('y2', H - 28).style('stroke', 'var(--cds-chart-reference)').style('display', 'none');
  const dot = svg.append('circle').attr('r', 4).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 2).style('display', 'none');
  const tip = document.createElement('div'); tip.className = 'do-tip'; tip.hidden = true; el.append(tip);
  svg.on('pointermove pointerdown', e => {
    const mx = d3.pointer(e)[0], p = d3.least(pts, q => Math.abs(x(q.d) - mx));
    rule.style('display', null).attr('x1', x(p.d)).attr('x2', x(p.d)); dot.style('display', null).attr('cx', x(p.d)).attr('cy', y(p.v));
    tip.hidden = false; tip.textContent = `${dm(p.d)}: ${fmt(p.v)}${p.l ? ' (' + p.l + ')' : ''}`;
    tip.style.left = Math.max(4, Math.min(x(p.d) + 24, el.clientWidth - tip.offsetWidth - 4)) + 'px';
  }).on('pointerleave', () => { tip.hidden = true; rule.style('display', 'none'); dot.style('display', 'none'); });
});
chart('chartgsec', 'India 10 yr', 2, 'India 10-year benchmark yield in percent');
chart('chartnifty', 'Nifty 50', 0, 'Nifty 50 daily close');
})();
