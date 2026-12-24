// The "Macro and rates" tab: rates, policy, credit, liquidity, funds and metals, from the radar, trend and moves tables.
// PULSE holds the parts the PDF report shares with the page.
window.PULSE = (() => {
  const day = d3.utcParse('%Y-%m-%d'), dm = d3.utcFormat('%-d %b'), dmy = d3.utcFormat('%-d %b %Y'), my = d3.utcFormat('%b %Y');
  const rows = id => { const q = dash.data(id); return q.status === 'ok' ? q.data || [] : []; };
  const has = v => v !== null && v !== undefined && v !== '';
  const n = (v, a, b = a) => Math.abs(+v).toLocaleString('en-IN', {minimumFractionDigits: a, maximumFractionDigits: b});
  const sign = v => +v > 0 ? '+' : +v < 0 ? '−' : '';
  const pc = v => has(v) ? (+v < 0 ? '−' : '') + n(v, 2) + '%' : '—';
  const cr = v => Math.abs(+v) >= 1e5 ? `₹${n(v / 1e5, 2)} lakh cr` : `₹${n(v, 0)} cr`;
  const value = r => !has(r.value) ? '—' : r.unit === '%' ? (/-/.test(r.value.slice(1)) ? r.value.replace('-', '–') + '%' : pc(r.value))
    : (+r.value < 0 ? '−' : '') + (r.unit === '₹ cr' ? cr(r.value) : r.unit === '$ bn' ? `$${n(r.value / 1000, 2)} tn` : r.unit === '$/oz' ? '$' + n(r.value, 2) : '₹' + n(r.value, 0));
  const move = (r, k) => !has(r[k]) ? '—' : sign(r[k]) + (r.chg === '₹ cr' ? cr(r[k]) : r.chg === '%' ? n(r[k], r.section === 'metals' ? 2 : 1) + '%' : n(r[k], 0, 1));
  const stale = r => { const d = day(r.asof || ''); return !!d && (Date.now() - d) / 864e5 > +r.max_age + 1; };
  const quarter = s => { const d = day(s || ''); return d ? `${d3.utcFormat('%b')(d)}–${d3.utcFormat('%b %Y')(d3.utcMonth.offset(d, 2))}` : ''; };
  const of = section => rows('radar').filter(r => r.section === section);
  const top = v => +String(v).split('-').pop();
  // Runs of moves in one direction, newest first.
  const cycles = bank => {
    const out = []; let last = null;
    for (const m of rows('moves').filter(m => m.bank === bank)) { const b = +m.bps, c = out[out.length - 1]; if (c && Math.sign(c.bps) === Math.sign(b)) { c.bps += b; c.count++; c.end = m.date; c.to = m.level; } else out.push({bank, bps: b, count: 1, start: m.date, end: m.date, from: last, to: m.level}); last = m.level; }
    return out.reverse();
  };
  const span = c => c.start === c.end ? my(day(c.start)) : `${my(day(c.start))} to ${my(day(c.end))}`;
  const COUNTRY = ['India', 'US'];
  // Every table as heads and rows of cells, so the page and the PDF always agree. A cell is text, or {t: text, s: small text, w: warn}.
  const dated = r => ({t: has(r.value) && r.asof ? (r.unit === '$ bn' ? my : dm)(day(r.asof)) : '—', s: has(r.value) && stale(r) ? 'Stale' : '', w: true});
  const T = {
    bonds: () => ({heads: ['10-year bond', 'Yield', '1 day', '1 week', '1 month', '1 year', 'As of'], rows: of('pulse').filter(r => /^10-year/.test(r.name)).map(r => { const [c, d] = (r.detail || '').split('~'); return [{t: c, s: has(r.value) ? d : 'Source unavailable'}, value(r), ...['d1', 'w1', 'm1', 'y1'].map(k => move(r, k)), dated(r)]; })}),
    indicators: () => {
      const mine = of('pulse').filter(r => !/^10-year/.test(r.name)).map(r => { const [c, q] = (r.detail || '').split('~'), when = s => !s ? '' : q ? quarter(s) : my(day(s)); return {c, name: r.name, row: [has(r.prior) ? {t: pc(r.prior), s: when(r.prior_asof)} : '—', {t: pc(r.value), s: when(r.asof) + (has(r.value) && stale(r) ? ', stale' : '')}]}; });
      for (const r of rows('macro')) if (r.indicator !== 'CPI inflation') mine.push({c: 'India', name: r.indicator + ', year on year', row: ['prior', 'latest'].map(k => has(r[k]) ? {t: pc(r[k]), s: my(day(r[k + '_month']))} : '—')});
      return {heads: ['Indicator', 'Previous', 'Latest'], rows: COUNTRY.flatMap(c => mine.filter(m => m.c === c).map(m => [{t: m.name, s: c === 'US' ? 'United States' : c}, ...m.row]))};
    },
    gdp: () => {
      const g = of('gdp'), qs = [...new Set(g.map(r => r.name))].sort().reverse().slice(0, 5), at = (c, q) => g.find(r => r.name === q && (r.detail || '').startsWith(c + '~')) || {};
      return {heads: ['Quarter', 'India, on quarter', 'India, on year', 'US, on quarter', 'US, on year'], rows: qs.map(q => [quarter(q), ...COUNTRY.flatMap(c => [pc(at(c, q).value), pc(at(c, q).prior)])])};
    },
    policy: () => ({heads: ['Policy rate', 'Now', 'Last move', 'A year ago', '1-year change'], rows: of('policy').map(r => [{t: r.name, s: r.detail === 'US' ? 'United States' : r.detail}, value(r), {t: has(r.d1) ? `${sign(r.d1)}${n(r.d1, 0)} bps` : '—', s: r.asof ? dmy(day(r.asof)) : ''}, value({...r, value: r.prior}), has(r.y1) ? `${sign(r.y1)}${n(r.y1, 0)} bps` : '—'])}),
    cycles: () => ({heads: ['Rate cycle', 'Moves', 'Total', 'From and to'], rows: ['RBI', 'Fed'].flatMap(b => cycles(b).slice(0, 5).map(c => [{t: b + (c.bps > 0 ? ' increases' : ' cuts'), s: span(c)}, String(c.count), `${sign(c.bps)}${n(c.bps, 0)} bps`, `${c.from ? c.from.replace('-', '–') : '—'} to ${c.to.replace('-', '–')}%`]))}),
    moves: () => ({heads: ['Date', 'Bank', 'Change', 'New rate'], rows: [...rows('moves')].sort((a, b) => a.date < b.date ? 1 : -1).map(m => [dmy(day(m.date)), m.bank, `${sign(m.bps)}${n(m.bps, 0)} bps`, m.level.replace('-', '–') + '%'])}),
    credit: () => ({heads: ['Instrument', 'Yield', '1 day', '1 week', '1 month', '1 year', 'As of'], rows: of('credit').map(r => [r.name, value(r), ...['d1', 'w1', 'm1', 'y1'].map(k => move(r, k)), dated(r)])}),
    fd: () => {
      const f = of('fd');
      return {heads: ['Company', '12 months', '24 months', '36 months', 'Before the increases'], rows: [...new Set(f.map(r => r.name))].map(name => {
        const three = f.filter(r => r.name === name), a = three[0];
        return [{t: name, s: has(a.value) ? `from ${dmy(day(a.asof))}` : 'Source unavailable'}, ...three.map(r => ({t: pc(r.value), s: has(r.prior) && has(r.value) ? `${sign(r.value - r.prior)}${n((r.value - r.prior) * 100, 0)} bps` : ''})), has(a.prior) ? {t: three.map(r => n(r.prior, 2)).join(' / ') + '%', s: `card of ${dmy(day(a.prior_asof))}`} : {t: '—', s: 'No earlier card found'}];
      })};
    },
    liquidity: () => ({heads: ['Measure', 'Latest', '1 week', '1 month', '1 year', 'As of'], rows: of('liquidity').map(r => [{t: r.name, s: !has(r.value) ? 'Source unavailable' : r.detail === 'Fortnight' ? 'Shorter change is over a fortnight' + (has(r.prior) ? `; yearly growth was ${n(r.prior, 1)}% a year earlier` : '') : r.detail}, value(r), move(r, 'w1'), move(r, 'm1'), move(r, 'y1'), dated(r)])}),
    funds: () => {
      const y = of('ytm');
      return {heads: ['Fund type', '7-day return', 'Change on week', '1-month return', 'LIC MF yield', 'Axis MF yield'], rows: of('funds').map(r => [{t: r.name, s: has(r.value) ? `returns to ${dm(day(r.asof))}` : 'Source unavailable'}, pc(r.value), has(r.w1) ? `${sign(r.w1)}${n(r.w1, 0)} bps` : '—', pc(r.prior), ...['LIC MF', 'Axis MF'].map(h => { const v = y.find(q => q.name === r.name && q.detail === h) || {}; return {t: pc(v.value), s: has(v.value) ? dm(day(v.asof)) + (stale(v) ? ', stale' : '') : ''}; })])};
    },
    metals: () => ({heads: ['Metal', 'Price', '1 day', '1 week', '1 month', '1 year', 'As of'], rows: of('metals').map(r => [{t: `${r.name} (${r.unit})`, s: has(r.value) ? r.detail : 'Source unavailable'}, value(r), ...['d1', 'w1', 'm1', 'y1'].map(k => move(r, k)), dated(r)]), tone: true}),
    dates: () => ({heads: ['Coming up', 'Decision'], rows: of('dates').sort((a, b) => (a.value || '9') < (b.value || '9') ? -1 : 1).map(r => [{t: r.name, s: r.detail}, has(r.value) ? dmy(day(r.value)) : '—'])}),
  };
  const trend = k => rows('trend').filter(r => has(r[k])).map(r => ({d: day(r.date), v: +r[k]}));
  const steps = bank => {
    const all = rows('moves').filter(m => m.bank === bank).map(m => ({d: day(m.date), v: top(m.level)})), from = new Date(Date.UTC(2018, 0, 1)), before = all.filter(p => p.d <= from).pop(), pts = all.filter(p => p.d > from);
    if (before) pts.unshift({d: from, v: before.v}); if (pts.length) pts.push({d: d3.utcDay.floor(new Date()), v: pts[pts.length - 1].v}); return pts;
  };
  const C = {
    yields: {title: '10-year yields, one year (%)', dp: 2, series: () => [['India', trend('in10')], ['United States', trend('us10')]]},
    policy: {title: 'Policy rates since 2018 (%)', dp: 2, step: true, long: true, series: () => [['RBI repo rate', steps('RBI')], ['Fed funds, top of range', steps('Fed')]]},
    credit: {title: 'Credit yields, one year (%)', dp: 2, series: () => [['AAA bonds, 3 years', trend('aaa3')], ['AA bonds, 3 years', trend('aa3')], ['Commercial paper, 3 months', trend('cp3')]]},
    liquidity: {title: 'Net RBI cash injection, one year (₹ lakh crore)', dp: 2, zero: true, series: () => [['Net injection', trend('liq')]]},
    gold: {title: 'Gold futures, one year ($ an ounce)', dp: 0, series: () => [['Gold', trend('gold')]]},
    silver: {title: 'Silver futures, one year ($ an ounce)', dp: 2, series: () => [['Silver', trend('silver')]]},
  };
  return {T, C, stale};
})();

(() => {
  const {T, C} = window.PULSE, color = i => dash.colors?.[i] || ['#2a78d6', '#1baf7a', '#c98500'][i];
  const status = () => ['radar', 'moves', 'trend', 'macro'].map(i => dash.data(i).status).includes('loading') ? 'loading' : dash.data('radar').status;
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
    const W = Math.max(240, el.clientWidth - 28), H = 218, all = list.flatMap(s => s.pts), ext = d3.extent(all, p => p.v); if (c.zero) { ext[0] = Math.min(0, ext[0]); ext[1] = Math.max(0, ext[1]); }
    const svg = d3.select(el).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img')
      .attr('aria-label', c.title + '. ' + list.map(s => { const z = s.pts[s.pts.length - 1]; return `${s.label}: ${fmt(s.pts[0].v)} on ${when(s.pts[0].d)}, ${fmt(z.v)} on ${when(z.d)}`; }).join('. '));
    const y = d3.scaleLinear().domain(ext).nice(4).range([H - 28, 14]), ticks = y.ticks(4), probe = svg.append('text'), wide = t => { probe.text(t); return probe.node().getComputedTextLength(); };
    const tick = v => (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-IN', {maximumFractionDigits: 2}), left = Math.max(...ticks.map(t => wide(tick(t)))) + 10, right = Math.max(...list.map(s => wide(fmt(s.pts[s.pts.length - 1].v)))) + 14; probe.remove();
    const x = d3.scaleUtc().domain(d3.extent(all, p => p.d)).range([left, W - right]);
    for (const t of ticks) { svg.append('line').attr('x1', left).attr('x2', W - right).attr('y1', y(t)).attr('y2', y(t)).style('stroke', c.zero && !t ? 'var(--cds-chart-reference)' : 'var(--cds-chart-grid)'); svg.append('text').attr('x', left - 8).attr('y', y(t) + 4).attr('text-anchor', 'end').text(tick(t)); }
    for (const t of x.ticks(W < 420 ? 3 : 5)) if (x(t) > left + 14 && x(t) < W - right + 4) svg.append('text').attr('x', x(t)).attr('y', H - 6).attr('text-anchor', 'middle').text(axis(t));
    const line = d3.line().x(p => x(p.d)).y(p => y(p.v)); if (c.step) line.curve(d3.curveStepAfter);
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
      for (const s of list) { const p = on(s, t); if (p) { const r = document.createElement('div'); r.textContent = `${s.label}: ${fmt(p.v)}`; tip.append(r); } }
      tip.style.left = Math.max(4, Math.min(x(t) + 24, el.clientWidth - tip.offsetWidth - 4)) + 'px';
    }).on('pointerleave', () => { tip.hidden = true; rule.style('display', 'none'); });
  });
})();
