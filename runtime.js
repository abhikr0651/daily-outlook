// A small stand-in for the dashboard runtime: loads data.json, computes tables on demand, and redraws visible parts.
(async () => {
  const calcs = {}, draws = {}, ready = [];
  let store = null, memo = {}, go = false, text = '', checked = 0;
  const seen = e => !e.closest('[hidden]');
  const paint = e => { if (seen(e)) draws[e.dataset.draw]?.(e); };
  // Saving a file, with the same call as on the original dashboard.
  window.claude = {use: async name => name !== 'downloads' ? null : {save: async ({filename, data}) => {
    const a = document.createElement('a'), url = URL.createObjectURL(new Blob([data], {type: 'application/pdf'}));
    a.href = url; a.download = filename; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
  }}};
  window.dash = {
    colors: ['#2a78d6', '#1baf7a', '#c98500'],
    calc: (id, o) => { calcs[id] = o; },
    data: id => {
      if (!store) return {status: 'error', data: []};
      if (calcs[id]) return {status: 'ok', data: memo[id] ??= calcs[id].fn(...calcs[id].inputs.map(i => dash.data(i).data))};
      return {status: 'ok', data: store[id] ?? []};
    },
    draw: (name, fn) => { if (fn) draws[name] = fn; if (go) document.querySelectorAll(`[data-draw="${name}"]`).forEach(paint); },
    onData: fn => { ready.push(fn); },
    setLink: id => history.replaceState(null, '', '#' + id),
  };
  // Reads data.json; the browser asks the server whether its saved copy is still current. True when the data is new.
  const load = async () => {
    checked = Date.now();
    try { const r = await fetch('data.json', {cache: 'no-cache'}); if (!r.ok) throw Error(r.status); const t = await r.text(); if (t === text) return false; store = JSON.parse(t); text = t; memo = {}; return true; }
    catch (e) { console.error('data.json could not be loaded', e); return false; }
  };
  await load();
  for (const src of ['outlook.js', 'market.js', 'pulse.js', 'report.js']) await new Promise((ok, bad) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = bad; document.body.append(s); });
  go = true; ready.forEach(f => f());
  const all = () => document.querySelectorAll('[data-draw]').forEach(paint);
  new MutationObserver(ms => { for (const m of ms) if (!m.target.hidden) m.target.querySelectorAll('[data-draw]').forEach(paint); })
    .observe(document.body, {attributes: true, attributeFilter: ['hidden'], subtree: true});
  all();
  document.querySelector(`[data-tab="${CSS.escape(location.hash.slice(1))}"]`)?.click();
  // An open tab picks up new data: when it comes back into view and every 15 minutes. The tab, search and scrolling stay as they are.
  const check = async () => {
    if (document.hidden || Date.now() - checked < 6e4) return;
    if (!await load()) return dash.draw('refreshed');
    const at = [...document.querySelectorAll('.do-scroll, .p-tall')].map(e => [e, e.scrollTop, e.scrollLeft]), y = scrollY;
    all(); for (const [e, top, left] of at) { e.scrollTop = top; e.scrollLeft = left; } scrollTo(0, y);
  };
  addEventListener('focus', check); document.addEventListener('visibilitychange', check); setInterval(check, 9e5);
  let t; addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => document.querySelectorAll('[data-draw^="chart"]').forEach(paint), 200); });
})();
