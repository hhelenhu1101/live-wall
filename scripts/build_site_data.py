"""Step 5: turn the raw downloads into the one file the web page reads: site/data/wall.json.
Usage: python scripts/build_site_data.py [OUT_JSON]      (reads RAW_DIR, default raw/)

Method (also shown on the page):
- Growth = last 12 months vs the 12 months before (rolling window, so it works on any day).
- "vs market" divides a topic's growth by the growth of the whole source, so a source that grew for
  everyone doesn't make every topic look hot.
- Heat = weighted geometric mean of the "vs market" ratios: trials 1, papers 1, preprints 0.5, NIH 0.5.
  Small counts are smoothed (+10 preprints, +5 NIH projects) so a jump from 1 to 3 isn't "+200%".
"""
import collections
import datetime as dt
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import RAW_DIR, load  # noqa: E402
from topics import TOPICS, WATCH  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else 'site/data/wall.json'

counts = load('counts.json')
spons = load('sponsors.json')
latest = load('latest.json')
AS_OF = dt.date.fromisoformat(counts['as_of'])
YEAR = AS_OF.year
SERIES = [f'Y{y}' for y in range(YEAR - 5, YEAR)] + ['YTD']
NIH_PREV, NIH_NOW = (str(x) for x in counts['nih_fy'])
mk, cnt = counts['market'], counts['topics']

# --- preprints: use every server that has both windows downloaded ------------------------------
SERVERS = [s for s in ('medrxiv', 'biorxiv') if all(os.path.exists(os.path.join(RAW_DIR, f'{s}_{w}.json')) for w in ('now', 'last_year'))]
NICE = {'medrxiv': 'medRxiv', 'biorxiv': 'bioRxiv'}
pre = {}
for w in ('now', 'last_year'):
    seen = {}
    for srv in SERVERS:
        for r in load(f'{srv}_{w}.json'):
            r['server'] = NICE[srv]
            seen.setdefault(r['doi'], r)   # a paper can appear once per version: keep one
    pre[w] = list(seen.values())
have_pre = bool(SERVERS)


def hits(t, w):
    rx = re.compile(t['rx'], re.I)
    return [r for r in pre.get(w, []) if rx.search((r.get('title') or '') + ' ' + (r.get('abstract') or ''))]


def ratio(a, b):
    return a / b if b else float('nan')


def pct(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round((x - 1) * 100)


mkt = {'ct': ratio(mk['ct']['R12'], mk['ct']['P12']), 'pm': ratio(mk['pm']['R12'], mk['pm']['P12']),
       'nih': ratio(mk['nih'][NIH_NOW], mk['nih'][NIH_PREV]),
       'pre': ratio(len(pre['now']), len(pre['last_year'])) if have_pre else None}

CLASS = {'INDUSTRY': 'Company', 'OTHER': 'University / hospital / institute', 'OTHER_GOV': 'Government', 'NIH': 'Government',
         'FED': 'Government', 'NETWORK': 'Research network', 'INDIV': 'Individual', 'AMBIG': 'Unclear', 'UNKNOWN': 'Unclear'}
CLASS_ZH = {'Company': '企业', 'University / hospital / institute': '高校/医院/研究所', 'Government': '政府机构',
            'Research network': '研究网络', 'Individual': '个人', 'Unclear': '不明'}


def phase(p):
    return (p or '').replace('EARLY_PHASE1', 'Early Ph1').replace('PHASE', 'Ph').replace(',', '/').replace('NA', '')


# --- Frontier Radar: one row per topic ----------------------------------------------------------
radar, producers = [], {}
for t in TOPICS:
    k, r = t['key'], cnt[t['key']]
    ctY = ratio(r['ct']['R12'], r['ct']['P12'])
    pmY = ratio(r['pm']['R12'], r['pm']['P12'])
    nihY = ratio(r['nih'][NIH_NOW] + 5, r['nih'][NIH_PREV] + 5)
    parts = [(math.log(ctY / mkt['ct']), 1), (math.log(pmY / mkt['pm']), 1), (math.log(nihY / mkt['nih']), .5)]
    row = dict(key=k, en=t['en'], zh=t['zh'], watch=k in WATCH,
               trials=r['ct']['R12'], trials_yoy=pct(ctY), trials_vs=pct(ctY / mkt['ct']),
               papers=r['pm']['R12'], papers_yoy=pct(pmY), papers_vs=pct(pmY / mkt['pm']),
               nih=r['nih'][NIH_NOW], nih_vs=pct(nihY / mkt['nih']),
               trials_series=[r['ct'][w] for w in SERIES], papers_series=[r['pm'][w] for w in SERIES])
    if have_pre:
        a, b = hits(t, 'now'), hits(t, 'last_year')
        prR = ((len(a) + 10) / (len(b) + 10)) / mkt['pre']
        parts.append((math.log(prR), .5))
        row.update(preprints=len(a), preprints_last=len(b), preprints_vs=pct(prR))
    row['heat'] = pct(math.exp(sum(v * w for v, w in parts) / sum(w for _, w in parts)))
    sp = spons[k]
    row['industry_share'] = round(100 * sum(1 for _, c in sp if c == 'INDUSTRY') / len(sp)) if sp else None
    top = collections.Counter((n, c) for n, c in sp).most_common(6)
    producers[k] = {'trials': [dict(org=n, type=CLASS.get(c, c), type_zh=CLASS_ZH.get(CLASS.get(c, c), ''), n=v) for (n, c), v in top]}
    if have_pre:
        inst = collections.Counter((x.get('author_corresponding_institution') or '').strip() for x in hits(t, 'now'))
        inst.pop('', None)
        producers[k]['preprints'] = [dict(org=n, n=v) for n, v in inst.most_common(6)]
    radar.append(row)
radar.sort(key=lambda x: -x['heat'])
for i, x in enumerate(radar):
    x['rank'] = i + 1

# --- Watchlist: newest trials and preprints of our Watch topics --------------------------------
watch = {}
for k in WATCH:
    t = next(x for x in TOPICS if x['key'] == k)
    rows = sorted(latest['watch'].get(k, []), key=lambda x: x['posted'] or '', reverse=True)
    w = {'key': k, 'new_trials_30d': len(rows),
         'latest_trials': [dict(date=x['posted'], org=x['sponsor'], type=CLASS.get(x['cls'], x['cls']), title=x['title'],
                                phase=phase(x['phase']), country=x['country'], url=f"https://clinicaltrials.gov/study/{x['nct']}") for x in rows[:8]]}
    if have_pre:
        ps = sorted(hits(t, 'now'), key=lambda x: x.get('date') or '', reverse=True)[:8]
        w['latest_preprints'] = [dict(date=x.get('date'), org=(x.get('author_corresponding_institution') or '').strip(), title=x.get('title'),
                                      server=x['server'], url=f"https://doi.org/{x['doi']}") for x in ps]
    watch[k] = w

# --- Ticker: newest trials of the big companies, subsidiaries mapped to parents ------------------
PARENT = [(r'lilly', 'Eli Lilly'), (r'novo nordisk', 'Novo Nordisk'), (r'janssen|johnson & johnson|biosense webster', 'Johnson & Johnson'),
          (r'merck sharp|msd', 'Merck & Co.'), (r'pfizer', 'Pfizer'), (r'abbvie|allergan', 'AbbVie'), (r'bristol|juno|celgene', 'Bristol Myers Squibb'),
          (r'amgen', 'Amgen'), (r'gilead|kite', 'Gilead'), (r'regeneron', 'Regeneron'), (r'vertex', 'Vertex'), (r'abbott', 'Abbott'),
          (r'medtronic', 'Medtronic'), (r'stryker', 'Stryker'), (r'boston scientific', 'Boston Scientific'), (r'intuitive', 'Intuitive Surgical'),
          (r'novartis', 'Novartis'), (r'sanofi|genzyme', 'Sanofi'), (r'astrazeneca|alexion', 'AstraZeneca'), (r'glaxo|gsk', 'GSK'), (r'takeda', 'Takeda')]
EXTRA = {'incretin': r'glipron|glutide|maridebart|bimagrumab'}   # new drug names the keyword search misses
feed = []
for x in latest['companies']:
    parent = next((p for rx, p in PARENT if re.search(rx, x['sponsor'] or '', re.I)), x['sponsor'])
    text = ' '.join(filter(None, [x['title'], x['conditions'], x['interventions']]))
    tags = [t['en'].split(' (')[0].split(' /')[0] for t in TOPICS
            if t['key'] != 'ai' and (re.search(t['rx'], text, re.I) or (t['key'] in EXTRA and re.search(EXTRA[t['key']], text, re.I)))]
    feed.append(dict(date=x['posted'], company=parent, raw=x['sponsor'] if parent.lower() not in (x['sponsor'] or '').lower() else None,
                     title=x['title'], phase=phase(x['phase']), tag=', '.join(tags), url=f"https://clinicaltrials.gov/study/{x['nct']}"))
feed.sort(key=lambda r: r['date'] or '', reverse=True)

# --- labels, so the page never hard-codes a date ---------------------------------------------------
def en_date(d):
    return d.strftime('%b %-d, %Y')


def zh_date(d):
    return f'{d.year}年{d.month}月{d.day}日'


R12_EN, R12_ZH = '12 months to ' + en_date(AS_OF) + ' vs the 12 months before', '近12个月 vs 再往前12个月'
market = [dict(en='New trials registered', zh='ClinicalTrials.gov 新登记试验', src='ClinicalTrials.gov', now=mk['ct']['R12'], prev=mk['ct']['P12'], chg=pct(mkt['ct']), window='Last 12 months vs prior 12'),
          dict(en='New papers indexed', zh='PubMed 新收录论文', src='PubMed', now=mk['pm']['R12'], prev=mk['pm']['P12'], chg=pct(mkt['pm']), window='Last 12 months vs prior 12'),
          dict(en='NIH-funded projects', zh='NIH 资助项目', src='NIH RePORTER', now=mk['nih'][NIH_NOW], prev=mk['nih'][NIH_PREV], chg=pct(mkt['nih']), window=f'FY{NIH_NOW} vs FY{NIH_PREV}')]
if have_pre:
    market.append(dict(en='New preprints (' + ' + '.join(NICE[s] for s in SERVERS) + ')', zh='预印本', src=' / '.join(NICE[s] for s in SERVERS),
                       now=len(pre['now']), prev=len(pre['last_year']), chg=pct(mkt['pre']), window='Last 30 days vs a year earlier'))
labels = dict(as_of_en=en_date(AS_OF), as_of_zh=zh_date(AS_OF),
              series_years=[str(y) for y in range(YEAR - 5, YEAR)] + [f'{YEAR}*'],
              series_note_en=f'{YEAR}* = Jan 1 – {en_date(AS_OF)}', series_note_zh=f'{YEAR}* = 1月1日至{AS_OF.month}月{AS_OF.day}日',
              growth_en=R12_EN, growth_zh=R12_ZH)
out = dict(generated_at=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), as_of=AS_OF.isoformat(), labels=labels,
           watch=WATCH, market=market, radar=radar, producers=producers, watchlist=watch, feed=feed,
           has_preprints=have_pre, preprint_servers=[NICE[s] for s in SERVERS])
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
with open(OUT, 'w') as f:
    json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
print('ok', OUT, os.path.getsize(OUT), 'bytes; as of', AS_OF, '; preprints from', SERVERS or 'none')
for x in radar[:8]:
    print(f"{x['rank']:>2} {x['key']:<12} heat {x['heat']:>+4}%  trials {x['trials']}")
