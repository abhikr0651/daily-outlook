// The "Macro and rates" tab: rates, policy, credit, liquidity, funds and metals, from the radar, trend and moves tables.
// PULSE holds the parts the PDF report shares with the page.
window.PULSE = (() => {
  const day = d3.utcParse('%Y-%m-%d'), dmy = d3.utcFormat('%-d %b %Y'), my = d3.utcFormat('%b %Y');
  const rows = id => { const q = dash.data(id); return q.status === 'ok' ? q.data || [] : []; };
  const has = v => v !== null && v !== undefined && v !== '';
  const n = (v, a, b = a) => Math.abs(+v).toLocaleString('en-IN', {minimumFractionDigits: a, maximumFractionDigits: b});
  const sign = v => +v > 0 ? '+' : +v < 0 ? '−' : '';
  const pc = v => has(v) ? (+v < 0 ? '−' : '') + n(v, 2) + '%' : '—';
  const cr = v => Math.abs(+v) >= 1e5 ? `₹${n(v / 1e5, 2)} lakh cr` : `₹${n(v, 2)} cr`;
  const value = r => !has(r.value) ? '—' : r.unit === '%' ? (/-/.test(r.value.slice(1)) ? r.value.replace('-', '–') + '%' : pc(r.value))
    : (+r.value < 0 ? '−' : '') + (r.unit === '₹ cr' ? cr(r.value) : r.unit === 'US$ bn' ? `$${n(r.value, 2)} bn` : r.unit === '$/oz' ? '$' + n(r.value, 2) : '₹' + n(r.value, 2));
  const move = (r, k) => !has(r[k]) ? '—' : sign(r[k]) + (r.chg === '₹ cr' ? cr(r[k]) : r.chg === 'US$ bn' ? `$${n(r[k], 2)} bn` : r.chg === '%' ? n(r[k], 2) + '%' : n(r[k], 2));
  const stale = r => window.DAYS.stale(r);
  const quarter = s => { const d = day(s || ''); return d ? `${d3.utcFormat('%b')(d)}–${d3.utcFormat('%b %Y')(d3.utcMonth.offset(d, 2))}` : ''; };
  const of = section => rows('radar').filter(r => r.section === section);
  const top = v => +String(v).split('-').pop();
  // Every table as heads and rows of cells, so the page and the PDF always agree. A cell is text, or {t: text, s: small text, w: warn}.
  // Under a name: its note, and the date of a figure that is not from the previous close.
  const under = (r, note = '') => ({s: [note, window.DAYS.off(r)].filter(Boolean).join('; '), w: stale(r) && has(r.value)});
  const T = {
    banks: () => ({heads: ['Central bank', 'Policy rate', 'Last change', 'Next decision', '10-year yield', 'Bps (change from previous close)'], rows: of('cb').map(r => {
      const y = rows('quotes').find(q => q.name === ({'Euro area': 'Germany', India: 'India 10 yr benchmark'}[r.name] || r.name)) || {};
      return [{t: r.name, s: r.detail}, value(r), {t: has(r.d1) ? `${sign(r.d1)}${n(r.d1, 0)} bps` : '—', s: r.asof ? dmy(day(r.asof)) : ''}, has(r.prior_asof) ? dmy(day(r.prior_asof)) : '—', {t: pc(y.value), s: window.DAYS.off(y)}, has(y.change) ? sign(y.change) + n(y.change, 2) : '—'];
    })}),
    inflation: () => ({heads: ['Economy', 'Previous', 'Latest'], rows: of('cpi').map(r => [r.name, {t: pc(r.prior), s: has(r.prior) ? my(day(r.prior_asof)) : ''}, {t: pc(r.value), s: has(r.value) ? my(day(r.asof)) + (stale(r) ? ', stale' : '') : ''}])}),
    policy: () => ({heads: ['Policy rate', 'Now', 'Last move', 'A year ago', '1-year change'], rows: of('policy').map(r => [{t: r.name, s: r.detail === 'US' ? 'United States' : r.detail}, value(r), {t: has(r.d1) ? `${sign(r.d1)}${n(r.d1, 0)} bps` : '—', s: r.asof ? dmy(day(r.asof)) : ''}, value({...r, value: r.prior}), has(r.y1) ? `${sign(r.y1)}${n(r.y1, 0)} bps` : '—'])}),
    credit: () => ({heads: ['Instrument', 'Yield', 'Over G-sec, bps', '1 week', '1 month', '1 year'], rows: of('credit').map(r => [{t: r.name, ...under(r, r.detail)}, value(r), has(r.prior) ? sign(r.prior) + n(r.prior, 2) : '—', ...['w1', 'm1', 'y1'].map(k => move(r, k))])}),
    fd: () => {
      const f = of('fd');
      return {heads: ['Company', '12 months', '24 months', '36 months'], rows: [...new Set(f.map(r => r.name))].map(name => {
        const three = f.filter(r => r.name === name), a = three[0];
        return [{t: name, s: has(a.value) ? `from ${dmy(day(a.asof))}` : 'Source unavailable'}, ...three.map(r => pc(r.value))];
      })};
    },
    liquidity: () => ({heads: ['Measure', 'Latest', '1 week', '1 month', '1 year'], rows: of('liquidity').map(r => [{t: r.name, ...under(r, has(r.value) ? r.detail : 'Not available')}, value(r), move(r, 'w1'), move(r, 'm1'), move(r, 'y1')])}),
    funds: () => ({heads: ['Fund type', '1 month, annualised', '3 months, annualised', '6 months, annualised'], rows: of('funds').map(r => [{t: r.name, ...under(r)}, pc(r.prior), pc(r.value), pc(r.m1)])}),
    metals: () => ({heads: ['Metal', 'Price', '1 day', '1 week', '1 month', '1 year'], rows: of('metals').map(r => [{t: `${r.name} (${r.unit})`, ...under(r, has(r.value) ? r.detail : 'Not available')}, value(r), ...['d1', 'w1', 'm1', 'y1'].map(k => move(r, k))]), tone: true}),
  };
  const trend = k => rows('trend').filter(r => has(r[k])).map(r => ({d: day(r.date), v: +r[k], ...(has(r[k + '_low']) ? {lo: +r[k + '_low'], hi: +r[k + '_high']} : {})}));
  const steps = bank => {
    const all = rows('moves').filter(m => m.bank === bank).map(m => ({d: day(m.date), v: top(m.level)})), from = new Date(Date.UTC(2018, 0, 1)), before = all.filter(p => p.d <= from).pop(), pts = all.filter(p => p.d > from);
    if (before) pts.unshift({d: from, v: before.v}); if (pts.length) pts.push({d: d3.utcDay.floor(new Date()), v: pts[pts.length - 1].v}); return pts;
  };
  const C = {
    policy: {title: 'Policy rates since 2018 (%)', dp: 2, step: true, long: true, series: () => [['RBI repo rate', steps('RBI')], ['Fed funds, top of range', steps('Fed')]]},
    credit: {title: 'Credit yields, one year (%)', dp: 2, series: () => [['AAA bonds, 3 years', trend('aaa3')], ['Commercial paper, 3 months, finance companies', trend('cpf3')], ['Commercial paper, 3 months, large companies', trend('cp3')]]},
    gold: {title: 'Gold futures, daily, one year ($ an ounce)', dp: 2, series: () => [['Gold', trend('gold')]]},
    silver: {title: 'Silver futures, daily, one year ($ an ounce)', dp: 2, series: () => [['Silver', trend('silver')]]},
  };
  // Where each page's figures come from, for the foot of the page.
  const from = (id, keep) => [...new Set(rows(id).filter(keep).map(r => r.source).filter(Boolean))].join(', ');
  const weekly = () => { const w = rows('history').filter(r => r.series === 'India 10 yr' && r.label === 'weekly').pop(); return w ? `RBI weekly figures to ${d3.utcFormat('%-d %B')(day(w.date))}, then ` : ''; };
  const sdl = () => { const m = /estimated from its (.*) bonds/.exec(rows('quotes').find(r => r.name === 'SDL 10 yr')?.detail || ''); return m ? `, estimated on a straight line between Maharashtra’s ${m[1]} bonds` : ''; };
  const SRC = {
    market: () => `G-sec and T-bill yields: CCIL. SDL yield: CCIL and RBI auctions${sdl()}. Global 10-year yields: ${from('quotes', r => r.block === 'yields')}. Indian indices: NSE. USD/INR: RBI/FBIL. Global markets and commodities: CNBC. Economic indicators: MoSPI and the Office of the Economic Adviser. Nifty chart: NSE and CNBC. 10-year chart: ${weekly()}CNBC and CCIL daily closes.`,
    aaa: () => 'AAA yields: NSE and BSE trades.',
    policy: () => `Policy rates: the central banks. 10-year yields: ${from('quotes', r => r.block === 'yields')} and CCIL. Inflation: ${from('radar', r => r.section === 'cpi')}.`,
    credit: () => `Commercial paper: F-TRAC. AAA bonds: NSE and BSE trades. Fixed deposits: the companies’ websites. Liquidity and reserves: RBI. Debt flows: NSDL. Funds: AMFI.`,
    metals: () => 'India gold and silver: IBJA afternoon rates. New York futures: CNBC.',
  };
  return {T, C, SRC, stale};
})();

(() => {
  const dmShort = d3.utcFormat('%-d %b'), {T, C} = window.PULSE, color = i => dash.colors?.[i] || ['#2a78d6', '#1baf7a', '#c98500'][i];
  const status = () => ['radar', 'moves', 'trend', 'quotes'].map(i => dash.data(i).status).includes('loading') ? 'loading' : dash.data('radar').status;
  for (const [id, keys] of [['src-outlook', ['market', 'aaa']], ['src-macro', ['policy', 'credit', 'metals']]]) dash.draw(id, el => { el.textContent = status() === 'loading' ? '' : keys.map(k => window.PULSE.SRC[k]()).join(' '); });
  for (const [id, make] of Object.entries(T)) dash.draw('p-' + id, table => {
    if (status() === 'loading') return;
    const {heads, rows, tone} = make(), thead = document.createElement('thead'), tb = document.createElement('tbody'), hr = thead.insertRow();
    for (const h of heads) { const th = document.createElement('th'); th.scope = 'col'; th.textContent = h; hr.append(th); }
    for (const r of rows) { const tr = tb.insertRow(); r.forEach((c, i) => {
      const td = tr.insertCell(), t = c.t ?? c; td.textContent = t;
      if (tone && heads[i] !== 'Price' && /^[+−]/.test(t)) td.className = t[0] === '+' ? 'do-up' : 'do-down';
      if (c.s) { const s = document.createElement('small'); s.textContent = c.s; if (c.w) s.className = 'do-stale'; td.append(s); }
    }); }
    if (!rows.length) { const td = tb.insertRow().insertCell(); td.colSpan = heads.length; td.textContent = 'This data could not be loaded.'; }
    table.replaceChildren(thead, tb);
  });
  for (const [id, c] of Object.entries(C)) dash.draw('chart-p-' + id, el => {
    if (status() === 'loading') return;
    el.classList.remove('dash-skeleton'); el.replaceChildren();
    const list = c.series().map(([label, pts], i) => ({label, pts, i})).filter(s => s.pts.length > 1);
    if (!list.length) { const p = document.createElement('p'); p.textContent = 'This chart has no data in the latest refresh.'; el.append(p); return; }
    const fmt = v => (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-IN', {minimumFractionDigits: c.dp, maximumFractionDigits: c.dp});
    const when = d3.utcFormat(c.long ? '%-d %b %Y' : '%-d %b %y'), axis = d3.utcFormat(c.long ? '%Y' : '%b %y');
    if (list.length > 1) { const l = document.createElement('div'); l.className = 'p-legend'; for (const s of list) { const k = document.createElement('span'), i = document.createElement('i'); i.style.background = color(s.i); k.append(i, s.label); l.append(k); } el.append(l); }
    const W = Math.max(240, el.clientWidth - 28), H = 218, all = list.flatMap(s => s.pts), ext = d3.extent(all.flatMap(p => p.lo ? [p.lo, p.hi] : [p.v])); if (c.zero) { ext[0] = Math.min(0, ext[0]); ext[1] = Math.max(0, ext[1]); }
    const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img')
      .attr('aria-label', c.title + '. ' + list.map(s => { const z = s.pts[s.pts.length - 1]; return `${s.label}: ${fmt(s.pts[0].v)} on ${when(s.pts[0].d)}, ${fmt(z.v)} on ${when(z.d)}`; }).join('. '));
    const y = d3.scaleLinear().domain(ext).nice(4).range([H - 28, 14]), ticks = y.ticks(4), probe = svg.append('text'), wide = t => { probe.text(t); return probe.node().getComputedTextLength(); };
    const tick = v => (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-IN', {maximumFractionDigits: 2}), left = Math.max(...ticks.map(t => wide(tick(t)))) + 10, right = Math.max(...list.map(s => wide(fmt(s.pts[s.pts.length - 1].v)))) + 14; probe.remove();
    const x = d3.scaleUtc().domain(d3.extent(all, p => p.d)).range([left, W - right]);
    for (const t of ticks) { svg.append('line').attr('x1', left).attr('x2', W - right).attr('y1', y(t)).attr('y2', y(t)).style('stroke', c.zero && !t ? 'var(--cds-chart-reference)' : 'var(--cds-chart-grid)'); svg.append('text').attr('x', left - 8).attr('y', y(t) + 4).attr('text-anchor', 'end').text(tick(t)); }
    for (const t of x.ticks(W < 420 ? 3 : 5)) if (x(t) > left + 14 && x(t) < W - right + 4) svg.append('text').attr('x', x(t)).attr('y', H - 6).attr('text-anchor', 'middle').text(axis(t));
    const line = d3.line().x(p => x(p.d)).y(p => y(p.v)); if (c.step) line.curve(d3.curveStepAfter);
    for (const s of list) for (const p of s.pts) if (p.lo) svg.append('line').attr('x1', x(p.d)).attr('x2', x(p.d)).attr('y1', y(p.lo)).attr('y2', y(p.hi)).style('stroke', color(s.i)).style('stroke-opacity', .35).style('stroke-width', 1.5);
    for (const s of list) svg.append('path').attr('d', line(s.pts)).style('fill', 'none').style('stroke', color(s.i)).style('stroke-width', 2).style('stroke-linejoin', 'round');
    // End values, nudged apart when two lines finish close together.
    const ends = list.map(s => ({s, p: s.pts[s.pts.length - 1]})).map(e => ({...e, at: y(e.p.v)})).sort((a, b) => a.at - b.at); ends.forEach((e, i) => { if (i) e.at = Math.max(e.at, ends[i - 1].at + 15); });
    for (const e of ends) { svg.append('circle').attr('cx', x(e.p.d)).attr('cy', y(e.p.v)).attr('r', 4).style('fill', color(e.s.i)); svg.append('text').attr('x', x(e.p.d) + 8).attr('y', e.at + 4).style('fill', 'var(--color-fg)').style('font-weight', 600).text(fmt(e.p.v)); }
    const rule = svg.append('line').attr('y1', 14).attr('y2', H - 28).style('stroke', 'var(--cds-chart-reference)').style('display', 'none');
    const tip = document.createElement('div'); tip.className = 'do-tip'; tip.hidden = true; el.append(tip);
    const days = [...new Set(all.map(p => +p.d))].sort((a, b) => a - b), on = (s, t) => { const i = d3.bisector(p => +p.d).right(s.pts, t) - 1; return i < 0 ? null : s.pts[i]; };
    svg.on('pointermove pointerdown', e => {
      const at = x.invert(Math.max(left, Math.min(d3.pointer(e)[0], W - right))), t = c.step ? +d3.utcDay.floor(at) : d3.least(days, d => Math.abs(d - at));
      rule.style('display', null).attr('x1', x(t)).attr('x2', x(t)); tip.hidden = false; tip.replaceChildren(when(new Date(t)));
      for (const s of list) { const p = on(s, t); if (p) { const r = document.createElement('div'); r.textContent = `${s.label}: ${fmt(p.v)}` + (p.lo && +p.d === t ? `, day’s range ${fmt(p.lo)} to ${fmt(p.hi)}` : '') + (!c.step && +p.d !== t ? ` (${dmShort(p.d)})` : ''); tip.append(r); } }
      tip.style.left = Math.max(4, Math.min(x(t) + 24, el.clientWidth - tip.offsetWidth - 4)) + 'px';
    }).on('pointerleave', () => { tip.hidden = true; rule.style('display', 'none'); });
  });
})();
