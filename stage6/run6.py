"""Run from repository root. Never writes to archived releases."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
from pathlib import Path
from collections import Counter
import numpy as np
from plant import HERE, S52, H, PERIOD, HORIZON, BUDGET, STOP, END, W, AMAX, BRAKE, JMAX, LAT_A, LAT_V, VMAX
from control import WEIGHTS
from cases import cases,check_inputs
from simulate6 import run


def dump(obj):
    return json.dumps(obj,ensure_ascii=True,allow_nan=False,separators=(',',':'))


def store(folder,name,data):
    (folder/name).write_text(json.dumps(data,indent=2,ensure_ascii=True,allow_nan=False)+'\n',encoding='utf8',newline='\n')


def classify(d):
    c,rows,x = d['case'],d['cycles'],d['summary']
    if not rows:
        return 'input'
    if x['failure'] and rows[-1]['reason'] in ('timeout','deadline','solver_error'):
        return 'budget_or_solver'
    if x['failure'] and x['failure']!='minimum_risk':
        return x['failure']
    if x['ledger'][1]['line'] is not None:
        return 'crossed'
    if x['ledger'][1]['complete'] is not None:
        return 'merged_not_crossed'
    if c.get('cut'):
        return 'cut'
    if c.get('kind')=='road':
        if rows[0]['room']<0:
            return 'road'
        if c['duration']==24:
            return 'dynamics'
        if any(t.get('reject')=='road' for r in rows for t in r['trials'] if t['name'].startswith('launch')):
            return 'road'
        if c['x']+2.5+c['v']*(c['start']+c['duration'])/10>STOP:
            return 'road'
    return 'no_verified_gap'


def timing(arr):
    return dict(n=len(arr),mean_ms=float(np.mean(arr)),p95_ms=float(np.quantile(arr,.95)),
                maximum_ms=max(arr),over200=sum(t>200 for t in arr),
                rate=sum(t>200 for t in arr)/len(arr))


def experiment(root,only):
    check_inputs()
    print('OK: 19 release hashes and seed 3 input replay',flush=True)
    suite = [c for c in cases() if not only or only==c['name']]
    if not suite:
        raise ValueError('unknown case')
    raw,out = root/'raw',root/'public'
    root.mkdir(parents=True,exist_ok=False)
    raw.mkdir()
    out.mkdir()
    meta = dict(python=platform.python_version(),numpy=np.__version__,os=platform.system(),
                release=platform.release(),machine=platform.machine(),cpu=platform.processor(),
                logical=os.cpu_count(),h=H,period_steps=PERIOD,horizon_steps=HORIZON,budget_ms=BUDGET,
                width=W,nose=STOP,line=END,accel=[-BRAKE,AMAX],speed=[0,VMAX],jerk=JMAX,
                lateral_max=[LAT_V,LAT_A],weights=WEIGHTS,arm='M2',cases=suite)
    store(out,'config.json',meta)
    stats,errors,samples,hashes,groups = {},{},[],{},{}
    totals,spans,actions,status = Counter(),Counter(),Counter(),Counter()
    times,normal = [],[]
    with (out/'cycles.csv').open('w',newline='',encoding='utf8') as cf, (out/'vehicles.csv').open('w',newline='',encoding='utf8') as vf:
        w = csv.writer(cf,lineterminator='\n')
        v = csv.writer(vf,lineterminator='\n')
        w.writerow('case step head front rear ms action reason jerk1 jerk7 fallback_ok brake_room return_ok end_room'.split())
        v.writerow('case id start end entered grant launches complete line status incomplete stop_s wait_to_merge_or_censor_s outside_s dual_from dual_to dual_steps end_x end_v cause failure min_lower main_loss brake_steps'.split())
        for idx,case in enumerate(suite):
            name=case['name']
            d = run(case)
            x = d['summary']
            cause = classify(d)
            # Digest excludes wall time and includes every vehicle state, applied controls and decision.
            path = dump([d['frames'],[{k:z for k,z in r.items() if k!='ms'} for r in d['cycles']]])
            hashes[name] = hashlib.sha256(path.encode()).hexdigest()
            with gzip.open(raw/(name+'.json.gz'),'wt',encoding='utf8') as fp:
                fp.write(dump(d))
            group = name.split('_')[0] if name.startswith(('end_','history_','exit_','dev_','queue_')) else 'other'
            bucket = groups.setdefault(group,Counter())
            bucket['cases']+=1
            bucket['failed']+=int(bool(x['failure']))
            bucket[cause]+=1
            totals.update(x['violation_steps'])
            spans.update(x['events'])
            for i,r in x['ledger'].items():
                status[r['status']]+=1
                v.writerow([name,i,x['start'],x['end'],r['entered'],r.get('grant'),dump(r.get('launches',[])),
                    r.get('complete'),r.get('line'),r['status'],r.get('follow_incomplete',''),
                    r.get('stopped_steps',0)/10,r.get('waiting_s'),r.get('outside_wait_s',0),
                    r.get('first_dual'),r.get('last_dual'),r.get('dual_steps'),r.get('end_s'),r.get('end_v'),
                    cause,x['failure'],x['min_lower'],sum(a['displacement_loss'] for a in x['main'].values()),
                    sum(a['brake_steps'] for a in x['main'].values())])
            for t in d['cycles']:
                times.append(t['ms'])
                if not t['fault']:
                    normal.append(t['ms'])
                actions[t['chosen']]+=1
                ret = [a for a in t['trials'] if a['name'].startswith('return')]
                used = next((a for a in t['trials'] if a['name']==t['chosen']),{})
                w.writerow([name,t['step'],t['head'],*(t['pair'] or ('','')),round(t['ms'],5),t['chosen'],
                            t['reason'],round(t['issued'][1],7),t['issued'].get(7),
                            int(not t['failed']) if t['fault'] or t['ms']>200 else '',
                            round(t['room'],4) if t['room'] is not None else '',
                            int(any('reject' not in a for a in ret)) if ret else '',used.get('end_room')])
            if x['exceptions'] or x['failure']:
                errors[name]=dict(exceptions=x['exceptions'],failure=d['first_failure'])
            if group in ('queue','other'):
                samples.append(x)
            stats[name]=dict(error=x['replay_error'],main=x['main'],changes=x['changes'],
                             reference=x['reference'],lower=x['min_lower'])
            print(idx+1,name,cause,x['failure'] or '-',flush=True)
    store(out,'failures.json',errors)
    store(out,'examples.json',samples)
    store(out,'tracking.json',stats)
    store(out,'digests.json',hashes)
    report=dict(cases=len(suite),vehicles=status,groups=groups,actions=actions,
                max_error=max(a['error'] for a in stats.values()),violations=totals,events=spans,
                timing=timing(times),noninjected=timing(normal),
                failed=[k for k,e in errors.items() if e['failure']])
    store(out,'summary.json',report)
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--case')
    args=p.parse_args()
    experiment(args.out,args.case)
