"""Step 3: the newest trials (last 30 days), for the ticker and the Watchlist.
(a) every trial led by the big companies we follow, (b) every trial in our Watch topics.
Writes RAW_DIR/latest.json. Under a minute."""
from config import LATEST_FROM, log, save
from sources import _posted, ct_studies
from topics import TOPICS, WATCH

# Lead-sponsor names as ClinicalTrials.gov spells them. Subsidiaries are mapped to parents later (entity resolution).
COMPANIES = ['Eli Lilly', 'Novo Nordisk', 'Janssen', 'Johnson & Johnson', 'Merck Sharp', 'Pfizer', 'AbbVie',
             'Bristol-Myers Squibb', 'Amgen', 'Gilead', 'Regeneron', 'Vertex', 'Abbott', 'Medtronic', 'Stryker',
             'Boston Scientific', 'Intuitive Surgical', 'Novartis', 'Sanofi', 'AstraZeneca', 'GlaxoSmithKline', 'Takeda']
FIELDS = ('NCTId,BriefTitle,LeadSponsorName,LeadSponsorClass,StudyFirstPostDate,Phase,Condition,'
          'InterventionName,OverallStatus,LocationCountry')


def row(s):
    ps = s['protocolSection']
    lead = ps.get('sponsorCollaboratorsModule', {}).get('leadSponsor', {})
    locs = ps.get('contactsLocationsModule', {}).get('locations') or []
    return {'nct': ps['identificationModule']['nctId'], 'title': ps['identificationModule'].get('briefTitle'),
            'sponsor': lead.get('name'), 'cls': lead.get('class'),
            'posted': ps.get('statusModule', {}).get('studyFirstPostDateStruct', {}).get('date'),
            'phase': ','.join(ps.get('designModule', {}).get('phases') or []),
            'conditions': '; '.join((ps.get('conditionsModule', {}).get('conditions') or [])[:3]),
            'interventions': '; '.join(i.get('name', '') for i in (ps.get('armsInterventionsModule', {}).get('interventions') or [])[:3]),
            'country': locs[0].get('country') if locs else None}


base = {'filter.advanced': _posted(LATEST_FROM, 'MAX'), 'fields': FIELDS, 'sort': 'StudyFirstPostDate:desc'}
out = {'from': LATEST_FROM, 'companies': [], 'watch': {}}
q = ' OR '.join(f'"{c}"' for c in COMPANIES)
out['companies'] = [row(s) for s in ct_studies({**base, 'query.lead': q, 'pageSize': 200})]
log('company trials, last 30 days:', len(out['companies']))
for t in TOPICS:
    if t['key'] in WATCH:
        out['watch'][t['key']] = [row(s) for s in ct_studies({**base, 'query.term': t['ct'], 'pageSize': 200})]
        log(t['key'], len(out['watch'][t['key']]), 'new trials, last 30 days')
save('latest.json', out)
