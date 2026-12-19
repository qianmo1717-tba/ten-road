"""Read back two complete runs. Check the archived receipts, decisions and state evolution."""
from pathlib import Path
import argparse
import csv
import json
import gzip
import hashlib
from collections import Counter
from plant import Car, H, lanes, JMAX, BRAKE, AMAX, clamp
from run6 import dump, store
from cases import cases


def parse(folder, file):
    return json.loads((folder/'public'/file).read_text())


def audit_runs(a,b):
    files=['vehicles.csv','tracking.json','config.json','digests.json']
    for name in files:
        assert (a/'public'/name).read_bytes()==(b/'public'/name).read_bytes(), name
    counts = Counter()
    errors=[0.,0.,0.]
    snippets=[]
    values = parse(a,'digests.json')
    assert list(values)==[c['name'] for c in cases()]
    for name,expected in values.items():
        for root in (b,a):
            with gzip.open(root/'raw'/(name+'.json.gz')) as fh:
                d=json.load(fh)
            frames,cycles=d['frames'],d['cycles']
            path=dump([frames,[{k:v for k,v in r.items() if k!='ms'} for r in cycles]])
            assert hashlib.sha256(path.encode()).hexdigest()==expected
        assert len(frames)==1+2*len(cycles)
        assert bool(d['first_failure'])==bool(d['summary']['failure'])
        counts['cycles']+=len(cycles)
        for j,z in enumerate(frames):
            f={v[0]:Car(*v[:-1]) for v in z['vehicles']}
            assert all(lanes(f[v[0]])==v[-1] for v in z['vehicles'])
            if j:
                t=cycles[(j-1)//2]
                assert z['n']==t['step']+1+(j-1)%2
                assert t['head']==next(iter(frames[j-1]['queue']),None)
                assert set(t['issued'])==set(z['applied'])
                for k,(u,h,stop) in z['applied'].items():
                    c,r=prev[int(k)],f[int(k)]
                    requested=t['issued'][k]
                    limited=clamp(requested,max(-JMAX,(-BRAKE-c.a)/H),min(JMAX,(AMAX-c.a)/H))
                    if c.v==c.a==0:
                        limited=max(0.,limited)
                    assert abs(limited-u)<1e-9 and 0<=h<=H+1e-10
                    counts['receipts']+=1
                    counts['stop_events']+=int(stop)
                    counts['limited_moving']+=int(abs(requested-u)>1e-8 and c.v>0)
                    counts['hold_limited']+=int(abs(requested-u)>1e-8 and c.v==0)
                    # Independent 2-point Gauss quadrature, exact for quadratic velocity.
                    nodes=[h*(.5-3**.5/6),h*(.5+3**.5/6)]
                    s=c.x+h/2*sum(c.v+c.a*m+u*m*m/2 for m in nodes)
                    v=c.v+h/2*sum(c.a+u*m for m in nodes)
                    acc=0 if stop else c.a+u*h
                    assert not stop or abs(v)<1e-8
                    errors=[max(old,abs(delta)) for old,delta in zip(errors,[s-r.x,v-r.v,acc-r.a])]
                    if name in ('sample','queue_0','queue_1','cut','late_cut','R0009'):
                        snippets.append([name,z['n'],k,t['head'],t['chosen'],requested,u,h,int(stop),
                                         r.x,r.v,r.a,r.y,'/'.join(map(str,lanes(r))),z['lower']])
                counts['physics_steps']+=1
            prev=f
        for t in cycles:
            valid=[r for r in t['trials'] if r['name']==t['chosen'] and 'reject' not in r]
            assert (len(valid)==1) if not t['failed'] else t['chosen']=='minimum_risk'
            if t['chosen'].startswith('launch'):
                assert t['head'] is not None and None not in t['pair']
            if t['chosen'].startswith('continue'):
                ret=[r for r in t['trials'] if r['name'].startswith('return')]
                assert ret
                counts['continue_without_return']+=int(all('reject' in r for r in ret))
        if name=='sample':
            sample=cycles[0]
    assert max(errors)<1e-8
    print(counts,errors)
    store(a/'public','repeat.json',dict(identical_cases=len(values),same_files=files,
          rerun_timing=parse(b,'summary.json')['timing'],counts=counts,max_errors_sva=errors))
    store(a/'public','cost_example.json',sample)
    with (a/'public'/'receipts.csv').open('w',newline='',encoding='utf8') as fp:
        w=csv.writer(fp,lineterminator='\n')
        w.writerow('case step id head action requested applied active_s stop s v a y lanes lower'.split())
        w.writerows(snippets)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('first',type=Path)
    p.add_argument('second',type=Path)
    args=p.parse_args()
    if not __debug__:
        raise RuntimeError('assertions required')
    audit_runs(args.first,args.second)
