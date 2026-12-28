(() => {
// Bond quotes as everyone sees them: the Normal and Treasury tabs, ranking, exchange trades and history.
const LISTS = {
  isin: {name: 'Normal bonds', cols: ['sr', 'isin', 'issuer', 'qty', 'coupon', 'yield', 'maturity', 'call', 'ip', 'rating', 'type', 'remark']},
  inst: {name: 'Treasury bonds, 25 Cr lots', cols: ['sr', 'issuer', 'qty', 'coupon', 'yield', 'maturity', 'call', 'rating', 'tenor']},
  cp: {name: 'Treasury commercial paper', cols: ['issuer', 'rating', 'maturity', 'yield', 'allin', 'qty']}};
const KINDS = Object.keys(LISTS), all = (s, f) => document.querySelectorAll(s).forEach(f);
const readIso = d3.utcParse('%Y-%m-%d'), long = d3.utcFormat('%-d %b %Y'), short = d3.utcFormat('%-d %b');
const shown = v => { const d = /^\d{4}-\d\d-\d\d$/.test(v || '') && readIso(v); return d ? long(d) : v || '—'; };
const GRADES = ['AAA', 'AA+', 'AA', 'AA-', 'A+', 'A', 'A-', 'BBB+', 'BBB', 'BBB-', 'BB+', 'BB', 'BB-', 'B+', 'B', 'B-', 'C', 'D', 'Other'];
// The lowest long-term rating named, when agencies differ.
const grade = r => { const g = [...String(r || '').matchAll(/(?<![A-Z])(?:AAA|AA|A|BBB|BB|B|C|D)(?![A-Z0-9])[+-]?/g)].map(m => GRADES.indexOf(m[0])).filter(i => i >= 0); return g.length ? GRADES[Math.max(...g)] : 'Other'; };
const first = v => { const m = String(v ?? '').match(/\d+(\.\d+)?/); return m ? +m[0] : null; };
const parse = (saved, table = 'table') => {
  const [head, ...body] = (saved?.[table] ?? '').split('\n').map(line => line.split('\t'));
  return body.map((cells, n) => ({...Object.fromEntries(head.map((k, i) => [k, cells[i] || null])), n}));
};
const bondKey = (kind, r) => kind === 'isin' ? r.isin : kind === 'inst' ? [r.issuer, r.coupon, r.maturity].join('|') : [r.issuer, r.maturity].join('|');
// Two rows can quote the same bond, so the second one's key ends in #2.
const keyed = (kind, rows) => { const n = {}; return rows.map(r => { const k = bondKey(kind, r); n[k] = (n[k] || 0) + 1; return {...r, key: n[k] > 1 ? `${k}#${n[k]}` : k}; }); };
window.BQ = {LISTS, KINDS, all, readIso, shown, grade, parse, keyed};

// ---- Exchange trades: one row for each bond
dash.calc('bond_trades', {inputs: ['bq_trades'], title: 'Exchange trades by bond', description: 'NSE and BSE trades joined for each ISIN. A day counts only if at least Rs 10 lakh was traded. Yields are averages weighted by traded value.',
  fn: (saved) => {
    const days = saved.filter(d => d.date).sort((a, b) => a.date < b.date ? -1 : 1), out = {}, full = s => `20${s.slice(0, 2)}-${s.slice(2, 4)}-${s.slice(4)}`;
    for (const b of saved.filter(d => d.asof).sort((a, c) => a.asof < c.asof ? -1 : 1)) {
      const weeks = b.weeks.split(',');
      for (const line of b.table.split('\n')) {
        const [isin, bits, last, prev, wk] = line.split('|'); if (out[isin]) continue;
        const at = s => { if (!s) return null; const [d, price, y] = s.split(','); return {date: full(d), price: +price, y: +y}; };
        out[isin] = {asof: b.asof, bits: parseInt(bits, 16), trades: [at(prev), at(last)].filter(Boolean), trend: (wk || '').split(',').map((y, i) => y ? [weeks[i], +y, 'w'] : null).filter(Boolean)};
      }
    }
    for (const d of days) for (const line of d.table.split('\n')) {
      const [isin, price, y] = line.split('|'), o = out[isin]; if (!o || d.date <= o.asof) continue;
      o.trades.push({date: d.date, price: +price, y: +y}); o.trend.push([d.date, +y]);
    }
    return Object.entries(out).map(([isin, o]) => {
      const later = days.filter(d => d.date > o.asof).slice(-22), k = later.length, on = new Set(o.trades.map(t => t.date)), [p, l] = o.trades.length > 1 ? o.trades.slice(-2) : [null, o.trades[0]];
      const days22 = (o.bits >>> k).toString(2).replace(/0/g, '').length + later.filter(d => on.has(d.date)).length;
      // A last trade 300 bps or more from the middle of the trades before it says little about the bond's market yield.
      const before = l ? [...o.trend.filter(q => q[0] < l.date).map(q => q[1]), ...(p ? [p.y] : [])] : [], usual = before.length > 1 ? d3.median(before) : null, odd = usual !== null && Math.abs(l.y - usual) >= 2.995;
      return {isin, last_date: l?.date ?? null, last_price: l?.price ?? null, last_yield: l?.y ?? null, prev_date: p?.date ?? null, prev_price: p?.price ?? null, prev_yield: p?.y ?? null,
        change_bps: p ? Math.round((l.y - p.y) * 100) : null, days22, usual, odd, trend: o.trend.map(t => t.join(' ')).join(';')};
    });
  }});

// ---- Ranking
const CREDIT = {AAA: 100, 'AA+': 90, AA: 80, 'AA-': 70, 'A+': 55, A: 42, 'A-': 30, 'BBB+': 15}, WEIGHT = {credit: .6, peers: .15, market: .1, traded: .15};
const clip = x => Math.max(0, Math.min(100, x)), bpsScore = b => b === null ? 50 : clip(50 + b * 50 / 75);
for (const kind of KINDS) dash.calc('ranked_' + kind, {inputs: ['bq_' + kind, 'bond_trades', 'bq_trades'], title: LISTS[kind].name + ', ranked', description: 'The saved quotes with the latest exchange trade and a rule-based score: credit rating 60%, yield against similar bonds 15%, how often it trades 15%, yield against the last trade 10%. A bond with no exchange data gets no points for trading, and an unusual last trade is not used.',
  fn: (saved, trades, files) => {
    const s = saved[0], byIsin = new Map(trades.map(t => [t.isin, t])), match = new Map((files.find(f => f.id === 'match')?.table ?? '').split('\n').map(l => l.split('\t')).map(([k, i]) => [k, i]));
    const before = new Map((s?.prev_table ?? '').split('\n').map(l => l.split('\t'))), from = readIso(s?.date ?? '');
    const rows = keyed(kind, parse(s)).map(r => {
      const isin = kind === 'isin' ? r.isin : kind === 'inst' ? match.get(bondKey(kind, r)) ?? null : null, t = byIsin.get(isin), y = first(r.yield), words = `${r.issuer} ${r.type ?? ''} ${r.rating ?? ''}`;
      const other = /tax.?free|zero coupon|^zcb/i.test(`${words} ${r.coupon ?? ''}`) || /xirr|indicative/i.test(r.yield ?? ''), g = grade(r.rating);
      const old = first(before.get(r.key)), stale = !t?.last_date || !from || (from - readIso(t.last_date)) / 864e5 > 30;
      const cut = /perpetual/i.test(words) ? 20 : /sub-?debt|subordinat|tier.?(2|ii\b)/i.test(words) ? 12 : /unsecured/i.test(words) && !/psu/i.test(words) ? 5 : 0;
      return {...r, match_isin: isin, y, grade: g, why: g === 'Other' ? 'no confirmed rating' : other ? 'its yield is tax-free, zero-coupon or indicative, so it can’t be compared with the others' : y === null ? 'no yield' : null,
        quote_bps: old === null || y === null ? null : Math.round((y - old) * 100), last_yield: t?.last_yield ?? null, last_price: t?.last_price ?? null, last_date: t?.last_date ?? null, prev_price: t?.prev_price ?? null, prev_yield: t?.prev_yield ?? null, prev_date: t?.prev_date ?? null, change_bps: t?.change_bps ?? null,
        gap_bps: other || !t || t.last_yield === null || y === null ? null : Math.round((y - t.last_yield) * 100), stale, odd: !!t?.odd, usual: t?.usual ?? null, days22: t ? t.days22 : null, trend: t?.trend ?? '', credit: g === 'Other' ? null : clip((CREDIT[g] ?? 5) - cut), cut};
    });
    const fit = rows.filter(r => !r.why);
    for (const r of fit) {
      const near = fit.filter(x => x.grade === r.grade && (kind === 'cp' ? x.maturity === r.maturity : x.bucket === r.bucket)), peers = near.length >= 3 ? near : null;
      r.peers = peers ? peers.length : 0; r.peer_bps = peers ? Math.round((r.y - d3.median(peers, x => x.y)) * 100) : null;
      r.s_peers = bpsScore(r.peer_bps > 100 ? null : r.peer_bps); r.s_market = bpsScore(r.stale || r.odd ? null : r.gap_bps); r.s_traded = r.days22 === null ? (kind === 'cp' ? 50 : 0) : clip(r.days22 / 15 * 100);
      r.score = Math.round(r.credit * WEIGHT.credit + r.s_peers * WEIGHT.peers + r.s_market * WEIGHT.market + r.s_traded * WEIGHT.traded);
      const usual = d3.median(r.trend.split(';').filter(Boolean), p => +p.split(' ')[1]);
      r.flags = [r.odd ? 'Unusual last trade' : null, r.gap_bps !== null && !r.stale && !r.odd && r.gap_bps <= -50 ? 'Quoted below market yield' : null, r.last_yield !== null && !r.stale && !r.odd && r.last_yield - usual >= .5 ? 'Traded yield rising' : null, r.peer_bps > 100 ? 'Yield far above similar bonds' : null, r.days22 === null ? (kind === 'cp' ? null : 'No exchange data') : r.days22 < 3 ? 'Rarely traded' : null].filter(Boolean).join(', ');
    }
    for (const group of d3.group(fit, r => r.bucket ?? '').values()) group.sort((a, b) => b.score - a.score || b.y - a.y).forEach((r, i) => { r.rank = i + 1; r.of = group.length; });
    return rows.map(r => ({rank: null, score: null, flags: '', ...r}));
  }});

// ---- Tabs
const TABS = ['outlook', 'macrorates', 'bondquotes', 'treasury'], HOME = {bondquotes: 'isin', treasury: 'inst'};
let list = 'isin', sort = {key: null, dir: 1}, find = '', want = '', past = '', best = true, open = null;
const tabOf = kind => kind === 'isin' ? 'bondquotes' : 'treasury';
const syncTabs = () => {
  all('[data-tab]', b => all('#' + b.dataset.tab, s => b.setAttribute('aria-selected', String(!s.hidden))));
  for (const t in HOME) all('#' + t, s => { if (!s.hidden && tabOf(list) !== t) pick(HOME[t]); });
};
const openTab = id => { for (const t of TABS) all('#' + t, s => { s.hidden = t !== id; }); syncTabs(); dash.setLink(id); };

const redraw = () => { dash.draw('q-' + list); dash.draw('q-count'); };
const clearSort = () => { sort = {key: null, dir: 1}; all('.q-table th', th => th.removeAttribute('aria-sort')); };
function pick(kind) {
  list = kind; want = ''; find = ''; past = ''; open = null; clearSort();
  all('[data-find]', i => { i.value = ''; });
  all('[data-list]', b => b.setAttribute('aria-pressed', String(b.dataset.list === kind)));
  all('[data-list-card]', s => { s.hidden = s.dataset.listCard !== kind; });
  for (const d of ['q-rating', 'q-when', 'q-date', 'q-detail']) dash.draw(d);
  redraw();
}
all('[data-tab]', b => b.addEventListener('click', () => openTab(b.dataset.tab)));
all('[data-list]', b => b.addEventListener('click', () => pick(b.dataset.list)));
all('[data-find]', i => i.addEventListener('input', () => { find = i.value.trim().toLowerCase(); redraw(); }));
all('[data-best]', b => b.addEventListener('click', () => { best = !best; all('[data-best]', x => x.setAttribute('aria-pressed', String(best))); clearSort(); redraw(); }));
all('.q-table th button', b => b.addEventListener('click', () => {
  const th = b.closest('th'), key = th.dataset.field, next = sort.key !== key ? {key, dir: 1} : sort.dir === 1 ? {key, dir: -1} : {key: null, dir: 1};
  clearSort(); sort = next; if (sort.key) th.setAttribute('aria-sort', sort.dir === 1 ? 'ascending' : 'descending');
  redraw();
}));
dash.onData(syncTabs);

// ---- Tables
const metaOf = kind => { const q = dash.data('bq_' + kind); return q.status === 'ok' ? q.data[0] : null; };
const oldOf = kind => { const q = dash.data('bq_old_' + kind); return q.status === 'ok' ? q.data : []; };
const rowsOf = kind => {
  if (past) return keyed(kind, parse(oldOf(kind).find(d => d.date === past))).map(r => ({...r, grade: grade(r.rating), flags: ''}));
  const q = dash.data('ranked_' + kind); return q.status === 'ok' ? q.data || [] : [];
};
const picked = kind => rowsOf(kind).filter(r => (!want || r.grade === want) && (!find || `${r.issuer} ${r.isin || ''} ${r.match_isin || ''}`.toLowerCase().includes(find)));
const sortKey = (key, r) => {
  const v = r[key]; if (v === null || v === undefined || v === '') return null;
  if (typeof v === 'number') return key === 'score' ? -v : v;
  if (key === 'rating') return GRADES.indexOf(r.grade);
  if (key === 'maturity') { const d = readIso(v); if (d) return +d; if (/perpetual/i.test(v)) return 9e15; const m = v.match(/^(\d+)(?:\/\d+)?M$/i); if (m) return +m[1]; const y = v.match(/(?:([A-Za-z]{3}) )?(\d{4})/); return y ? Date.UTC(+y[2], Math.max(0, 'janfebmaraprmayjunjulaugsepoctnovdec'.indexOf((y[1] || '').toLowerCase()) / 3), 1) : 8e15; }
  return ['sr', 'coupon', 'yield', 'allin', 'tenor'].includes(key) ? first(v) : v.toLowerCase();
};
const signed = n => n === null || n === undefined ? '—' : (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n);
const pct = v => v === null || v === undefined ? '—' : v.toFixed(2) + '%';
dash.draw('q-rating', sel => {
  const have = new Set(rowsOf(list).map(r => r.grade));
  sel.replaceChildren(new Option('All ratings', ''), ...GRADES.filter(g => have.has(g)).map(g => new Option(g === 'Other' ? 'To be confirmed' : g, g)));
  sel.value = want; sel.onchange = () => { want = sel.value; redraw(); };
});
dash.draw('q-when', sel => {
  const m = metaOf(list), dates = (m?.dates || '').split(',').filter(Boolean).sort().reverse();
  sel.replaceChildren(new Option(m?.date ? `${shown(m.date)} (latest)` : 'Latest', ''), ...dates.map(d => new Option(shown(d), d)));
  sel.value = past; sel.onchange = () => { past = sel.value; open = null; clearSort(); for (const d of ['q-rating', 'q-date', 'q-detail']) dash.draw(d); redraw(); };
});
dash.draw('q-date', el => {
  const d = past || metaOf(list)?.date; el.replaceChildren(); el.textContent = d ? shown(d) : '—';
  if (!past && d && window.DAYS.missed(d) > 1) { const s = document.createElement('b'); s.className = 'do-stale'; s.textContent = ' (older quotes)'; el.append(s); }
});
dash.draw('q-traded', el => { const q = dash.data('bond_trades'); const d = q.status === 'ok' && q.data ? d3.max(q.data, r => r.last_date) : null; el.textContent = d ? shown(d) : '—'; });
dash.draw('q-count', el => { const n = picked(list).length, t = rowsOf(list).length; el.textContent = n === t ? `${t} quotes` : `${n} of ${t} quotes`; });
const message = (tb, n, text) => { const td = tb.insertRow().insertCell(); td.colSpan = n; td.textContent = text; };
const small = (td, text, cls) => { if (!text) return; const s = document.createElement('small'); s.textContent = text; if (cls) s.className = cls; td.append(s); };
const CELL = {
  rank: (td, r) => { td.textContent = r.rank ?? '—'; td.className = 'q-num'; },
  score: (td, r) => { td.textContent = r.score ?? '—'; },
  issuer: (td, r) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'q-link'; b.textContent = r.issuer; b.onclick = () => { open = r.key; dash.draw('q-detail'); all('#' + tabOf(list) + ' [data-detail]', e => e.scrollIntoView({block: 'start'})); }; td.append(b); small(td, r.flags, 'do-stale'); td.className = 'q-iss q-wrap'; },
  yield: (td, r) => { td.textContent = r.yield || '—'; td.className = 'q-num'; },
  last_yield: (td, r) => { td.textContent = pct(r.last_yield); if (r.last_date) small(td, `${short(readIso(r.last_date))}, ₹${r.last_price.toFixed(2)}`); },
  change_bps: (td, r) => { td.textContent = signed(r.change_bps); if (r.change_bps !== null && r.change_bps !== undefined) small(td, `since ${short(readIso(r.prev_date))}, price ${signed(+(r.last_price - r.prev_price).toFixed(2))}`); },
  gap_bps: (td, r) => { td.textContent = signed(r.gap_bps); if (r.gap_bps !== null && (r.stale || r.odd)) small(td, r.stale ? 'old trade' : 'unusual trade'); },
  quote_bps: (td, r) => { td.textContent = signed(r.quote_bps); }};
for (const kind of KINDS) dash.draw('q-' + kind, tb => {
  const cols = [...tb.closest('table').querySelectorAll('thead th')].map(th => th.dataset.field), q = dash.data(past ? 'bq_old_' + kind : 'ranked_' + kind);
  tb.replaceChildren();
  if (q.status === 'loading') return;
  if (q.status !== 'ok') return message(tb, cols.length, 'These quotes could not be loaded.');
  if (!rowsOf(kind).length) return message(tb, cols.length, 'No quotes have been added to this list yet.');
  let rows = picked(kind), group = null; if (!rows.length) return message(tb, cols.length, 'No quotes match this search.');
  const order = [...new Set(rowsOf(kind).map(r => r.bucket))];
  if (sort.key) rows = rows.slice().sort((a, b) => { const x = sortKey(sort.key, a), y = sortKey(sort.key, b); return x === null || y === null ? (x === null) - (y === null) : (x < y ? -1 : x > y ? 1 : a.n - b.n) * sort.dir; });
  else if (best && !past) rows = rows.slice().sort((a, b) => order.indexOf(a.bucket) - order.indexOf(b.bucket) || (a.rank ?? 1e4) - (b.rank ?? 1e4) || a.n - b.n);
  for (const r of rows) {
    if (!sort.key && r.bucket && r.bucket !== group) {
      group = r.bucket; const tr = tb.insertRow(), td = tr.insertCell(); tr.className = 'q-group'; td.colSpan = cols.length;
      const s = document.createElement('span'); s.textContent = group; td.append(s);
    }
    const tr = tb.insertRow(); tr.dataset.key = r.key;
    for (const k of cols) { const td = tr.insertCell(); if (CELL[k]) CELL[k](td, r); else { td.textContent = shown(r[k]); if (['qty', 'type', 'rating', 'remark'].includes(k)) td.className = 'q-wrap'; } }
  }
});

// ---- One bond
dash.draw('q-detail', el => {
  el.replaceChildren(); const r = open && rowsOf(list).find(x => x.key === open); if (!r) return;
  const add = (tag, text, cls, to = el) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; to.append(e); return e; };
  const card = add('div', '', 'do-card'); add('h2', r.issuer, '', card);
  const body = add('div', '', 'q-inset', card), line = t => add('p', t, 'q-line', body);
  line([r.isin || (r.match_isin && `Matched to ISIN ${r.match_isin} by issuer, coupon and maturity`), r.coupon && `coupon ${r.coupon}`, `matures ${shown(r.maturity)}`, r.rating].filter(Boolean).join(', ') + '.');
  if (!past) {
    line(r.rank ? `Ranked ${r.rank} of ${r.of}${r.bucket ? ' in ' + r.bucket : ''}, with a score of ${r.score} out of 100.` : `Not ranked: ${r.why}.`);
    if (r.rank) {
      const ul = add('ul', '', 'q-list', body), li = t => add('li', t, '', ul);
      li(`Credit rating (60%): ${r.credit} points for ${r.grade}${r.cut ? `, after ${r.cut} off for ranking below or without security` : ''}.`);
      li(r.peer_bps === null ? 'Yield against similar bonds (15%): 50 points, because too few bonds in this group have the same rating.' : `Yield against similar bonds (15%): ${Math.round(r.s_peers)} points, ${signed(r.peer_bps)} bps against the middle of the ${r.peers} bonds rated ${r.grade} in this group.${r.peer_bps > 100 ? ' A gap this wide earns nothing extra, because it can be a sign of risk.' : ''}`);
      li(r.odd && !r.stale ? `Yield against the last trade (10%): 50 points, because the last trade, at ${pct(r.last_yield)}, is far from this bond’s usual ${pct(r.usual)}.` : r.gap_bps === null || r.stale ? 'Yield against the last trade (10%): 50 points, because there is no trade in the past 30 days to compare with.' : `Yield against the last trade (10%): ${Math.round(r.s_market)} points, ${signed(r.gap_bps)} bps.`);
      li(r.days22 === null ? (list === 'cp' ? 'How often it trades (15%): 50 points, because commercial paper has no exchange trades here.' : 'How often it trades (15%): 0 points, because it has no exchange data.') : `How often it trades (15%): ${Math.round(r.s_traded)} points, traded on ${r.days22} of the last 22 trading days.`);
    }
    if (r.flags) add('p', `Check first: ${r.flags.toLowerCase()}.`, 'q-line do-stale', body);
    if (r.last_date) line(`Last trade ${shown(r.last_date)}: ${pct(r.last_yield)} at ₹${r.last_price.toFixed(2)}${r.prev_date ? `. Before that, ${shown(r.prev_date)}: ${pct(r.prev_yield)} at ₹${r.prev_price.toFixed(2)}` : ''}.`);
  }
  const m = metaOf(list), quotes = [...oldOf(list), ...(m ? [m] : [])].map(d => { const x = keyed(list, parse(d)).find(q => q.key === r.key); return x && first(x.yield) !== null ? {d: readIso(d.date), v: first(x.yield)} : null; }).filter(Boolean).sort((a, b) => a.d - b.d);
  const cur = past ? null : r, trades = (cur?.trend || '').split(';').filter(Boolean).map(p => p.split(' ')).map(([d, v, w]) => ({d: readIso(d), v: +v, w})).sort((a, b) => a.d - b.d);
  const sets = [{name: 'Exchange trades: middle yield of each week, then daily', pts: trades, c: dash.colors[0]}, {name: 'Our quote', pts: quotes, c: dash.colors[1]}].filter(s => s.pts.length), every = sets.flatMap(s => s.pts);
  add('h3', 'Yield trend (%)', 'q-h3', body);
  if (new Set(every.map(p => +p.d)).size < 2) line('A trend appears once this bond has quotes or trades on at least two dates.');
  else {
    const key = add('div', '', 'q-key', body); for (const s of sets) { const k = add('span', '', '', key), i = add('i', '', '', k); i.style.background = s.c; k.append(s.name); }
    const box = add('div', '', 'do-chart', body), W = Math.max(240, box.clientWidth - 28), H = 230;
    const svg = d3.select(box).append('svg').attr('width', W).attr('height', H).attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img').attr('aria-label', `Yield trend for ${r.issuer}`);
    const [lo, hi] = d3.extent(every, p => p.v), pad = Math.max(.1, (hi - lo) * .1), y = d3.scaleLinear().domain([lo - pad, hi + pad]).nice(4).range([H - 28, 12]), x = d3.scaleUtc().domain(d3.extent(every, p => p.d)).range([46, W - 14]);
    for (const t of y.ticks(4)) { svg.append('line').attr('x1', 46).attr('x2', W).attr('y1', y(t)).attr('y2', y(t)).style('stroke', 'var(--cds-chart-grid)'); svg.append('text').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(t.toFixed(2)); }
    const [d0, d1] = x.domain(); for (const [i, f] of [0, .5, 1].entries()) svg.append('text').attr('x', x(+d0 + (d1 - d0) * f)).attr('y', H - 6).attr('text-anchor', ['start', 'middle', 'end'][i]).text(short(new Date(+d0 + (d1 - d0) * f)));
    for (const s of sets) {
      svg.append('path').attr('d', d3.line().x(p => x(p.d)).y(p => y(p.v))(s.pts)).style('fill', 'none').style('stroke', s.c).style('stroke-width', 2).style('stroke-linejoin', 'round');
      svg.selectAll(null).data(s.pts).join('circle').attr('cx', p => x(p.d)).attr('cy', p => y(p.v)).attr('r', 4).style('fill', s.c).style('stroke', 'var(--color-panel)').style('stroke-width', 1.5);
    }
    const tip = add('div', '', 'do-tip', box); tip.hidden = true;
    svg.on('pointermove pointerdown', e => {
      const mx = d3.pointer(e)[0], near = d3.least(every, p => Math.abs(x(p.d) - mx)).d;
      const week = trades.some(q => +q.d === +near && q.w);
      tip.hidden = false; tip.textContent = `${week ? 'Week ending ' : ''}${long(near)}: ` + sets.map(s => { const p = s.pts.find(q => +q.d === +near); return p && `${s.name.startsWith('Our') ? 'our quote' + (week ? ' that day' : '') : 'traded'} ${p.v.toFixed(2)}%`; }).filter(Boolean).join(', ');
      tip.style.left = Math.max(4, Math.min(x(near) + 20, box.clientWidth - tip.offsetWidth - 4)) + 'px';
    }).on('pointerleave', () => { tip.hidden = true; });
    const more = add('details', '', 'q-more', body); add('summary', 'Show the figures', '', more);
    const t = add('table', '', 'q-table', more), h = t.createTHead().insertRow(); for (const c of ['Date', 'Traded yield', 'Our quote']) add('th', c, '', h);
    const tb = t.createTBody(); for (const d of [...new Set(every.map(p => +p.d))].sort((a, b) => b - a)) { const tr = tb.insertRow(); tr.insertCell().textContent = (trades.some(q => +q.d === d && q.w) ? 'Week ending ' : '') + long(new Date(d)); for (const p of [trades, quotes]) tr.insertCell().textContent = pct(p.find(q => +q.d === d)?.v); }
  }
  const shut = add('button', 'Close', 'q-btn', body); shut.type = 'button'; shut.onclick = () => { open = null; dash.draw('q-detail'); };
});
pick('isin');
})();
