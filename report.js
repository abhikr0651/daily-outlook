// The "Download PDF report" button: writes the Market outlook and Macro and rates tabs as an A4 PDF from the data on the page.
(() => {
  const PW = 595.28, PH = 841.89, M = 36, CW = PW - 2 * M, GAP = 14, HALF = (CW - GAP) / 2, FOOT = 40;
  const NAVY = '#081f5c', HEAD = '#b7c6e4', INK = '#1a1a1a', SOFT = '#5f6368', LINE = '#dddddd', BLUE = '#2a78d6', UP = '#1a7a3c', DOWN = '#b3261e', WARN = '#8a5300';
  // Character widths of the PDF's built-in fonts, for codes 32 to 126.
  const WIDE = {
    F1: [278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584],
    F2: [278,333,474,556,556,889,722,238,333,333,389,584,278,333,278,278,556,556,556,556,556,556,556,556,556,556,333,333,584,584,584,611,975,722,722,722,722,667,611,778,722,278,556,722,611,833,722,778,667,778,722,667,611,722,667,944,667,667,611,333,278,333,584,556,333,556,611,556,611,556,333,611,611,278,278,556,278,889,611,611,611,611,389,556,333,611,556,778,556,556,500,389,280,389,584]};
  const EXTRA = {'–': [0x96, 556, 556], '—': [0x97, 1000, 1000], '‘': [0x91, 222, 278], '’': [0x92, 222, 278], '“': [0x93, 333, 500], '”': [0x94, 333, 500], '•': [0x95, 350, 350], '€': [0x80, 556, 556], '…': [0x85, 1000, 1000], '\u00a0': [0x20, 278, 278]};
  // These fonts have no rupee sign or true minus, so they become "Rs" and an en dash.
  const clean = s => [...String(s ?? '').replace(/[\u2009\u202f]/g, ' ').replace(/₹\s?(?=\d)/g, 'Rs\u00a0').replace(/₹/g, 'Rs').replace(/−/g, '–').replace(/[\u2010\u2011]/g, '-')]
    .map(c => EXTRA[c] || /[\x20-\x7e\xa1-\xff]/.test(c) ? c : c.normalize('NFD').replace(/[^\x20-\x7e]/g, '') || '?').join('');
  const width = (s, size, font = 'F1') => { let w = 0; for (const c of clean(s)) { const e = EXTRA[c], i = c.charCodeAt(0) - 32; w += e ? e[font === 'F1' ? 1 : 2] : WIDE[font][i] ?? 556; } return w * size / 1000; };
  const code = s => [...clean(s)].map(c => { const n = EXTRA[c]?.[0] ?? c.charCodeAt(0); return n > 126 || c === '(' || c === ')' || c === '\\' ? '\\' + n.toString(8).padStart(3, '0') : String.fromCharCode(n); }).join('');
  const f = n => (+n).toFixed(2), rgb = h => [1, 3, 5].map(i => (parseInt(h.slice(i, i + 2), 16) / 255).toFixed(3)).join(' ');
  const wrap = (s, max, size, font) => { const out = []; let line = ''; for (const w of clean(s).split(/ +/)) { const next = line ? line + ' ' + w : w; if (line && width(next, size, font) > max) { out.push(line); line = w; } else line = next; } if (line) out.push(line); return out; };
  const fit = (s, max, size, font) => { let t = clean(s); if (width(t, size, font) <= max) return t; while (t && width(t + '…', size, font) > max) t = t.slice(0, -1); return t.trimEnd() + '…'; };

  // Pages are drawn with y measured down from the top.
  function sheet() {
    const pages = []; let ops, links;
    const api = {
      add() { ops = []; links = []; pages.push({ops, links}); },
      rect(x, y, w, h, fill, stroke) { if (fill) ops.push(`${rgb(fill)} rg ${f(x)} ${f(PH - y - h)} ${f(w)} ${f(h)} re f`); if (stroke) ops.push(`${rgb(stroke)} RG 0.6 w ${f(x)} ${f(PH - y - h)} ${f(w)} ${f(h)} re S`); },
      line(pts, color, w = 0.5) { ops.push(`${rgb(color)} RG ${w} w 1 j 1 J ` + pts.map(([x, y], i) => `${f(x)} ${f(PH - y)} ${i ? 'l' : 'm'}`).join(' ') + ' S'); },
      dot(x, y, r, color) { const k = r * .5523, Y = PH - y; ops.push(`${rgb(color)} rg ${f(x + r)} ${f(Y)} m ${f(x + r)} ${f(Y + k)} ${f(x + k)} ${f(Y + r)} ${f(x)} ${f(Y + r)} c ${f(x - k)} ${f(Y + r)} ${f(x - r)} ${f(Y + k)} ${f(x - r)} ${f(Y)} c ${f(x - r)} ${f(Y - k)} ${f(x - k)} ${f(Y - r)} ${f(x)} ${f(Y - r)} c ${f(x + k)} ${f(Y - r)} ${f(x + r)} ${f(Y - k)} ${f(x + r)} ${f(Y)} c f`); },
      text(s, x, y, {size = 8, font = 'F1', color = INK, align = 'left'} = {}) { const w = width(s, size, font); if (align === 'right') x -= w; if (align === 'center') x -= w / 2; ops.push(`BT ${rgb(color)} rg /${font} ${size} Tf ${f(x)} ${f(PH - y)} Td (${code(s)}) Tj ET`); return w; },
      link(url, x, y, w, h) { links.push({url, box: [x, PH - y - h, x + w, PH - y].map(f).join(' ')}); },
      each(fn) { pages.forEach((p, i) => { ops = p.ops; links = p.links; fn(i + 1, pages.length); }); },
      bytes(title) {
        const objs = [], put = s => objs.push(s), n = pages.length, first = 6, pageAt = [];
        let next = first; for (const p of pages) { pageAt.push(next); next += 2 + p.links.length; }
        const u16 = s => '<FEFF' + [...s].map(c => c.charCodeAt(0).toString(16).padStart(4, '0')).join('') + '>';
        put('<< /Type /Catalog /Pages 2 0 R /Lang (en-IN) /ViewerPreferences << /DisplayDocTitle true >> >>');
        put(`<< /Type /Pages /Count ${n} /Kids [${pageAt.map(i => i + ' 0 R').join(' ')}] >>`);
        for (const b of ['Helvetica', 'Helvetica-Bold']) put(`<< /Type /Font /Subtype /Type1 /BaseFont /${b} /Encoding /WinAnsiEncoding >>`);
        put(`<< /Title ${u16(title)} >>`);
        pages.forEach((p, i) => {
          const at = pageAt[i], body = p.ops.join('\n');
          put(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${PW} ${PH}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${at + 1} 0 R /Annots [${p.links.map((_, k) => `${at + 2 + k} 0 R`).join(' ')}] >>`);
          put(`<< /Length ${body.length} >>\nstream\n${body}\nendstream`);
          for (const l of p.links) put(`<< /Type /Annot /Subtype /Link /Rect [${l.box}] /Border [0 0 0] /A << /S /URI /URI (${encodeURI(decodeURI(l.url)).replace(/[()\\]/g, c => '%' + c.charCodeAt(0).toString(16))}) >> >>`);
        });
        let out = '%PDF-1.4\n'; const at = objs.map((o, i) => { const p = out.length; out += `${i + 1} 0 obj\n${o}\nendobj\n`; return p; }), x = out.length;
        out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n${at.map(p => String(p).padStart(10, '0') + ' 00000 n \n').join('')}trailer\n<< /Size ${objs.length + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n${x}\n%%EOF\n`;
        return Uint8Array.from(out, c => c.charCodeAt(0));
      }};
    return api;
  }

  const readDay = d3.utcParse('%Y-%m-%d'), dm = d3.utcFormat('%-d %b'), my = d3.utcFormat('%b %y');
  const rowsOf = id => { const q = dash.data(id); return q.status === 'ok' ? q.data || [] : []; };
  const num = v => v === null || v === undefined || v === '' ? '—' : (+v).toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 4});
  const signed = v => v === null || v === undefined || v === '' ? '—' : (+v > 0 ? '+' : +v < 0 ? '−' : '') + Math.abs(+v);

  function build() {
    const quotes = rowsOf('quotes'), history = rowsOf('history'), macro = rowsOf('macro'), news = rowsOf('news'), run = new Date(quotes[0].run_at), p = sheet();
    const ist = o => new Intl.DateTimeFormat('en-IN', {timeZone: 'Asia/Kolkata', ...o}).format(run), dated = ist({weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'});
    const find = n => quotes.find(r => r.name === n) || {}, onDay = r => r.asof ? d3.utcFormat('%-d %B')(readDay(r.asof)) : 'an unknown date';
    const live = find('Nifty 50').detail || '', open = !!live;
    p.add();
    // Title band
    p.rect(0, 0, PW, 104, NAVY);
    p.text('IIFL Capital', M, 28, {size: 9, color: '#c9d4ee'}); p.text(`Page refreshed ${ist({day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false})} IST`, PW - M, 28, {size: 9, color: '#c9d4ee', align: 'right'});
    p.text('Daily Outlook', M, 54, {size: 24, font: 'F2', color: '#ffffff'}); p.text(find('Nifty 50').asof ? `${/open/.test(live) ? 'Market open on' : open ? 'Provisional close of' : 'Market close of'} ${onDay(find('Nifty 50'))} ${find('Nifty 50').asof.slice(0, 4)}` : dated, PW - M, 54, {size: 11, font: 'F2', color: '#ffffff', align: 'right'});
    const n = find('Nifty 50'), lead = `Nifty 50 ${open ? 'was at' : 'closed at'} ${num(n.value)} (${signed(n.change)}%) on ${onDay(n)}. The India 10-year was quoted at ${num(find('India 10 yr, market quote').value)}% on ${onDay(find('India 10 yr, market quote'))} and the US 10-year at ${num(find('United States').value)}% on ${onDay(find('United States'))}.`;
    wrap(lead, CW, 10).slice(0, 2).forEach((l, i) => p.text(l, M, 76 + i * 14, {size: 10, color: '#ffffff'}));

    const card = (title, x, y, w, h) => { p.rect(x, y, w, h, '#ffffff', LINE); p.rect(x, y, w, 19, HEAD); p.text(title, x + 8, y + 13, {size: 9.5, font: 'F2', color: NAVY}); };
    // Charts
    const chart = (title, name, dp, x, y, w, h) => {
      card(title, x, y, w, h);
      const pts = history.filter(r => r.series === name && r.value).map(r => ({d: readDay(r.date), v: +r.value})), show = v => v.toLocaleString('en-IN', {minimumFractionDigits: dp, maximumFractionDigits: dp});
      if (pts.length < 2) return p.text('No data in the latest refresh.', x + 8, y + 36, {color: SOFT});
      const last = pts[pts.length - 1]; p.text(`${dm(pts[0].d)} to ${dm(last.d)}`, x + 8, y + 31, {size: 7, color: SOFT});
      const sy = d3.scaleLinear().domain(d3.extent(pts, q => q.v)).nice(4).range([y + h - 20, y + 46]), ticks = sy.ticks(4), left = x + 14 + Math.max(...ticks.map(t => width(show(t), 7)));
      const sx = d3.scaleUtc().domain(d3.extent(pts, q => q.d)).range([left, x + w - 20]);
      for (const t of ticks) { p.line([[left, sy(t)], [x + w - 8, sy(t)]], '#e5e5e5'); p.text(show(t), left - 5, sy(t) + 2.5, {size: 7, color: SOFT, align: 'right'}); }
      for (let i = 0; i < 4; i++) { const q = pts[Math.round(i * (pts.length - 1) / 3)]; p.text(dm(q.d), sx(q.d), y + h - 8, {size: 7, color: SOFT, align: i ? 'center' : 'left'}); }
      p.line(pts.map(q => [sx(q.d), sy(q.v)]), BLUE, 1.4); p.dot(sx(last.d), sy(last.v), 2.4, BLUE);
      p.text(show(last.v), x + w - 8, Math.max(y + 40, sy(last.v) - 7), {size: 8, font: 'F2', align: 'right'});
    };
    chart('India 10-year benchmark yield (%)', 'India 10 yr', 2, M, 118, HALF, 158); chart('Nifty 50 close', 'Nifty 50', 0, M + HALF + GAP, 118, HALF, 158);

    // Tables, two columns that share the space left on the page
    const market = (title, first, change, block) => ({title, heads: [first, block === 'gsec' || block === 'yields' ? 'Yield %' : block === 'india' ? 'Level' : 'Close', change, 'As of'], rows: quotes.filter(r => r.block === block).map(r => {
      const d = readDay(r.asof || ''), stale = window.DAYS.stale(r), c = r.change === null || r.change === '' ? 0 : +r.change;
      return {name: r.name, sub: r.value ? r.detail : r.note, cells: [num(r.value), signed(r.change), d ? dm(d) : '—'], tone: r.change_unit === '%' && c ? (c > 0 ? UP : DOWN) : INK, stale};
    })});
    const facts = {title: 'Economic indicators (year on year)', heads: ['Indicator', 'Previous', 'Latest'], rows: macro.map(r => ({name: r.indicator, cells: ['prior', 'latest'].map(k => r[k] ? (+r[k]).toFixed(2) + '%' : '—'), subs: ['prior', 'latest'].map(k => { const d = readDay(r[k + '_month'] || ''); return d ? my(d) : ''; }), tone: INK}))};
    const columns = [[market('G-Sec and bond yields', 'Security', 'Bps', 'gsec'), facts], [market('Indian indices', 'Index', 'Change %', 'india'), market('Global markets', 'Market', 'Change %', 'global'), market('Global 10-year yields', 'Country', 'Bps', 'yields')]];
    const note = wrap('Figures come from public sources and may be delayed. “Stale” marks a figure that is two or more expected updates behind, counted in Indian working days. T-bill yields are the cut-offs at the last weekly auction, dated on the auction day. SDL 10 yr is the amount-weighted cut-off on 10-year state paper at the latest auction that had any. The 7.21% GS 2036 is at its last auction cut-off. AAA yields are value-weighted averages of recent NSE and BSE trades in government-backed AAA companies; their spread first puts the G-sec yield on the same once-a-year basis. Global yields are from CNBC, and ANBIMA for Brazil: the latest quote, or the last close if that market was shut. Brent is one named contract. This report is for information only and is not investment advice.', CW, 7);
    note.forEach((l, i) => p.text(l, M, PH - FOOT - 4 - (note.length - 1 - i) * 9.5, {size: 7, color: SOFT}));
    const top = 290, space = PH - FOOT - 16 - note.length * 9.5 - top, rowH = Math.min(21, ...columns.map(c => (space - c.length * 33 - (c.length - 1) * 12) / Math.max(1, d3.sum(c, t => t.rows.length))));
    columns.forEach((col, i) => {
      let y = top; const x = M + i * (HALF + GAP);
      for (const t of col) {
        card(t.title, x, y, HALF, 33 + t.rows.length * rowH);
        const stops = t.heads.length === 4 ? [x + HALF - 92, x + HALF - 48, x + HALF - 8] : [x + HALF - 70, x + HALF - 8], label = {size: 7, color: SOFT};
        p.text(t.heads[0], x + 8, y + 29, label); t.heads.slice(1).forEach((h, k) => p.text(h, stops[k], y + 29, {...label, align: 'right'}));
        y += 33;
        for (const r of t.rows) {
          p.line([[x, y], [x + HALF, y]], LINE);
          const two = r.sub || r.subs || r.stale, base = y + (two ? rowH * .43 : rowH * .5 + 3), low = y + rowH * .43 + 7.5, max = stops[0] - x - 48;
          p.text(fit(r.name, max, 8), x + 8, r.sub ? base : y + rowH * .5 + 3); if (r.sub) p.text(fit(r.sub, max, 6.5), x + 8, low, {size: 6.5, color: SOFT});
          r.cells.forEach((c, k) => { const under = r.subs?.[k] || (r.stale && k === 2 && 'Stale'); p.text(c, stops[k], under ? y + rowH * .43 : y + rowH * .5 + 3, {align: 'right', color: k === 1 && !r.subs ? r.tone : INK}); if (under) p.text(under, stops[k], low, {size: 6.5, align: 'right', font: r.subs ? 'F1' : 'F2', color: r.subs ? SOFT : WARN}); });
          y += rowH;
        }
        y += 12;
      }
    });

    // Text pages and the macro and rates pages
    let y = 0; const newPage = () => { p.add(); p.rect(0, 0, PW, 40, NAVY); p.text('Daily Outlook', M, 25, {size: 12, font: 'F2', color: '#ffffff'}); p.text(`Refreshed ${dated}`, PW - M, 25, {size: 9, color: '#c9d4ee', align: 'right'}); y = 56; };
    const room = h => { if (y + h > PH - FOOT - 8) newPage(); };
    const articles = (title, kinds, caution = '') => {
      const items = news.filter(r => kinds.includes(r.kind)).sort((a, b) => kinds.indexOf(a.kind) - kinds.indexOf(b.kind)).map(r => ({r, head: wrap(r.headline, CW - 16, 10, 'F2'), body: wrap(r.body, CW - 16, 9)}));
      const tall = a => a.head.length * 13 + a.body.length * 12.5 + 20;
      room(24 + (caution ? 12 : 0) + (items[0] ? tall(items[0]) : 16)); p.rect(M, y, CW, 19, HEAD); p.text(title, M + 8, y + 13, {size: 9.5, font: 'F2', color: NAVY}); y += 24;
      if (caution) { p.text(caution, M + 8, y + 7, {size: 7.5, color: SOFT}); y += 12; }
      if (!items.length) { p.text('No drafted text for this refresh.', M + 8, y + 9, {size: 9, color: SOFT}); y += 22; }
      items.forEach((a, i) => {
        room(tall(a)); if (i && y > 60) p.line([[M + 8, y - 1], [M + CW - 8, y - 1]], LINE);
        for (const l of a.head) { p.text(l, M + 8, y + 11, {size: 10, font: 'F2'}); y += 13; }
        for (const l of a.body) { p.text(l, M + 8, y + 11, {size: 9}); y += 12.5; }
        const web = /^https?:\/\//.test(a.r.link || ''), w = p.text(a.r.source || '', M + 8, y + 10, {size: 7.5, color: web ? BLUE : SOFT});
        if (web) p.link(a.r.link, M + 8, y + 2, w, 11);
        y += 20;
      });
      y += 6;
    };
    const cautionOf = id => document.querySelector(`#${id} .do-sub`)?.textContent || '';

    const P = window.PULSE;
    if (P && rowsOf('radar').length) {
      const brief = s => s.replace('Commercial paper', 'CP').replace('3 months, large companies', '3m, companies').replace('3 months, finance companies', '3m, lenders').replace(/(\d) years?$/, '$1 yr'), T = c => c.t ?? c, S = c => c.s || '';
      // A table block: columns as wide as their text, the first one takes the rest. Notes wrap under the title.
      const grid = (title, t, note = '') => ({
        height: w => 33 + (note ? wrap(note, w - 16, 7).length * 9 + 2 : 0) + t.rows.reduce((h, r) => h + (r.some(S) ? 18 : 12.5), 0),
        draw(x, top, w) {
          card(title, x, top, w, this.height(w)); let at = top + 19;
          if (note) { for (const l of wrap(note, w - 16, 7)) { at += 9; p.text(l, x + 8, at, {size: 7, color: SOFT}); } at += 2; }
          const n = t.heads.length, wide = t.heads.map((h, k) => Math.max(width(h, 7), ...t.rows.map(r => Math.max(width(T(r[k]), 8), width(S(r[k]), 6.5))))), used = d3.sum(wide.slice(1)), pad = Math.max(6, Math.min(34, (w - 16 - Math.min(wide[0], w * .55) - used) / (n - 1)));
          const stops = []; let edge = x + w - 8; for (let k = n - 1; k > 0; k--) { stops[k] = edge; edge -= wide[k] + pad; }
          p.text(t.heads[0], x + 8, at + 10, {size: 7, color: SOFT}); t.heads.forEach((h, k) => { if (k) p.text(h, stops[k], at + 10, {size: 7, color: SOFT, align: 'right'}); }); at += 14;
          for (const r of t.rows) {
            const high = r.some(S) ? 18 : 12.5; p.line([[x, at], [x + w, at]], LINE);
            r.forEach((c, k) => {
              const s = S(c), base = at + (s ? 8.2 : high / 2 + 2.8), tone = t.tone && t.heads[k] !== 'Price' && /^[+−]/.test(T(c)) ? (T(c)[0] === '+' ? UP : DOWN) : INK;
              p.text(k ? T(c) : fit(T(c), edge - x - 6, 8), k ? stops[k] : x + 8, base, {align: k ? 'right' : 'left', color: tone});
              if (s) p.text(k ? s : fit(s, edge - x - 6, 6.5), k ? stops[k] : x + 8, at + 15.4, {size: 6.5, align: k ? 'right' : 'left', color: c.w ? WARN : SOFT});
            });
            at += high;
          }
        }});
      const plot = (c, h = 132) => ({height: () => h, draw(x, top, w) {
        card(c.title, x, top, w, h);
        const list = c.series().map(([label, pts], i) => ({label, pts, color: [BLUE, '#1baf7a', '#c98500'][i]})).filter(s => s.pts.length > 1), fmt = (v, d = c.dp) => (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-IN', {minimumFractionDigits: d, maximumFractionDigits: d});
        if (!list.length) return p.text('No data in the latest refresh.', x + 8, top + 34, {color: SOFT});
        let lx = x + 8; if (list.length > 1) for (const s of list) { p.line([[lx, top + 28.5], [lx + 10, top + 28.5]], s.color, 1.6); lx += 14 + p.text(brief(s.label), lx + 13, top + 31, {size: 7, color: SOFT}) + 10; }
        const all = list.flatMap(s => s.pts), ext = d3.extent(all, q => q.v); if (c.zero) { ext[0] = Math.min(0, ext[0]); ext[1] = Math.max(0, ext[1]); }
        const sy = d3.scaleLinear().domain(ext).nice(4).range([top + h - 19, top + 40]), ticks = sy.ticks(4), show = v => (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-IN', {maximumFractionDigits: 2});
        const left = x + 13 + Math.max(...ticks.map(t => width(show(t), 7))), ends = list.map(s => s.pts[s.pts.length - 1]), right = x + w - 14 - Math.max(...ends.map(e => width(fmt(e.v), 7.5, 'F2'))), sx = d3.scaleUtc().domain(d3.extent(all, q => q.d)).range([left, right]);
        for (const t of ticks) { p.line([[left, sy(t)], [right, sy(t)]], c.zero && !t ? '#999999' : '#e5e5e5'); p.text(show(t), left - 5, sy(t) + 2.5, {size: 7, color: SOFT, align: 'right'}); }
        for (const t of sx.ticks(4)) if (sx(t) > left + 8 && sx(t) < right + 4) p.text(d3.utcFormat(c.long ? '%Y' : '%b %y')(t), sx(t), top + h - 7, {size: 7, color: SOFT, align: 'center'});
        for (const s of list) p.line(s.pts.flatMap((q, i) => c.step && i ? [[sx(q.d), sy(s.pts[i - 1].v)], [sx(q.d), sy(q.v)]] : [[sx(q.d), sy(q.v)]]), s.color, 1.3);
        const tags = list.map((s, i) => ({s, e: ends[i], at: sy(ends[i].v)})).sort((a, b) => a.at - b.at); tags.forEach((g, i) => { if (i) g.at = Math.max(g.at, tags[i - 1].at + 8.5); });
        for (const g of tags) { p.dot(sx(g.e.d), sy(g.e.v), 2.2, g.s.color); p.text(fmt(g.e.v), sx(g.e.d) + 5, g.at + 2.7, {size: 7.5, font: 'F2'}); }
      }});
      const stack = (...b) => ({height: w => d3.sum(b, q => q.height(w)) + 10 * (b.length - 1), draw(x, top, w) { for (const q of b) { q.draw(x, top, w); top += q.height(w) + 10; } }});
      const row = (...b) => { const w = b.length > 1 ? HALF : CW, h = Math.max(...b.map(q => q.height(w))); room(h); b.forEach((q, i) => q.draw(M + i * (HALF + GAP), y, w)); y += h + 11; };
      const head = (s, next) => { room(next + 22); p.text(s, M, y + 9, {size: 12, font: 'F2', color: NAVY}); y += 17; };
      const t = Object.fromEntries(Object.entries(P.T).map(([k, make]) => [k, make()]));
      newPage(); head('Policy watch', 90);
      row(grid('Major central banks and 10-year yields', t.banks, 'Policy rates with the last change and the next decision. The euro area’s yield is Germany’s. Yield changes are since the previous close.'));
      row(grid('Latest inflation, change on a year earlier', t.inflation), stack(grid('RBI and Fed policy rates', {...t.policy, heads: ['Rate', 'Now', 'Last move', 'Year ago', '1 year']}), plot(P.C.policy, 115)));
      articles('What the RBI and the Fed said', ['rbi', 'fed'], cautionOf('p-reading'));
      newPage(); head('Credit, liquidity, funds and metals', 200);
      row(grid('Commercial paper and corporate bonds', {...t.credit, rows: t.credit.rows.map(([a, ...b]) => [{...a, t: a.t.replace('Commercial paper', 'CP')}, ...b])}, 'Value-weighted averages of actual trades; changes in bps. AAA: government-backed companies, NSE and BSE. The 1-year spread is over the latest 364-day T-bill cut-off. CP: commercial paper, F-TRAC; large companies include state-owned lenders. A dash means too few trades to compare.'));
      row(plot(P.C.credit), plot(P.C.liquidity));
      row(grid('Corporate fixed deposit rates', t.fd, '“Before” is an earlier rate card, on the date shown, from before the RBI’s October 2026 increase. Rates are for 12 / 24 / 36 months.'));
      row(grid('Net liquidity, foreign exchange reserves and foreign debt flows', t.liquidity));
      row(grid('Money market, short duration and gilt funds', t.funds, 'Median of up to six large direct plans. Past returns, not portfolio yields. Short duration and gilt funds move with bond prices.'));
      row(grid('Gold and silver', t.metals));
            row(plot(P.C.gold), plot(P.C.silver));
      head('What lies ahead', 150);
      articles('Fixed income, gold and silver', ['view_fi', 'view_gold', 'view_silver'], cautionOf('p-views'));
      row(grid('RBI and Fed decisions', t.dates));
    }

    // News
    newPage();
    articles('Debt markets', ['debt'], cautionOf('debt')); articles('Domestic news', ['domestic']); articles('International news', ['international']);
    p.each((i, all) => { p.line([[M, PH - FOOT + 6], [PW - M, PH - FOOT + 6]], LINE); p.text('IIFL Capital Daily Outlook', M, PH - FOOT + 20, {size: 7.5, color: SOFT}); p.text(`Page ${i} of ${all}`, PW - M, PH - FOOT + 20, {size: 7.5, color: SOFT, align: 'right'}); });
    return {filename: `Daily-Outlook-${new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Kolkata'}).format(run)}.pdf`, data: p.bytes(`Daily Outlook, ${dated}`)};
  }

  let status = '', saver = null;
  const say = s => { status = s; dash.draw('r-status'); };
  dash.draw('r-status', el => { el.textContent = status; });
  const button = document.querySelector('#r-download');
  button.addEventListener('click', async () => {
    if (!rowsOf('quotes').length) return say('The market figures have not loaded yet. Try again in a moment.');
    button.disabled = true; say('Preparing the report…');
    try { await saver.save(build()); say('Report downloaded.'); }
    catch (e) { say(e?.code === 'declined' ? 'Download cancelled.' : e?.code === 'rate_limited' ? 'A download is already waiting for your answer.' : 'The report could not be downloaded.'); if (!e?.code) console.error(e); }
    button.disabled = false;
  });
  Promise.resolve(window.site?.use('downloads')).then(d => { saver = d || null; button.hidden = !saver; });
})();
