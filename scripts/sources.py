"""One small function per open data source. All free, no key, no registration.

ClinicalTrials.gov v2 API   https://clinicaltrials.gov/data-api/api
PubMed E-utilities          https://www.ncbi.nlm.nih.gov/books/NBK25499/
NIH RePORTER v2 API         https://api.reporter.nih.gov/
bioRxiv / medRxiv API       https://api.biorxiv.org/
"""
from config import get

CT = 'https://clinicaltrials.gov/api/v2/studies'
PM = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi'
NIH = 'https://api.reporter.nih.gov/v2/projects/search'
RXIV = 'https://api.biorxiv.org/details'


def _posted(a, b):
    """ClinicalTrials.gov filter: first posted between a and b ('MAX' = up to today)."""
    return f'AREA[StudyFirstPostDate]RANGE[{a},{b}]'


def ct_count(query, a, b):
    """Number of trials first posted between a and b. query=None counts every trial (the 'market')."""
    p = {'filter.advanced': _posted(a, b), 'countTotal': 'true', 'pageSize': 1, 'fields': 'NCTId'}
    if query:
        p['query.term'] = query
    return get(CT, p)['totalCount']


def ct_studies(params, max_pages=50):
    """Yield every study for a search, following nextPageToken (up to 1,000 per page)."""
    p = dict(params)
    for _ in range(max_pages):
        j = get(CT, p)
        yield from j.get('studies', [])
        if not j.get('nextPageToken'):
            return
        p['pageToken'] = j['nextPageToken']


def pm_count(query, a, b):
    """Number of PubMed papers added (Entrez date) between a and b. 'all[sb]' = every paper."""
    p = {'db': 'pubmed', 'term': query, 'datetype': 'edat', 'mindate': a.replace('-', '/'),
         'maxdate': b.replace('-', '/'), 'rettype': 'count', 'retmode': 'json', 'tool': 'live-wall'}
    return int(get(PM, p)['esearchresult']['count'])


def nih_count(query, fy):
    """Number of NIH-funded projects in fiscal year fy whose title/abstract match. query=None counts all."""
    crit = {'fiscal_years': [fy]}
    if query:
        crit['advanced_text_search'] = {'operator': 'advanced', 'search_field': 'projecttitle,abstracttext', 'search_text': query}
    return get(NIH, body={'criteria': crit, 'limit': 1, 'include_fields': ['ProjectNum']})['meta']['total']


def rxiv_papers(server, a, b):
    """Every preprint posted on server ('medrxiv' or 'biorxiv') between a and b. The API gives 30 per page."""
    rows, cursor = [], 0
    while True:
        j = get(f'{RXIV}/{server}/{a}/{b}/{cursor}')
        page = j.get('collection', [])
        for p in page:
            rows.append({k: p.get(k) for k in ('doi', 'title', 'abstract', 'date', 'category', 'author_corresponding_institution')})
        total = int(j['messages'][0].get('total', 0))
        cursor += len(page)
        if not page or cursor >= total:
            return rows
