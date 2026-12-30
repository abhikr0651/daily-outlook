#!/usr/bin/env python3
"""Headlines, outlook and policy notes. Usage: python3 -I news.py OUTDIR   (after collect.py and radar.py)   -> OUTDIR/news.csv
News rows are publishers' own headlines with a link, picked by subject and time: every story since 3:30 pm on the last working day before today.
Domestic and international news are for bond investors: data, central banks, public finances, currencies, energy and geopolitics, never share prices. Outlook rows are sentences built from this run's figures.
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
SITES = {'thehindubusinessline.com': 'BusinessLine', 'economictimes.indiatimes.com': 'The Economic Times', 'livemint.com': 'Mint', 'fxstreet.com': 'FXStreet', 'cnbc.com': 'CNBC', 'business-standard.com': 'Business Standard', 'bbc.com': 'BBC', 'bbc.co.uk': 'BBC', 'theguardian.com': 'The Guardian', 'dw.com': 'DW', 'scmp.com': 'South China Morning Post', 'cbc.ca': 'CBC', 'japantimes.co.jp': 'The Japan Times', 'agenciabrasil.ebc.com.br': 'Agência Brasil', 'ecb.europa.eu': 'ECB', 'bankofengland.co.uk': 'Bank of England', 'federalreserve.gov': 'Federal Reserve', 'rbi.org.in': 'RBI'}
def site(link):
    h = re.sub(r'^https?://(www\.)?', '', link).split('/')[0]; return SITES.get(h)      # only publishers whose own link we have
SKIP = re.compile(r'\b(enem(?:y|ies)|slams?|blasts?|rips?|feud|IPO|listing|multibagger|stocks? to (buy|watch)|to buy|buy,? sell|buy or sell|target price|price target|do you own|own any|tech picks|breakout|crossing|DMA|VWAP|RSI|shares? (crash|soar|jump|surge|rise|fall|tumble|gain|drop|slip|rall)\w*|share price|smallcap|small-cap|penny|brokerage|dividend|bonus issue|stock split|Q[1-4]|gold rate in india|price analysis|price forecast|according to fxstreet|hogs?|rare earth|says expert|stocks to|live updates?|market live|markets? live|stocks? in focus|ideas by|F&O|highlights|how the world|year in review|K-pop|big things|explained?|prediction|super rich|AI agents|crypto|bitcoin|astrolog\w*|Motilal|Axis MF)\b|\?|\|', re.I)
KINDS = {
 'debt': [(r'\b(india|indian|rbi|reserve bank|rupee|g-?sec|gilt)\b', 2), (r'\b(bonds?|yields?|g-?secs?|gilts?|debt|t-?bills?|SDLs?|state loans?|OMO|open market|liquidity|repo|CRR|commercial paper|certificates? of deposit|borrowing costs?|auction)\b', 3)],
 'domestic': [(r'\b(india|indian|rbi|rupee|nifty|sensex|d-street|dalal|FIIs?|FPIs?|GST|fiscal|monsoon|foreign exchange reserves|forex reserves|SEBI|new delhi)\b', 3), (r'\b(rupee|nifty|sensex|inflation|GDP|IIP|exports?|imports?|trade deficit|fiscal|FIIs?|FPIs?|economy|growth|tax|reserves|equities|markets?|winning (run|streak)|losing (run|streak)|credit|flows|selloff|sell-off|rate hikes?|interest rates?)\b', 2)],
 'international': [(r'\b(fed|federal reserve|treasur(y|ies)|ECB|bank of japan|boj|bank of england|china|japan|euro|yen|dollar|opec|crude|oil|brent|wti|wall street|S&P|nasdaq|dow|tariffs?|iran|israel|russia|ukraine|cuba|european shares|nikkei|hormuz|u\.?s\.?)\b', 3), (r'\b(yields?|rates?|inflation|shares|stocks|futures|bonds?|oil|crude|gold|minutes|exports?|tariffs?|dollar|economy|markets?)\b', 2)]}
INDIA = re.compile(KINDS['domestic'][0][0], re.I); words = lambda s: {w for w in re.findall(r'[a-z0-9]{3,}', s.lower()) if w not in ('the', 'and', 'for', 'after', 'with', 'from', 'says', 'amid', 'india', 'indian', 'into', 'growth', 'per', 'cent', 'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')}
HOME = ('BusinessLine', 'The Economic Times', 'Mint', 'Business Standard')
INDUSTRY = ('BusinessLine Companies', 'ET Industry', 'ET Energy', 'Mint Industry', 'Business Standard Industry')      # read for the core sectors only
SHUT = json.load(open(HERE + '/cache/nse_holidays.json')); back = NOW.date() - D(1)
while back.weekday() > 4 or back.isoformat() in SHUT: back -= D(1)
SINCE = dt.datetime.combine(back, dt.time(15, 30), NOW.tzinfo)
items, older, sector_items, LOG = [], [], [], {}
for i in C['items']:
    src = site(i['link'])
    if not src or src == 'RBI' or not i['title']: continue      # RBI's own releases are figures, already on the page
    when = dt.datetime.fromisoformat(i['published'])
    m = re.search(r'/(20\d\d)/(\d\d)/(\d\d)/', i['link'])      # some feeds give the time of the last update; the link has the day of publication
    if m and dt.date(*map(int, m.groups())) not in (when.date(), when.astimezone(dt.timezone(-D(hours=5))).date() if src == 'CNBC' else None): when = dt.datetime(*map(int, m.groups()), 12, tzinfo=when.tzinfo)
    if i['source'] in INDUSTRY or src in HOME: sector_items.append((i, src, when))
    if i['source'] not in INDUSTRY and SINCE - D(days=2) <= when < SINCE and not SKIP.search(i['title']): older.append((i, src, when))
    if when < SINCE or i['source'] in INDUSTRY or SKIP.search(i['title']): continue      # since the last working day's close, so that an afternoon release is still here in the morning
    if when.tzinfo and when <= NOW + D(minutes=10): items.append((i, src, when))
# One story per subject in each block, and the latest one: otherwise a busy day gives three headlines on the rupee.
TOPICS = [('rupee', r'rupee|paise'), ('indices', r'nifty|sensex|d-street|dalal|indian (shares|equities|stocks)'), ('flows', r'FIIs?|FPIs?|foreign (investors|money)'), ('currencies', r'euro|yen|franc|sterling|pound|dollar|forex'), ('oil', r'crude|oil|brent|wti|opec'), ('wall street', r'wall street|dow|nasdaq|s&p|stock futures|u\.?s\.? stocks'), ('fed', r'fed|federal reserve|treasur(?:y|ies)'), ('asia', r'nikkei|kospi|hang seng|asian? shares|japan|china'), ('europe', r'european shares|stoxx|ecb'), ('conflict', r'strikes?|attacks?|war|ceasefire|missiles?|iran|israel|russia|ukraine|cuba')]
def topic(t): return next((k for k, p in TOPICS if re.search(rf'\b(?:{p})\b', t, re.I)), None)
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
# ---- domestic and international news for bond investors
EQUITY = re.compile(r"\b(nifty|sensex|(?<!oil )(?<!crude )(?<!coal )(?<!food )(?<!grain )(?<!wheat )stocks?|shares|share (?:price|sale)s?|equit(?:y|ies)|d-street|dalal|wall street|nasdaq|dow|S&P 500|stoxx|nikkei|kospi|hang seng|ftse|dax|m-?cap|market cap\w*|IPOs?|bulls?|bears?|chipmakers?|mutual funds?|SIPs?|AUM|earnings|quarterly results|indian markets?|favou?rites?|top picks?|\d+ sectors|markets? (?:likely|set|seen|may|to|open|close|today)|portfolio (?:returns?|picks?)|stake|acqui\w+|merger|CEO|startups?)\b", re.I)
TRIVIA = re.compile(r"\b(your|you|how to|here(?:'|’)?s|things to|in (?:\w+ )?charts|what (?:is|are|to)|why|who is|ITR|income tax (?:return|refund|notice)|pay commission|dearness|DA hike|EPFO?|PAN|aadhaar|credit cards?|home loans?|FD rates?|fixed deposits?|gold (?:rate|price)s? (?:today|in)|salary|pension(?:ers)?|bank holidays?|holiday list|lottery|recap|quiz|podcast|op-ed|opinion|column|editorial|letters?|horoscope|movie|cricket|celebrit\w+|alcohol|liquor|sugar|LTCG|capital gains|customers should|AI tool|mule accounts|the year in|year in|wrapped|look(?:ing)? back|biggest .* of 2026|technical analysis|price outlook|bulls|elliott|support level|resistance|EUR/USD|GBP/USD|USD/\w{3}|AUD/USD|XAU\w*)\b|\?|\|", re.I)
# (weight, subject, words): the weight is how much a bond investor needs to know it; one story to a subject.
HOME_SUBJECTS = [
 (12, 'iip', r'IIP|industrial (?:output|production|growth)|factory output'), (12, 'cpi', r'CPI|retail inflation|consumer (?:price )?inflation'), (11, 'wpi', r'WPI|wholesale (?:price )?inflation'),
 (12, 'gdp', r'GDP|GVA|economic growth'), (12, 'policy', r'MPC|repo rate|RBI (?:policy|raises?|hikes?|cuts?|holds?|keeps?)|rate (?:hikes?|cuts?|increase)|monetary policy|interest rates?'),
 (11, 'fiscal', r'fiscal (?:deficit|consolidation|slippage|gap)|(?:government|govt|market|state|gross|net) borrowings?|(?:union )?budget|debt-to-GDP|supplementary demands?'), (11, 'external', r'current account|trade (?:deficit|gap|surplus)|balance of payments|merchandise exports?'),
 (10, 'core', r'core (?:sector|industries|infrastructure)'), (10, 'pmi', r'PMI'), (9, 'gst', r'GST (?:collections?|revenues?|mop-up)|tax (?:collections?|revenues?|mop-up)'), (10, 'rating', r'sovereign (?:rating|bond)|(?:moody|fitch|S&P)\b.*\b(?:rating|outlook|growth|india)'),
 (9, 'rupee', r'rupee'), (8, 'reserves', r'forex reserves|foreign exchange reserves|forex kitty'), (8, 'liquidity', r'liquidity|OMO|CRR|cash crunch'), (10, 'banks', r'(?:gross |net )?NPAs?|bad[- ]loans?(?: ratio)?|asset quality|financial stability|capital adequacy'), (8, 'flows', r'FPIs?|FIIs?|foreign (?:investors?|inflows?|outflows?|investment)|FDI|capital (?:flows?|inflows?|outflows?)'),
 (8, 'prices', r'inflation|food prices|fuel prices|petrol|diesel|LPG|monsoon|MSP|el ni[nñ]o'), (8, 'oil', r'crude|oil|hormuz|energy (?:security|imports?|supplies)|LNG'), (8, 'trade', r'tariffs?|trade (?:deal|pact|agreement|talks)|FTA|anti-dumping'), (6, 'goods', r'exports?|imports?'),
 (7, 'geopolitics', r'pakistan|sanctions?|border|ceasefire|strikes?|geopolitic\w*|west asia|middle east|foreign ministry|jaishankar'), (7, 'rbi', r'RBI|reserve bank'), (6, 'activity', r'economy|economic|industrial activity|capex|private investment|consumption|unemployment|jobless|jobs data|credit growth|power demand|manufacturing'), (5, 'fin', r'finance ministry|finmin|sitharaman|niti aayog|disinvestment|public debt|states?(?:’|\')? (?:debt|finances?)')]
DATA = ('iip', 'cpi', 'wpi', 'gdp', 'core', 'pmi')      # one story is enough for a data release
WORLD_SUBJECTS = [
 (12, 'bank', r'fed|federal reserve|fomc|ecb|european central bank|bank of england|boe|bank of japan|boj|pboc|people(?:\'|’)s bank|rba|reserve bank of australia|bank of canada|boc|bundesbank|copom|central bank|rate (?:hikes?|cuts?|decision|path|rise)|interest rates?|monetary policy|warsh|lagarde|bailey|ueda|bullock|macklem'),
 (12, 'prices', r'inflation|CPI|PPI|PCE|consumer prices|producer prices|deflation'), (11, 'growth', r'GDP|recession|economic growth|trade (?:deficit|surplus|gap)|current account|economy (?:grows?|grew|shrinks?|shrank|contracts?|expands?|slows?|stalls?)|stagflation'), (11, 'jobs', r'payrolls?|jobless|unemployment|jobs (?:report|data|growth|market)|labou?r market|wage growth|wages'),
 (12, 'bonds', r'treasur(?:y|ies)|bond (?:yields?|market|sale|sell-?off)|bonds?|yields?|gilts?|bunds?|JGBs?|borrowing costs?|debt (?:ceiling|sale|auction|crisis|burden)|credit rating|downgrade'), (9, 'fiscal', r'budget|deficit|fiscal|shutdown|stimulus|tax (?:cuts?|rises?|bill)|spending (?:bill|plan|cuts?)|national debt'),
 (10, 'activity', r'PMI|retail sales|industrial (?:output|production|profits?)|factory (?:activity|output|orders)|manufacturing|consumer confidence|business confidence|ifo|zew|housing (?:starts|market)|home (?:sales|prices)|house prices|durable goods'),
 (10, 'conflict', r'hormuz|ceasefire|blockade|sanctions?|invasion|(?:peace|nuclear) (?:deal|talks)|(?:air|military|precision|drone|missile)\s?-?strikes?|strikes? (?:on|against)|direct threat|declares? war|red sea'), (6, 'conflict', r'attacks?|war|missiles?|nuclear|troops|escalat\w+|struck'),
 (9, 'oil', r'opec\+?|crude|oil|brent|wti|natural gas|LNG|energy (?:prices?|crisis|supply)'),
 (9, 'trade', r'tariffs?|trade (?:war|deal|talks|surplus|deficit|pact|data)|exports?|imports?|export (?:controls?|curbs?)|rare earths?'), (7, 'fx', r'dollar|euro|yen|yuan|renminbi|sterling|pound|aussie|loonie|real\b.*\bcurrency|intervention'), (5, 'economy', r'economy|economic|economists?')]
# The economies in the yields and central bank tables. Short names are read in capitals only, so that "us" is not the United States.
PLACES = [('United Kingdom', r'\b(?:UK|U\.K\.|BoE|(?i:britain|british|bank of england|starmer|gilts?|sterling|england))\b'), ('Euro area', r'\b(?:EU|ECB|(?i:euro ?zone|euro area|european?|europe|germany|german|bundesbank|bunds?|france|french|italy|italian|spain|spanish|lagarde|berlin|euro))\b'),
 ('Japan', r'\b(?:BoJ|BOJ|JGBs?|(?i:japan|japanese|bank of japan|ueda|tokyo|yen))\b'), ('China', r'\b(?:PBoC|PBOC|(?i:china|chinese|beijing|yuan|renminbi|xi jinping))\b'), ('Australia', r'\b(?:RBA|(?i:australian?|reserve bank of australia|aussie))\b'),
 ('Canada', r'\b(?:BoC|(?i:canada|canadian|bank of canada|carney|loonie))\b'), ('Brazil', r'\b(?i:brazil|brazilian|copom|lula|petrobras)\b'), ('United States', r'(?<![\w.])(?:US|U\.S\.|USA|Fed|FOMC|(?i:united states|america|american|federal reserve|treasury|treasuries|trump|white house|warsh|washington|dollar))(?!\w)')]
WORLD_EVENT = re.compile(r'\b(hormuz|opec|brent|crude|oil|iran|israel|russia|ukraine|gaza|red sea|saudi|houthis?|nato|taiwan|cuba|venezuela|middle east|west asia|G7|G20|IMF|world bank)\b', re.I)
COLOUR = re.compile(r"\b(flights?|travel\w*|insurance|airlines?|tourists?|protest\w*|rall(?:y|ies) (?:in|against)|thousands|long-held|friend|cry|darkest|deaths?|toll|killed|health ministry|reveals?|recounts?|timeline|video|photos?|family|families|voters?|poll|legacy|profile|kim jong|north korean?|condemns?|vows?|democrats?|republicans?|GOP|bipartisan|brutal|dig at|former president|secret report)\b|^.{0,60}!", re.I)      # colour around an event, not the event
# Share market pages, opinion pieces and slideshows, told by the address of the story.
SECTION = re.compile(r'/(?:stocks?|stock-markets?|share-market|ipos?|mutual-funds?|mf|commentary|opinions?|columns?|editorials?|blogs?|slideshow|web-stories|lifestyle|sports?)(?:/|-)', re.I)
def subjects(t, table): return sorted(((w, k) for w, k, p in table if re.search(rf'\b(?:{p})(?!\w)', t, re.I)), reverse=True)
def places(t): return [n for _, n in sorted((m.start(), n) for n, m in ((n, re.search(p, t)) for n, p in PLACES) if m)]      # the one named first leads
def scored(w, found, when): return w + min(2, len(found) - 1) - (NOW - when).total_seconds() / 3600 / 8
def repeat(t, cut=.4): w = words(t); return any(len(w & u) >= cut * min(len(w), len(u)) for u in used)
def world(t): return bool(places(t) or WORLD_EVENT.search(t))
def domestic(most=6):
    pool = []
    for i, src, when in items:
        t = i['title']; found = subjects(t, HOME_SUBJECTS)
        if not found or SECTION.search(i['link']) or EQUITY.search(t) or TRIVIA.search(t) or not (INDIA.search(t) or src in HOME and not world(t)): continue
        figure = 1.5 * (found[0][1] in DATA and bool(re.search(r'\d%|\d per ?cent', t)))      # a release is best told with its number
        pool.append((scored(found[0][0], found, when) + figure, when, found[0][1], t, src, i['link']))
    got = []; LOG['domestic'] = sorted(pool, key=lambda x: -x[0])
    for per in (1, 2):      # one story to a subject; a second one only while there are fewer than four
        for s, when, k, t, src, link in sorted(pool, key=lambda x: -x[0]):
            if len(got) >= (most if per == 1 else 4): break
            if sum(g[0] == k for g in got) >= (1 if k in DATA else per) or repeat(t): continue
            used.append(words(t)); got.append((k, when, t, src, link))
    for k, title, src, link, when in releases():      # a data release that no publisher's headline covers is told from the page's own figures
        if not any(g[0] == k for g in got): got = [(k, when, title, src, link)] + got[:most - 1]
    for k, when, t, src, link in got: add('domestic', t, f'{when:%-d %B}.', src, link)
def releases():
    """Indian data first seen by this page since the last working day's close. cache/macro_seen.json holds when each month's figure first appeared."""
    path = HERE + '/cache/macro_seen.json'; seen = json.load(open(path)) if os.path.exists(path) else {}; out = []
    if not os.path.exists(OUT + '/macro.csv'): return out
    for r in csv.DictReader(open(OUT + '/macro.csv')):
        k = {'IIP growth': 'iip', 'CPI inflation': 'cpi', 'WPI inflation': 'wpi'}.get(r['indicator'])
        if not k or not r['latest'] or not r['prior']: continue
        if seen.get(k, {}).get('month') != r['latest_month']:
            if r['latest_month'] < seen.get(k, {}).get('month', ''): continue      # an older month means the source is catching up, not a release
            seen[k] = dict(month=r['latest_month'], first=NOW.isoformat(timespec='minutes'))
        first = dt.datetime.fromisoformat(seen[k]['first'])
        if first < SINCE: continue
        a, b = float(r['latest']), float(r['prior']); m = lambda s: f'{dt.date.fromisoformat(s):%B}'
        out.append((k, f"{r['indicator']} {'rose' if a > b else 'slowed' if a >= 0 else 'fell'} to {a:g}% in {m(r['latest_month'])} from {b:g}% in {m(r['prior_month'])}" if a != b else f"{r['indicator']} was unchanged at {a:g}% in {m(r['latest_month'])}", r['source'], 'https://www.mospi.gov.in/', first))
    json.dump(seen, open(path, 'w'), indent=0, sort_keys=True); return out
def international(most=8):
    pool = []
    for i, src, when in items + older:
        t = i['title']; found = subjects(t, WORLD_SUBJECTS); where = places(t)
        if not found or SECTION.search(i['link']) or EQUITY.search(t) or TRIVIA.search(t) or COLOUR.search(t) or INDIA.search(t) or src in HOME and re.search(r'\b(crore|lakh)\b|₹|\bRs\b', t, re.I): continue
        if not where and (not WORLD_EVENT.search(t) or src in HOME and re.search(r'\b(govt|ministry|petrol|diesel|kerala|sowing|outlook:|states?|crore)\b', t, re.I)): continue      # an Indian story that doesn't name India
        if re.match(r'(?:.{0,24}\b)?(?:oil|crude|brent|wti)\b', t, re.I): found = [(9, 'oil')] + [f for f in found if f[1] != 'oil']
        # A currency or metal move alone matters less than what moved it.
        w = found[0][0] - (6 if re.match(r'(?:gold|silver|bitcoin|dollar|euro|yen|sterling|pound|aussie)\b', t, re.I) else 0)
        k = found[0][1]; pool.append((scored(w, found, when) - (NOW - when).total_seconds() / 3600 / 3 * (k == 'oil'), when, k, 'Global' if k == 'oil' or not where else where[0], t, src, i['link']))
    # An economy with nothing since the last close may show an important story from the two days before it; the date is always given.
    got = []; best = sorted(pool, key=lambda x: -x[0]); fresh = {x[3] for x in best if x[1] >= SINCE and x[0] >= 3}; LOG['international'] = best; count = lambda j, v: sum(g[j] == v for g in got)
    # First one story for each economy, then more on the largest events. No economy has more than two, except the United States with three.
    for deal in (1, 2, 3):
        for s, when, k, where, t, src, link in best:
            if len(got) >= most: break
            if count(0, where) >= (deal if where == 'United States' else min(deal, 2)) or s < (3 if deal == 1 else 6 if deal == 2 else 5) or when < SINCE and (deal < 3 and (deal > 1 or where in fresh) or where == 'Global') or count(1, k) >= {'bank': 4, 'oil': 1, 'conflict': 2}.get(k, 3) or repeat(t): continue
            used.append(words(t)); got.append((where, k, when, t, src, link, s))
    for where, k, when, t, src, link, s in sorted(got, key=lambda g: -g[6]): add('international', t, f'{where}. {when:%-d %B}.', src, link)
# ---- the eight core industries, kept for a week in cache/sector_news.json because each has only a few stories
SECTORS = [('Core sectors', r'core (?:sector|industries|infrastructure)'), ('Steel', r'steel(?:makers?)?|JSW steel|SAIL'), ('Cement', r'cement|ultratech'), ('Coal', r'coal|coking coal'), ('Electricity', r'electricity|power (?:demand|generation|output|consumption|capacity|plants?|sector|supply|tariffs?|producers?|projects?|ministry)|thermal power|discoms?|NTPC|renewable energy|peak demand'),
 ('Refinery products', r'(?:oil )?refiner(?:y|ies|s)|refining|petroleum products?|petrol|diesel|fuel (?:demand|consumption|sales|exports?)|OMCs?'), ('Natural gas', r'natural gas|LNG|city gas|gas (?:output|production|prices?|supply|supplies|demand|imports?)'), ('Fertilisers', r'fertili[sz]ers?|urea|DAP'), ('Crude oil', r'crude (?:oil )?(?:output|production|imports?)|domestic crude|ONGC|oil (?:output|production|exploration|imports?)')]
ANGLES = [('growth', r'growth|grows?|grew|output|production|demand|consumption|capacity|expan\w+|record|generation|sales|rises?|rose|falls?|fell|slows?|contracts?|loading'), ('revenue', r'revenues?|profits?|margins?|EBITDA|realisations?|turnover|earnings|dues'), ('economy', r'economy|GDP|imports?|exports?|duty|duties|safeguard|tariffs?|policy|jobs|capex|invest\w*|infrastructure|crore|billion|subsid(?:y|ies)|supply|supplies|stocks|shortages?|projects?'), ('cost', r'costs?|prices?|pric(?:ey|ier|ing)|fuel costs?|input|hikes?')]
def unfit(t): return bool(TRIVIA.search(t) or re.search(r'\b(shares|stocks? (?:to|in|of|falls?|rises?|jumps?|slips?|gains?|surges?|tanks?)|share price|target|brokerages?|multibagger|IPO|nifty|sensex|buy|sell|dividend|bonus|stake|CEO|arrest\w*|blast|deaths?|dead|killed|dies|rescue\w*|bodies|trapped|sugar|edible oil|palm oil|accident|scam|murder|electric vehicles?)\b', t, re.I))
def core(most=4):
    path = HERE + '/cache/sector_news.json'; kept = {x['link']: x for x in (json.load(open(path)) if os.path.exists(path) else []) if not unfit(x['title'])}
    for i, src, when in sector_items:
        t = i['title']
        if src not in HOME or when > NOW + D(minutes=10) or i['link'] in kept: continue
        if unfit(t): continue
        if not INDIA.search(t) and world(t): continue      # another country's industry
        name = next((n for n, p in SECTORS if re.search(rf'\b(?:{p})\b', t, re.I)), None); angle = [a for a, p in ANGLES if re.search(rf'\b(?:{p})\b', t, re.I)]
        if name and angle: kept[i['link']] = dict(link=i['link'], title=t, source=src, when=when.isoformat(timespec='minutes'), sector=name, angles=angle)
    for l in [l for l, x in kept.items() if NOW - dt.datetime.fromisoformat(x['when']) > D(days=9 if x['sector'] == 'Core sectors' else 7)]: del kept[l]
    json.dump(sorted(kept.values(), key=lambda x: x['when'], reverse=True), open(path, 'w'), ensure_ascii=False, indent=0)
    big = re.compile(r"\bindia(?:'s|’s|n)?\b|\b(?:government|govt|ministry|centre|demand|output|production|capacity|imports?|exports?|prices?|costs?|margins?|industry|sector|makers|million tonnes?|MT|GW|BU|per cent)\b|%|\d", re.I)
    def worth(x): return 2 * len(x['angles']) + min(5, len(set(m.lower() for m in big.findall(x['title'])))) - (NOW - dt.datetime.fromisoformat(x['when'])).total_seconds() / 86400
    got = []
    for per in (1, 2):      # different sectors first; a second story on one only when there are too few
        for x in sorted(kept.values(), key=lambda x: -worth(x)):
            if len(got) >= most: break
            if sum(g['sector'] == x['sector'] for g in got) >= per or x in got or repeat(x['title'], .6): continue
            used.append(words(x['title'])); got.append(x)
    for x in got: add('core', x['title'], f"{x['sector']}. {dt.datetime.fromisoformat(x['when']):%-d %B}.", x['source'], x['link'])
pick('debt', 5); domestic(); international(); core()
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
for kind, best in LOG.items():      # in the run's log only: what was weighed, best first
    for x in best[:45]: print(f"{kind:13} {x[0]:5.1f} {x[2]:10} {x[3] if kind == 'international' else '':14} {'shown' if any(r['link'] == x[-1] for r in ROWS) else '     '} {x[-3]}")
