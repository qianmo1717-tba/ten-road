"""Local paired development runs, including adverse controls."""
import argparse
from functools import partial
import gzip
import hashlib
import json
import csv
from collections import Counter
from pathlib import Path
import guard
from cases import cases,check_inputs
from local import run,baseline
from run6 import store,dump,timing


def suite():
    for c in cases():
        yield 'original',c
    for when in range(26,50,2):
        yield 'unseen',dict(name=f'surprise_{when}',seed=3,cut=when)
    for visible in (20,26):
        for offset in (-4,1,6):
            for cut in (None,36):
                yield 'observable',dict(name=f'near_{visible}_{offset}_{cut}',seed=3,
                                        visible=visible,offset=offset,cut=cut)
    # Equal upstream state for both controllers. A scheduled window cannot open
    # until nominal free travel reaches the original requested handoff point.
    for c in cases():
        if c.get('kind')=='road' and c['x']>=205 and c['v']==20:
            t=2*((c['x']+30+3)//4)
            yield 'upstream',dict(c,name='early_'+c['name'],x=-30,
                         start=t+c.get('start',0),faults={t:'timeout'} if c.get('faults') else {},
                         steps=260)


def digest(d):
    return hashlib.sha256(dump([d['frames'],[{k:v for k,v in r.items() if k!='ms'}
                             for r in d['cycles']]]).encode()).hexdigest()


def row(d,arm,group):
    x,cy=d['summary'],d['cycles']
    def first(k):
        return next((r['step'] for r in cy if k(r)),None)
    ret=[[t for t in r['trials'] if t['name'].startswith('return')]
         for r in cy if r['chosen'].startswith('continue')]
    w=x['ledger'][1]
    return dict(group=group,name=x['name'],arm=arm,fail=x['failure'],steps=x['end']-x['start'],
        violations=sum(x['violation_steps'].values()),events=sum(x['events'].values()),
        status=w['status'],launch=next((r[0] for r in w['launches']),None),complete=w['complete'],
        line=w['line'],first_alert=first(lambda r:r.get('risk')),
        first_brake=first(lambda r:r['chosen']=='stop'),withdraw=first(lambda r:r.get('withdraw')),
        end_x=round(w['end_s'],5),end_v=round(w['end_v'],5),wait_s=w['stopped_steps']/10,
        main_loss=round(sum(m['displacement_loss'] for m in x['main'].values()),6),
        continue_n=len(ret),no_return=sum(all('reject' in t for t in a) for a in ret),
        min_lower=round(x['min_lower'],5),digest=digest(d))


def experiment(root, repeat=False):
    check_inputs()
    for line in (guard.HERE.parent/'SHA256.txt').read_text().splitlines():
        sha,name=line.split()
        assert hashlib.sha256((guard.HERE.parent/name).read_bytes()).hexdigest()==sha
    locked=json.loads((guard.HERE.parent/'results/digests.json').read_text())
    root.mkdir(parents=True,exist_ok=False)
    raw=root/'raw'
    raw.mkdir()
    rows,failures,times,vehicles=[],{},[],[]
    for group,c in suite():
        for arm,policy in [('60',baseline),('broad',partial(guard.solve,broad=True)),('61',guard.solve)]:
            if repeat and arm!="61":
                continue
            d=run(c,policy)
            name=c['name']
            r=row(d,arm,group)
            if group=='original' and arm=='60':
                assert locked[name]==r['digest'],name
            rows.append(r)
            with gzip.open(raw/(name+'_'+arm+'.json.gz'),'wt',encoding='utf8') as f:
                f.write(dump(d))
            if arm=='61':
                times.extend(t['ms'] for t in d['cycles'])
                if d['first_failure']:
                    failures[name]=d['first_failure']
                for i,v in d['summary']['ledger'].items():
                    vehicles.append(dict(case=name,id=i,status=v['status'],grant=v.get('grant'),
                        complete=v.get('complete'),line=v.get('line'),outside_s=v.get('outside_wait_s',0),
                        censored=v.get('follow_incomplete',False),failure=r['fail']))
        print(name,r['fail'],r['status'],flush=True)
    for name,table in [('paired',rows),('vehicles',vehicles)]:
        with (root/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=table[0],lineterminator='\n')
            w.writeheader()
            w.writerows(table)
    store(root,'failures.json',failures)
    store(root,'timing.json',timing(times))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--repeat',action='store_true')
    args=p.parse_args()
    experiment(args.out,args.repeat)
