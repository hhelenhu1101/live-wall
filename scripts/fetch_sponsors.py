"""Step 2: who leads each topic's trials of the last 12 months (company, university, hospital, government ...).
Writes RAW_DIR/sponsors.json. About 3 minutes."""
from config import WINDOWS, log, save
from sources import _posted, ct_studies
from topics import TOPICS

a, b = WINDOWS['R12']
out = {}
for t in TOPICS:
    rows = []
    for s in ct_studies({'query.term': t['ct'], 'filter.advanced': _posted(a, b),
                         'fields': 'NCTId,LeadSponsorName,LeadSponsorClass', 'pageSize': 1000}):
        lead = s['protocolSection'].get('sponsorCollaboratorsModule', {}).get('leadSponsor', {})
        rows.append([lead.get('name'), lead.get('class')])   # class: INDUSTRY, OTHER (academic), NIH, FED ...
    out[t['key']] = rows
    log(t['key'], len(rows), 'trials')
save('sponsors.json', out)
