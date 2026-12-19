"""Frozen local regressions and input gate. Only the decision snapshot enters the plant."""
import json
import hashlib
from plant import S52, W, Car, measured, restore, adjacent, lanes
from control import State
from handoff import export
from check52 import HISTORY


def check_inputs():
    for line in (S52/'SHA256.txt').read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((S52/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('5.2 source changed: '+name)
    old = json.loads((S52/'sample.json').read_text())
    new = export(3)
    for key in ['snapshot','candidate','first_control','acceleration_profile']:
        if old[key]!=json.loads(json.dumps(new[key])):
            raise ValueError('snapshot replay failed: '+key)
    return old


def read52(d, seed):
    snap = d['snapshot']
    f = restore(snap)
    if (d['schema_version']!='5.2' or d['allow_execution'] is not False or
        snap['time']['origin']!=['simulation','local5',seed,seed,'recording_frame_0'] or
        snap['time']['step']!=20 or d['ramp_id']!=1 or d['arm']!='M2' or
        d['first_control']['measured_sva']!=[f[1].x,f[1].v,f[1].a]):
        raise ValueError('identity, clock, or measured state')
    shifts = {i:(20-2*(abs(c.progress)-1),1 if c.progress>0 else -1)
              for i,c in f.items() if c.progress}
    s = State(f,20,shifts,(1,),[1],{1:f[1].v})
    p = d['candidate']
    if p:
        ids = (p['front_id'],p['rear_id'])
        if p['ramp_id']!=1 or None in ids or len(set(ids))!=2 or not set(ids)<=f.keys():
            raise ValueError('invalid target')
        if p['snapshot_s']==2. and ((p['launch_s']==2. and adjacent(f,1)!=ids) or
              {int(k):v for k,v in p['actual_lanes'].items()}!={i:lanes(c) for i,c in f.items()}):
            raise ValueError('current observation differs from candidate')
        s.earliest = round(p['launch_s']*10)
        s.reference = dict(pair=ids,end=round(p['start_window_s'][1]*10),
                           speed=p['alignment_speed_mps'])
    return s


def cases():
    yield dict(name='sample',seed=3)
    yield dict(name='delayed',seed=170)
    yield dict(name='cut',seed=3,cut=24)
    yield dict(name='late_cut',seed=3,cut=36)
    yield dict(name='timeout',seed=3,faults={20:'timeout',26:'timeout'})
    yield dict(name='cut_timeout',seed=3,cut=24,faults={24:'timeout'})
    yield dict(name='solver_failure',seed=3,faults={20:'solver_error'})
    yield dict(name='R0009',kind='reversal')
    for pre in [False,True]:
        yield dict(name='queue_'+str(int(pre)),kind='queue',pre=pre)
    yield dict(name='queue_pending',kind='queue',pending=True,steps=40)
    yield dict(name='blocked',kind='blocked')
    yield dict(name='no_exit',kind='road',x=252,v=20,faults={0:'timeout'})
    for x in (140,205,245):
        for v in (8,20):
            for duration in (24,30,36):
                for start in (0,10):
                    yield dict(name=f'end_{x}_{v}_{duration}_{start}',kind='road',
                               x=x,v=v,duration=duration,start=start)
    for seed in HISTORY:
        yield dict(name=f'history_{seed}',seed=seed)
    events = json.loads((S52/'confirm.json').read_text())['events']
    for d in events:
        if d['remaining']:
            yield dict(name=f'exit_{d["seed"]}',seed=d['seed'])
    for seed in range(610000,610016):
        yield dict(name=f'dev_{seed}',seed=seed)


def build(case):
    if 'seed' in case:
        seed = case['seed']
        d = json.loads((S52/'sample.json').read_text()) if seed==3 else export(seed,detail=False)
        return read52(d,seed)
    kind = case['kind']
    if kind=='queue':
        snap = json.loads((S52/'fixtures.json').read_text())['queue']['off']['initial']
        f = restore(snap)
        if case.get('pending'):
            f.pop(7)
    elif kind=='reversal':
        f = {0:Car(0,0.,22.),1:Car(1,4.1,18.,-W),2:Car(2,60.,22.),3:Car(3,-60.,18.)}
    elif kind=='blocked':
        f = {0:Car(0,95.,16.),1:Car(1,95.,16.,-W),2:Car(2,116.,16.),3:Car(3,74.,16.)}
    else:
        x,v = case['x'],case['v']
        f = {0:Car(0,x-40,v),1:Car(1,x,v,-W),2:Car(2,x+40,v)}
    q = [1,7] if 7 in f else [1]
    return State(f,0,{},tuple(q),q,{i:f[i].v for i in q},case.get('pre',False),
                 duration=case.get('duration',30),earliest=case.get('start',0))
