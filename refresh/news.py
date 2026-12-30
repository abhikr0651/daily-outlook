#!/usr/bin/env python3
"""Headlines, outlook and policy notes. Usage: python3 -I news.py OUTDIR   (after collect.py and radar.py)   -> OUTDIR/news.csv
News rows are publishers' own headlines with a link, picked by subject and time: stories since 9 am on the last working day before today that no earlier day's outlook has shown (cache/shown.json).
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
SITES = {'thehindubusinessline.com': 'BusinessLine', 'economictimes.indiatimes.com': 'The Economic Times', 'livemint.com': 'Mint', 'business-standard.com': 'Business Standard', 'thehindu.com': 'The Hindu', 'cnbctv18.com': 'CNBC-TV18', 'financialexpress.com': 'Financial Express', 'ndtvprofit.com': 'NDTV Profit',
         'bloomberg.com': 'Bloomberg', 'reuters.com': 'Reuters', 'cnbc.com': 'CNBC', 'imf.org': 'IMF', 'worldbank.org': 'World Bank', 'marketwatch.com': 'MarketWatch', 'wsj.com': 'WSJ', 'ft.com': 'Financial Times', 'finance.yahoo.com': 'Yahoo Finance', 'investing.com': 'Investing.com', 'investinglive.com': 'InvestingLive', 'scmp.com': 'SCMP', 'fortune.com': 'Fortune', 'nikkei.com': 'Nikkei Asia', 'businessinsider.com': 'Business Insider', 'bbc.com': 'BBC', 'bbc.co.uk': 'BBC', 'theguardian.com': 'The Guardian', 'ecb.europa.eu': 'ECB', 'bankofengland.co.uk': 'Bank of England', 'federalreserve.gov': 'Federal Reserve', 'rbi.org.in': 'RBI'}
def site(i):
    h = i.get('publisher') or re.sub(r'^https?://', '', i['link']).split('/')[0]; return next((n for d, n in SITES.items() if h == d or h.endswith('.' + d)), None)      # only publishers we know
SKIP = re.compile(r'\b(enem(?:y|ies)|slams?|blasts?|rips?|feud|IPO|listing|multibagger|stocks? to (buy|watch)|to buy|buy,? sell|buy or sell|target price|price target|do you own|own any|tech picks|breakout|crossing|DMA|VWAP|RSI|shares? (crash|soar|jump|surge|rise|fall|tumble|gain|drop|slip|rall)\w*|share price|smallcap|small-cap|penny|brokerage|dividend|bonus issue|stock split|Q[1-4]|gold rate in india|price analysis|price forecast|according to fxstreet|hogs?|rare earth|says expert|stocks to|live updates?|market live|markets? live|stocks? in focus|ideas by|F&O|highlights|how the world|year in review|K-pop|big things|explained?|prediction|super rich|AI agents|crypto|bitcoin|astrolog\w*|Motilal|Axis MF)\b|\?|\|', re.I)
INDIA = re.compile(r"\b(india|indian|rbi|rupee|new delhi|modi|GST|SEBI|sitharaman)\b", re.I); words = lambda s: {w for w in re.findall(r'[a-z0-9]{3,}', s.lower()) if w not in ('the', 'and', 'for', 'after', 'with', 'from', 'says', 'amid', 'india', 'indian', 'into', 'growth', 'per', 'cent', 'january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')}
HOME = ('BusinessLine', 'The Economic Times', 'Mint', 'Business Standard', 'The Hindu', 'CNBC-TV18', 'Financial Express', 'NDTV Profit')
INDUSTRY = ('BusinessLine Companies', 'ET Industry', 'ET Energy', 'Mint Industry', 'Business Standard Industry', 'ET Energy News', 'ET Energy Coal', 'ET Energy Power', 'ET Energy Oil', 'ET Infra', 'ET Manufacturing', 'Google Core')      # read for the core sectors only
SHUT = json.load(open(HERE + '/cache/nse_holidays.json')); back = NOW.date() - D(1)
while back.weekday() > 4 or back.isoformat() in SHUT: back -= D(1)
SINCE = dt.datetime.combine(back, dt.time(9), NOW.tzinfo)      # from the last working day's morning report; what that day's page went on to show is left out below
HOUSES = re.compile(r"\b(morgan stanley|jp\s?morgan|goldman(?: sachs)?|IMF|international monetary fund|world bank|OECD|nomura|barclays|HSBC|UBS|citi(?:group)?|deutsche bank|bofa|bank of america|pimco|blackrock|moody(?:'|’)?s|fitch|S&P Global|crisil|icra)\b", re.I)
SECTORS = [('Core sectors', r'core (?:sector|industries|infrastructure)'), ('Steel', r'steel(?:makers?)?|JSW steel|SAIL'), ('Cement', r'cement|ultratech'), ('Coal', r'coal|coking coal'), ('Electricity', r'electricity|power (?:demand|generation|output|consumption|capacity|plants?|sector|supply|tariffs?|producers?|projects?|ministry)|thermal power|discoms?|NTPC|renewable energy|peak demand'),
 ('Refinery products', r'(?:oil )?refiner(?:y|ies|s)|LPG|refining|petroleum products?|petrol|diesel|fuel (?:demand|consumption|sales|exports?)|OMCs?'), ('Natural gas', r'natural gas|LNG|city gas|gas (?:output|production|prices?|supply|supplies|demand|imports?)'), ('Fertilisers', r'fertili[sz]ers?|urea|DAP'), ('Crude oil', r'crude (?:oil )?(?:output|production|imports?)|domestic crude|ONGC|oil (?:output|production|exploration|imports?)')]
items, sector_items, LOG = [], [], {}
TRUSTS = ('Google REIT', 'Google REIT results', 'Google InvIT', 'Google InvIT private', 'ET Realty', 'ET Realty Commercial', 'CNBC-TV18 Property', 'CNBC-TV18 Business')
for i in C['items']:
    if i['source'] in TRUSTS: continue      # read for the REITs and InvITs section only
    src = site(i)
    if i['source'].startswith('Google') and src in ('BusinessLine', 'The Economic Times', 'Mint', 'Business Standard', 'The Hindu', 'CNBC-TV18'): continue      # read from their own feeds, whose dates are right; the search gives some old stories a new date
    if not src or src == 'RBI' or not i['title']: continue      # RBI's own releases are figures, already on the page
    when = dt.datetime.fromisoformat(i['published'])
    m = re.search(r'/(20\d\d)/(\d\d)/(\d\d)/', i['link'])      # some feeds give the time of the last update; the link has the day of publication
    if m and dt.date(*map(int, m.groups())) not in (when.date(), when.astimezone(dt.timezone(-D(hours=5))).date() if src == 'CNBC' else None): when = dt.datetime(*map(int, m.groups()), 12, tzinfo=when.tzinfo)
    if i['source'] in INDUSTRY or src in HOME: sector_items.append((i, src, when))
    if when < (min(SINCE, NOW - D(days=3)) if HOUSES.search(i['title']) else SINCE) or i['source'] in INDUSTRY and (not i['source'].startswith(('ET Energy ', 'ET Infra', 'ET Manu')) or any(re.search(rf'\b(?:{p})\b', i['title'], re.I) for _, p in SECTORS)) or SKIP.search(i['title']): continue      # since the last working day's morning report
    if when.tzinfo and when <= NOW + D(minutes=10): items.append((i, src, when))
# ---- domestic and international news for bond investors
EQUITY = re.compile(r"\b(nifty|sensex|(?<!oil )(?<!crude )(?<!coal )(?<!food )(?<!grain )(?<!wheat )stocks?|shares|share (?:price|sale)s?|equit(?:y|ies)|d-street|dalal|wall street|nasdaq|dow|S&P 500|stoxx|nikkei|kospi|hang seng|ftse|dax|m-?cap|market cap\w*|IPOs?|bulls?|bears?|chipmakers?|mutual funds?|SIPs?|AUM|earnings|quarterly results|indian markets?|favou?rites?|top picks?|\d+ sectors|markets? (?:likely|set|seen|may|to|open|close|today)|portfolio (?:returns?|picks?)|stake|acqui\w+|merger|CEO|startups?)\b", re.I)
TRIVIA = re.compile(r"\b(your|you|how to|here(?:'|’)?s|things to|in (?:\w+ )?charts|what (?:is|are|to)|why|who is|ITR|income tax (?:return|refund|notice)|pay commission|dearness|DA hike|EPFO?|PAN|aadhaar|credit cards?|home loans?|FD rates?|fixed deposits?|gold (?:rate|price)s? (?:today|in)|salary|pension(?:ers)?|bank holidays?|holiday list|lottery|recap|quiz|podcast|op-ed|opinion|column|editorial|letters?|horoscope|movie|cricket|celebrit\w+|alcohol|liquor|sugar|LTCG|capital gains|customers should|AI tool|mule accounts|the year in|year in|wrapped|look(?:ing)? back|biggest .* of 2026|technical analysis|price outlook|bulls|elliott|support level|resistance|EUR/USD|GBP/USD|USD/\w{3}|AUD/USD|XAU\w*)\b|\?|\|", re.I)
# (weight, subject, words): the weight is how much a bond investor needs to know it; one story to a subject.
HOME_SUBJECTS = [
 (12, 'iip', r'IIP|industrial (?:output|production|growth)|factory output'), (12, 'cpi', r'CPI|retail inflation|consumer (?:price )?inflation'), (11, 'wpi', r'WPI|wholesale (?:price )?inflation'),
 (12, 'gdp', r'GDP|GVA|economic growth'), (12, 'services', r'services (?:sector|output|production)'), (11, 'hedging', r'hedging costs?|overseas borrowing'), (12, 'policy', r'MPC|repo rate|RBI (?:policy|raises?|hikes?|cuts?|holds?|keeps?)|rate (?:hikes?|cuts?|increase)|monetary policy|interest rates?'),
 (11, 'fiscal', r'fiscal (?:deficit|consolidation|slippage|gap)|(?:government|govt|market|state|gross|net) borrowings?|(?:union )?budget|debt-to-GDP|supplementary demands?'), (11, 'external', r'current account|trade (?:deficit|gap|surplus)|balance of payments|merchandise exports?'),
 (10, 'core', r'core (?:sector|industries|infrastructure)'), (10, 'pmi', r'PMI'), (9, 'gst', r'GST (?:collections?|revenues?|mop-up)|tax (?:collections?|revenues?|mop-up)'), (10, 'rating', r'sovereign (?:rating|bond)|(?:moody|fitch|S&P)\b.*\b(?:rating|outlook|growth|india)'),
 (9, 'rupee', r'rupee'), (8, 'reserves', r'forex reserves|foreign exchange reserves|forex kitty'), (8, 'liquidity', r'liquidity|OMO|CRR|cash crunch'), (10, 'banks', r'(?:gross |net )?NPAs?|bad[- ]loans?(?: ratio)?|asset quality|financial stability|capital adequacy'), (8, 'flows', r'FPIs?|FIIs?|foreign (?:investors?|inflows?|outflows?|investment)|FDI|capital (?:flows?|inflows?|outflows?)'),
 (8, 'prices', r'inflation|food prices|fuel prices|petrol|diesel|LPG|monsoon|MSP|el ni[nñ]o'), (8, 'oil', r'crude|oil|hormuz|energy (?:security|imports?|supplies)|LNG'), (8, 'trade', r'tariffs?|trade (?:deal|pact|agreement|talks)|FTA|anti-dumping'), (6, 'goods', r'exports?|imports?'),
 (7, 'geopolitics', r'pakistan|sanctions?|border|ceasefire|strikes?|geopolitic\w*|west asia|middle east|foreign ministry|jaishankar'), (7, 'rbi', r'RBI|reserve bank'), (6, 'activity', r'economy|economic|industrial activity|capex|private investment|consumption|unemployment|jobless|jobs data|credit growth|power demand|manufacturing'), (5, 'fin', r'finance ministry|finmin|sitharaman|niti aayog|disinvestment|public debt|states?(?:’|\')? (?:debt|finances?)')]
DATA = ('services', 'iip', 'cpi', 'wpi', 'gdp', 'core', 'pmi')      # one story is enough for a data release
WORLD_SUBJECTS = [
 (12, 'bank', r'fed|federal reserve|fomc|ecb|european central bank|bank of england|boe|bank of japan|boj|pboc|people(?:\'|’)s bank|rba|reserve bank of australia|bank of canada|boc|bundesbank|copom|central bank|rate (?:hikes?|cuts?|decision|path|rise)|interest rates?|monetary policy|warsh|lagarde|bailey|ueda|bullock|macklem'),
 (12, 'prices', r'inflation|CPI|PPI|PCE|consumer prices|producer prices|deflation'), (11, 'growth', r'GDP|recession|economic growth|trade (?:deficit|surplus|gap)|current account|economy (?:grows?|grew|shrinks?|shrank|contracts?|expands?|slows?|stalls?)|stagflation'), (11, 'jobs', r'payrolls?|jobless|unemployment|jobs (?:report|data|growth|market)|labou?r market|wage growth|wages'),
 (12, 'bonds', r'treasur(?:y|ies)|bond (?:yields?|market|sale|sell-?off)|bonds?|yields?|gilts?|bunds?|JGBs?|borrowing costs?|debt (?:ceiling|sale|auction|crisis|burden)|credit rating|downgrade'), (9, 'fiscal', r'budget|deficit|fiscal|shutdown|stimulus|tax (?:cuts?|rises?|bill)|loan interest subsid\w+|spending (?:bill|plan|cuts?)|national debt'),
 (10, 'activity', r'PMI|retail sales|industrial (?:output|production|profits?)|factory (?:activity|output|orders)|manufacturing|consumer confidence|business confidence|ifo|zew|housing (?:starts|market)|home (?:sales|prices)|house prices|durable goods'),
 (10, 'conflict', r'hormuz|ceasefire|blockade|sanctions?|invasion|(?:peace|nuclear) (?:deal|talks)|(?:air|military|precision|drone|missile)\s?-?strikes?|strikes? (?:on|against)|direct threat|declares? war|red sea|cuba strikes?|attacks? on cuba|taiwan'), (6, 'conflict', r'attacks?|war|missiles?|nuclear|troops|escalat\w+|struck'),
 (9, 'oil', r'opec\+?|crude|oil|brent|wti|natural gas|LNG|energy (?:prices?|crisis|supply)'),
 (9, 'trade', r'tariffs?|trade (?:war|deal|talks|surplus|deficit|pact|data)|exports?|imports?|export (?:controls?|curbs?)|rare earths?'), (7, 'fx', r'dollar|euro|yen|yuan|renminbi|sterling|pound|aussie|loonie|real\b.*\bcurrency|intervention'), (5, 'economy', r'economy|economic|economists?')]
# The economies in the yields and central bank tables. Short names are read in capitals only, so that "us" is not the United States.
PLACES = [('United Kingdom', r'\b(?:UK|U\.K\.|BoE|(?i:britain|british|bank of england|starmer|gilts?|sterling|england))\b'), ('Euro area', r'\b(?:EU|ECB|(?i:euro ?zone|euro area|european?|europe|germany|german|bundesbank|bunds?|france|french|italy|italian|spain|spanish|lagarde|berlin|euro))\b'),
 ('Japan', r'\b(?:BoJ|BOJ|JGBs?|(?i:japan|japanese|bank of japan|ueda|tokyo|yen))\b'), ('China', r'\b(?:PBoC|PBOC|(?i:china|chinese|beijing|yuan|renminbi|xi jinping))\b'), ('Australia', r'\b(?:RBA|(?i:australian?|reserve bank of australia|aussie))\b'),
 ('Canada', r'\b(?:BoC|(?i:canada|canadian|bank of canada|carney|loonie))\b'), ('Brazil', r'\b(?i:brazil|brazilian|copom|lula|petrobras)\b'), ('United States', r'(?<![\w.])(?:US|U\.S\.|USA|Fed|FOMC|(?i:united states|america|american|federal reserve|treasury|treasuries|trump|white house|warsh|washington|dollar))(?!\w)')]
WORLD_EVENT = re.compile(r'\b(hormuz|opec|brent|crude|oil|iran|israel|russia|ukraine|gaza|red sea|saudi|houthis?|nato|taiwan|cuba|venezuela|middle east|west asia|G7|G20|IMF|world bank)\b', re.I)
COLOUR = re.compile(r"\b(unlawful|legal|parliament approves|barbaric|weapons tech|stoves|flights?|travel\w*|insurance|airlines?|tourists?|protest\w*|rall(?:y|ies) (?:in|against)|thousands|long-held|friend|cry|darkest|deaths?|toll|killed|health ministry|reveals?|recounts?|timeline|video|photos?|family|families|voters?|poll|legacy|profile|kim jong|north korean?|condemns?|vows?|democrats?|republicans?|GOP|bipartisan|brutal|dig at|former president|secret report)\b|^.{0,60}!", re.I)      # colour around an event, not the event
# Share market pages, opinion pieces and slideshows, told by the address of the story.
SECTION = re.compile(r'/(?:stocks?|stock-markets?|share-market|ipos?|mutual-funds?|mf|commentary|opinions?|columns?|editorials?|blogs?|slideshow|web-stories|lifestyle|sports?)(?:/|-)', re.I)
def subjects(t, table): return sorted(((w, k) for w, k, p in table if re.search(rf'\b(?:{p})(?!\w)', t, re.I)), reverse=True)
def places(t): return [n for _, n in sorted((m.start(), n) for n, m in ((n, re.search(p, t)) for n, p in PLACES) if m)]      # the one named first leads
def world(t): return bool(places(t) or WORLD_EVENT.search(t))
# ---- one story to a theme on the whole page, and none that an earlier day's outlook has shown
THEMES = {'gulf': r'hormuz|iran\w*|houthis?|saudi|red sea|tankers?|gulf|yemen|west asia|middle east|mideast', 'cuba': r'cuban?|havana', 'russia': r'russian?|ukrain\w+|kremlin|putin|moscow|kyiv', 'israel': r'israeli?|gaza|lebanon|hamas|hezbollah', 'taiwan': r'taiwan\w*', 'venezuela': r'venezuela\w*|maduro',
 'oil': r'crude|oil|brent|wti|opec\+?', 'us rates': r'treasur(?:y|ies)|u\.?s\.? (?:10-year|yields?|bonds?|debt)|10-year yield|note auction', 'fed': r'fed|federal reserve|fomc|warsh|powell', 'us budget': r'shutdown|debt ceiling|national debt|spending bill|tax bill|u\.?s\.? (?:budget|deficit)', 'us trade': r'u\.?s\.? (?:goods )?trade|goods trade deficit', 'tariffs': r'tariffs?|trade war', 'us economy': r'u\.?s\.? (?:economy|growth|gdp|inflation|cpi|jobs|payrolls|jobless|consumer|home|housing)|jobless claims|payrolls',
 'ecb': r'ecb|lagarde|euro ?zone|euro area', 'boe': r'bank of england|boe|gilts?|u\.?k\.?', 'japan': r'boj|bank of japan|yen|jgbs?|japan\w*|ueda|tokyo', 'china': r'pboc|china|chinese|beijing|yuan', 'dollar': r'dollar', 'gold': r'gold|silver',
 'rupee': r'rupee|forex reserves|foreign exchange reserves', 'liquidity': r'liquidity|omo|open market operations?|crr|cash crunch', 'india bonds': r'india(?:n)? bonds?|g-?secs?|government bonds?|govt bonds?|gilts?|primary dealers?|state (?:loans?|debt)|sdls?', 'corporate bonds': r'corporate bonds?|infrastructure bonds?|infra bonds?|ncds?|debentures?|commercial paper|bond (?:sale|issue)', 'banks': r'npas?|bad[- ]loans?|asset quality|financial stability|stressed assets?|insolvency|ibc|recovery rate', 'cyber': r'cyber\w*|digital banking|frauds?',
 'india growth': r'(?:gdp|growth|economy|economists|slowdown|fy ?2[78]|capex|private investment|industrial (?:growth|output|production|activity)|iip)', 'exports': r'exports?|ftas?|trade (?:deals?|pacts?|agreements?|deficit)|imports?', 'inflation': r'inflation|cpi|wpi|food prices', 'services': r'services sector', 'fiscal': r'fiscal|budget|(?:government|govt|market|gross|net|state) borrowings?|deficit|disinvestment|sasci|supplementary demands?', 'taxes': r'gst|tax (?:collections?|revenues?|mop-up)', 'fuel': r'lpg|petrol|diesel|fuel|under-recover\w+|omcs?|refiners?', 'flows': r'fpis?|fiis?|foreign (?:investors?|inflows?|outflows?|money)|fdi', 'rbi policy': r'repo rate|mpc|monetary policy|rate (?:hikes?|cuts?)|malhotra', 'crop': r'monsoon|sowing|crop|msp|el ni[nñ]o'}
def themes(t, home=False):
    k = {k for k, p in THEMES.items() if re.search(rf'(?<!\w)(?:{p})(?!\w)', t, re.I)}
    if re.search(r'trade deficit', t, re.I): k.discard('fiscal')
    if lead(t) == 'us rates': k = {'us rates'}      # what moved Treasuries is told beside the event itself
    if 'taiwan' in k: k.discard('china')
    if not home and HOUSES.search(t): k = {'view ' + x for x in k}
    return k if not home else {x if x in ('russia', 'israel', 'cuba', 'tariffs') else 'home ' + x for x in k}      # India's oil bill and the oil price are two stories
def lead(t):      # the theme named first
    m = [(x.start(), k) for k, x in ((k, re.search(rf'(?<!\w)(?:{p})(?!\w)', t, re.I)) for k, p in THEMES.items()) if x]; return min(m)[1] if m else ''
STEM = lambda w: re.sub(r'(?:ing|ed|es|s)$', '', w) if len(w) > 4 else w
def stems(t): return {STEM(w) for w in words(re.sub(r"[’']s\b", '', t))} - {'2026', '2027', 'goldman', 'sachs', 'morgan', 'stanley', 'jpmorgan', 'say', 'report', 'year', 'high', 'new', 'over', 'amid', 'despite', 'more', 'than', 'may', 'will', 'its', 'has', 'are'}
def alike(a, b, cut=.45): n = len(a & b); return n >= 2 and n >= cut * min(len(a), len(b))
SHOWN = HERE + '/cache/shown.json'; shown = json.load(open(SHOWN)) if os.path.exists(SHOWN) else {}
TODAY = NOW.date().isoformat(); PAST = [(r['link'], stems(r['headline'])) for d, rows in shown.items() if d < TODAY for r in rows]
used, taken, leads, kinds = [], set(), set(), set()
def old(i): return any(i['link'] == l or alike(stems(i['title']), w, .5) for l, w in PAST)
def size(t):      # how many publishers carry the story: the best sign that it matters
    w = stems(t); return len({src for x, src, _ in items if alike(w, stems(x['title']))})
VIEW = re.compile(r'\b(yields?|rates?|fed|inflation|GDP|growth|recession|bonds?|treasur(?:y|ies)|deficit|debt|dollar|rupee|econom(?:y|ic|ies)|central banks?|oil|crude|fiscal|borrowing)\b', re.I)
DULL = re.compile(r"\b(early trade|paise|settles?|opens? (?:flat|higher|lower)|closing bell|markets wrap|stocks? wrap|in six charts|2026 (?:saw|was)|year[- ]end(?:er)?|new year|holiday|orange bonds?|gender|basmati|rice|cotton|shipyards?|car carrier|microwav\w+|options? (?:see|traders?)|payment frauds?|cyber\w*|branch closures?|gold|transition year|easy short|market news and analysis|EV chargers?|jokes?|begs?|mulls? naming|cricketer|film|museum|ex-\w+ held|voluntarily|electoral|chess|airlines?|spicejet|hasina\w*|prediction markets|crypto\w*|sugar|silver|must|STT|tax offsets|taxonomy|working paper|database|conference|blogs of|hires?|appoints?|names? new|lawsuit|sues?|settlement|bonus(?:es)?|layoffs?|headcount|price target|upgrades? .* to buy|raises \$|hedge funds?|credit card|deposit rates?)\b", re.I)
WEEKLY = re.compile(r'\b(weekly (?:fall|rise|gain|loss|drop|decline)|(?:worst|best) week|for the week|week ahead)\b', re.I)      # last week's news by Tuesday
def judge(i, src, when, table, home):
    """(points, subject) for one story, or None when it is not for this reader"""
    t = i['title']; view = HOUSES.search(t) and VIEW.search(t); found = subjects(t, table)
    if len(t) < 25 or not found and not view or SECTION.search(i['link']) or EQUITY.search(t) or TRIVIA.search(re.sub(r'(?i)\bwhy ', '', t) if view else t) or DULL.search(t) or old(i) or WEEKLY.search(t) and when.weekday() in (1, 2, 3): return None
    if not home and COLOUR.search(t): return None
    k = 'view' if view else found[0][1]; w = 12.5 if view else found[0][0]
    if k in DATA and re.search(r'\d%|\d per ?cent', t): w += 1.5
    return w + min(2, max(0, len(found) - 1)) + 1.5 * min(3, size(t) - 1) + (1 if src in ('Reuters', 'Bloomberg', 'CNBC', 'BusinessLine', 'The Economic Times') else 0) - (NOW - when).total_seconds() / 3600 / 8, k
def house(t): m = HOUSES.search(t); return m and re.sub(r'\W|sachs', '', m[1].lower())
def choose(kind, pool, most, least, place=lambda x: '', caps=lambda p: 9, note=''):
    """The best stories, each on themes that nothing above it on the page has used. `least` is the fewest points a story needs: a short list is better than filler."""
    LOG[kind] = pool = sorted(pool, key=lambda x: -x[0]); got = []; home_ = kind in ('debt', 'domestic')
    for x in pool:
        s, when, k, t, src, link, th = x; w = stems(t); here = place(x)
        if len(got) >= most or s < least: break
        if (th & taken if kind == 'international' else th and (th <= taken or lead(t) in leads)) or any(alike(w, u) for u in used) or sum(g[1] == here for g in got) >= caps(here) or sum(g[0][4] == src for g in got) >= (4 if kind == 'international' else 3) or home_ and k in kinds or k == 'view' and house(t) in {house(g[0][3]) for g in got} or k == 'view' and sum(g[0][2] == 'view' for g in got) >= 3: continue
        used.append(w); taken.update(th); leads.add(lead(t)); kinds.add(k) if home_ else None; got.append((x, here))
    for (s, when, k, t, src, link, th), here in got: add(kind, t, f"{here + '. ' if here else ''}{when:%-d %B}.", src, link)
DEBT = re.compile(r"\b(bonds?|g-?secs?|gilts?|yields?|t-?bills?|treasury bills?|SDLs?|state (?:loans?|borrowings?)|OMOs?|open market operations?|liquidity|repo|CRR|commercial paper|certificates? of deposit|debentures?|NCDs?|primary dealers?|corporate debt|masala|borrowing calendar|overseas borrowings?|hedging costs?|\w+-backed securities|sovereign (?:debt|rating))\b", re.I)
def debt(most=4):
    pool = []
    for i, src, when in items:
        t = i['title']
        if not DEBT.search(t) or not (INDIA.search(t) or src in HOME and not world(t)): continue
        j = judge(i, src, when, HOME_SUBJECTS + [(9, 'debt', DEBT.pattern[3:-3])], True)
        if j: pool.append((j[0], when, j[1], t, src, i['link'], themes(t, True)))
    choose('debt', pool, most, 6)
def domestic(most=6):
    pool = []
    for i, src, when in items:
        t = i['title']
        if not (INDIA.search(t) or src in HOME and not world(t)): continue
        j = judge(i, src, when, HOME_SUBJECTS, True)
        if j: pool.append((j[0], when, j[1], t, src, i['link'], themes(t, True)))
    fresh = [(k, t, src, link, when) for k, t, src, link, when in releases() if not any(x[2] == k for x in pool) and not old(dict(title=t, link='-'))]      # a data release that no publisher's headline covers is told from the page's own figures
    pool += [(30, when, k, t, src, link, themes(t, True)) for k, t, src, link, when in fresh]
    choose('domestic', pool, most, 5.5)
def where(x):
    p = places(x[3]); return 'Macro view' if x[2] == 'view' else 'Geopolitics' if x[2] == 'conflict' else 'Global' if x[2] == 'oil' or not p else p[0]
def international(most=8):
    pool = []
    for i, src, when in items:
        t = i['title']; view = HOUSES.search(t) and VIEW.search(t)
        if INDIA.search(t) or src in HOME and re.search(r'\b(crore|lakh)\b|₹|\bRs\b', t, re.I) or not view and not places(t) and (not WORLD_EVENT.search(t) or src in HOME and re.search(r'\b(govt|ministry|petrol|diesel|kerala|sowing|outlook:|states?|crore)\b', t, re.I)): continue
        if view and src in HOME and not world(t) and not re.search(r'\b(global|world)\b', t, re.I): continue      # an Indian agency's view of India
        j = judge(i, src, when, WORLD_SUBJECTS, False)
        if j: pool.append((j[0] - 3 * (src in HOME) - 3 * bool(re.search(r'\bsays?$', t, re.I)) - (3 if re.match(r'(?:dollar|euro|yen|sterling|pound|aussie)\b', t, re.I) else 0), when, 'oil' if re.match(r'(?:.{0,24}\b)?(?:oil|crude|brent|wti)\b', t, re.I) else j[1], t, src, i['link'], themes(t)))
    choose('international', pool, most, 5.5, where, lambda p: 3 if p in ('United States', 'Macro view', 'Geopolitics') else 2)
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
# ---- the eight core industries: stories no outlook has shown, from the last two days if the last close is too recent to give enough
ANGLES = [('growth', r'growth|grows?|grew|output|production|demand|consumption|capacity|expan\w+|record|generation|sales|rises?|rose|falls?|fell|slows?|contracts?|loading'), ('revenue', r'revenues?|profits?|margins?|EBITDA|realisations?|turnover|earnings|dues'), ('economy', r'economy|GDP|imports?|exports?|duty|duties|safeguard|tariffs?|policy|jobs|capex|invest\w*|infrastructure|crore|billion|subsid(?:y|ies)|supply|supplies|stocks|shortages?|projects?'), ('cost', r'costs?|prices?|pric(?:ey|ier|ing)|fuel costs?|input|hikes?')]
def unfit(t): return bool(TRIVIA.search(t) or re.search(r'\b(shares|stocks? (?:to|in|of|falls?|rises?|jumps?|slips?|gains?|surges?|tanks?)|share price|target|brokerages?|multibagger|IPO|nifty|sensex|buy|sell|dividend|bonus|stake|CEO|arrest\w*|blast|deaths?|dead|killed|dies|rescue\w*|bodies|trapped|sugar|edible oil|palm oil|accident|scam|murder|electric vehicles?)\b', t, re.I))
BIG = re.compile(r"\bindia(?:'s|’s|n)?\b|\b(?:government|govt|ministry|centre|demand|output|production|capacity|imports?|exports?|prices?|costs?|margins?|industry|sector|makers|million tonnes?|MT|GW|BU|per cent)\b|%|\d", re.I)
SMALL = re.compile(r"\b(limited|ltd|IPO|order|bags?|wins?|commissions?|substation|jaipur|bengaluru|mumbai|merger|integration|solar rooftop|EV|battery|rare earth|magnet|taxonomy|trapped|MoU|awards?|expo|summit|LoIs?)\b", re.I)      # one company's or one town's news
STATE = re.compile(r'\b(?:pradesh|rajasthan|gujarat|maharashtra|punjab|haryana|bihar|odisha|jharkhand|kerala|karnataka|tamil nadu|telangana|assam|uttarakhand|bengal|goa|delhi|paradip|port|berth)\b', re.I)      # one state or port
def core(most=4):
    pool = []
    for i, src, when in sector_items:
        t = i['title']
        if src not in HOME + ('Reuters', 'Bloomberg') or not SINCE - D(days=2) <= when <= NOW + D(minutes=10) or unfit(t) or SMALL.search(t) or DULL.search(t) or old(i) or not INDIA.search(t) and (world(t) or src not in HOME): continue
        name = next((n for n, p in SECTORS if re.search(rf'\b(?:{p})\b', t, re.I)), None); angle = [a for a, p in ANGLES if re.search(rf'\b(?:{p})\b', t, re.I)]
        if name and angle: pool.append((2 * len(angle) + min(5, len({m.lower() for m in BIG.findall(t)})) + 3 * bool(re.search(r"\bindia(?:'s|’s)\b", t, re.I) and re.search(r'output|production|demand|consumption|capacity', t, re.I)) - 5 * bool(STATE.search(t)) - (NOW - when).total_seconds() / 3600 / 12, when, name, t, src, i['link'], set()))
    choose('core', pool, most, 1.5, lambda x: x[2], lambda p: 2 if p == 'Refinery products' else 1)
# ---- REITs and InvITs, listed and private: stories of the last ten days that no outlook has shown
NAMES = [('Embassy REIT', r'embassy (?:office parks )?reit|embassy office parks'), ('Mindspace REIT', r'mindspace'), ('Brookfield India REIT', r'brookfield india|brookfield reit'), ('Nexus Select Trust', r'nexus select'), ('Knowledge Realty Trust', r'knowledge realty'), ('Bagmane REIT', r'bagmane'), ('IndiGrid', r'indigrid'), ('PowerGrid InvIT', r'power ?grid (?:infrastructure investment trust|invit)|pg ?invit'),
 ('IRB InvIT', r'irb (?:invit|infrastructure trust)'), ('National Highways Infra Trust', r'national highways infra trust|NHIT'), ('Raajmarg InvIT', r'raa?jmarg'), ('Cube Highways Trust', r'cube highways'), ('Vertis InvIT', r'vertis'), ('Capital Infra Trust', r'capital infra trust'), ('Altius InvIT', r'altius'), ('Indus Infra Trust', r'indus infra trust'), ('Energy Infrastructure Trust', r'energy infrastructure trust'), ('Interise Trust', r'interise'), ('Anantam Highways Trust', r'anantam'), ('Shrem InvIT', r'shrem'), ('Anzen InvIT', r'anzen'), ('Oriental InfraTrust', r'oriental infratrust'),
 ('NDR InvIT', r'NDR (?:InvIT|warehousing)'), ('SM REIT', r'SM REITs?|small and medium REITs?|propshare'), ('Rules', r'SEBI|CBDT|RBI'), ('InvITs', r'InvITs?|infrastructure investment trusts?'), ('REITs', r'REITs'), ('Office market', r'office (?:leasing|space|vacancy|rentals?|demand)|(?:mall|retail|warehous\w+) (?:leasing|occupancy|vacancy)')]
FACTS = [(12, r'occupanc\w+|vacanc\w+|tenan\w+|NOI|net operating income|revenues?|distribut\w+|DPU|leas(?:e|es|ed|ing)|rentals?|msf|(?:mn|million) sq ?ft|expir\w+|toll (?:revenue|collections?)'), (11, r'acquir\w+|acquisition|fund ?rais\w+|raises?|NCDs?|bonds?|debt|rating|FPO|IPO|public offer|offer for sale|draft papers|DRHP|refinanc\w+|conversion|sponsor|assets?|units?|crore')]
NOT = re.compile(r"\b(share price|stocks?|shares|buy|sell|upside|target|rated|initiates?|explained|explainer|what (?:is|are)|how|why|meaning|which|where to|mutual funds?|index fund|ETFs?|vs|conference|CEO|trading plan|analysis|taxation|tax rules|check|need to know|investors should|ASX|TSX|NYSE|NSEI|upcoming IPOs|advises|invest(?:ing)? in)\b|\?", re.I)
PRESS = {**SITES, 'moneycontrol.com': 'Moneycontrol', 'businesstoday.in': 'Business Today', 'indianexpress.com': 'Indian Express', 'timesofindia.indiatimes.com': 'The Times of India'}
def reit(most=4):
    host = lambda i: (i.get('publisher') or re.sub(r'^https?://', '', i['link']).split('/')[0]).removeprefix('www.'); every = [(i, stems(i['title']), host(i)) for i in C['items'] if i['source'] in TRUSTS]; pool, seen = [], {}
    for d, rows in shown.items():
        for r in rows:
            if d < TODAY and r['kind'] == 'reit': seen[r['body'].split('. ')[0]] = d
    for i, w, h in every:
        t = i['title']; when = dt.datetime.fromisoformat(i['published']); src = next((n for d, n in PRESS.items() if h == d or h.endswith('.' + d)), None)
        name = next((n for n, p in NAMES if re.search(rf'\b(?:{p})\b', t, re.I)), None); f = [x for x, p in FACTS if re.search(rf'\b(?:{p})\b', t, re.I)]
        if not src or src == 'Business Standard' or not name or not f or NOT.search(t) or when > NOW + D(minutes=10) or old(i): continue
        if name in ('Rules', 'REITs') and not (re.search(r'\b(?:REITs?|InvITs?)\b', t, re.I) and (INDIA.search(t) or name == 'Rules')) or name == 'Office market' and not re.search(r'\b(?:india\w*|top (?:six|seven|eight|\d) cities|bengaluru|mumbai|hyderabad|delhi|NCR|pune|chennai|GCCs?)\b', t, re.I): continue
        # The news search gives some old stories a new date, so a story known only from it needs a second publisher.
        if i['source'].startswith('Google') and src not in ('Reuters', 'Bloomberg') and len({k for _, x, k in every if alike(w, x)}) < 2: continue
        if name in seen and when.date().isoformat() <= seen[name]: continue      # a trust comes back only with news later than the day it was last shown
        pool.append((f[0] + len(f) - 1 - (4 if name == 'Office market' else 0) + (1 if not i['source'].startswith('Google') else 0) + .5 * bool(re.search(r'\d', t)) - (NOW - when).total_seconds() / 86400 * .6, when, name, t, src, i['link'], set()))
    choose('reit', pool, most, 3, lambda x: x[2], lambda p: 1)
# The outlook is the morning's. After the close, and on a day without trading, its stories stay as they are; what is published then goes into the next outlook, once.
trading = NOW.weekday() < 5 and TODAY not in SHUT; latest = max((d for d in shown if d <= TODAY and any(r.get('now') for r in shown[d])), default=None)
if latest and (not trading or latest == TODAY and NOW.time() >= dt.time(15, 30)):
    for r in shown[latest]:
        if r.get('now'): add(r['kind'], r['headline'], r['body'], r['source'], r['link'])
else:
    debt(); domestic(); international(); core(); reit()
    day_rows = {r['link']: {k: v for k, v in r.items() if k != 'now'} for r in shown.get(TODAY, [])}      # everything today's page has shown, with the present list marked
    for r in ROWS: day_rows[r['link']] = dict(r)
    here = {r['link'] for r in ROWS}; shown[TODAY] = [dict(r, now=1) if l in here else r for l, r in day_rows.items()]
json.dump({d: shown[d] for d in sorted(shown)[-20:]}, open(SHOWN, 'w'), ensure_ascii=False, indent=0)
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
    for x in best[:40]: print(f"{kind:13} {x[0]:5.1f} {x[2]:10} {'shown' if any(r['link'] == x[5] for r in ROWS) else '     '} {x[3]} | {x[4]} | {', '.join(sorted(x[6]))}")
