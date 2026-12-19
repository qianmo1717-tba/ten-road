"""Local sensitivity in a separate process from SUMO. Vary only the advisory veto."""
import argparse
import csv
import json
import gzip
from pathlib import Path
from types import FunctionType
from config62 import OLD,save,check_release
import guard
from experiments import suite,row,run,digest
from run6 import dump


def rule(mode):
    def veto(e,f,risk):
        if mode=='observe':
            return [i for i,_,_ in risk if f[i].y<guard.W-.01]
        if mode=='alert_only':
            return []
        raise ValueError(mode)
    if mode=='guard':
        return guard.solve
    if mode=='broad':
        return lambda s,fault=None:guard.solve(s,fault,broad=True)
    # Isolate this switch from all other importers, including the sealed solver.
    fn=guard.solve
    solver=FunctionType(fn.__code__,dict(fn.__globals__,conflicts=veto),fn.__name__,fn.__defaults__)
    solver.__kwdefaults__=fn.__kwdefaults__
    return solver


def experiment(out):
    check_release()
    out.mkdir(parents=True,exist_ok=False)
    with (OLD/'results/paired.csv').open() as f:
        locked={(r['name'],r['arm']):r for r in csv.DictReader(f)}
    stats=[]
    failures={}
    for group,c in suite():
        for arm in (('guard','observe','alert_only','broad') if group in ('unseen','observable')
                    else ('guard',)):
            d=run(c,rule(arm))
            x=row(d,arm,group)
            if arm in ('guard','broad'):
                assert x['digest']==locked[c['name'],'61' if arm=='guard' else 'broad']['digest']
            if d['first_failure']:
                failures[c['name']+'_'+arm]=d['first_failure']
            x['collision_steps']=d['summary']['violation_steps'].get('collision',0)
            x['follow_incomplete']=d['summary']['ledger'][1]['follow_incomplete']
            stats.append(x)
            with gzip.open(out/(c['name']+'_'+arm+'.gz'),'wt') as f:
                f.write(dump(d))
    with (out/'local.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=stats[0],lineterminator='\n')
        w.writeheader()
        w.writerows(stats)
    save(out/'failures.json',failures)
    print(len(stats),len(failures))


if __name__=='__main__':
    if not __debug__: raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    experiment(p.parse_args().out)
