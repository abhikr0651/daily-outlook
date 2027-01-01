#!/usr/bin/env python3
"""Daily Outlook collector: public sources only, read-only, standard library.
Usage: python3 -I collect.py OUTDIR
Writes quotes.csv, history.csv, macro.csv, checks.csv, shared.json and candidates.json, and runs credit.py first. A source that fails leaves an
empty value and a note; old numbers are never carried forward. cache/ keeps the NSE holiday
list, the RBI's closing G-sec yields, the India 10-year closes and the last auction of the new 10-year bond.
checks.csv compares each main figure with a second source; radar.py adds its own comparisons."""
import sys, os, re, csv, json, html, io, time, subprocess, tempfile, statistics
import urllib.request, urllib.parse, email.utils
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
CACHE = os.path.dirname(os.path.abspath(__file__)) + '/cache'; os.makedirs(CACHE, exist_ok=True)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOW = dt.datetime.now(IST); TODAY = NOW.date()
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
problems = []

def get(url, tries=2, timeout=30):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == tries - 1: raise
        except Exception:
            if i == tries - 1: raise
        time.sleep(2)
def text(b):
    s = b.decode('utf8', 'ignore')
    s = re.sub(r'(?is)<(script|style).*?</\1>', ' ', s)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()
def attempt(name, fn, default=None):
    try: return fn()
    except Exception as e:
        problems.append(f'{name}: {type(e).__name__} {str(e)[:120]}'); return default
def load(name): return json.load(open(f'{CACHE}/{name}')) if os.path.exists(f'{CACHE}/{name}') else {}
def store(name, d):
    p = f'{CACHE}/{name}'; json.dump(d, open(p + '.tmp', 'w'), indent=0, sort_keys=True); os.replace(p + '.tmp', p)
def longdate(s): return dt.datetime.strptime(s.replace(',', ''), '%B %d %Y').date()

# ---- Market holidays. India: the NSE's own list, kept by date because it names only the current year.
# The others: official 2027 calendars and the rest of December 2026 (Federal Reserve banks and NYSE, JPX, SSE, gov.uk, ASX).
# Germany follows the euro area's TARGET days, which are fixed by rule.
def nse_days():
    j = json.loads(get('https://www.nseindia.in/api/holiday-master?type=trading'))['CBM']
    got = {dt.datetime.strptime(r['tradingDate'], '%d-%b-%Y').date().isoformat(): r['description'].strip('* ') for r in j}
    if len(got) < 10: raise RuntimeError('holiday list too short')
    store('nse_holidays.json', {**{k: v for k, v in load('nse_holidays.json').items() if k[:4] not in {d[:4] for d in got}}, **got})
attempt('NSE holidays', nse_days); HOLIDAYS = load('nse_holidays.json')
if not any(d[:4] == str(TODAY.year) for d in HOLIDAYS): problems.append(f'NSE holidays: no list for {TODAY.year}, so only weekends count as closed')
def easter(y):
    a, b, c = y % 19, y // 100, y % 100; h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30; l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451; return dt.date(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
SHUT = {'US': '2026-12-25 2027-01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 10-11 11-11 11-25 12-24', 'UK': '2026-12-25 12-28 2027-01-01 03-26 03-29 05-03 05-31 08-30 12-27 12-28',
        'Japan': '2026-12-31 2027-01-01 01-11 02-11 02-23 03-22 04-29 05-03 05-04 05-05 07-19 08-11 09-20 09-23 10-11 11-03 11-23 12-31', 'Australia': '2026-12-25 12-28 2027-01-01 01-26 03-26 03-29 06-14 12-27 12-28',
        'Canada': '2026-12-25 12-28 2027-01-01 02-15 03-26 05-24 07-01 08-02 09-06 09-30 10-11 11-11 12-27 12-28', 'Brazil': '2026-12-24 12-25 12-31 2027-01-01 02-08 02-09 03-26 04-21 05-27 09-07 10-12 11-02 11-15 12-24 12-31',
        'China': '2027-01-01 02-05 02-08 02-09 02-10 02-11 02-12 04-05 05-03 05-04 05-05 06-09 09-15 10-01 10-04 10-05 10-06 10-07'}
def spell(s):   # a year is written once and holds for the dates after it
    year, out = '', set()
    for d in s.split():
        if len(d) > 5: year, d = d[:4], d[5:]
        out.add(f'{year}-{d}')
    return out
SHUT = {k: spell(v) for k, v in SHUT.items()}
def shut(d, where='India'):
    if d.weekday() > 4: return True
    if where == 'India': return d.isoformat() in HOLIDAYS
    if where == 'Germany': e = easter(d.year); return (d.month, d.day) in ((1, 1), (5, 1), (12, 25), (12, 26)) or d in (e - dt.timedelta(2), e + dt.timedelta(1))
    return d.isoformat() in SHUT[where]
def last_open(d, where='India'):
    while shut(d, where): d -= dt.timedelta(1)
    return d
if TODAY.year > 2027: problems.append('The table of foreign market holidays ends in 2027: extend SHUT in collect.py')

def holiday(asof, where):
    """The last weekday before today, such as '28 Dec', when that market has been shut on every day since the figure's date: the figure is its latest close, not a late one."""
    d = TODAY - dt.timedelta(1)
    while d.weekday() > 4: d -= dt.timedelta(1)
    return f'{d:%-d %b}' if asof < d and all(shut(asof + dt.timedelta(i), where) for i in range(1, (d - asof).days + 1)) else ''
ROWS = []
# max_missed: how many Indian working days may pass after the figure's date before the page marks it stale. A closure of the
# figure's own market right after that date is added, so a long foreign holiday is not marked.
def add(block, name, value, asof, source, max_missed, change=None, unit='', detail='', note='', where='India'):
    d = asof and asof + dt.timedelta(1)
    while d and where != 'India' and shut(d, where): max_missed += not shut(d); d += dt.timedelta(1)
    if where != 'India' and asof and value is not None and (day := holiday(asof, where)): detail = f'{detail}; holiday {day}' if detail else f'Holiday {day}'
    ROWS.append(dict(block=block, name=name, value=value, change=change, change_unit=unit,
        asof=asof.isoformat() if asof else None, max_missed=max_missed, detail=detail, source=source,
        note=note or ('' if value is not None else 'Source unavailable')))

# ---- Second source for each main figure. ok: within the tolerance. differs: the figure is withheld from the site. A figure is compared only
# with one for the same day; otherwise the result says why there was no comparison.
CHECKS = []
def check(name, shown, source, other, second, tol, unit='%', asof=None, why=''):
    """unit '%': tolerance in percent of the figure. unit 'bps': tolerance in basis points between two yields."""
    gap = None if shown is None or other is None else abs(shown - other) * 100 if unit == 'bps' else abs(shown / other - 1) * 100
    res = 'not compared' if gap is None else 'ok' if gap <= tol + 1e-9 else 'differs'
    CHECKS.append(dict(name=name, shown=shown, source=source, other=other, second=second, gap=None if gap is None else round(gap, 2), unit=unit, asof=asof and asof.isoformat(), result=res, why=why or ('no second figure for the same day' if gap is None else '')))
    if res == 'differs': problems.append(f'CHECK {name}: {source} {shown}, {second} {other}, apart by {gap:.2f} {unit}')
def cnbc(symbols):
    j = json.loads(get('https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=' + '%7C'.join(map(urllib.parse.quote, symbols)) + '&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json')); out = {}
    f = lambda v: float(v.strip('%').replace(',', '')) if v and re.match(r'-?[\d.,]+%?$', v) else None
    for q in j['FormattedQuoteResult']['FormattedQuote']:
        last, ch = f(q.get('last')), 0.0 if q.get('change') == 'UNCH' else f((q.get('change') or '').replace('+', ''))
        if last is not None: out[q['symbol']] = dict(last=last, change=ch, prev=round(last - ch, 4) if ch is not None else None, pct=f((q.get('change_pct') or '').replace('+', '')), when=dt.datetime.strptime(q['last_time'], '%Y-%m-%dT%H:%M:%S.%f%z') if 'T' in q['last_time'] else dt.datetime.strptime(q['last_time'], '%Y-%m-%d').replace(hour=11, tzinfo=dt.timezone.utc))
    return out
ZONE = {'India': 'Asia/Kolkata', 'US': 'America/New_York', 'UK': 'Europe/London', 'Germany': 'Europe/Berlin', 'Japan': 'Asia/Tokyo', 'China': 'Asia/Shanghai', 'Australia': 'Australia/Sydney', 'Canada': 'America/Toronto', 'Brazil': 'America/Sao_Paulo'}
CNB = {'United States': 'US10Y', 'United Kingdom': 'GB10Y-GB', 'Germany': 'DE10Y-DE', 'Japan': 'JP10Y-JP', 'China': 'CN10Y-CN', 'Australia': 'AU10Y-AU', 'Canada': 'CA10Y-CA', 'Brazil': 'BR10Y-BR', 'India': 'IN10Y-IN'}
Z = attempt('CNBC', lambda: cnbc(['.NSEI', '.NSEBANK', '.DJI', '.SPX', '.FTSE', '.SSEC', 'INR=', '@LCO.1', *CNB.values()]), {})
def quoted(q, where):      # the trading day a quote belongs to: one stamped before 7 am local time is still the evening before
    t = q['when'].astimezone(ZoneInfo(ZONE[where])); return (t - dt.timedelta(hours=7)).date()
def second(sym, d, where):
    """CNBC's figure for day d: its last price if that is from d, or its previous close if d was the trading day before."""
    q = Z.get(sym)
    if not q or not d: return None
    day = last_open(quoted(q, where), where)
    return q['last'] if day == d else q['prev'] if last_open(day - dt.timedelta(1), where) == d else None

# ---- CNBC price histories: closes of finished sessions
CLOSE = {'India': dt.time(15, 45), 'US': dt.time(16, 20), 'UK': dt.time(16, 50), 'China': dt.time(15, 15)}
def bars(sym, where, days=20):
    tz = ZoneInfo(ZONE[where]); now = NOW.astimezone(tz)
    j = json.loads(get(f'https://ts-api.cnbc.com/harmony/app/bars/{urllib.parse.quote(sym)}/1D/{now - dt.timedelta(days):%Y%m%d}000000/{now + dt.timedelta(1):%Y%m%d}000000/adjusted/EST5EDT.json'))['barData']['priceBars']
    out = {dt.datetime.strptime(b['tradeTime'][:8], '%Y%m%d').date(): float(b['close']) for b in j if b['close']}
    out = {d: v for d, v in out.items() if not shut(d, where) and (d < now.date() or (d == now.date() and now.time() >= CLOSE.get(where, dt.time(23, 59))))}
    if len(out) < 5: raise RuntimeError('price history too short')
    return sorted(out.items())
YS = {'Dow Jones': ('.DJI', 'US'), 'S&P 500': ('.SPX', 'US'), 'FTSE 100': ('.FTSE', 'UK'), 'Shanghai Composite': ('.SSEC', 'China')}
with ThreadPoolExecutor(4) as x: Y = dict(zip(YS, x.map(lambda k: attempt('CNBC ' + k, lambda: bars(*YS[k]), []), YS)))

# ---- Futures: each contract's own settlement price, kept by contract and day, so that a change never compares two different contracts
FUT = load('futures.json')      # {root: {contract: {day: settlement}}}
def futures(root):
    """(contract with the most trading, front contract), after adding the latest settlements to the saved ones"""
    j = json.loads(get('https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=' + '%7C'.join(f'%40{root}.{i}' for i in (1, 2, 3, 4)) + '&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json')); num = lambda v: float((v or '0').replace(',', '')); got = []
    for q in j['FormattedQuoteResult']['FormattedQuote']:
        m = re.search(r"\((\w{3})'(\d\d)\)", q.get('name') or '')
        if not m or not q.get('settleDate') or not num(q.get('previous_day_closing')): continue
        c = dt.datetime.strptime(m[1] + m[2], '%b%y').strftime('%Y-%m'); FUT.setdefault(root, {}).setdefault(c, {})[q['settleDate']] = num(q.get('settlePrice')) or num(q['previous_day_closing']); got.append((num(q.get('volume')), c))
    if not got: raise RuntimeError('no settlement prices')
    return max(got)[1], got[0][1]
def probe():
    j = json.loads(get('https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols=' + '%7C'.join(f'%40{r}.{i}' for r in ('GC', 'SI', 'LCO') for i in (1, 2, 3)) + '&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json'))
    for q in j['FormattedQuoteResult']['FormattedQuote']: print('PROBE', {k: q.get(k) for k in ('symbol', 'name', 'last', 'last_time', 'change', 'previous_day_closing', 'settleDate', 'settlePrice', 'volume', 'curmktstatus', 'open')})
    for r in ('GC', 'SI', 'LCO'): print('PROBE bars', r, [(b['tradeTime'], b['open'], b['close']) for b in json.loads(get(f'https://ts-api.cnbc.com/harmony/app/bars/%40{r}.1/1D/20261222000000/20270102000000/adjusted/EST5EDT.json'))['barData']['priceBars']])
    t = text(get('https://www.rbi.org.in/'))
    for k in ('INR / 1 USD', '1 USD', 'Reference Rate', 'Government Securities Market', 'as on', 'T-bills', 'Policy Repo Rate', 'GS 2036', 'Classic Website', 'Forex', 'crore'):
        for m in list(re.finditer(re.escape(k), t))[:3]: print('PROBE', k, m.start(), '|', t[max(0, m.start() - 150):m.start() + 350])
    print('PROBE links', [(a, text(b.encode())) for a, b in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', get('https://www.rbi.org.in/').decode('utf8', 'ignore')) if re.search(r'classic|reference|press|MPC|policy|WSS|money market', a + b, re.I)][:60])
attempt('probe', probe)
LEAD = {k: attempt(f'CNBC {k} futures', lambda: futures(k), None) for k in ('LCO', 'GC', 'SI')}
store('futures.json', {k: {c: dict(sorted(v.items())[-300:]) for c, v in x.items() if c >= f'{TODAY - dt.timedelta(60):%Y-%m}'} for k, x in FUT.items()})
def commodity(root, which):      # Brent: the front contract, which is the one the press quotes. Gold and silver: the contract with the most trading, as in radar.py
    c = LEAD[root][which]; ser = {dt.date.fromisoformat(d): v for d, v in FUT[root][c].items()}; d = max(x for x in ser if x < TODAY); p = last_open(d - dt.timedelta(1), 'US')
    return ser[d], d, round((ser[d] / ser[p] - 1) * 100, 2) if p in ser else None, f'{dt.date.fromisoformat(c + "-01"):%B %Y} contract'

# ---- NSE official close file
def nse():
    for back in range(1, 9):
        d = TODAY - dt.timedelta(days=back)
        if d.weekday() > 4: continue
        try: b = get(f'https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv')
        except urllib.error.HTTPError as e:
            if e.code == 404: continue
            raise
        t = {r['Index Name']: r for r in csv.DictReader(b.decode('utf8', 'ignore').splitlines())}
        return {k: (float(t[k]['Closing Index Value']), float(t[k]['Change(%)']),
                    dt.datetime.strptime(t[k]['Index Date'], '%d-%m-%Y').date()) for k in ('Nifty 50', 'Nifty Bank')}
    raise RuntimeError('no close file in 8 days')
N = attempt('NSE', nse, {})
# Every market table shows the last session that closed before today, so the page stays the same through the day.
for k, label, sym in (('Nifty 50', 'Nifty 50', '.NSEI'), ('Nifty Bank', 'Bank Nifty', '.NSEBANK')):
    v = N.get(k, (None, None, None)); add('india', label, v[0], v[2], 'NSE', 1, v[1], '%')
    check(label, v[0], 'NSE', second(sym, v[2], 'India'), 'CNBC', .05, asof=v[2])
for k, (sym, w) in YS.items():
    p = [x for x in Y[k] if x[0] < TODAY]
    if len(p) > 1: add('global', k, round(p[-1][1], 2), p[-1][0], 'CNBC', 1, round((p[-1][1] / p[-2][1] - 1) * 100, 2), '%', where=w); check(k, round(p[-1][1], 2), 'CNBC', None, '', .1, asof=p[-1][0], why='no second source')
    else: add('global', k, None, None, 'CNBC', 1)

# ---- RBI homepage: rupee reference rate, G-secs. The day before's reference rate comes from the RBI's own archive.
def rbi():
    s = text(get('https://www.rbi.org.in/')); i = s.index('Government Securities Market'); b = s[i:i + 900]
    gd = longdate(re.search(r'# as on ([A-Z][a-z]+ \d{1,2}, \d{4})', b)[1]); fx = re.search(r'INR / 1 USD : ([\d.]+).{0,250}?As at [\d.]+ ?[ap]m of ([A-Z][a-z]+ \d{1,2}, \d{4})', s)
    return gd, dict(re.findall(r'([\d.]+% GS \d{4}) : ([\d.]+)%', b)), dict(re.findall(r'(\d+) day T-bills : ([\d.]+)%', b)), (float(fx[1]), longdate(fx[2])) if fx else None
R = attempt('RBI homepage', rbi, (None, {}, {}, None))
def archive():
    u = 'https://www.rbi.org.in/scripts/ReferenceRateArchive.aspx'; s = get(u).decode('utf8', 'ignore')
    f = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', s)}
    f.update(chkUSD='on', txtFromDate=f'{TODAY - dt.timedelta(12):%d/%m/%Y}', txtToDate=f'{TODAY:%d/%m/%Y}', btnSubmit=' GO ')
    s = text(urllib.request.urlopen(urllib.request.Request(u, urllib.parse.urlencode(f).encode(), {'User-Agent': UA}), timeout=30).read())
    return {dt.datetime.strptime(d, '%d/%m/%Y').date(): float(v) for d, v in re.findall(r'(\d\d/\d\d/\d{4}) (\d\d\.\d+)', s[s.index('USD (INR / 1 USD)'):])}
def usd():
    ser = attempt('RBI reference rate archive', archive, {})
    if R[3]: ser[R[3][1]] = R[3][0]
    ds = [x for x in sorted(ser) if x < TODAY]; d = ds[-1]; p = last_open(d - dt.timedelta(1))      # a change only against the day before
    return ser[d], d, round((ser[d] / ser[p] - 1) * 100, 2) if p in ser else None
v = attempt('RBI reference rate', usd, (None, None, None)); add('india', 'USD/INR', v[0], v[1], 'RBI/FBIL', 1, v[2], '%', 'A rise is a weaker rupee'); check('USD/INR', v[0], 'RBI', second('INR=', v[1], 'India'), 'CNBC', .75, asof=v[1])
for n, root, which in (('Gold ($/oz)', 'GC', 0), ('Silver ($/oz)', 'SI', 0), ('Brent crude ($/barrel)', 'LCO', 1)):
    v = attempt(n, lambda: commodity(root, which), (None, None, None, '')); add('commodities', n, v[0] and round(v[0], 2), v[1], 'CNBC', 1, v[2], '%', v[3], where='US'); check(n, v[0] and round(v[0], 2), 'CNBC', None, '', 1.5, asof=v[1], why='no second source')

# ---- 10-year yields: CNBC's quote, checked against the official daily yield of each country that publishes one openly
def rows(u, enc='utf8', **k): return list(csv.reader(io.StringIO(get(u, **k).decode(enc, 'ignore'))))
def us10(): t = rows(f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{TODAY.year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={TODAY.year}&page&_format=csv'); i = t[0].index('10 Yr'); return {dt.datetime.strptime(x[0], '%m/%d/%Y').date(): float(x[i]) for x in t[1:12] if len(x) > i and x[i]}
def uk10(): return {dt.datetime.strptime(a, '%d %b %Y').date(): float(b) for a, b in re.findall(r'(\d\d \w{3} \d{4}),([\d.]+)', get(f'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom={TODAY - dt.timedelta(15):%d/%b/%Y}&Dateto=now&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N').decode())}
def de10(): return {dt.date.fromisoformat(a): float(b.replace(',', '.')) for a, b in re.findall(r'(\d{4}-\d\d-\d\d);([\d,]+)', get('https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?lastNObservations=10&format=csv').decode('utf-8-sig'))}
def jp10(): t = rows('https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv'); i = t[1].index('10Y'); return {dt.datetime.strptime(x[0], '%Y/%m/%d').date(): float(x[i]) for x in t[2:] if re.match(r'\d{4}/', x[0] if x else '') and x[i] not in ('', '-')}
def ca10(): return {dt.date.fromisoformat(o['d']): float(o['BD.CDN.10YR.DQ.YLD']['v']) for o in json.loads(get('https://www.bankofcanada.ca/valet/observations/BD.CDN.10YR.DQ.YLD/json?recent=8'))['observations'] if o['BD.CDN.10YR.DQ.YLD'].get('v')}
OFFICIAL = {'United States': (us10, 'US Treasury', 6), 'United Kingdom': (uk10, 'Bank of England', 10), 'Germany': (de10, 'Bundesbank', 10), 'Japan': (jp10, 'Japan’s finance ministry', 6), 'Canada': (ca10, 'Bank of Canada', 6)}
with ThreadPoolExecutor(5) as x:
    OFF = dict(zip(OFFICIAL, x.map(lambda n: attempt(OFFICIAL[n][1] + ' 10-year', OFFICIAL[n][0], {}), OFFICIAL)))
    PAST = dict(zip(OFFICIAL, x.map(lambda n: dict(attempt(f'CNBC {n} 10-year history', lambda: bars(CNB[n], {'United States': 'US', 'United Kingdom': 'UK'}.get(n, n)), [])), OFFICIAL)))
def brazil():      # {day: {maturity: yield}} from ANBIMA, whose indicative rates are the market's official reference
    out = {}
    for back in range(1, 12):
        d = TODAY - dt.timedelta(back)
        if shut(d, 'Brazil'): continue
        try: t = get(f'https://www.anbima.com.br/informacoes/merc-sec/arqs/ms{d:%y%m%d}.txt').decode('latin-1')
        except urllib.error.HTTPError as e:
            if e.code == 404: continue
            raise
        x = {c[4]: float(c[7].replace(',', '.')) for l in t.splitlines() if l.startswith('NTN-F@') and len(c := l.split('@')) > 7}
        if x: out[d] = x
        if len(out) == 2: return out
    raise RuntimeError('fewer than two daily files')
CLOSES = load('closes10.json')
def global10(n, w):
    """(yield, change in bps, day) at the last close before today"""
    if n == 'Brazil':
        a = brazil(); d, e = sorted(a, reverse=True); m = min((k for k in a[d] if k in a[e]), key=lambda k: (abs(int(k[:4]) - TODAY.year - 10), -int(k))); return a[d][m], round((a[d][m] - a[e][m]) * 100, 2), d
    h = {d: v for d, v in (PAST.get(n) or dict(attempt(f'CNBC {n} 10-year history', lambda: bars(CNB[n], w), []))).items() if d < TODAY}; q = Z.get(CNB[n])
    if q and q['prev'] and (p := last_open(quoted(q, w) - dt.timedelta(1), w)) < TODAY and p > max(h, default=dt.date.min): h[p] = q['prev']      # the history can be a day behind
    h = {**{dt.date.fromisoformat(k): x for k, x in CLOSES.get(n, {}).items() if dt.date.fromisoformat(k) < TODAY}, **h}      # a close seen earlier is not lost when the history leaves it out
    CLOSES[n] = {k.isoformat(): h[k] for k in sorted(h)[-12:]}
    d = max(h); e = last_open(d - dt.timedelta(1), w); return h[d], round((h[d] - h[e]) * 100, 2) if e in h else None, d
for n in (k for k in CNB if k != 'India'):
    w = {'United States': 'US', 'United Kingdom': 'UK'}.get(n, n); v, ch, d = attempt(f'{n} 10-year yield', lambda: global10(n, w), (None, None, None)); src = 'ANBIMA' if n == 'Brazil' else 'CNBC'; due = last_open(TODAY - dt.timedelta(1), w); wait = ''
    if d and d < due:      # the usual source is late: a note that the close is awaited, or for Canada the central bank's close of the same benchmark bond. Other official yields are measured differently and would look like a jump.
        o = {k: x for k, x in OFF.get(n, {}).items() if k < TODAY and n == 'Canada'}; k = max(o, default=d); e = last_open(k - dt.timedelta(1), w)
        if k > d: v, ch, d, src = o[k], round((o[k] - o[e]) * 100, 2) if e in o else None, k, OFFICIAL[n][1]
        if d < due: wait = f'{due:%-d %b} close awaited'
        print(n, '10-year was late:', d, v, src, wait)
    add('yields', n, v, d, src, 1, ch, 'bps', wait, where=w)
    if n in OFFICIAL:
        both = max((x for x in OFF[n] if x in PAST[n]), default=None); check(f'{n} 10-year yield', both and round(PAST[n][both], 4), 'CNBC', both and OFF[n][both], OFFICIAL[n][1], OFFICIAL[n][2], 'bps', both)
    else: check(f'{n} 10-year yield', v, src, second(CNB[n], d, w) if n == 'Brazil' else None, 'CNBC' if n == 'Brazil' else '', 15, 'bps', d, 'no second source')

# ---- Credit yields worked out from trades
def credit():
    o = subprocess.run([sys.executable, '-I', os.path.dirname(os.path.abspath(__file__)) + '/credit.py', OUT], capture_output=True, text=True, timeout=240)
    if o.returncode: raise RuntimeError(o.stderr.strip()[-150:])
    j = json.load(open(OUT + '/credit.json')); problems.extend('Credit: ' + p for p in j['problems']); return j
K = attempt('Credit yields', credit, {'levels': {}, 'split': {}})
annual = lambda y: ((1 + y / 200) ** 2 - 1) * 100      # G-sec yields count interest twice a year, corporate bond yields once
def near(ser, d): return next((ser[q] for i in range(6) if (q := d - dt.timedelta(i)) in ser), None)

# ---- RBI press releases, newest first
seen = {}
def press(n=160):
    def pr(p):
        if p not in seen:
            try: seen[p] = get(f'https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid={p}').decode('utf8', 'ignore')
            except Exception: return ''
        return seen[p]
    top = max(map(int, re.findall(r'prid=(\d+)', get('https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx').decode('utf8', 'ignore'))))
    for start in range(top, top - n, -20):
        with ThreadPoolExecutor(4) as x: yield from list(x.map(pr, range(start, start - 20, -1)))
def released(s): return dt.datetime.strptime(re.search(r'Date\s*:\s*([A-Z][a-z]{2} \d{2}, \d{4})', text(s.encode()))[1], '%b %d, %Y').date()

# ---- G-secs from the RBI homepage, T-bill cut-offs from the auction result
def tbills(depth=4):
    own = load('bill364.json'); first = None; n = 0
    for s in press(300):
        if 'T-Bill Auction Result: Cut-off' not in s: continue
        t = text(s.encode()); ten = re.findall(r'(\d+)-Day', re.search(r'Cut-off T-Bill (.*?) I\.', t)[1]); cut = re.findall(r'YTM ?: ?([\d.]+)%|\b(NA)\b', re.search(r'Implicit Yield at Cut-Off Price (.*?) III\.', t, re.I)[1])
        if len(ten) != len(cut): raise RuntimeError('auction result not understood')
        got = {k: float(y) if y else None for k, (y, _) in zip(ten, cut)}
        if not first: first = released(s), got
        if got.get('364'): own[released(s).isoformat()] = got['364']
        if own and max(own) >= (first[0] - dt.timedelta(8 * depth)).isoformat() or n + 1 >= depth: break
        n += 1
    if own: store('bill364.json', own)
    if not first: raise RuntimeError('no auction result found')
    return first
B = attempt('RBI T-bill auction', tbills, (None, {}))
BILLS = {dt.date.fromisoformat(d): v for d, v in load('bill364.json').items()}      # the AAA 1-year spread is measured from the latest 364-day cut-off
if R[0] and R[1]:   # kept by date, so that radar.py can compare RBI closes with RBI closes
    own = load('rbi_gsec.json')
    for k, v in R[1].items(): own.setdefault(k, {})[R[0].isoformat()] = float(v)
    store('rbi_gsec.json', own)
# ---- Closing yields from CCIL, the clearing house: its indicative yields for each tenor, and the last trades on the RBI's order matching system
def ccil():
    own = load('ccil.json'); s = get('https://www.ccilindia.com/web/ccil/tenorwise-indicative-yields').decode('utf8', 'ignore')
    for d, tenor, bond, y in re.findall(r'<td[^>]*>\s*(\d{4}-\d\d-\d\d)[^<]*</td>\s*<td[^>]*>\s*([^<]+?)\s*</td>\s*<td[^>]*>\s*([^<]+?)\s*</td>\s*<td[^>]*>\s*([\d.]+)\s*</td>', s): own.setdefault(d, {})[tenor] = [html.unescape(bond), float(y)]
    store('ccil.json', dict(sorted(own.items())[-40:])); return own
def trades():      # after the close at 5 pm the table holds the day's last trades
    own = load('last_trades.json')
    if not shut(TODAY) and dt.time(17, 5) <= NOW.time():
        s = urllib.request.urlopen(urllib.request.Request('https://www.ccilindia.com/rbi-nds-om1?p_p_id=com_ccil_ndsom_entire_CCILNdsOM_EntirePortlet_INSTANCE_uzhk&p_p_lifecycle=2&p_p_state=normal&p_p_mode=view&p_p_resource_id=ndsom&p_p_cacheability=cacheLevelPage', b'', {'User-Agent': UA}), timeout=30).read()
        got = {f'{float(m[1]):.2f}% GS {m[2]}': r['lty'] for r in json.loads(json.loads(s)['result1']) if r.get('lty') and r.get('book_indc') == 'RGLR' and (m := re.fullmatch(r'(\d\d\.\d\d) GS (\d{4})', r['ismt_idnt'].strip()))}
        got.update({f'{float(m[1]):.2f}% Maharashtra SGS {m[2]}': r['lty'] for r in json.loads(json.loads(s)['result1']) if r.get('lty') and r.get('book_indc') == 'RGLR' and (m := re.fullmatch(r'(\d\d\.\d\d) MH S(?:GS|DL) (\d{4})', r['ismt_idnt'].strip()))})
        if got: own[TODAY.isoformat()] = got; store('last_trades.json', dict(sorted(own.items())[-40:]))
    return own
CC = attempt('CCIL yields', ccil, None) or load('ccil.json'); LT = attempt('CCIL trades', trades, None) or load('last_trades.json')
own = load('rbi_gsec.json')
for d, x in CC.items():
    for bond, y in x.values():
        if re.fullmatch(r'[\d.]+% GS \d{4}', bond): own.setdefault(bond, {})[d] = y
store('rbi_gsec.json', own)
prior = lambda: sorted((d for d in CC if d < TODAY.isoformat()), reverse=True); PREV = last_open(TODAY - dt.timedelta(1))
LAST = dt.date.fromisoformat(prior()[0]) if prior() else None
if LAST != PREV: problems.append(f'CCIL: no yields for {PREV}, the latest are from {LAST}')
def close(label, tenor, detail=None):
    x = CC.get(LAST.isoformat(), {}).get(tenor) if LAST else None
    if not x: return add('gsec', label or tenor, None, None, 'CCIL', 1)
    p = last_open(LAST - dt.timedelta(1)).isoformat(); was = own.get(x[0], {}).get(p) or (CC.get(p, {}).get(tenor) if CC.get(p, {}).get(tenor, [''])[0] == x[0] or 'DTB' in x[0] else None); was = was[1] if isinstance(was, list) else was
    add('gsec', label or x[0], x[1], LAST, 'CCIL', 1, round((x[1] - was) * 100, 2) + 0.0 if was else None, 'bps', x[0] if detail is None else detail); return x
close('91-day T-bill', '91D', ''); close('364-day T-bill', '364D', ''); b10 = close('India 10 yr benchmark', '9Y-10Y'); close(None, '13Y-15Y', '15 yr'); close(None, '28Y-30Y', '30 yr')
if b10: check('India 10-year benchmark', b10[1], 'CCIL', second(CNB['India'], LAST, 'India'), 'CNBC', 8, 'bps', LAST)
# The chart of the benchmark bond, and the G-sec yields that the AAA spreads are measured from, are RBI and CCIL closes.
GS = {k: {dt.date.fromisoformat(d): v for d, v in x.items()} for k, x in load('rbi_gsec.json').items()}
for d, x in LT.items():      # on a day without a published close, the day's last trade stands in: better than an older close
    for k in GS:
        if k in x: GS[k].setdefault(dt.date.fromisoformat(d), x[k])
def gsec(y, d):      # (yield, bond) of the G-sec that matures nearest to y years from now, at its close on day d or up to five days before, which covers a long weekend
    c = sorted((abs(int(k[-4:]) - TODAY.year - y), k) for k in GS if abs(int(k[-4:]) - TODAY.year - y) <= 1); return next(((v, k) for _, k in c if (v := near(GS[k], d))), (None, ''))
bench = load('in10.json')
for d, v in own.get('6.94% GS 2036', {}).items():
    if d < TODAY.isoformat(): bench[d] = v
store('in10.json', bench)

# ---- The 10-year state loan (SDL) is Maharashtra's. The state sells no 10-year bond, so unless one of its bonds with 9 to 11 years left has a yield that day,
# the figure is on a straight line between its nearest bonds either side of 10 years, with both yields from the same day.
def maharashtra():
    own = load('maharashtra.json') or {'matures': {}, 'yields': {}}; Y, M8 = own['yields'], own['matures']; n = 0
    for d, x in LT.items():
        for b, y in x.items():
            if 'Maharashtra' in b: Y.setdefault(d, {})[b] = y
    for s in press(80):      # cut-off yields at the RBI's auctions
        if 'Result of Yield/Price Based Auction of State Government' not in s: continue
        d = released(s).isoformat()
        for y, b, day in re.findall(r'[\d.]+/([\d.]+) Re-issue of ([\d.]+% Maharashtra SGS \d{4}), issued on ([A-Z][a-z]+ \d{1,2}, \d{4})', text(s.encode())): Y.setdefault(d, {})[b] = float(y); M8[b] = longdate(day).replace(year=int(b[-4:])).isoformat()
        n += 1
        if n == 2: break
    before = {}
    for d, x in sorted(CC.items()):
        for b, y in x.values():
            if 'Maharashtra' in b and before.get(b) == y: Y.get(d, {}).pop(b, None) if b not in LT.get(d, {}) else None      # the same yield to four decimals: carried over from the day before, not a new one
            elif 'Maharashtra' in b: Y.setdefault(d, {})[b] = y
        before = {b: y for b, y in x.values()}
    own['yields'] = dict(sorted(Y.items())[-40:]); store('maharashtra.json', own); return own
MH = attempt('Maharashtra yields', maharashtra, None) or load('maharashtra.json') or {'matures': {}, 'yields': {}}
def ten(day):      # (yield, note) at 10 years, or None
    d = dt.date.fromisoformat(day); pts = sorted(((dt.date.fromisoformat(MH['matures'][b]) - d).days / 365.25, y, b) for b, y in MH['yields'].get(day, {}).items() if b in MH['matures'])
    if near10 := min((p for p in pts if 9 <= p[0] <= 11), key=lambda p: abs(p[0] - 10), default=None): return near10[1], near10[2]
    lo = max((p for p in pts if 4 <= p[0] < 10), default=None); hi = min((p for p in pts if 10 < p[0] <= 16), default=None)
    return (round(lo[1] + (hi[1] - lo[1]) * (10 - lo[0]) / (hi[0] - lo[0]), 4), f'Maharashtra, estimated from its {lo[2][-4:]} and {hi[2][-4:]} bonds') if lo and hi else None
got = next(((d, v) for d in sorted(MH['yields'], reverse=True) if d < TODAY.isoformat() and (v := ten(d))), None)
if got: was = ten(last_open(dt.date.fromisoformat(got[0]) - dt.timedelta(1)).isoformat()); add('gsec', 'SDL 10 yr', got[1][0], dt.date.fromisoformat(got[0]), 'CCIL and RBI auctions', 9, round((got[1][0] - was[0]) * 100, 2) if was else None, 'bps', got[1][1]); print('SDL', got, MH['yields'][got[0]])
else: add('gsec', 'SDL 10 yr', None, None, 'CCIL and RBI auctions', 9)
SPREAD = {}; TB = CC.get(LAST.isoformat(), {}).get('364D') if LAST else None; BILL = TB[1] if TB else BILLS[max(BILLS)] if BILLS and (TODAY - max(BILLS)).days < 45 else None      # T-bill yields count interest once a year, like corporate bonds
for y in (1, 3, 5, 10):
    ser = {dt.date.fromisoformat(d): v for d, v in K['levels'].get(f'aaa{y}', {}).items()}; d = max((x for x in ser if x < TODAY), default=None)
    g, base = gsec(y, d) if d and y > 1 else (BILL if y == 1 else None, '364-day T-bill'); SPREAD[y] = round((ser[d][0] - (annual(g) if y > 1 else g)) * 100) if g and d else None
    p = d and last_open(d - dt.timedelta(1)); ch = round((ser[d][0] - ser[p][0]) * 100) if p in ser else None
    if y != 5: add('gsec', f'AAA corporate {y} yr', ser[d][0] if d else None, d, 'NSE and BSE trades', 2, ch, 'bps', f'{abs(SPREAD[y])} bps {"over" if SPREAD[y] >= 0 else "below"} the {base}' if SPREAD[y] is not None else '')
    n, b = (K['split'].get(f'aaa{y}') or {}).get('N'), (K['split'].get(f'aaa{y}') or {}).get('B'); check(f'AAA {y}-year yield, by exchange', n and n[0], 'NSE trades', b and b[0], 'BSE trades', 20, 'bps', d)

# ---- MoSPI: latest two months for each indicator
M = []
def api(p, n=10): return json.loads(get(f'https://api.mospi.gov.in/api/{p}&limit={n}&Format=JSON')).get('data') or []
def months():
    y, m = TODAY.year, TODAY.month
    for _ in range(5):
        m -= 1
        if m == 0: y, m = y - 1, 12
        yield y, m
def macro(name, fn, src):
    got = []
    def go():
        for y, m in months():
            v = fn(y, m)
            if v is not None: got.append((dt.date(y, m, 1), v))
            if len(got) == 2: return
        raise RuntimeError('fewer than two months returned')
    attempt('MoSPI ' + name, go); got.extend([(None, None)] * (2 - len(got)))
    (d1, v1), (d0, v0) = got[:2]
    M.append(dict(indicator=name, latest_month=d1 and d1.isoformat(), latest=v1, prior_month=d0 and d0.isoformat(), prior=v0, source=src))
def cpi(code):  # None = headline; 01.1 = food (CFPI)
    def f(y, m):
        for r in api(f'cpi/getCPIData?base_year=2024&year={y}&month_code={m}', 50):
            if r['sector'] == 'Combined' and r['state'] == 'All India' and r['code'] == code and (code or r['division'] == 'CPI (General)') and r['inflation']: return float(r['inflation'])
    return f
def wpi(y, m):
    def idx(yy): return next((float(r['index_value']) for r in api(f'wpi/getWpiRecords?base_year=2022-23&year={yy}&month_code={m}') if r['major_group'] == 'Wholesale Price Index'), None)
    a = idx(y); b = idx(y - 1) if a else None
    return round((a / b - 1) * 100, 2) if a and b else None
def iip(y, m): return next((float(r['growth_rate']) for r in api(f'iip/getIIPMonthly?base_year=2022-23&year={y}&month_code={m}') if r['type'] == 'General'), None)
macro('WPI inflation', wpi, 'Office of the Economic Adviser, via MoSPI')
macro('CPI inflation', cpi(None), 'MoSPI')
macro('Food inflation (CPI)', cpi('01.1'), 'MoSPI')
macro('IIP growth', iip, 'MoSPI')

# ---- headline candidates
# A search of Google News, for publishers without an open feed; news.py keeps only the publishers it knows. The window covers a weekend.
def google(q, days=4 if TODAY.weekday() in (0, 5, 6) else 3): return 'https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q=' + urllib.parse.quote(q + f' when:{days}d')
FEEDS = {'BusinessLine': 'https://www.thehindubusinessline.com/markets/feeder/default.rss',
 'ET Bonds': 'https://economictimes.indiatimes.com/markets/bonds/rssfeeds/2146846.cms',
 'ET Markets': 'https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms',
 'BusinessLine Economy': 'https://www.thehindubusinessline.com/economy/feeder/default.rss',
 'BusinessLine Banking': 'https://www.thehindubusinessline.com/money-and-banking/feeder/default.rss',
 'ET Forex': 'https://economictimes.indiatimes.com/markets/forex/rssfeeds/1150221130.cms',
 'ET Economy': 'https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms',
 'ET Banking': 'https://economictimes.indiatimes.com/industry/banking/finance/rssfeeds/13358259.cms',
 'Mint': 'https://www.livemint.com/rss/markets',
 'Business Standard Finance': 'https://www.business-standard.com/rss/finance-103.rss',
 'Mint Economy': 'https://www.livemint.com/rss/economy',
 'Business Standard': 'https://www.business-standard.com/rss/markets-106.rss',
 'Business Standard Economy': 'https://www.business-standard.com/rss/economy-102.rss',
 'CNBC': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114',
 'CNBC World': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362',
 'CNBC Economy': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258',
 'CNBC Europe': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19794221',
 'CNBC Asia': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19832390',
 'CNBC Politics': 'https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000113',
 'Bloomberg Economics': 'https://feeds.bloomberg.com/economics/news.rss',
 'Bloomberg Markets': 'https://feeds.bloomberg.com/markets/news.rss',
 'Bloomberg Politics': 'https://feeds.bloomberg.com/politics/news.rss',
 'ECB': 'https://www.ecb.europa.eu/rss/press.html',
 'Bank of England': 'https://www.bankofengland.co.uk/rss/news',
 'Federal Reserve': 'https://www.federalreserve.gov/feeds/press_monetary.xml',
 'The Hindu Economy': 'https://www.thehindu.com/business/Economy/feeder/default.rss',
 'CNBC-TV18 Economy': 'https://www.cnbctv18.com/commonfeeds/v1/cne/rss/economy.xml',
 'ET Energy News': 'https://energy.economictimes.indiatimes.com/rss/topstories',
 'ET Energy Coal': 'https://energy.economictimes.indiatimes.com/rss/coal',
 'ET Energy Power': 'https://energy.economictimes.indiatimes.com/rss/power',
 'ET Energy Oil': 'https://energy.economictimes.indiatimes.com/rss/oil-and-gas',
 'ET Infra': 'https://infra.economictimes.indiatimes.com/rss/topstories',
 'ET Manufacturing': 'https://manufacturing.economictimes.indiatimes.com/rss/topstories',
 'BBC Business': 'https://feeds.bbci.co.uk/news/business/rss.xml',
 'Guardian Economics': 'https://www.theguardian.com/business/economics/rss',
 'ET World': 'https://economictimes.indiatimes.com/news/international/world-news/rssfeeds/858478126.cms',
 'BusinessLine Companies': 'https://www.thehindubusinessline.com/companies/feeder/default.rss',
 'ET Industry': 'https://economictimes.indiatimes.com/industry/rssfeeds/13352306.cms',
 'ET Energy': 'https://economictimes.indiatimes.com/industry/energy/rssfeeds/13358350.cms',
 'Mint Industry': 'https://www.livemint.com/rss/industry',
 'Business Standard Industry': 'https://www.business-standard.com/rss/industry-217.rss',
 'Google India': google('India (RBI OR bonds OR fiscal OR inflation OR rupee OR economy) (site:reuters.com OR site:bloomberg.com)'),
 'Google World': google('("central bank" OR inflation OR yields OR GDP OR budget OR deficit) (site:reuters.com OR site:bloomberg.com)'),
 'Google Geopolitics': google('(sanctions OR tariffs OR ceasefire OR shutdown OR strikes) (site:bloomberg.com OR site:reuters.com OR site:cnbc.com)'),
 'Google Houses': google('("Morgan Stanley" OR "JPMorgan" OR "JP Morgan" OR "Goldman Sachs") (yields OR Fed OR inflation OR rates OR GDP)'),
 'Google MS': google('"Morgan Stanley" (yields OR Fed OR inflation OR "rate hike" OR "rate cut" OR GDP OR dollar)'),
 'Google JPM': google('("JPMorgan" OR "JP Morgan") (yields OR Fed OR inflation OR "rate hike" OR "rate cut" OR GDP OR "emerging market bonds")'),
 'Google IMF': google('IMF (growth OR inflation OR debt OR outlook OR economy) (site:imf.org OR site:reuters.com OR site:bloomberg.com OR site:cnbc.com)'),
 'Google REIT': google('India REIT (Embassy OR Mindspace OR Brookfield OR Nexus OR "Knowledge Realty" OR Bagmane)', 10),
 'Google REIT results': google('India (REIT OR InvIT) (distribution OR NOI OR occupancy OR leasing OR acquisition OR revenue OR SEBI)', 10),
 'Google InvIT': google('InvIT (IndiGrid OR PowerGrid OR IRB OR "Cube Highways" OR "National Highways" OR Vertis OR "Capital Infra" OR Raajmarg OR Altius OR NHAI)', 10),
 'Google InvIT private': google('InvIT ("privately listed" OR unlisted OR private OR raises OR units) India', 10),
 'ET Realty': 'https://realty.economictimes.indiatimes.com/rss/topstories',
 'ET Realty Commercial': 'https://realty.economictimes.indiatimes.com/rss/commercial',
 'CNBC-TV18 Property': 'https://www.cnbctv18.com/commonfeeds/v1/cne/rss/real-estate.xml',
 'CNBC-TV18 Business': 'https://www.cnbctv18.com/commonfeeds/v1/cne/rss/business.xml',
 'Google Core': google('India (steel OR cement OR fertiliser OR electricity OR refinery OR coal OR "natural gas") (output OR demand OR prices OR capacity)'),
 'RBI': 'https://www.rbi.org.in/pressreleases_rss.xml'}
TRUSTS = ('Google REIT', 'Google REIT results', 'Google InvIT', 'Google InvIT private', 'ET Realty', 'ET Realty Commercial', 'CNBC-TV18 Property', 'CNBC-TV18 Business')      # few stories each, so ten days of them
def feed(kv):
    n, u = kv
    def go():
        out = []
        for i in re.findall(r'(?s)<item.*?</item>', get(u).decode('utf8', 'ignore')):
            f = lambda t: text(html.unescape(re.sub(r'<!\[CDATA\[|\]\]>', '', (re.findall(rf'(?s)<{t}[^>]*>(.*?)</{t}>', i) or [''])[0])).encode())
            p = email.utils.parsedate_tz(f('pubDate'))
            when = dt.datetime.fromtimestamp(email.utils.mktime_tz(p) - (19800 if n == 'RBI' else 0), IST) if p else None
            if when and NOW - when < dt.timedelta(days=10 if n in TRUSTS else 5): out.append(dict(source=n, published=when.isoformat(timespec='minutes'), title=re.sub(r' - [^-]{3,40}$', '', f('title')) if n.startswith('Google') else f('title'), summary=f('description')[:700], link=f('link'), publisher=(re.findall(r'<source url="https?://([^/"]+)', i) or [''])[0]))
        return out[:100 if n.startswith('Google') else 60 if n != 'RBI' else 12]
    return attempt('Feed ' + n, go, [])
with ThreadPoolExecutor(8) as x: items = [i for l in x.map(feed, FEEDS.items()) for i in l]
store('closes10.json', CLOSES)
# The latest weekly reserves figure, since news items often repeat an older week's.
def reserves():
    for s in press():
        if 'Weekly Statistical Supplement' not in s: continue
        t = text(s.encode()); m = re.search(r'Foreign Exchange Reserves\* Item As on (\w+ \d+, \d{4}) .*?1 Total Reserves -?\d+ (\d+) -?\d+ (-?\d+)', t); link = 'https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=' + str(next(k for k, v in seen.items() if v == s))
        if not m: continue
        items.append(dict(source='RBI', published=released(s).isoformat(), title=f'Foreign exchange reserves in the week to {m[1]}', summary=f'Total reserves were US$ {int(m[2]) / 1000:.3f} billion on {m[1]}, {"up" if int(m[3]) >= 0 else "down"} US$ {abs(int(m[3])) / 1000:.3f} billion over the week.', link=link)); return
    raise RuntimeError('no weekly supplement found')
attempt('RBI reserves', reserves)
json.dump(dict(run_at=NOW.isoformat(timespec='minutes'), items=items), open(f'{OUT}/candidates.json', 'w'), ensure_ascii=False, indent=1)
json.dump(dict(lead=LEAD, spread=SPREAD, credit=K['levels']), open(f'{OUT}/shared.json', 'w'))

for i, r in enumerate(ROWS): r['run_at'] = '' if i else NOW.isoformat(timespec='minutes')
def dump(name, rows, cols):
    with open(f'{OUT}/{name}', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
nifty = load('nifty.json')      # official closes, kept by day; CNBC's history fills days without a saved close
last = (N.get('Nifty 50') or (0, 0, TODAY))[2]; nifty = {**{d.isoformat(): c for d, c in attempt('CNBC Nifty history', lambda: bars('.NSEI', 'India', 380 if len(nifty) < 240 else 30), []) if d <= last}, **nifty}
if N.get('Nifty 50'): nifty[last.isoformat()] = N['Nifty 50'][0]
store('nifty.json', nifty)
YEAR = (last - dt.timedelta(365)).isoformat()      # both charts cover a year
H = [dict(series='Nifty 50', date=d, value=round(c, 2), label='') for d, c in sorted(nifty.items()) if d >= YEAR]
H += [dict(series='Market holiday', date=d, value='', label=n) for d, n in sorted(HOLIDAYS.items()) if d >= (TODAY - dt.timedelta(60)).isoformat()]   # the page counts working days with these
# Before the daily closes begin, the chart has the RBI's figure for each week (the 10-year par yield in its Weekly Statistical Supplement).
weekly = {d: v for d, v in load('in10_weekly.json').items() if d < min(bench)}
H += [dict(series='India 10 yr', date=d, value=v, label='weekly' if d in weekly else '') for d, v in sorted({**weekly, **bench}.items()) if d >= YEAR]
dump('quotes.csv', ROWS, list(ROWS[0])); dump('history.csv', H, ['series', 'date', 'value', 'label']); dump('macro.csv', M, list(M[0])); dump('checks.csv', CHECKS, list(CHECKS[0]))
print('run', NOW.isoformat(timespec='minutes'), '| quotes', len(ROWS), 'missing', [r['name'] for r in ROWS if r['value'] is None], '| history', len(H), '| headlines', len(items))
print('checks:', {k: sum(c['result'] == k for c in CHECKS) for k in ('ok', 'differs', 'not compared')}, [c['name'] for c in CHECKS if c['result'] == 'not compared'])
print('problems:', problems or 'none')
