#!/usr/bin/env python3
"""Credit yields worked out from actual trades. Usage: python3 -I credit.py OUTDIR   -> OUTDIR/credit.json
AAA: NSE and BSE trades in bonds of NABARD, SIDBI and REC. Commercial paper: F-TRAC, the CCIL reporting platform, new issues and secondary trades of two fixed groups of large issuers, so the average does not move with who happens to trade.
A yield is the value-weighted average of the last sessions, after dropping trades far from the middle. cache/levels.json keeps each day's averages; single trades are read again when needed and never kept."""
import sys, os, re, csv, io, json, html, zipfile, statistics, subprocess, tempfile, time
import urllib.request, urllib.parse, http.cookiejar
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = HERE + '/cache'; TF = tempfile.mkdtemp()
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36'
NOW = dt.datetime.now(dt.timezone(dt.timedelta(hours=5.5))); TODAY = NOW.date(); D = dt.timedelta; problems = []
STORE = CACHE + '/levels.json'; L = json.load(open(STORE)); S = {'bonds': {}, 'cp': {}}
HOL = json.load(open(CACHE + '/nse_holidays.json')) if os.path.exists(CACHE + '/nse_holidays.json') else {}
session = lambda d: d.weekday() < 5 and d.isoformat() not in HOL
num = lambda s: float(re.sub(r'[^\d.\-]', '', s or '') or 'nan')
def day(s, *f):
    for x in f:
        try: return dt.datetime.strptime((s or '').strip(), x).date()
        except ValueError: pass
AAA = re.compile(r'NATIONAL BANK FOR AGRI|SMALL INDUSTRIES DEV|^REC L|RURAL ELECTRIF')
BASIS = 'NABARD SIDBI REC'      # change this with the list above: a new basis has a year of history worked out again, so that changes compare like with like
AA = re.compile(r'CHOLAMANDALAM INVEST|PIRAMAL (FINANCE|CAPITAL)|HINDUJA LEYLAND|TVS CREDIT|GODREJ (HOUSING )?FINANCE|360 ONE PRIME|NUVAMA WEALTH')
BUCKETS = {'aaa1': ('AAA', .75, 1.35), 'aaa3': ('AAA', 2.5, 3.6), 'aaa5': ('AAA', 4.4, 5.6), 'aaa10': ('AAA', 8.5, 11)}
FIRMS = set('INE733E INE094A INE514E INE020B INE134E INE029A INE242A INE002A INE929O INE556F INE261F INE481G INE047A INE752E INE213A INE280A'.split())      # NTPC HPCL EXIM REC PFC BPCL IOC Reliance, its retail arm, SIDBI NABARD UltraTech Grasim PowerGrid ONGC Titan
LENDERS = set('INE296A INE306N INE976I INE674K INE498L INE756I INE916D INE660A INE774D'.split())      # Bajaj Finance, Tata Capital, AB Capital, L&T Finance, HDB, Kotak Prime, Sundaram, Mahindra Finance
CP = {'cp3': (75, 105, FIRMS), 'cpf3': (75, 105, LENDERS), 'cpf6': (150, 210, LENDERS), 'cpf12': (300, 366, LENDERS)}
GROUPS = {'cpf6': LENDERS | {'INE891K'}}      # six-month paper trades less often, so Axis Finance counts here too
def master():
    rows = list(csv.reader(open(TF + '/master.csv', encoding='utf8', errors='ignore'))); h = next(i for i, r in enumerate(rows) if r and r[0] == 'Sectype'); H = rows[h]; a, b, c = H.index('ISIN'), H.index('Issuer'), H.index('Maturity Date')
    return {r[a].strip(): (r[b].strip().upper(), day(r[c], '%d-%b-%Y')) for r in rows[h + 1:] if len(r) > a}
M, EXTRA = {}, {}
def fetch(d, kind, tmp):
    name, url, ref, ok = (f'{d}-nse.csv', f'https://nsearchives.nseindia.in/archives/debt/cbm/cbm_trd{d:%Y%m%d}.csv', 'https://www.nseindia.com/', b'Trade Date') if kind == 'nse' else (f'{d}-bse.zip', f'https://www.bseindia.com/download/Bhavcopy/Debt/DEBTBHAVCOPY{d:%d%m%Y}.zip', 'https://www.bseindia.com/', b'PK')
    p = f'{tmp}/{name}'; subprocess.run(['curl', '-sL', '-m', '40', '-A', UA, '-e', ref, '-o', p, url], capture_output=True)
    b = open(p, 'rb').read() if os.path.exists(p) else b''; return b if b.startswith(ok) else None
def bse(b):
    z = zipfile.ZipFile(io.BytesIO(b))
    for f in z.namelist():
        if f.startswith('icdm'): yield from csv.DictReader(io.StringIO(z.read(f).decode('latin1')))
def files(d, tmp):
    n, b = fetch(d, 'nse', tmp), fetch(d, 'bse', tmp)
    if n is None or b is None: return None      # one exchange alone would shift the average
    for r in bse(b):      # the BSE gives the maturity of bonds too new for the NSE's list
        if m := day(r['Maturity Date'], '%d/%m/%Y'): EXTRA.setdefault((r['ISIN No.'] or '').strip(), ((r['Issuer Name'] or '').strip().upper(), m))
    return n, b
def bonds(d, n, b):
    out = []
    def take(isin, who, m, y, lakh, ex):
        g = 'AAA' if AAA.search(who) else 'AA' if AA.search(who) else None
        if g and m and isin[7:8] in ('0', 'A', 'B') and isin[7:9] not in ('14', '07') and 4 < y < 16 and lakh >= (500 if g == 'AAA' else 100): out.append([g, isin, round((m - d).days / 365.25, 3), y, round(lakh / 100, 2), ex])
    for r in csv.DictReader(io.StringIO(n.decode('utf8', 'ignore'))):
        i = (r['ISIN'] or '').strip()
        if i not in M and i[:7] in ('INE261F', 'INE556F', 'INE020B') and i[7:9] == '08' and num(r['Total Trade Value (Rs. in lacs)']) >= 500: print('no maturity known for', i[:7] + '…' + i[-3:], d, num(r['Total Trade Value (Rs. in lacs)']) / 100, 'crore')
        if i in M: take(i, *M[i], num(r['Weighted Average Yield (YTM) (%)']), num(r['Total Trade Value (Rs. in lacs)']), 'N')
    for r in bse(b): take((r['ISIN No.'] or '').strip(), (r['Issuer Name'] or '').strip().upper(), day(r['Maturity Date'], '%d/%m/%Y'), num(r['Weighted Average Yield']), num(r['Turnover (Rs. Lakh)']), 'B')
    return out
def ftrac(a, b):      # new issues (PRI) and secondary trades (SEC), at most seven days in one request
    got = {}; q = 'ctl00$SuperMainContent$'
    for kind in ('PRI', 'SEC'):
        u = f'https://www.ftrac.co.in/CP_{kind}_MEM_TRAD_MARK_WATC_VIEW.aspx'; o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); o.addheaders = [('User-Agent', UA)]
        s = o.open(u, timeout=30).read().decode('utf8', 'ignore'); f = {k: html.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', s)}
        f.update({q + 'txtFrmDealDate': f'{a:%d/%m/%Y}', q + 'txtToDealDate': f'{b:%d/%m/%Y}', q + 'btnExprtExcel': 'Export', q + 'ddlExport': 'EXCEL'})
        s = o.open(urllib.request.Request(u, urllib.parse.urlencode(f).encode()), timeout=60).read().decode('utf8', 'ignore'); amt, way = (7, 13) if kind == 'PRI' else (7, 11); n = 0
        for r in re.findall(r'(?is)<tr.*?</tr>', s):
            c = [html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(r'(?is)<t[dh][^>]*>(.*?)</t[dh]>', r)]
            k = 0 if kind == 'PRI' else 1
            if len(c) > 11 and c[k][:3] == 'INE' and (m := day(c[2 + k], '%d-%b-%Y')) and (t := day(c[4], '%d-%b-%Y')) and 60 <= (m - t).days <= 366: got.setdefault(t.isoformat(), []).append([c[k], (m - t).days, num(c[way]), round(num(c[amt]) / 1e7, 2)]); n += 1
            elif 'Maturity Date' in c: n += 1
        if not n: raise RuntimeError(f'{kind} {a} to {b}: no table returned')
    return got
# ---- bond sessions of the last twelve days without an average yet, with the four sessions before each
last = TODAY - D(0 if NOW.hour >= 21 else 1); REBUILD = L.get('basis') != BASIS; SPAN = 385 if REBUILD else 12; back = [d for i in range(SPAN + 18) if session(d := last - D(i))]; new = [d for d in back if (last - d).days <= SPAN and (REBUILD or d.isoformat() not in L['bond_days'])]
want = list(dict.fromkeys(x for d in new for x in [y for y in back if y <= d][:5])); missing = []
def security_master():
    got = {}
    for start in range(0, len(back), 40) if REBUILD else (0,):      # a list names only bonds still alive, so older days need older lists
        for d in back[start:start + 6]:
            p = TF + '/master.csv'; open(p, 'w').close(); subprocess.run(['curl', '-sL', '-m', '60', '-A', UA, '-e', 'https://www.nseindia.com/', '-o', p, f'https://nsearchives.nseindia.in/content/debt/Corporate_bond_report_{d:%d-%b-%Y}.csv'], capture_output=True)
            if open(p, 'rb').read(3) == b',,,': got = {**master(), **got}; break
        else: problems.append(f'NSE security master not available around {back[start]}')
    return got
if want: M = security_master()
if M:
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as x:
        raw = dict(x.map(lambda d: (d, files(d, tmp)), want)); before = len(M); M = {**EXTRA, **M}
        for d, r in raw.items():
            if r is None: missing.append(d.isoformat())
            else: S['bonds'][d.isoformat()] = bonds(d, *r)
    if REBUILD and len(missing) > len(want) / 10: raise RuntimeError(f'history not rebuilt: {len(missing)} of {len(want)} days missing')
if missing: problems.append('no complete NSE and BSE file for ' + ', '.join(sorted(missing)[-6:]))
fresh = {'bonds': [d.isoformat() for d in new if all(y.isoformat() in S['bonds'] for y in [y for y in back if y <= d][:5])], 'cp': []}      # an average needs all its sessions
# ---- commercial paper: four weeks of deals, enough for the averages of the last nine days
def paper(z):
    for i in range(2):
        try: return ftrac(*z)
        except Exception as e:
            if i: problems.append(f'F-TRAC: {type(e).__name__} {str(e)[:100]}'); return None
            time.sleep(2)
with ThreadPoolExecutor(3) as x: got = list(x.map(paper, [(TODAY - D(7 * i + 6), TODAY - D(7 * i)) for i in range(4)]))
if None not in got:
    for g in got: S['cp'].update(g)
    if NOW.hour < 17: S['cp'].pop(TODAY.isoformat(), None)      # a day counts only when its trading has ended
    fresh['cp'] = [d for d in S['cp'] if (TODAY - dt.date.fromisoformat(d)).days <= 9]
# ---- one yield per bucket and day
def average(t, least_cr, least_n, wide, firms=1):      # t: [(id, yield, crore)]
    if not t: return None
    mid = statistics.median([y for _, y, _ in t]); t = [r for r in t if abs(r[1] - mid) <= wide]; cr = sum(r[2] for r in t); ids = {r[0] for r in t}
    return (round(sum(r[1] * r[2] for r in t) / cr, 2), len(ids), round(cr)) if cr >= least_cr and len(ids) >= least_n and len({i[:7] for i in ids}) >= firms else None
def level(k, d):
    pool = S['cp'] if k in CP else S['bonds']; days = [x for x in sorted(pool) if x <= d][-10:]
    if not days or days[-1] != d: return None
    for n in ((10,) if k in ('cpf6', 'cpf12') else (5,) if k in CP else (3, 5)):
        use = days[-n:]
        if (dt.date.fromisoformat(d) - dt.date.fromisoformat(use[0])).days > 9: use = [x for x in use if (dt.date.fromisoformat(d) - dt.date.fromisoformat(x)).days <= (16 if n == 10 else 9)]
        if k in CP: lo, hi, who = CP[k]; who = GROUPS.get(k, who); r = average([(i, y, cr) for x in use for i, t, y, cr in pool[x] if lo <= t <= hi and i[:7] in who and 4 < y < 14], 100, 3, .6, 3)
        else: g, lo, hi = BUCKETS[k]; r = average([(i, y, cr) for x in use for gg, i, t, y, cr, _ in pool[x] if gg == g and lo <= t <= hi], 100 if g == 'AAA' else 20, 2, .6 if g == 'AAA' else .9)
        if r: return [*r, len(use)]
res = L['levels']
if REBUILD and S['bonds']: L['bond_days'] = []; res.update({k: {} for k in BUCKETS}); L['basis'] = BASIS
for k in (*CP, *BUCKETS):
    for d in fresh['cp' if k in CP else 'bonds']:
        if v := level(k, d): res.setdefault(k, {})[d] = v
        else: res.setdefault(k, {}).pop(d, None)
    res[k] = {d: v for d, v in sorted(res[k].items()) if d >= (TODAY - D(400)).isoformat()}
def split(k):      # the same average on each exchange alone, as a check
    g, lo, hi = BUCKETS[k]; days = sorted(S['bonds'])[-5:]; return {e: average([(i, y, cr) for x in days for gg, i, t, y, cr, q in S['bonds'][x] if gg == g and lo <= t <= hi and q == e], 25, 1, .6 if g == 'AAA' else .9) for e in 'NB'}
if fresh['bonds'] and max(fresh['bonds']) > max(L['bond_days'], default=''): L['split'] = {k: split(k) for k in BUCKETS}
L['bond_days'] = sorted({*L['bond_days'], *fresh['bonds']})[-300:]
json.dump(L, open(STORE + '.tmp', 'w'), separators=(',', ':')); os.replace(STORE + '.tmp', STORE)
json.dump({'levels': res, 'split': L['split'], 'problems': problems}, open(OUT + '/credit.json', 'w'))
print('credit', {k: (max(v), v[max(v)]) if v else None for k, v in res.items()}); print('new bond days', fresh['bonds'], 'cp days', len(fresh['cp']), '| problems:', problems or 'none')
def alone(k, d):      # one session by itself, with no minimum: shows in the log how much trades on a day
    g, lo, hi = BUCKETS[k]; return average([(i, y, cr) for gg, i, t, y, cr, _ in S['bonds'].get(d, []) if gg == g and lo <= t <= hi], 0, 1, .6)
for k in BUCKETS: print(k, 'longest', max((x[2] for r in S['bonds'].values() for x in r if x[1][:7] == 'INE020B'), default=None), 'by session', {d: alone(k, d) for d in sorted(S['bonds'])[-9:]}); print(k, 'averages', len(res[k]), {d: v for d, v in list(res[k].items())[-9:]})
if REBUILD: print('sessions with a trade', {k: sum(1 for d in S['bonds'] if alone(k, d)) for k in BUCKETS}, 'of', len(S['bonds']))
