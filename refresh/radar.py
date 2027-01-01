#!/usr/bin/env python3
"""Daily Outlook, macro and rates: public sources only, standard library. Run after collect.py.
Usage: python3 -I radar.py OUTDIR
Writes radar.csv, moves.csv, trend.csv and policy.json. It adds its own second-source checks to those in collect.py's checks.csv. A source that fails leaves an empty value and a note.
max_missed is how many Indian working days may pass after a figure's date before the page marks it stale.
cache/ keeps what sources do not republish: IBJA closes, FD cards and the RBI's daily liquidity figure, by date."""
import sys, os, re, csv, json, html, time, subprocess, tempfile, statistics, io, zipfile
import urllib.request, urllib.parse
import datetime as dt
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = HERE + '/cache'
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); NOW = dt.datetime.now(IST); TODAY = NOW.date(); D = dt.timedelta
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
problems = []
def get(url, tries=2, timeout=40):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == tries - 1: raise
        except Exception:
            if i == tries - 1: raise
        time.sleep(2)
def text(b):
    s = b.decode('utf8', 'ignore') if isinstance(b, bytes) else b
    s = re.sub(r'(?is)<(script|style).*?</\1>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
def attempt(name, fn, default=None):
    try: return fn()
    except Exception as e: problems.append(f'{name}: {type(e).__name__} {str(e)[:120]}'); return default
def load(name): return json.load(open(f'{CACHE}/{name}')) if os.path.exists(f'{CACHE}/{name}') else {}
def store(name, d):
    p = f'{CACHE}/{name}'; json.dump(d, open(p + '.tmp', 'w'), indent=0, sort_keys=True); os.replace(p + '.tmp', p)
def reuse():      # between full runs these slower figures stand, so that market prices can be refreshed often
    k = load('macro_run.json'); mins = int(os.environ.get('MACRO_EVERY') or 0)
    if not k or (NOW - dt.datetime.fromisoformat(k['at'])).total_seconds() > mins * 60: return
    old = json.load(open(os.path.dirname(HERE) + '/data.json'))
    for n in ('radar', 'trend', 'moves'):
        with open(f'{OUT}/{n}.csv', 'w', newline='') as f: csv.writer(f).writerows(l.split('|') for l in old[f'saved_{n}'][0]['table'].split('\n'))
    json.dump(k['policy'], open(f'{OUT}/policy.json', 'w'), ensure_ascii=False); print('macro figures stand from', k['at']); sys.exit()
def date(s, *fmts):
    s = re.sub(r'\s+', ' ', s.replace(',', ' ')).strip()
    for f in fmts or ('%d %B %Y', '%B %d %Y', '%b %d %Y', '%d %b %Y'):
        try: return dt.datetime.strptime(s, f).date()
        except ValueError: pass
    raise ValueError('date ' + s)
paren = lambda s: (-1 if s[0] in '(-' else 1) * float(s.strip('()-').replace(',', ''))
COLS = ['section', 'name', 'value', 'unit', 'asof', 'prior', 'prior_asof', 'd1', 'w1', 'm1', 'y1', 'chg', 'detail', 'source', 'max_missed']
ROWS = []
def add(section, name, value=None, asof=None, source='', max_missed=2, unit='%', prior=None, prior_asof=None, d1=None, w1=None, m1=None, y1=None, chg='', detail=''):
    iso = lambda d: d.isoformat() if isinstance(d, dt.date) else d
    ROWS.append(dict(section=section, name=name, value=value, unit=unit, asof=iso(asof), prior=prior, prior_asof=iso(prior_asof), d1=d1, w1=w1, m1=m1, y1=y1, chg=chg,
        detail=detail or ('' if value is not None else 'Source unavailable'), source=source, max_missed=max_missed))
SHARED = json.load(open(OUT + '/shared.json')) if os.path.exists(OUT + '/shared.json') else {}
CHECKS = list(csv.DictReader(open(OUT + '/checks.csv'))) if os.path.exists(OUT + '/checks.csv') else []
def check(name, shown, source, other, second, tol, unit='%', asof=None, why=''):      # the same rule as in collect.py
    gap = None if shown is None or other is None else abs(shown - other) * 100 if unit == 'bps' else abs(shown / other - 1) * 100
    res = 'not compared' if gap is None else 'ok' if gap <= tol + 1e-9 else 'differs'
    CHECKS.append(dict(name=name, shown=shown, source=source, other=other, second=second, gap=None if gap is None else round(gap, 2), unit=unit, asof=asof.isoformat() if isinstance(asof, dt.date) else asof, result=res, why=why or ('no second figure for the same date' if gap is None else '')))
    if res == 'differs': problems.append(f'CHECK {name}: {source} {shown}, {second} {other}, apart by {gap:.2f} {unit}')
# Indian trading days: the holiday list that collect.py keeps.
HOLIDAYS = load('nse_holidays.json')
reuse()
def last_open(d):
    while d.weekday() > 4 or d.isoformat() in HOLIDAYS: d -= D(1)
    return d
# Compare a dated series with 1 day, 1 week, 1 month and 1 year earlier: the last value on or before each date, at most 4 days before it.
def back(ser, slack=4):
    ds = sorted(ser); last = ds[-1]; out = {}
    out['d1'] = ds[-2] if len(ds) > 1 and (last - ds[-2]).days <= 6 else None
    for k, n in (('w1', 7), ('m1', 30), ('y1', 365)):
        t = last - D(n); c = [d for d in ds if t - D(slack) <= d <= t]
        out[k] = c[-1] if c else None
    return last, out
def bps(ser): last, b = back(ser); return last, {k: round((ser[last] - ser[d]) * 100, 1) if d else None for k, d in b.items()}
def pct(ser): last, b = back(ser); return last, {k: round((ser[last] / ser[d] - 1) * 100, 2) if d else None for k, d in b.items()}, b

JXA = "ObjC.import('PDFKit');function run(a){const d=$.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(a[0]));return d.isNil()?'':ObjC.unwrap(d.string)}"
def pdf(p):      # text of a PDF
    c = ['/usr/bin/osascript', '-l', 'JavaScript', '-e', JXA, p] if sys.platform == 'darwin' else ['pdftotext', '-raw', p, '-']
    return subprocess.run(c, capture_output=True, text=True, timeout=60).stdout
S = {k: {} for k in ('cp3', 'cpf3', 'aaa3', 'liq')}
# ---- Credit yields that credit.py worked out from trades
def credit():
    L = SHARED.get('credit') or {}; sp = SHARED.get('spread') or {}
    for k, lab in (('cp3', 'Commercial paper, 3 months, large companies'), ('cpf3', 'Commercial paper, 3 months, finance companies'), ('cpf6', 'Commercial paper, 6 months, finance companies'),
                   ('aaa1', 'AAA bonds, 1 year'), ('aaa3', 'AAA bonds, 3 years'), ('aaa5', 'AAA bonds, 5 years'), ('aaa10', 'AAA bonds, 10 years')):
        full = {dt.date.fromisoformat(d): v for d, v in L.get(k, {}).items()}; src = 'F-TRAC trades' if k[:2] == 'cp' else 'NSE and BSE trades'
        if not full or (TODAY - max(full)).days > 21: add('credit', lab, source=src, detail='Too few trades'); continue
        ser = {d: v[0] for d, v in full.items()}; last, b = back(ser, 7); ch = {q: round((ser[last] - ser[d]) * 100) if d else None for q, d in b.items()}; y, n, cr, _ = full[last]
        if k in S: S[k] = ser
        if k == 'cpf6': ch = {}      # too few issuers trade it for a like-for-like change
        add('credit', lab, y, last, src, 3, prior=sp.get(k[3:]) if k[:3] == 'aaa' else None, chg='bps', detail=f'{n} bonds' if k[:3] == 'aaa' else f'{n} papers, ₹{cr:,} cr traded', **ch)
attempt('Credit yields', credit)
if not any(q['section'] == 'credit' for q in ROWS): add('credit', 'Commercial paper and bonds', source='NSE, BSE and F-TRAC trades')

# ---- Corporate FD cards: 12, 24 and 36 month cumulative rates, non-senior, below Rs 3 crore
def bajaj():
    s = text(get('https://www.bajajfinserv.in/investments/fixed-deposit-interest-rates')); m = re.search(r'w\.e\.f\.? (\d{1,2} \w+,? \d{4})\)\. Non-Senior.*?12 - 17 ([\d.]+)%.*?18 - 30 ([\d.]+)%.*?31 . 60 ([\d.]+)%', s); return date(m[1]), [*map(float, m.groups()[1:])]
def shriram():
    s = text(get('https://www.shriramfinance.in/fixed-deposit')); m = re.search(r'with effect from (\w+ \d{1,2}, \d{4})\).*?Period \(Months\) 12 15 \(Digital Only\) 18-23 24-35 36-60 .*?Cumulative At Maturity % p\.a\. ([\d.]+) [\d.]+ [\d.]+ ([\d.]+) ([\d.]+)', s); return date(m[1]), [*map(float, m.groups()[1:])]
def icici():
    s = text(get('https://www.icicihfc.com/fixed-deposit')); s = s[s.index('Tenure (In Months)'):][:900]
    r = [float(re.search(p + r' months ([\d.]+)%', s)[1]) for p in ('>=12 to <24', '>=24 to <36', '>=36 to <48')]; return date(re.search(r'Deposits from (\w+ \d{1,2}, \d{4})', s)[1]), r
def sundaram():
    s = text(get('https://www.sundaramfinance.in/deposits')); m = re.search(r'Effective (\w+ \d{1,2}, \d{4})\).{0,400}? 12 [\d.]+ [\d.]+ [\d.]+ ([\d.]+) [\d.]+ [\d.]+ 24 [\d.]+ [\d.]+ [\d.]+ ([\d.]+) [\d.]+ [\d.]+ 36 [\d.]+ [\d.]+ [\d.]+ ([\d.]+)', s); return date(m[1]), [*map(float, m.groups()[1:])]
fd = load('fd.json'); hike = '2026-10-07'   # first RBI increase of this cycle
for name, fn, src in (('Bajaj Finance', bajaj, 'bajajfinserv.in'), ('Shriram Finance', shriram, 'shriramfinance.in'), ('Sundaram Finance', sundaram, 'sundaramfinance.in'), ('ICICI Home Finance', icici, 'icicihfc.com')):
    v = attempt('FD ' + name, fn)
    if v and all(4 < x < 13 for x in v[1]): fd.setdefault(name, {})[v[0].isoformat()] = v[1]
    else: v = None
    old = [d for d in sorted(fd.get(name, {})) if d < hike]; base = old[-1] if old else None
    for i, t in enumerate((12, 24, 36)):
        add('fd', name, v and v[1][i], v and v[0], src, 400, prior=fd[name][base][i] if base else None, prior_asof=base, detail=f'{t} months')
store('fd.json', fd)

# ---- Policy rates: seed list plus whatever the RBI and the Fed have published since
RBI = 'https://web.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx'
moves = load('moves.json'); policy = {}
def rbi_policy():
    page = get('https://web.rbi.org.in/Scripts/Annualpolicy.aspx').decode('utf8', 'ignore')
    ids = [m[1] for m in re.finditer(r'(?s)Resolution of the Monetary Policy Committee.{0,900}?prid=(\d+)', page)]
    seen = []
    for p in dict.fromkeys(ids):
        s = text(get(f'{RBI}?prid={p}')); m = re.search(r'Date : (\w+ \d+, \d{4})', s); v = re.search(r'policy repo rate under the liquidity adjustment facility \(LAF\)\s+(?:by (\d+) (?:bps|basis points) to|unchanged at) ([\d.]+) per cent', s)
        if not (m and v): continue
        d = date(m[1]); up = 'increase' in s[max(0, v.start() - 60):v.start()]; seen.append((d, float(v[2])))
        if v[1]: moves['RBI'][d.isoformat()] = [int(v[1]) * (1 if up else -1), v[2]]
        if len(seen) == 1:
            i = s.find('After a detailed'); j = s.find('Chief General Manager', i); n = re.search(r'next meeting of the MPC is scheduled (?:for|during) (\w+) (\d+)(?: to |-)(?:(\w+) )?(\d+),? (\d{4})', s)
            policy['RBI'] = dict(date=d.isoformat(), link=f'{RBI}?prid={p}', source='RBI', text=s[i:j][:9000])
            if n: policy['RBI']['next'] = date(f'{n[3] or n[1]} {n[4]} {n[5]}').isoformat(); policy['RBI']['next_detail'] = f'MPC meets {n[1]} {n[2]} to {n[3] + " " if n[3] else ""}{n[4]}'
        if len(seen) == 2: break
    if not seen: raise RuntimeError('no resolution found')
    if abs(float(moves['RBI'][max(moves['RBI'])][1]) - seen[0][1]) > .001: raise RuntimeError('repo rate does not match the list of moves')
attempt('RBI policy', rbi_policy)
def fed_policy():
    s = text(get('https://www.federalreserve.gov/monetarypolicy/openmarket.htm'))
    new = {}
    for y, b in re.findall(r'\b(20\d\d) Date Increase Decrease Level \(%\) (.*?)(?=Back to year navigation|$)', s):
        for mon, d, up, dn, lev in re.findall(r'([A-Z][a-z]+) (\d{1,2}) \*? ?(\d+) (\d+) ([\d.]+-[\d.]+)', b):
            if int(y) >= 2015: new[(date(f'{mon} {d} {y}') - D(1)).isoformat()] = [int(up) - int(dn), lev]   # the page lists the day a rate takes effect, the day after the decision
    if new and min(new)[:4] == '2015': moves['Fed'] = new
    else: raise RuntimeError('the list of moves was not read in full')
    r = get('https://www.federalreserve.gov/feeds/press_monetary.xml').decode('utf8', 'ignore')
    link = re.search(r'(?s)<title>Federal Reserve issues FOMC statement</title>.*?(https://www\.federalreserve\.gov/newsevents/pressreleases/monetary(\d{8})a\.htm)', r)
    if link[2] < max(new).replace('-', ''): raise RuntimeError('the latest move has no statement on its decision date')
    t = text(get(link[1])); i = t.index('For release at')
    policy['Fed'] = dict(date=dt.datetime.strptime(link[2], '%Y%m%d').date().isoformat(), link=link[1], source='Federal Reserve', text=t[i:t.find('For media inquiries', i)][:6000])
attempt('Fed policy', fed_policy)
store('moves.json', moves)
def fomc():
    s = text(get('https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm')); out = []
    for y in (TODAY.year, TODAY.year + 1):
        i = s.find(f'{y} FOMC Meetings'); b = s[i:i + 2600] if i > 0 else ''; b = b.split(f'{y - 1} FOMC Meetings')[0]
        for m, a, m2, z in re.findall(r'(January|February|March|April|May|June|July|August|September|October|November|December)(?:/\w+)? (\d{1,2})-(?:(\w+) )?(\d{1,2})\*?(?= |$)', b): out.append((date(f'{m2 or m} {z} {y}'), f'FOMC meets {m} {a} to {z}'))
    return sorted({x for x in out if x[0] >= TODAY})[:3]
if policy.get('RBI', {}).get('next', '') >= TODAY.isoformat(): add('dates', 'RBI repo rate decision', policy['RBI']['next'], policy['RBI']['next'], 'RBI', 400, '', detail=policy['RBI']['next_detail'])
else: problems.append('RBI: no upcoming meeting date found'); add('dates', 'RBI repo rate decision', source='RBI', detail='Date not published yet')
for d, t in attempt('Fed calendar', fomc, []): add('dates', 'Fed rate decision', d.isoformat(), d, 'Federal Reserve', 400, '', detail=t)

# ---- Policy rates in the table
def level(v): return float(str(v).split('-')[-1])
for bank, c, src in (('RBI', 'India', 'RBI'), ('Fed', 'US', 'Federal Reserve')):
    ser = {dt.date.fromisoformat(d): v for d, v in moves[bank].items()}; ds = sorted(ser); yr = [d for d in ds if d <= TODAY - D(365)]
    ok = bank in policy
    add('policy', 'Repo rate' if c == 'India' else 'Fed funds target', ser[ds[-1]][1] if ok else None, ds[-1], src, 400, prior=ser[yr[-1]][1], prior_asof=TODAY - D(365), d1=ser[ds[-1]][0], y1=round((level(ser[ds[-1]][1]) - level(ser[yr[-1]][1])) * 100), chg='bps', detail=c)
# ---- Major central banks: the banks' own data where they publish it openly
def steps(ser):      # last value, day and size of the last change of a daily series
    ds = sorted(ser); i = next((i for i in range(len(ds) - 1, 0, -1) if ser[ds[i]] != ser[ds[i - 1]]), None)
    return ser[ds[-1]], ds[i] if i else None, round((ser[ds[i]] - ser[ds[i - 1]]) * 100) if i else None
def boe(): return steps({dt.datetime.strptime(a, '%d %b %Y').date(): float(b) for a, b in re.findall(r'(\d\d \w{3} \d{4}),([\d.]+)', get(f'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/{TODAY.year - 2}&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N').decode())})
def ecb(k, flow='FM', n=6): return {r['TIME_PERIOD']: float(r['OBS_VALUE']) for r in csv.DictReader(io.StringIO(get(f'https://data-api.ecb.europa.eu/service/data/{flow}/{k}?lastNObservations={n}&format=csvdata').decode()))}
def ecb_rate(k='DFR'): return steps({dt.date.fromisoformat(d): v for d, v in ecb(f'B.U2.EUR.4F.KR.{k}.LEV').items()})
def valet(k, n): return {dt.date.fromisoformat(o['d']): float(o[k]['v']) for o in json.loads(get(f'https://www.bankofcanada.ca/valet/observations/{k}/json?recent={n}'))['observations'] if o[k]['v']}
def bcb(): return steps({dt.datetime.strptime(o['data'], '%d/%m/%Y').date(): float(o['valor']) for o in json.loads(get(f'https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/{TODAY.year - 1}&dataFinal={TODAY:%d/%m/%Y}'))})
def boj():
    m = re.search(r'Complementary Deposit Facility ([\d.]+) % since (\w+ \d+, \d{4})', text(get('https://www.boj.or.jp/en/'))); return float(m[1]), date(m[2]), None
def ours(bank): d = max(moves[bank]); return moves[bank][d][1], dt.date.fromisoformat(d), moves[bank][d][0]
def rba():      # the RBA's cash rate, from the Bank for International Settlements
    t = csv.DictReader(io.StringIO(get('https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.AU?lastNObservations=400&format=csv').decode('utf-8-sig')))
    return steps({dt.date.fromisoformat(x['TIME_PERIOD']): float(x['OBS_VALUE']) for x in t if x['OBS_VALUE'] not in ('', 'NaN')})
BANKS = (('United States', 'Federal Reserve', lambda: ours('Fed')), ('Euro area', 'ECB, deposit rate', ecb_rate), ('United Kingdom', 'Bank of England', boe), ('Japan', 'Bank of Japan', boj),
         ('Australia', 'Reserve Bank of Australia', rba), ('Canada', 'Bank of Canada', lambda: steps(valet('V39079', 500))), ('Brazil', 'Central Bank of Brazil', bcb), ('India', 'Reserve Bank of India', lambda: ours('RBI')))
# banks.json: each bank's last known rate, the day and size of its last change, and its announced decision days (from the official calendars)
KNOWN = load('banks.json')
with ThreadPoolExecutor(4) as x: own = dict(zip([b[0] for b in BANKS], x.map(lambda b: attempt(b[1], b[2]), BANKS)))
def stirt():      # monthly average overnight rates, compared with the policy rates of Japan and Australia
    out = {}
    for x in csv.DictReader(io.StringIO(get('https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/AUS+JPN.M.IRSTCI.PA.....?lastNObservations=3&format=csvfile', timeout=60).decode('utf-8-sig'))): out.setdefault(x['REF_AREA'], {})[x['TIME_PERIOD']] = float(x['OBS_VALUE'])
    return out
NIGHT = attempt('OECD overnight rates', stirt, {})
for c, bank, fn in BANKS:
    k = KNOWN[c]; o = own[c]
    if c in ('United States', 'India'): k['decisions'] = sorted({*k['decisions'], *(r['value'] for r in ROWS if r['section'] == 'dates' and r['value'] and r['name'].startswith({'United States': 'Fed', 'India': 'RBI'}[c]))})
    days = k['decisions']; iso = TODAY.isoformat(); upper = lambda v: float(str(v).split('-')[-1])
    if o and upper(o[0]) != upper(k['rate']):      # a new rate: dated on the decision day, not on the later day it took effect
        eff = o[1] or TODAY; when = max((d for d in days if (eff - D(10)).isoformat() <= d <= eff.isoformat()), default=eff.isoformat())
        k.update(size=round((upper(o[0]) - upper(k['rate'])) * 100), when=when, rate=o[0])
    due = max((d for d in days if d < iso), default=''); late = not o and due > k['read']      # a decision has passed since the rate was last read
    if o: k.update(read=iso, src='BIS' if c == 'Australia' else bank.split(',')[0])
    nxt = next((d for d in days if d >= iso), None)
    if not nxt: problems.append(f'{bank}: no decision days saved after today; add the new calendar to cache/banks.json')
    add('cb', c, None if late else k['rate'], k['when'], 'Reserve Bank of Australia' if c == 'Australia' else k.get('src', bank.split(',')[0]), 400, prior_asof=nxt, d1=k['size'], chg='bps', detail=bank + (', not yet confirmed after its latest meeting' if late else ''))
    if c in ('Japan', 'Australia'):
        n = NIGHT.get({'Japan': 'JPN', 'Australia': 'AUS'}[c], {}); m = max(n, default=''); ok = m > k['when'][:7]; check(f'{bank} policy rate', upper(k['rate']), k.get('src', bank), n[m] if ok else None, 'OECD, average overnight rate', 10, 'bps', k['when'], '' if ok else 'no full month since the last change yet')
store('banks.json', KNOWN)
m = attempt('Federal Reserve target, New York Fed', lambda: json.loads(get('https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json'))['refRates'][0]); check('Federal Reserve policy rate', upper(KNOWN['United States']['rate']), 'Federal Reserve', m and float(m['targetRateTo']), 'New York Fed', .5, 'bps', KNOWN['United States']['when'])

# ---- Latest inflation in the same economies
def bls(i): return {(r['year'], r['period']): r['value'] for r in json.loads(get(f'https://api.bls.gov/publicAPI/v2/timeseries/data/{i}?startyear={TODAY.year - 2}&endyear={TODAY.year}'))['Results']['series'][0]['data']}
def us_cpi():
    d = bls('CUUR0000SA0'); num = lambda k: float(d[k]) if d.get(k, '-') not in ('-', '') else None; out = []
    for y, p in sorted(d, reverse=True):
        a, b = num((y, p)), num((str(int(y) - 1), p))
        if p != 'M13' and a and b: out.append((dt.date(int(y), int(p[1:]), 1), round((a / b - 1) * 100, 1)))
    return out[:2]
def in_cpi():
    m = {r['indicator']: r for r in csv.DictReader(open(f'{OUT}/macro.csv'))}['CPI inflation']
    return [(dt.date.fromisoformat(m['latest_month']), float(m['latest'])), (dt.date.fromisoformat(m['prior_month']), float(m['prior']))]
two = lambda ser: [(d, ser[d]) for d in sorted(ser, reverse=True)[:2]]
def uk_cpi(): return two({dt.datetime.strptime(a.title(), '%Y %b').date(): float(b) for a, b in re.findall(r'"(\d{4} [A-Z]{3})","([\d.-]+)"', get('https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/d7g7/mm23').decode())})
def eu_cpi(): return two({dt.date.fromisoformat(d + '-01'): v for d, v in ecb('M.U2.N.000000.4D0.ANR', 'HICP', 3).items()})
def ca_cpi(): v = valet('V41690973', 16); return two({d: round((v[d] / v[d.replace(year=d.year - 1)] - 1) * 100, 1) for d in v if d.replace(year=d.year - 1) in v})
def br_cpi(): return two({dt.datetime.strptime(o['data'], '%d/%m/%Y').date(): float(o['valor']) for o in json.loads(get('https://api.bcb.gov.br/dados/serie/bcdata.sgs.13522/dados/ultimos/3?formato=json'))})
def jp_cpi():      # the headline rate as the Statistics Bureau publishes it; its page names one month, so earlier ones are kept
    t = re.sub(r'\s+', '', html.unescape(re.sub(r'<[^>]+>', '', get('https://www.stat.go.jp/data/cpi/sokuhou/tsuki/index-z.html').decode('cp932', 'ignore'))))
    m = re.search(r'全国(\d{4})年(?:（[^）]*）|\([^)]*\))?(\d{1,2})月', t); v = re.search(r'総合指数は.{0,40}?前年同月比は([\d.]+)[%％]の(上昇|下落)', t)
    if not m or not v: raise RuntimeError('release not understood')
    own = load('japan_cpi.json'); own[dt.date(int(m[1]), int(m[2]), 1).isoformat()] = float(v[1]) * (1 if v[2] == '上昇' else -1); store('japan_cpi.json', own)
    return two({dt.date.fromisoformat(d): x for d, x in own.items()})
O = {}
def oecd_cpi():
    for r in csv.DictReader(io.StringIO(get('https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/USA+AUS+BRA+CAN+IND.M.N.CPI.PA._T.N.GY?lastNObservations=4&format=csvfile', timeout=60).decode('utf-8-sig'))):
        if r['OBS_VALUE']: O.setdefault(r['REF_AREA'], {})[dt.date.fromisoformat(r['TIME_PERIOD'] + '-01')] = round(float(r['OBS_VALUE']), 2)
attempt('OECD inflation', oecd_cpi)
def eurostat():
    j = json.loads(get('https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?format=JSON&geo=EA&coicop18=TOTAL&unit=RCH_A&lastTimePeriod=3')); ix = j['dimension']['time']['category']['index']; return {dt.date.fromisoformat(t + '-01'): j['value'][str(i)] for t, i in ix.items() if str(i) in j['value']}
PRICES = (('United States', us_cpi, 'US Bureau of Labor Statistics', 'USA'), ('Euro area', eu_cpi, 'Eurostat, via ECB', 'EA'), ('United Kingdom', uk_cpi, 'Office for National Statistics', ''), ('Japan', jp_cpi, 'Statistics Bureau of Japan', ''), ('Australia', lambda: [(d, round(v, 1)) for d, v in two(O['AUS'])], 'Australian Bureau of Statistics, via OECD', ''),
          ('Canada', ca_cpi, 'Bank of Canada', 'CAN'), ('Brazil', br_cpi, 'Central Bank of Brazil', 'BRA'), ('India', in_cpi, 'MoSPI', 'IND'))
with ThreadPoolExecutor(4) as x: got = dict(zip([p[0] for p in PRICES], x.map(lambda p: attempt(f'{p[0]} inflation', p[1], []), PRICES)))
# A month's rate does not change after its release (in most countries), so when a source does not answer, its last two saved months stand; the page marks them stale if they get old.
KEPT = load('inflation.json')
for c in got:
    if len(got[c]) == 2: KEPT[c] = [[d.isoformat(), v] for d, v in got[c]]
    elif c in KEPT: got[c] = [(dt.date.fromisoformat(d), v) for d, v in KEPT[c]]
store('inflation.json', KEPT)
EA = attempt('Eurostat inflation', eurostat, {})
for c, _, src, o in PRICES:
    v = got[c]
    if len(v) == 2: add('cpi', c, v[0][1], v[0][0], src, 73, prior=v[1][1], prior_asof=v[1][0], detail={'Euro area': 'HICP', 'Brazil': 'IPCA'}.get(c, 'CPI'))
    else: add('cpi', c, source=src)
    if o and len(v) == 2:
        other = EA if o == 'EA' else O.get(o, {}); d = next((d for d, _ in v if d in other), None); check(f'{c} inflation', dict(v).get(d), src, other.get(d), 'Eurostat' if o == 'EA' else 'OECD', 11, 'bps', d or v[0][0])
    else: check(f'{c} inflation', v[0][1] if v else None, src, None, '', 11, 'bps', v[0][0] if v else None, 'no second source')

# ---- Liquidity and flows
top = attempt('RBI press list', lambda: max(map(int, re.findall(r'prid=(\d+)', get(RBI).decode('utf8', 'ignore')))), 0)
rel = {}; MMO = 'Money Market Operations as on'
def operations(s):   # (date, net injection in Rs crore) from one Money Market Operations release; None while the RBI has posted only its title
    m = re.search(MMO + r""" (\w+ \d+, \d{4}) .*?outstanding including today's operations\) \[injection \(\+\)/absorption \(-\)\]\* (-?[\d,.]+)""", s); return m and (date(m[1]), paren(m[2]))
def release(p):
    try: return p, text(get(f'{RBI}?prid={p}'))
    except Exception: return p, ''
def releases():
    for a in range(top, top - 160, -20):
        with ThreadPoolExecutor(6) as x:
            for p, s in x.map(release, range(a, a - 20, -1)):
                m = re.search(r'Date : \w+ \d+, \d{4} (.*)', s)
                if not m: continue
                if m[1].startswith(MMO) and operations(m[1]): rel.setdefault('mmo', m[1])
                if 'Weekly Statistical Supplement' in m[1][:120]: rel.setdefault('wss', m[1])
        if len(rel) == 2: return
    raise RuntimeError('found only ' + str(list(rel)))
if top: attempt('RBI releases', releases)
def past_operations(d):
    """The RBI's own figures as on day d and the days next to it, from its old releases: release numbers rise with their dates."""
    def when(p):
        for q in range(p, p + 12):
            m = re.search(r'Date : (\w+ \d+, \d{4})', release(q)[1])
            if m: return date(m[1])
    lo, hi = top - 9 * ((TODAY - d).days + 20), top      # lo was released on or before day d, hi after it
    if (when(lo) or TODAY) > d: raise RuntimeError(f'no release number for {d}')
    while hi - lo > 12:
        mid = (lo + hi) // 2
        if (when(mid) or TODAY) > d: hi = mid
        else: lo = mid
    with ThreadPoolExecutor(6) as x: return dict(o for _, s in x.map(release, range(lo, lo + 60)) if (o := operations(s)))
def liquidity():
    s = rel['mmo']; d, v = operations(s); own = load('liquidity.json'); own[d.isoformat()] = v; b = {}
    for k, n in (('w1', 7), ('m1', 30), ('y1', 365)):   # the RBI reports every calendar day, so compare with the exact day, or the nearest one within 3 days
        t = d - D(n)
        if t.isoformat() not in own: own.update({q.isoformat(): x for q, x in attempt(f'RBI liquidity, {t}', lambda: past_operations(t), {}).items()})
        near = [q for i in (0, 1, -1, 2, -2, 3, -3) if (q := (t + D(i)).isoformat()) in own]; b[k] = near[0] if near else None
    store('liquidity.json', own)
    for k, x in own.items(): S['liq'][dt.date.fromisoformat(k)] = x / 1e5
    ch = {k: round(v - own[q]) if q else None for k, q in b.items()}; off = [f"1 {n} is against {dt.date.fromisoformat(b[k]):%-d %b %Y}" for k, n, days in (('w1', 'week', 7), ('m1', 'month', 30), ('y1', 'year', 365)) if b[k] and b[k] != (d - D(days)).isoformat()]
    add('liquidity', 'Net RBI liquidity injection', round(v), d, 'RBI', 1, '₹ cr', chg='₹ cr', detail='; '.join(['A positive figure means the RBI is lending banks more than it absorbs', *off]), **ch)
if attempt('Banking liquidity', lambda: (liquidity(), 1)) is None: add('liquidity', 'Net RBI liquidity injection', source='RBI', unit='₹ cr')
def reserves():
    s = rel['wss']; m = re.search(r'Foreign Exchange Reserves\* Item As on (\w+\.? \d+, \d{4}) .*?1 Total Reserves (.*?) 1\.1 ', s); v = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', m[2].replace(',', ''))]; d = date(m[1].replace('.', ''))      # rupees and dollars: level, then the change over a week, since March and over a year
    if len(v) != 8 or not 200000 < v[1] < 2000000: raise RuntimeError('reserves row not understood')
    add('liquidity', 'Foreign exchange reserves', round(v[1] / 1000, 2), d, 'RBI weekly supplement', 9, 'US$ bn', w1=round(v[3] / 1000, 2), y1=round(v[7] / 1000, 2), chg='US$ bn', detail=f'{v[5] / 1000:+.2f} bn since March'.replace('-', '−'))
if attempt('RBI reserves', lambda: (reserves(), 1)) is None: add('liquidity', 'Foreign exchange reserves', source='RBI weekly supplement', unit='US$ bn')
def fpi():
    s = text(get('https://www.fpi.nsdl.co.in/web/Reports/Monthly.aspx')); p = re.split(r'(\d\d-[A-Z][a-z]{2}-20\d\d) Equity Stock', s); mtd = 0; last = None
    for d, b in zip(p[1::2], p[2::2]):
        v = sum(paren(re.search(re.escape(k) + r' Stock Exchange.*?Sub-total \S+ \S+ (\S+)', b)[1]) for k in ('Debt-General Limit', 'Debt-VRR', 'Debt-FAR')); mtd += v; last = (dt.datetime.strptime(d, '%d-%b-%Y').date(), v)
    add('liquidity', 'Foreign investors in debt, latest day', round(last[1]), last[0], 'NSDL', 1, '₹ cr', detail='Net, by reporting date: general, VRR and FAR routes')
    add('liquidity', 'Foreign investors in debt, month to date', round(mtd), last[0], 'NSDL', 1, '₹ cr', detail='Net, by reporting date: general, VRR and FAR routes')
if attempt('NSDL', lambda: (fpi(), 1)) is None: add('liquidity', 'Foreign investors in debt', source='NSDL', unit='₹ cr')

# ---- Funds: median return of large direct plans, from daily net asset values
CODES = {'Overnight funds': (119110, 119833, 145536, 145810, 146141, 146675), 'Liquid funds': (119091, 119800, 120197, 118701, 119766, 120389), 'Money market funds': (119092, 119821, 120211, 118719, 119746, 147567),
         'Short duration funds': (119016, 119816, 120754, 119739, 118796, 118407), 'Gilt funds': (119707, 119116, 120590, 118672, 119759, 118464)}
def amfi():
    """{code: {day: value}} from AMFI, the fund industry's own body: the last week, and the weeks that the 1-month, 3-month and 6-month returns start from."""
    want = {str(c) for l in CODES.values() for c in l}; out = {}
    def part(z):
        got = 0
        for l in get(f'https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?frmdt={TODAY - D(z[0]):%d-%b-%Y}&todt={TODAY - D(z[1]):%d-%b-%Y}', timeout=60).decode('utf8', 'ignore').split('\n'):
            c = l.strip().split(';'); got += len(c) > 7
            if c[0] in want: out.setdefault(int(c[0]), {})[dt.datetime.strptime(c[-1], '%d-%b-%Y').date()] = float(c[-2])
        if got < 1000: raise RuntimeError('AMFI history file not understood')
    with ThreadPoolExecutor(3) as x: list(x.map(part, ((7, 0), (42, 30), (103, 91), (196, 182))))
    return out
A = attempt('AMFI fund values', amfi, {})
def ret(n, end, days):      # (total, annualised) return; the base is the last value on or before the start, at most a week older
    e = max((d for d in n if d <= end), default=None); b = max((d for d in n if d <= end - D(days)), default=None)
    if not e or not b or (end - D(days) - b).days > 7: return None
    g = n[e] / n[b] - 1; return g * 100, g * 36500 / (e - b).days
for k, cs in CODES.items():
    navs = [(c, A[c]) for c in cs if c in A]
    if len(navs) >= 4:
        end = min(max(n) for _, n in navs); m, q, h = ([x for _, n in navs if (x := ret(n, end, z))] for z in (30, 91, 182)); med = lambda l, i: round(statistics.median([x[i] for x in l]), 2) if len(l) >= 4 else None
        add('funds', k, med(q, 1), end, 'AMFI net asset values', 2, prior=med(m, 1), m1=med(h, 1), detail=f'Median of {len(navs)} large direct plans')
        print('funds', k, 'to', end, '| 6 months, by plan:', [(c, (b := max(d for d in n if d <= end - D(182))).isoformat(), n[b], n[max(d for d in n if d <= end)], round(ret(n, end, 182)[1], 2)) for c, n in navs if ret(n, end, 182)])
    else: add('funds', k, source='AMFI net asset values'); problems.append(f'{k}: only {len(navs)} funds found in the AMFI file')

# ---- Gold and silver
def report(d):
    if d.weekday() > 4: return {}
    try: b = get(f'https://www.ibja.co/Upload/IBJA_Bullion%20Daily%20Report%20-%20{d:%d-%m-%Y}.pdf')
    except urllib.error.HTTPError as e:
        if e.code == 404: return {}
        raise
    with tempfile.TemporaryDirectory() as t:
        open(t + '/a.pdf', 'wb').write(b); s = ' '.join(pdf(t + '/a.pdf').split())
    return {date(re.sub(r'(?<=\d)[a-z]{2}', '', a), '%d %B %Y').isoformat(): [int(g), int(v)] for a, g, v in re.findall(r'(\d{1,2}(?:st|nd|rd|th) [A-Z][a-z]+ \d{4}) (\d{5,6}) (\d{5,6})(?= )', s[s.index('Date GOLD* SILVER*'):])}
def ibja():
    seen = load('ibja.json'); page = get('https://ibjarates.com/').decode('utf8', 'ignore')
    u = re.search(r'UploadedFiles/30DaysPdf/[^"]+?\.pdf', page)
    with tempfile.TemporaryDirectory() as t:
        open(t + '/a.pdf', 'wb').write(get('https://ibjarates.com/' + urllib.parse.quote(u[0])))
        s = ' '.join(pdf(t + '/a.pdf').split())
    n = 0
    for d, a in re.findall(r'(\d\d-[A-Z][a-z]{2}-\d\d) ((?:\d{5,6} ){11}\d{5,6})', s + ' '):
        v = [int(x) for x in a.split()]; seen[dt.datetime.strptime(d, '%d-%b-%y').date().isoformat()] = [v[1], v[11]]; n += 1
    if not n: raise RuntimeError('no rows in the 30-day file')
    # Older closes come from IBJA's daily report, which lists the four sessions before it: fill in what the changes below compare with.
    last = dt.date.fromisoformat(max(seen))
    for t in (last - D(k) for k in (7, 30, 365)):
        t = last_open(t)
        for i in range(1, 7):
            if t.isoformat() in seen: break
            seen.update(attempt(f'IBJA report {t + D(i)}', lambda: report(t + D(i)), {}))
    store('ibja.json', seen); return seen
I = attempt('IBJA', ibja, {})
for i, (n, u) in enumerate((('Gold 999, India', '₹/10 g'), ('Silver 999, India', '₹/kg'))):
    ser = {dt.date.fromisoformat(d): v[i] for d, v in I.items()}
    if ser: last, ch, b = pct(ser); add('metals', n, ser[last], last, 'IBJA afternoon rate', 1, u, chg='%', detail='Excludes GST' + (f"; 1 year is against {b['y1']:%-d %b %Y}" if b['y1'] and (last - b['y1']).days != 365 else ''), **ch)
    else: add('metals', n, source='IBJA afternoon rate', unit=u)
# New York futures: the price and the changes up to a month come from one named contract, the one with the most trading (collect.py keeps each
# contract's settlements). CNBC's leading-contract series, which moves from contract to contract, gives only the year's chart and the 1-year change.
FUT = load('futures.json')
RANGE = {'GC': {}, 'SI': {}}; PASTM = load('metals.json')      # {root: {day: [close, low, high]}}: dated closes seen earlier, for a run in which CNBC sends no history
def front(root):
    for n in range(2):      # the history sometimes comes back empty: ask again
        j = json.loads(get(f'https://ts-api.cnbc.com/harmony/app/bars/%40{root}.1/1D/{TODAY - D(400):%Y%m%d}000000/{TODAY + D(1):%Y%m%d}000000/adjusted/EST5EDT.json'))['barData']['priceBars']
        if len(j or []) > 100: break
        print('history of', root, 'was short:', len(j or [])); time.sleep(5)
    out = {}
    for b in j:
        d = dt.datetime.strptime(b['tradeTime'][:8], '%Y%m%d').date()
        if not b['close'] or d.weekday() > 4: continue
        out[d] = float(b['close']); lo, hi = float(b['low'] or 0), float(b['high'] or 0)
        if 0 < lo <= out[d] <= hi: RANGE[root][d] = lo, hi      # around a change of contract the range can belong to the other one: then the day has only its close
    for d, v in PASTM.get(root, {}).items():
        q = dt.date.fromisoformat(d)
        if q not in out and q < TODAY:
            out[q] = v[0]
            if len(v) == 3: RANGE[root][q] = v[1], v[2]
    PASTM[root] = {q.isoformat(): [out[q], *RANGE[root].get(q, ())] for q in sorted(out) if TODAY - D(400) <= q < TODAY}
    return out
for k, root, n in (('gold', 'GC', 'Gold, New York futures'), ('silver', 'SI', 'Silver, New York futures')):
    S[k] = attempt('CNBC ' + k, lambda: front(root), {}); lead = (SHARED.get('lead') or {}).get(root)
    if lead:
        ser = {dt.date.fromisoformat(d): v for d, v in FUT[root][lead[0]].items()}; last, ch, _ = pct(ser); S[k] = {d: v for d, v in S[k].items() if d <= last}; S[k] and S[k].setdefault(last, ser[last]); ch['y1'] = pct({**S[k], last: ser[last]})[1]['y1'] if S[k] else None
        add('metals', n, round(ser[last], 2), last, 'CNBC', 2, '$/oz', chg='%', detail=f'{dt.date.fromisoformat(lead[0] + "-01"):%B %Y} contract' + ('; 1 year compares the leading contracts' if ch['y1'] is not None else ''), **ch)
        check(n.split(',')[0] + ' futures', round(ser[last], 2), 'CNBC', None, '', 2, asof=last, why='no second source')
    else: add('metals', n, source='CNBC', unit='$/oz')

store('metals.json', PASTM)
# ---- One point a week for the credit chart, one a day for gold and silver: each series' last weekday value of the week, on that value's own date (a row holds only the series dated that day)
weeks = {}
for k in ('cp3', 'cpf3', 'aaa3'):
    for d in sorted(S.get(k, {})):
        if d >= TODAY - D(371) and d.weekday() < 5: weeks[k, d.isocalendar()[:2]] = d
points = {}
for (k, _), d in weeks.items(): points.setdefault(d.isoformat(), {'date': d.isoformat()})[k] = S[k][d]
for k, root in (('gold', 'GC'), ('silver', 'SI')):
    end = max(S[k], default=TODAY)
    for d in sorted(S[k]):
        if d >= end - D(365):
            p = points.setdefault(d.isoformat(), {'date': d.isoformat()}); p[k] = S[k][d]
            if d in RANGE[root]: p[k + '_low'], p[k + '_high'] = RANGE[root][d]
def dump(name, rows, cols):
    with open(f'{OUT}/{name}', 'w', newline='') as f: w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
def tidy(v, u): return v if not isinstance(v, float) and not re.fullmatch(r'-?\d+\.\d+', str(v or '')) else f'{float(v):,.2f}' if u == '%' else f'{float(v):.2f}' if abs(float(v) * 100 - round(float(v) * 100)) < 1e-6 else f'{float(v):.4f}'
for c in CHECKS: add('check', c['name'], tidy(c['shown'], c['unit']), c['asof'] or None, c['source'], 400, c['unit'], prior=tidy(c['other'], c['unit']), d1=c['gap'] if c['gap'] != '' else None, chg=c['result'], detail=c['second'] or c['why'])
dump('radar.csv', ROWS, COLS)
dump('trend.csv', [{**v, **{k: round(v[k], 2) for k in v if k != 'date'}} for _, v in sorted(points.items())], ['date', 'cp3', 'cpf3', 'aaa3', 'gold', 'gold_low', 'gold_high', 'silver', 'silver_low', 'silver_high'])
dump('moves.csv', [dict(bank=b, date=d, bps=v[0], level=v[1]) for b in ('RBI', 'Fed') for d, v in sorted(moves[b].items())], ['bank', 'date', 'bps', 'level'])
notes = load('policy_notes.json')
for b, p in policy.items(): p['note_saved'] = notes.get(b, {}).get('link') == p['link']
json.dump(policy, open(f'{OUT}/policy.json', 'w'), ensure_ascii=False, indent=1)
if sum(r['value'] in (None, '') for r in ROWS) <= len(ROWS) / 5: store('macro_run.json', {'at': NOW.isoformat(timespec='minutes'), 'policy': policy})
print('radar rows', len(ROWS), 'missing', [f"{r['section']}: {r['name']} {r['detail']}" for r in ROWS if r['value'] in (None, '')], '| weeks', len(points), '| moves', {b: len(m) for b, m in moves.items()})
print('policy statements', {b: (p['date'], 'note saved' if p['note_saved'] else 'NEEDS A NOTE') for b, p in policy.items()})
print('checks:', {k: sum(c['result'] == k for c in CHECKS) for k in ('ok', 'differs', 'not compared')}, 'not compared:', [c['name'] for c in CHECKS if c['result'] == 'not compared'])
print('problems:', problems or 'none')
