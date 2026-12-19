"""Independent read-back. Compare physical logs, not machine-dependent timings."""
from pathlib import Path
from collections import Counter
import csv
import argparse
import gzip
import json
from experiments import suite,digest
from run6 import store
from plant import Car,lanes,H,JMAX,BRAKE,AMAX,clamp


def rows(path):
    with path.open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def verify(first,second):
    paired=rows(first/'paired.csv')
    new=[r for r in paired if r['arm']=='61']
    assert new==rows(second/'paired.csv')
    assert (first/'vehicles.csv').read_bytes()==(second/'vehicles.csv').read_bytes()
    assert [(r['group'],r['name']) for r in new]==[(g,c['name']) for g,c in suite()]
    stats=Counter()
    max_err=0.
    trace=[]
    for r in new:
        name=r['name']
        for folder in (second,first):
            with gzip.open(folder/'raw'/(name+'_61.json.gz')) as f:
                d=json.load(f)
            assert digest(d)==r['digest']
        frames=d['frames']
        assert len(frames)==1+2*len(d['cycles'])
        assert bool(d['first_failure'])==bool(r['fail'])
        for j,frame in enumerate(frames):
            cars={v[0]:Car(*v[:-1]) for v in frame['vehicles']}
            assert all(v[-1]==lanes(cars[v[0]]) for v in frame['vehicles'])
            if j:
                stats['steps']+=1
                t=d['cycles'][(j-1)//2]
                assert frame['n']==t['step']+1+(j-1)%2
                assert t['head']==next(iter(frames[j-1]['queue']),None)
                assert set(t['issued'])==set(frame['applied'])
                for i,(u,h,stop) in frame['applied'].items():
                    stats['receipts']+=1
                    c,b=prev[int(i)],cars[int(i)]
                    jerk=clamp(t['issued'][i],max(-JMAX,(-BRAKE-c.a)/H),min(JMAX,(AMAX-c.a)/H))
                    if c.v==c.a==0:
                        jerk=max(0.,jerk)
                    assert abs(jerk-u)<1e-8 and 0<=h<=H
                    nodes=[h*(.5-3**.5/6),h*(.5+3**.5/6)]
                    x=c.x+h/2*sum(c.v+c.a*m+u*m*m/2 for m in nodes)
                    v=c.v+h/2*sum(c.a+u*m for m in nodes)
                    assert not stop or abs(v)<1e-8
                    max_err=max(max_err,abs(x-b.x),abs(v-b.v),abs((0 if stop else c.a+u*h)-b.a))
            prev=cars
        for t in d['cycles']:
            stats['cycles']+=1
            valid=[v for v in t['trials'] if 'reject' not in v and v['name']==t['chosen']]
            if t['failed']:
                assert t['chosen']=='minimum_risk'
            else:
                assert len(valid)==1
            if name in ('late_cut','near_20_1_36','early_no_exit','early_end_205_20_30_0'):
                trace.append([name,t['step'],t['chosen'],t['reason'],t['risk'],t['veto'],
                              t['room'],t['delayed_room'],t['issued']['1']])
    assert max_err<1e-8
    with (first/'trace.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('case step action reason alerts veto ideal_m feedback_delay_m jerk'.split())
        w.writerows(trace)
    report={}
    for group in ('original','exit','unseen','observable','upstream'):
        report[group]={}
        for arm in ('60','broad','61'):
            subset=[r for r in paired if r['arm']==arm and
                    (r['group']==group or (group=='exit' and r['name'].startswith('exit_')))]
            report[group][arm]=dict(n=len(subset),failed=sum(bool(r['fail']) for r in subset),
              head_crossed=sum(r['status']=='crossed' for r in subset),
              **{k:sum(int(r[k]) for r in subset) for k in ('violations','events','no_return','continue_n')})
    store(first,'verified.json',dict(groups=report,matched=len(new),counts=stats,max_error=max_err,
          timings=[json.loads((root/'timing.json').read_text()) for root in (first,second)]))
    print(stats,max_err)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    ap=argparse.ArgumentParser()
    ap.add_argument('first',type=Path)
    ap.add_argument('second',type=Path)
    args=ap.parse_args()
    verify(args.first,args.second)
