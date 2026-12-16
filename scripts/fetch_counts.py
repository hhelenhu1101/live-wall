"""Step 1: count activity per topic, and for the whole source (the 'market'), in every time window.
Writes RAW_DIR/counts.json. About 5 minutes."""
from config import AS_OF, NIH_FY, NIH_PREV_FY, WINDOWS, iso, log, save
from sources import ct_count, nih_count, pm_count
from topics import TOPICS


def count_all(ct_q, pm_q, nih_q):
    r = {'ct': {}, 'pm': {}, 'nih': {}}
    for w, (a, b) in WINDOWS.items():
        r['ct'][w] = ct_count(ct_q, a, b)   # new clinical trials
        r['pm'][w] = pm_count(pm_q, a, b)   # new papers
    for fy in (NIH_PREV_FY, NIH_FY):
        r['nih'][str(fy)] = nih_count(nih_q, fy)   # NIH-funded projects
    return r


out = {'as_of': iso(AS_OF), 'windows': WINDOWS, 'nih_fy': [NIH_PREV_FY, NIH_FY], 'topics': {}}
out['market'] = count_all(None, 'all[sb]', None)
log('market', out['market'])
for t in TOPICS:
    out['topics'][t['key']] = count_all(t['ct'], t['pm'], t['nih'])
    log(t['key'], out['topics'][t['key']]['ct']['R12'], 'trials in the last 12 months')
save('counts.json', out)
