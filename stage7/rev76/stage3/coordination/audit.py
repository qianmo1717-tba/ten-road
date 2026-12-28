"""Retrospective M4 resource audit for B06. No controller changes or causal interpretation."""
from pathlib import Path
import csv, gzip, sys, hashlib, statistics
from collections import defaultdict

here = Path(__file__).resolve().parent
results = here.parent / 'stress' / 'results'
work = Path(sys.argv[1])
if not __debug__:
    raise RuntimeError('Enable assertions')

def rows(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def write(name, data):
    with (here / name).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, list(data[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(data)

with gzip.open(results / 'inventory.csv.gz', 'rt', encoding='utf8') as f:
    hashes = {(x['run_id'],x['file']): x['sha256'] for x in csv.DictReader(f)}
paths = {x['run_id']: work / x['audit_path'] for x in rows(results / 'results.csv')}
summary, links = [], []
for rec in rows(results / 'runs.csv'):
    if rec['case'] not in ('BASE','R720') or rec['strategy'] != 'S111':
        continue
    uid = rec['run_id']
    def verified(name):
        p = paths[uid] / name
        assert hashlib.sha256(p.read_bytes()).hexdigest() == hashes[uid,name]
        return rows(p)
    tick = lambda x: round(10*float(x['t']))
    bids = verified('rank.csv')
    moves = verified('commands.csv')
    logs = verified('speeds.csv')
    l3 = verified('l3.csv')
    if rec['case']=='R720' and rec['seed']=='765001':
        sample=[]
        for name,table,ticks,key,j in [
              ('rank',bids,[1590],'target','M00076'),
              ('speeds',logs,[1590,1591],'id','M00076'),
              ('commands',moves,[1604],'id','R00024'),
              ('rank',bids,[2594],'target','M00142'),
              ('commands',moves,[2594],'id','M00142'),
              ('rank',bids,[14390],'target','M01503'),
              ('speeds',logs,[14390,14391],'id','M01503'),
              ('commands',moves,[14762],'id','R00271'),
              ('rank',bids,[17400],'target','M02081'),
              ('commands',moves,[17400],'id','M02081')]:
            for x in table:
                if tick(x) in ticks and x[key]==j:
                    sample.append(dict(file=name+'.csv',tick=tick(x),**x))
        assert len(sample)==13
        fields=dict.fromkeys([k for item in sample for k in item],'')
        write('example.csv',[{**fields,**item} for item in sample])
    starts = {(tick(x),x['id'],x['reason']):x for x in moves}
    speed = {(tick(x),x['id']):x for x in logs}
    for window,lo,hi in [('full',0,30001),('clock600_2400',6000,24000)]:
        valid = [x for x in bids if lo<=tick(x)<hi and x['resource'] and int(x['rank'])>=0]
        one,three = ([x for x in valid if x['scheme']==s] for s in ('S1','S3'))
        assert len(one)+len(three)==len(valid)
        shared = lambda field: len({(tick(x),x[field]) for x in one} & {(tick(x),x[field]) for x in three})
        overlap = {tick(x) for x in one} & {tick(x) for x in three}
        s3 = [x for x in three if x['result'] in ('speed','lateral')]
        previous = defaultdict(list)
        active,missing = 0,0
        for x in s3:
            t,j = tick(x), x['target']
            if x['result']=='speed':
                act = [speed[i,j] for i in (t,t+1) if (i,j) in speed]
                if not act:
                    assert t==30000
                    missing+=1
                    continue
                if not any(float(a['actual']) < float(a['free'])-1e-6 for a in act):
                    continue
                active+=1
            else:
                assert (t,j,'S3') in starts
            previous[j].append((t,x['result'],x['owner']))
        # Same vehicle as a later S1 gap boundary is a link, not a conflict.
        speed_wins = [x for x in s3 if x['result']=='speed']
        seen = set()
        consecutive = 0
        for x in speed_wins:
            t,j=tick(x),x['target']
            consecutive += int((t-10,j) in seen)
            seen.add((t,j))
        later = [x for x in one if x['result']=='lateral']
        count=matches=0
        for x in later:
            t=tick(x)
            z=starts[t,x['target'],'S1']
            found=matched=False
            for side in ('back','front'):
                j=z[side]
                candidates=[p for p in previous.get(j,()) if p[0]<t]
                if candidates:
                    u,kind,owner=max(candidates)
                    peer=z['front' if side=='back' else 'back']
                    matched |= peer==owner
                    found=True
                    if window=='full':
                        links.append(dict(case=rec['case'],seed=rec['seed'],S3_tick=u,S3_action=kind,
                            vehicle=j,ramp=owner,other_boundary=peer,same_pair=int(peer==owner),S1_tick=t,exit_vehicle=x['target'],side=side,lag_s=(t-u)/10))
            count+=found
            matches+=matched
        summary.append(dict(case=rec['case'],seed=rec['seed'],window=window,
            S1_bids=len(one),S3_bids=len(three),both_ticks=len(overlap),same_target=shared('target'),
            same_resource=shared('resource'),S3_speed=sum(x['result']=='speed' for x in s3),
            binding_speed=active,terminal=missing,nonpositive_speed=sum(float(x["value"])<=0 for x in speed_wins),repeat_next_s=consecutive,S3_lateral=sum(x['result']=='lateral' for x in s3),
            S1_lateral=len(later),later_S1_link=count,same_boundary_pair=matches,
            L3_reviews=sum(lo<=tick(x)<hi for x in l3),
            L3_changes=sum(lo<=tick(x)<hi and x['before']!=x['after'] for x in l3)))
assert len(summary)==12
write('resource_audit.csv',summary)
if links:
    write('vehicle_links.csv',links)
for case in ('BASE','R720'):
    a=[x for x in summary if x['case']==case and x['window']=='full']
    delays=[x['lag_s'] for x in links if x['case']==case]
    print(case,{k:sum(x[k] for x in a) for k in list(a[0])[3:]},len(delays),statistics.median(delays) if delays else None)
