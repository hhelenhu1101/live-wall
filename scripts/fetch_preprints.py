"""Step 4: every preprint of the last 30 days, and of the same 30 days a year ago, with the author's institution.
medRxiv (health sciences) by default, about 5 minutes. bioRxiv is ~4x bigger and slow (30 papers per page):
set INCLUDE_BIORXIV=1 to add it. Writes RAW_DIR/<server>_now.json and <server>_last_year.json."""
import os

from config import PRE_WINDOWS, log, save
from sources import rxiv_papers

servers = ['medrxiv'] + (['biorxiv'] if os.environ.get('INCLUDE_BIORXIV') == '1' else [])
for srv in servers:
    for name, (a, b) in PRE_WINDOWS.items():
        rows = rxiv_papers(srv, a, b)
        log(srv, name, a, b, len(rows), 'preprints')
        save(f'{srv}_{name}.json', rows)
