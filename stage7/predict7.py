"""Replay by recording and track. Export aggregates only."""
from pathlib import Path
import sys,json,hashlib
from collections import defaultdict,Counter
import numpy as np
from local7 import ROOT,table
from response import Online, Belief, base
from extract import SPLIT

def compute(records,split):
    src=Path('work/s4' if split=='E2' else 'work/s41')/(split+'.jsonl')
    old=json.loads((ROOT/'stage4/rev41'/(split+'.json')).read_text())
    assert hashlib.sha256(src.read_bytes()).hexdigest()==old['input_sha256']
    assert not set(records)&set(SPLIT['E1'])
    b=Belief(proxy=True)
    model=Online()
    data=defaultdict(list)
    counts=Counter()
    failures=Counter()
    unknown=Counter()
    for r in map(json.loads,src.open()):
        assert r['rec'] in records
        key=r['rec'],r['target']
        k,why=base.labels(r)
        t=r['t']
        e=b.observe(key,t,t+25,r['state'],None,None,k,model.weights,
            proxy=r['proxy'],usable=why!='constrained')
        assert e['reason'] not in ('duplicate_or_overlap','unaligned')
        counts[key]+=1
        for horizon in (['all','first6'] if counts[key]<=6 else ['all']):
            m=e['forecast']
            if m['status']=='failure':
                failures[horizon]+=1
            elif k=='?':
                unknown[horizon]+=1
            else:
                y=base.MODES.index(k)
                p=np.array(m['probabilities'][1:])
                data[horizon].append((key,y,p))
    assert sum(counts.values())==old['queries'] and len(counts)==old['targets']
    rows,bins=[],[]
    for name,x in data.items():
        n=Counter(d[0] for d in x)
        weights=np.array([1/len(n)/n[d[0]] for d in x])
        y=np.array([d[1] for d in x])
        for j,arm in enumerate(('fixed','online')):
            p=np.array([d[2][j] for d in x])
            loss=-np.log(p[np.arange(len(x)),y].clip(1e-9))
            bucket=np.minimum((10*p[:,1]).astype(int),9)
            ece=0.
            for i in range(10):
                h=bucket==i
                w=weights[h]
                a=w@p[h,1]
                b=w@(y[h]==1)
                ece+=abs(a-b)
                bins.append(dict(split=split,horizon=name,arm=arm,bin=i,n=int(h.sum()),
                     weight=w.sum(),expected=a/w.sum() if h.any() else '',
                     observed=b/w.sum() if h.any() else ''))
            rows.append(dict(split=split,horizon=name,arm=arm,total_tracks=len(counts),
                scored_tracks=len(n),windows=len(x),unknown=unknown[name],failed=failures[name],
                driver_nll=weights@loss,window_nll=loss.mean(),driver_ECE_Y=ece,
                driver_Brier_Y=weights@((p[:,1]-(y==1))**2)))
    return rows,bins

if __name__=='__main__':
    out=Path(sys.argv[1])
    a,b=compute(SPLIT['E2'],'E2')
    c,d=compute(range(61,73),'E3')
    table(out/'predict.csv',a+c)
    table(out/'calibration.csv',b+d)
