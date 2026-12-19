"""Run from repository root. Raw paired logs stay in ignored work/."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import numpy as np
from experiment import ARMS, play, compare
from policy import ROOT, WEIGHTS

HERE=Path(__file__).resolve().parent
OUT=ROOT/'work'/'s5'
SETS=dict(dev=range(256), independent=range(510000,511024))


def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def save(p,x):
    p.write_bytes((json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())


def trial(i):
    runs=[play(i,arm) for arm in ARMS]
    m0,m1,m2=runs
    ab=compare(m1,m2)
    assert not ab['prefix_changed']
    assert m1['history'][0].get('observed')==m2['history'][0].get('observed')
    for result in runs:
        for h in result['history']:
            for r in h.get('rows',[]):
                if r['branches']:
                    assert all(b['pre']==r['action'] for b in r['branches'])
    return runs,compare(m0,m1),ab


def ci(pairs):
    rng=np.random.default_rng(53017)
    out=dict(n=len(pairs))
    for key in ['gain_s','success','mainline_m']:
        x=np.array([p[key] for p in pairs])
        means=rng.choice(x,(4000,len(x))).mean(axis=1)
        out[key]=dict(mean=float(x.mean()),ci95=np.quantile(means,[.025,.975]).tolist(),
                      negative=int((x<0).sum()),zero=int((x==0).sum()),positive=int((x>0).sum()))
    for key in ['prediction','ranking','prefix_changed','lateral']:
        out[key]=sum(int(p[key]) for p in pairs)
    out['first_divergence']=dict(Counter(str(p['first_diff_s']) for p in pairs))
    return out


def run(split,jobs):
    OUT.mkdir(parents=True,exist_ok=True)
    raw=OUT/(split+'.jsonl')
    counts={k:Counter() for k in ARMS}
    data,contrast=[],[]
    cases={}
    with raw.open('wb') as file,ProcessPoolExecutor(max_workers=jobs) as pool:
        for runs,other,d in pool.map(trial,SETS[split],chunksize=4):
            data.append(d)
            contrast.append(other)
            for r in runs:
                c=counts[r['arm']]
                c[r['status']]+=1
                c['background_overlaps']+=bool(r['background_overlap'])
                c['truck_events']+=r['initial'][0].length>8
                c['changed_pair_from_snapshot']+=bool(r['selected'] and
                     (r['selected']['front_id'],r['selected']['rear_id'])!=initial_pair(r))
                c['first_updated']+=r['history'][0]['reason']=='updated'
                c['first_unknown']+=r['history'][0].get('observed')=='?'
            file.write((encode(dict(runs=runs,M1_M0=other,M2_M1=d))+'\n').encode())
            for tag,flag in [('divergence',d['first_diff_s'] is not None),('negative',d['gain_s']<0),
                             ('positive',d['gain_s']>0),('rank',d['ranking']),
                             ('prediction_only',d['prediction'] and not d['ranking'] and d['first_diff_s'] is None)]:
                if flag and tag not in cases:
                    cases[tag]=d['seed']
    sha=hashlib.sha256()
    with raw.open('rb') as fp:
        sha=hashlib.file_digest(fp,'sha256')
    res=dict(split=split,seeds=[min(SETS[split]),max(SETS[split])],weights=WEIGHTS,
             status=counts,M2_M1=ci(data),M1_M0=ci(contrast),examples=cases,log_sha256=sha.hexdigest())
    save(HERE/(split+'.json'),res)
    print(encode(res),flush=True)


def initial_pair(run):
    from geometry import adjacency
    return adjacency(run['initial'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('split',choices=SETS)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    run(a.split,a.jobs)
