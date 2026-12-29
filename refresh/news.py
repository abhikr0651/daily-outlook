#!/usr/bin/env python3
"""Headlines, outlook and policy notes. Usage: python3 -I news.py OUTDIR   (after collect.py and radar.py)   -> OUTDIR/news.csv
News rows are publishers' own headlines with a link, picked by subject words and time. Outlook rows are sentences built from this run's figures.
Policy rows are the saved summary of the latest statement, or, for a statement without one, the decision itself."""
import csv, json, os, re, sys, datetime as dt
OUT = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__)); D = dt.timedelta
C = json.load(open(OUT + '/candidates.json')); NOW = dt.datetime.fromisoformat(C['run_at'])
Q = {r['name']: r for r in csv.DictReader(open(OUT + '/quotes.csv'))}
R = list(csv.DictReader(open(OUT + '/radar.csv'))) if os.path.exists(OUT + '/radar.csv') else []
P = json.load(open(OUT + '/policy.json')) if os.path.exists(OUT + '/policy.json') else {}
NOTES = json.load(open(HERE + '/cache/policy_notes.json')); ROWS = []
def add(kind, headline, body, source, link): ROWS.append(dict(kind=kind, headline=headline, body=body, source=source, link=link))
# ---- headlines
SITES = {'thehindubusinessline.com': 'BusinessLine', 'economictimes.indiatimes.com': 'The Economic Times', 'livemint.com': 'Mint', 'fxstreet.com': 'FXStreet', 'cnbc.com': 'CNBC', 'business-standard.com': 'Business Standard', 'rbi.org.in': 'RBI'}
def site(link):
    h = re.sub(r'^https?://(www\.)?', '', link).split('/')[0]; return SITES.get(h)      # only publishers whose own link we have
SKIP = re.compile(r'\b(enem(?:y|ies)|slams?|blasts?|rips?|feud|IPO|listing|multibagger|stocks? to (buy|watch)|to buy|buy,? sell|buy or sell|target price|price target|do you own|own any|tech picks|breakout|crossing|DMA|VWAP|RSI|shares? (crash|soar|jump|surge|rise|fall|tumble|gain|drop|slip|rall)\w*|share price|smallcap|small-cap|penny|brokerage|dividend|bonus issue|stock split|Q[1-4]|gold rate in india|price analysis|price forecast|according to fxstreet|hogs?|rare earth|says expert|stocks to|live updates?|market live|markets? live|stocks? in focus|ideas by|F&O|highlights|how the world|year in review|K-pop|big things|explained?|prediction|super rich|AI agents|crypto|bitcoin|astrolog\w*|Motilal|Axis MF)\b|\?|\|', re.I)
KINDS = {
 'debt': [(r'\b(india|indian|rbi|reserve bank|rupee|g-?sec|gilt)\b', 2), (r'\b(bonds?|yields?|g-?secs?|gilts?|debt|t-?bills?|SDLs?|state loans?|OMO|open market|liquidity|repo|CRR|commercial paper|certificates? of deposit|borrowing costs?|auction)\b', 3)],
 'domestic': [(r'\b(india|indian|rbi|rupee|nifty|sensex|d-street|dalal|FIIs?|FPIs?|GST|fiscal|monsoon|foreign exchange reserves|forex reserves|SEBI|new delhi)\b', 3), (r'\b(rupee|nifty|sensex|inflation|GDP|IIP|exports?|imports?|trade deficit|fiscal|FIIs?|FPIs?|economy|growth|tax|reserves|equities|markets?|winning (run|streak)|losing (run|streak)|credit|flows|selloff|sell-off|rate hikes?|interest rates?)\b', 2)],
 'international': [(r'\b(fed|federal reserve|treasur(y|ies)|ECB|bank of japan|boj|bank of england|china|japan|euro|yen|dollar|opec|crude|oil|brent|wti|wall street|S&P|nasdaq|dow|tariffs?|iran|israel|russia|ukraine|cuba|european shares|nikkei|hormuz|u\.?s\.?)\b', 3), (r'\b(yields?|rates?|inflation|shares|stocks|futures|bonds?|oil|crude|gold|minutes|exports?|tariffs?|dollar|economy|markets?)\b', 2)]}
INDIA = re.compile(KINDS['domestic'][0][0], re.I); words = lambda s: {w for w in re.findall(r'[a-z0-9]{3,}', s.lower()) if w not in ('the', 'and', 'for', 'after', 'with', 'from', 'says', 'amid', 'india', 'indian', 'into')}
items = []
for i in C['items']:
    src = site(i['link'])
    if not src or src == 'RBI' or not i['title'] or SKIP.search(i['title']): continue      # RBI's own releases are figures, already on the page
    when = dt.datetime.fromisoformat(i['published'])
    m = re.search(r'/(20\d\d)/(\d\d)/(\d\d)/', i['link'])      # some feeds give the time of the last update; the link has the day of publication
    if m and dt.date(*map(int, m.groups())) not in (when.date(), when.astimezone(dt.timezone(-D(hours=5))).date() if src == 'CNBC' else None): when = dt.datetime(*map(int, m.groups()), 12, tzinfo=when.tzinfo)
    if when.date() != NOW.date(): continue      # only today's news
    if when.tzinfo and when <= NOW + D(minutes=10): items.append((i, src, when))
# One story per subject in each block, and the latest one: otherwise a busy day gives three headlines on the rupee.
TOPICS = [('rupee', r'rupee|paise'), ('indices', r'nifty|sensex|d-street|dalal|indian (shares|equities|stocks)'), ('flows', r'FIIs?|FPIs?|foreign (investors|money)'), ('currencies', r'euro|yen|franc|sterling|pound|dollar|forex'), ('oil', r'crude|oil|brent|wti|opec'), ('wall street', r'wall street|dow|nasdaq|s&p|stock futures|u\.?s\.? stocks'), ('fed', r'fed|federal reserve|treasur(?:y|ies)'), ('asia', r'nikkei|kospi|hang seng|asian? shares|japan|china'), ('europe', r'european shares|stoxx|ecb'), ('conflict', r'strikes?|attacks?|war|ceasefire|missiles?|iran|israel|russia|ukraine|cuba')]
def topic(t): return next((k for k, p in TOPICS if re.search(rf'\b(?:{p})\b', t, re.I)), None)
HOME = ('BusinessLine', 'The Economic Times', 'Mint', 'Business Standard')
ABROAD = re.compile(KINDS['international'][0][0], re.I)
LOOSE = {'debt': r'\b(bonds?|yields?|g-?secs?|gilts?|debt|t-?bills?|SDLs?|liquidity|repo|borrowings?|commercial paper|corporate bonds?|debentures?|NCDs?|deposits?|lending rates?|funding|credit growth)\b',
         'domestic': r'\b(econom(?:y|ic)|industrial|inflation|GDP|IIP|exports?|imports?|GST|tax|fiscal|banks?|PSBs?|markets?|equit(?:y|ies)|shares|demand|output|power|credit|rupee|FinMin|finance ministry|budget|capex|investment)\b'}
WIDER = {'debt': r'\b(RBI|reserve bank|banks?|NBFCs?|lenders?|loans?|rate (?:hikes?|cuts?)|credit)\b'}      # used only when a block would have fewer than three stories
used = []
def pick(kind, most, least=3):
    """Up to `most` of today's stories: first those that name the subject outright, one to a subject; then, while there are fewer than `least` or room is left, related ones."""
    strict, loose, wide = [], [], []
    for i, src, when in items:
        t = i['title']; hits = [bool(re.search(p, t, re.I)) for p, _ in KINDS[kind]]
        if kind == 'international' and (INDIA.search(t) or src in HOME and re.search(r'\b(markets? (likely|set|to|may|seen)|crore|lakh)\b|₹', t, re.I)): continue
        near = all(hits) or kind in LOOSE and src in HOME and re.search(LOOSE[kind], t, re.I) and (INDIA.search(t) or not ABROAD.search(t))
        if not near and kind in WIDER and src in HOME and re.search(WIDER[kind], t, re.I) and (INDIA.search(t) or not ABROAD.search(t)): wide.append((-(NOW - when).total_seconds() / 3600 / 4, when, i, src))
        if not near: continue
        n_words = sum(len(set(m if isinstance(m, str) else m[0] for m in re.findall(p, t, re.I))) for p, _ in KINDS[kind])
        (strict if all(hits) else loose).append((n_words - (NOW - when).total_seconds() / 3600 / 4, when, i, src))
    got = 0; seen, by, newest = {}, {}, {}
    for s, when, i, src in strict: k = topic(i['title']); newest[k] = max(newest.get(k, when), when)
    for pool, per_topic, per_source, goal in ((strict, 1, 2, most), (strict, 2, 3, least), (loose, 2, 3, least + 1), (strict + loose, 9, 9, least), (wide, 9, 9, least)):
        for s, when, i, src in sorted(pool, key=lambda x: -x[0]):
            if got >= goal: break
            w = words(i['title']); k = topic(i['title']) if kind != 'debt' else None
            if k and (seen.get(k, 0) >= per_topic or per_topic == 1 and when < newest.get(k, when) - D(hours=3)) or by.get(src, 0) >= per_source: continue
            if any(len(w & u) >= .4 * min(len(w), len(u)) for u in used): continue      # the same story from another page
            used.append(w); got += 1; seen[k] = seen.get(k, 0) + 1; by[src] = by.get(src, 0) + 1; add(kind, i['title'], f'{when:%-d %B}.', src, i['link'])
RES = next((i for i in C['items'] if i['source'] == 'RBI' and i['title'].startswith('Foreign exchange reserves in the week')), None)
for kind, n in (('debt', 5), ('domestic', 5), ('international', 5)):
    pick(kind, n)
    if kind == 'domestic' and RES and RES['published'][:10] == NOW.date().isoformat() and sum(x['kind'] == kind for x in ROWS) < 3: add(kind, RES['title'], RES['summary'], 'RBI', RES['link'])
# ---- the outlook: this run's figures in sentences
num = lambda v: float(v) if v not in (None, '') else None
day = lambda s: f'{dt.date.fromisoformat(s):%-d %B}'
def inr(v):
    s = str(int(round(v))); return s if len(s) <= 3 else re.sub(r'(?<=\d)(?=(\d\d)+$)', ',', s[:-3]) + ',' + s[-3:]
one = lambda section, name: next((r for r in R if r['section'] == section and r['name'] == name and r['value']), None)
def moved(r, k, unit, over):
    v = num(r[k])
    if v is None: return None
    return f'little changed over {over}' if abs(v) < (1 if unit == 'bps' else .05) else f"{'up' if v > 0 else 'down'} {abs(v):.0f} bps over {over}" if unit == 'bps' else f"{'up' if v > 0 else 'down'} {abs(v):.1f}% over {over}"
def sentence(r, unit):
    m = [x for x in (moved(r, 'w1', unit, 'a week'), moved(r, 'm1', unit, 'a month'), moved(r, 'y1', unit, 'a year')) if x]; return ', '.join(m[:-1]) + ' and ' + m[-1] if len(m) > 1 else ''.join(m)
rbi, fed = one('dates', 'RBI repo rate decision'), one('dates', 'Fed rate decision')
nxt = ' '.join(f'The next {n} decision is on {day(r["asof"])}.' for n, r in (('Fed', fed), ('RBI', rbi)) if r)
b = Q.get('India 10 yr benchmark', {}); us = Q.get('United States', {}); a3 = one('credit', 'AAA bonds, 3 years'); liq = one('liquidity', 'Net RBI liquidity injection'); body = []
if num(b.get('value')): body.append(f"The India 10-year yield closed at {num(b['value']):.2f}% on {day(b['asof'])}" + (f", against {num(us['value']):.2f}% for the US 10-year." if num(us.get('value')) else '.'))
if a3: body.append(f"Three-year AAA company bonds yielded {num(a3['value']):.2f}% on {day(a3['asof'])}, {sentence(a3, 'bps')}.")
if liq: v = num(liq['value']); body.append(f"The RBI was {'lending banks' if v > 0 else 'holding'} a net ₹{abs(v) / 1e5:.2f} lakh crore {'' if v > 0 else 'of their spare cash '}on {day(liq['asof'])}.")
if body: add('view_fi', 'Fixed income: where yields and liquidity stand', ' '.join(body + [nxt]).strip(), 'CCIL, CNBC, NSE, BSE and RBI', 'https://www.rbi.org.in/')
for kind, metal, unit in (('view_gold', 'Gold', '10 g'), ('view_silver', 'Silver', 'kg')):
    i, f = one('metals', f'{metal} 999, India'), one('metals', f'{metal}, New York futures'); body = []
    if i: body.append(f"In India, {metal.lower()} was ₹{inr(num(i['value']))} per {unit} on {day(i['asof'])}, {sentence(i, '%')}.")
    if f: body.append(f"New York futures were ${num(f['value']):,.2f} an ounce on {day(f['asof'])}, {sentence(f, '%')}.")
    if body: add(kind, f'{metal}: how prices have moved', ' '.join(body + ([f'The next Fed decision is on {day(fed["asof"])}.'] if fed else [])), 'IBJA and CNBC', 'https://ibjarates.com/')
# ---- policy
for bank, kind, name in (('RBI', 'rbi', 'Repo rate'), ('Fed', 'fed', 'Fed funds target')):
    p, n = P.get(bank), NOTES.get(bank); r = one('policy', name) or next((x for x in R if x['section'] == 'policy' and x['name'] == name and x['value']), None)
    if n and (not p or n['link'] == p['link']): add(kind, n['headline'], n['body'], n['source'], n['link']); continue
    if not p: continue
    d = dt.date.fromisoformat(p['date']); v = r['value'].replace('-', '% to ') if r else None
    if r and r['asof'] == p['date']: s = f"{'raised' if num(r['d1']) > 0 else 'cut'} its {'repo rate' if bank == 'RBI' else 'target range'} by {abs(num(r['d1'])):.0f} basis points to {v}%"
    else: s = f"left its {'repo rate' if bank == 'RBI' else 'target range'} unchanged" + (f' at {v}%' if v else '')
    add(kind, f"{'RBI' if bank == 'RBI' else 'Fed'}: {'rate ' + s.split()[0] if s.startswith(('raised', 'cut')) else 'no change'}", f"On {d:%-d %B} the {'RBI' if bank == 'RBI' else 'Fed'} {s}. The full statement is linked below.", p['source'], p['link'])
with open(OUT + '/news.csv', 'w', newline='') as f: w = csv.DictWriter(f, ['kind', 'headline', 'body', 'source', 'link']); w.writeheader(); w.writerows(ROWS)
print('news', {k: sum(r['kind'] == k for r in ROWS) for k in dict.fromkeys(r['kind'] for r in ROWS)})
