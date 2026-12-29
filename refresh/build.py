#!/usr/bin/env python3
"""Puts one run's figures into the site's data.json. Usage: python3 -I build.py OUTDIR data.json   (after collect.py, radar.py and news.py)
Stops without touching data.json when the run is badly incomplete."""
import csv, json, os, re, sys
OUT, DATA = sys.argv[1:3]
clean = lambda s: ' '.join(s.replace('|', '/').split())
def table(n): return '\n'.join('|'.join(map(clean, r)) for r in csv.reader(open(f'{OUT}/{n}.csv', newline='')))
def stop(why): print('STOPPED, the site keeps its last data:', why); sys.exit(1)
old = json.load(open(DATA)); new = {}
for n in ('quotes', 'history', 'macro', 'news', 'radar', 'trend', 'moves'):
    try: t = table(n)
    except OSError: t = ''
    if '\n' in t: new[n] = t
    elif n in ('quotes', 'history', 'news'): stop(f'{n} is missing or empty')
    else: new[n] = old['saved_' + n][0]['table']; print('KEPT the last', n, 'because this run has none')
Q = list(csv.DictReader(open(OUT + '/quotes.csv'))); have = {r['name'] for r in Q if r['value']}
lost = [r['name'] for r in Q if not r['value']]
if len(lost) > len(Q) / 4: stop(f'{len(lost)} of {len(Q)} market figures are missing: {lost}')
need = {'Nifty 50', 'USD/INR', 'Gold 999 (₹/10 g)', 'United States'} - have
if len(need) > 1: stop(f'main figures missing: {sorted(need)}')
rows = list(csv.DictReader(open(OUT + '/radar.csv'))) if os.path.exists(OUT + '/radar.csv') else []
gone = [r for r in rows if r['section'] != 'check' and not r['value']]
if rows and len(gone) > len(rows) / 5:
    for n in ('radar', 'trend', 'moves'): new[n] = old['saved_' + n][0]['table']
    print(f'KEPT the last macro figures: {len(gone)} were missing in this run')
# A figure that disagrees with its second source is withheld until the two agree again. The comparisons stay in the run's log.
C = {r['name']: r['chg'] for r in rows if r['section'] == 'check'}
if os.path.exists(OUT + '/checks.csv'): C.update({r['name']: r['result'] for r in csv.DictReader(open(OUT + '/checks.csv'))})      # a run that reuses the macro figures still checks its market figures
bad = [n for n, x in C.items() if x == 'differs']; print('checks:', {k: list(C.values()).count(k) for k in ('ok', 'differs', 'not compared')})
for name in bad: print(f'::warning::{name} differs from its second source')
def edit(part, change):
    head, *body = [l.split('|') for l in new[part].split('\n')]; out = [head]
    for l in body:
        r = change(dict(zip(head, l)))
        if r: out.append([r[k] for k in head])
    new[part] = '\n'.join('|'.join(l) for l in out)
def hold(r, name):
    if name in bad: r.update(value='', detail='Being updated', **{k: '' for k in ('change', 'd1', 'w1', 'm1', 'y1') if k in r})
    return r
edit('quotes', lambda r: hold(r, r['name'] + ' 10-year yield' if r['block'] == 'yields' else r['name']))
edit('radar', lambda r: None if r['section'] == 'check' else hold(r, {'cpi': r['name'] + ' inflation', 'cb': r['detail'] + ' policy rate'}.get(r['section'], '')))
text = json.dumps({'saved_' + k: [{'table': v}] for k, v in new.items()}, ensure_ascii=False, separators=(',', ':'))
if re.search(r'/Users/|/home/|[\w.+-]+@[\w-]+\.\w{2,}', text): stop('the data holds an email address or a file path')
if re.search(r'\bIN[E0-9][0-9A-Z]{9}\b', text): stop('the data holds a bond ISIN')
open(DATA, 'w', encoding='utf-8').write(text); print('built', {k: len(v) for k, v in new.items()}, '| missing', lost + [r['name'] for r in gone])
