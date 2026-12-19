"""Search only an explicitly exploratory development range for an action boundary."""
from concurrent.futures import ProcessPoolExecutor
from experiment import play,compare
from policy import ACTIONS


def probe(seed):
    b=play(seed,'M2')
    if len(b['history'])<2 or b['history'][0]['reason']!='updated':
        return
    h=b['history'][1]
    if 'rows' not in h:
        return
    scores=[]
    for r in h['rows']:
        if r['score'] is None:
            continue
        # A cheap filter: decisions with no mode-dependent rewards are invariant.
        vals=[u['value'] for u in r['branches'] if u['obs']!='?']
        scores.append((min(vals),max(vals),r['action']))
    if not scores or all(lo==hi for lo,hi,k in scores):
        return
    a=play(seed,'M1')
    d=compare(a,b)
    if d['first_diff_s'] is not None:
        return d


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        print([d for d in pool.map(probe,range(10000,12000),chunksize=8) if d])
