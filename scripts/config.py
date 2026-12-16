"""Shared settings for every script.

Everything hangs on ONE date, AS_OF (default: yesterday in UTC), so the same code works on any day.
Raw downloads go to RAW_DIR (default: raw/). They are never committed to GitHub; see .gitignore.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

RAW_DIR = os.environ.get('RAW_DIR', 'raw')
os.makedirs(RAW_DIR, exist_ok=True)

# --- the one date everything hangs on -------------------------------------------------------
_today = dt.datetime.now(dt.timezone.utc).date()
AS_OF = dt.date.fromisoformat(os.environ['AS_OF']) if os.environ.get('AS_OF') else _today - dt.timedelta(days=1)


def years_back(d, n):
    """Same calendar day n years earlier (Feb 29 becomes Feb 28)."""
    try:
        return d.replace(year=d.year - n)
    except ValueError:
        return d.replace(year=d.year - n, day=28)


def days_back(d, n):
    return d - dt.timedelta(days=n)


iso = dt.date.isoformat

# --- time windows (start, end), both days included ------------------------------------------
# Y2021..Y2025: full calendar years for the trend line. YTD: this year so far.
# R12: the last 12 months. P12: the 12 months before that. Growth ("YoY") = R12 / P12.
# A rolling 12-month window works on every day of the year; "this year vs last year" is too noisy in January.
WINDOWS = {f'Y{y}': (f'{y}-01-01', f'{y}-12-31') for y in range(AS_OF.year - 5, AS_OF.year)}
WINDOWS['YTD'] = (f'{AS_OF.year}-01-01', iso(AS_OF))
WINDOWS['R12'] = (iso(days_back(AS_OF, 364)), iso(AS_OF))
WINDOWS['P12'] = (iso(days_back(AS_OF, 729)), iso(days_back(AS_OF, 365)))

# NIH fiscal years run Oct 1 - Sep 30. Use the latest finished one, and compare with two years earlier,
# because FY2025 was an unusual year for NIH funding.
NIH_FY = AS_OF.year if AS_OF.month >= 10 else AS_OF.year - 1
NIH_PREV_FY = NIH_FY - 2

# Preprints: the last 30 days vs the same 30 days one year earlier (each month is a few thousand papers).
_ly = years_back(AS_OF, 1)
PRE_WINDOWS = {'now': (iso(days_back(AS_OF, 29)), iso(AS_OF)), 'last_year': (iso(days_back(_ly, 29)), iso(_ly))}

# "Newest" lists (ticker, watchlist): trials first posted in the last 30 days.
LATEST_FROM = iso(days_back(AS_OF, 30))

# --- polite downloading ---------------------------------------------------------------------
# No API keys. The User-Agent names the project, not a person.
UA = 'live-wall-open-data-bot/1.0 (public research dashboard; open data only)'
# Minimum seconds between two calls to the same host (PubMed allows 3/s without a key, NIH RePORTER 1/s).
MIN_GAP = {'clinicaltrials.gov': 1.0, 'eutils.ncbi.nlm.nih.gov': 0.4, 'api.reporter.nih.gov': 1.1, 'api.biorxiv.org': 0.3}
_last_call = {}


def get(url, params=None, body=None, tries=5):
    """GET (or POST when body is given) a JSON API. Retries, then fails loudly so bad data is never published."""
    if params:
        url += '?' + urllib.parse.urlencode(params)
    host = urllib.parse.urlparse(url).hostname
    data = json.dumps(body).encode() if body is not None else None
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    if data:
        headers['Content-Type'] = 'application/json'
    for i in range(tries):
        wait = MIN_GAP.get(host, 0.5) - (time.time() - _last_call.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=120) as r:
                return json.loads(r.read())
        except Exception as e:  # network error, HTTP 429/5xx, bad JSON ...
            print(f'  retry {i + 1}/{tries} {host}: {e}', file=sys.stderr, flush=True)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f'Gave up after {tries} tries: {url[:160]}')


def save(name, obj):
    path = os.path.join(RAW_DIR, name)
    with open(path, 'w') as f:
        json.dump(obj, f)
    print(f'saved {path}', flush=True)


def load(name):
    with open(os.path.join(RAW_DIR, name)) as f:
        return json.load(f)


def log(*a):
    print(*a, flush=True)
