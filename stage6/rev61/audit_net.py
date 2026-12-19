"""FCD and trip audit independent of requests. Reconstruct clocks and front coordinates."""
import argparse
from collections import Counter
from pathlib import Path
import csv
import gzip
import hashlib
import json
from statistics import mean
import xml.etree.ElementTree as ET
from traffic61 import ORIGIN,STEPS,SEEDS
from network import read_types,inputs,v53
import numpy as np

def timing(ms):
    return dict(n=len(ms),mean_ms=mean(ms),p95_ms=float(np.quantile(ms,.95)),
                max_ms=max(ms),over200=sum(x>200 for x in ms))


def table(path,items):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=items[0],lineterminator='\n')
        w.writeheader()
        w.writerows(items)


def scan(d,types):
    active=set()
    counts=Counter()
    spans=Counter()
    first={}
    passage={}
    prev={}
    ramps={}
    feed=hashlib.sha256()
    frames=0
    # Fixed SUMO 1.24 FCD schema. Only parse lanes covering the study corridor.
    with gzip.open(d/'track.xml.gz','rb') as fh:
        for raw in fh:
            if b'<timestep ' in raw:
                tick=round(float(raw.split(b'"')[1])*5)
                assert tick==frames
                frames+=1
                batch=[]
            elif b'<vehicle ' in raw:
                feed.update(raw)
                if b'id="B' in raw:
                    continue
                p=raw.split(b'"')
                assert p[4]==b' y=' and p[8]==b' pos=' and p[10]==b' lane=' and p[12]==b' acceleration='
                i,lane=p[1].decode(),p[11].decode()
                edge=lane[0]
                pos=float(p[9])
                if edge=='D' and pos>=500:
                    passage.setdefault(i,tick)
                if edge=='K' or (edge=='U' and pos<550) or (edge=='D' and pos>150):
                    continue
                y,v=float(p[5]),float(p[7])
                _,length,width,_=types[i]
                x=ORIGIN[edge]+pos
                if i[0]=='R':
                    a=ramps.setdefault(i,dict(first=None,clear=None,slow=0,peak=0,static=0))
                    if y+width/2>-18.75 and a['first'] is None:
                        a['first']=tick
                    if y-width/2>=-18.75 and a['clear'] is None:
                        a['clear']=tick
                    a['slow']=a['slow']+1 if lane=='A_0' and pos>=240 and v<1 and a['first'] is None else 0
                    a['peak']=max(a['peak'],a['slow'])
                    if i in prev:
                        old_y,old_v=prev[i]
                        if min(y,old_y)<-16.875 and v==old_v==0 and abs(y-old_y)>.002:
                            a['static']+=1
                    prev[i]=y,v
                batch.append((x-length/2,i,y,v,length,width))
            elif b'</timestep>' in raw:
                batch.sort()
                hits=set()
                for j,(x,i,y,v,l,w) in enumerate(batch):
                    for z,k,b,u,ll,ww in batch[j+1:]:
                        gap=z-x-(l+ll)/2
                        if z-x>100:
                            break
                        if (i[0]!='R' and k[0]!='R') or 2*abs(b-y)>w+ww:
                            continue
                        for code,bound in [('overlap',0),('gap2',2),('dynamic',2+.36*v+1.2*max(0.,v-u))]:
                            if gap<bound-1e-8:
                                hits.add((code,*sorted((i,k))))
                                first.setdefault(code,dict(tick=tick,rear=i,front=k,gap=round(gap,4),
                                                           bound=round(bound,4),rear_v=v,front_v=u))
                counts.update({a[0] for a in hits})
                spans.update(a[0] for a in hits-active)
                active=hits
    assert frames==STEPS
    return passage,ramps,counts,spans,first,feed.hexdigest()


def audit(folder):
    d=next((folder/'v53_step').iterdir())
    cfg=inputs(d)
    assert cfg==json.loads((folder/'inputs.json').read_text())
    types=read_types(d)
    trips={v.get('id'):v.attrib for v in ET.parse(d/'trips.xml').findall('tripinfo')}
    assert trips.keys()==types.keys()
    changes={v.get('id'):v.attrib for v in ET.parse(d/'changes.xml').findall('change')
             if v.get('from')=='A_0' and v.get('to')=='A_1'}
    logs=json.loads((folder/'actions.json').read_text())
    actions=[r for r in logs if r['target'] is not None]
    requests={r['id']:r for r in actions if r['launch']}
    assert len(requests)==sum(r['launch'] for r in logs)
    passed,ramps,steps,events,first,sha=scan(d,types)
    tag=folder.name
    result=dict(run=tag)
    for prefix in 'MRB':
        ids=[i for i in types if i.startswith(prefix)]
        entered=[i for i in ids if float(trips[i]['depart'])>=0]
        done=[i for i in entered if float(trips[i]['arrival'])>=0]
        result[prefix+'_n']=len(ids)
        result[prefix+'_outside']=len(ids)-len(entered)
        result[prefix+'_unfinished']=len(entered)-len(done)
        if prefix=='B':
            continue
        result[prefix+'_D']=sum(600<=passed.get(i,-1)<3600 for i in ids)
        result[prefix+'_delay']=round(mean(float(trips[i]['timeLoss'])+float(trips[i]['departDelay'])
                                      for i in ids),5) if len(done)==len(ids) else None
        result[prefix+'_entry_s']=round(sum(float(trips[i]['departDelay']) for i in entered),3)
    result.update(collisions=len(ET.parse(d/'collisions.xml').findall('collision')),
                  slow10=sum(r['peak']>=50 for r in ramps.values()),
                  static_cars=sum(r['static']>0 for r in ramps.values()),
                  not_clear=result['R_n']-sum(r['clear'] is not None for r in ramps.values()),
                  auto=sum(i[0]=='R' and t[0].endswith('A') for i,t in types.items()),
                  monitored=len({r['id'] for r in logs}),controlled=len({r['id'] for r in actions}),
                  issued=len(actions),overrides=sum(abs(r['target']-r['actual'])>1e-5 for r in actions),
                  requests=len(requests),confirmed=sum('traci' in changes.get(i,{}).get('reason','') for i in requests),
                  brake_steps=sum(r['action']=='brake' for r in logs),
                  short_steps=sum(bool(r.get('insufficient')) for r in logs),
                  feedback_short=sum(bool(r.get('feedback_short')) for r in logs),
                  failed_plans=sum(bool(r.get('failed')) for r in logs),
                  failed_ids=len({r['id'] for r in logs if r.get('failed')}))
    for code in ('overlap','gap2','dynamic'):
        result[code+'_steps']=steps[code]
        result[code+'_events']=events[code]
    vehicles=[]
    for i in sorted(k for k in types if k.startswith('R')):
        a=ramps.get(i,{})
        req=requests.get(i,{})
        change=changes.get(i,{})
        vehicles.append(dict(run=tag,id=i,kind=types[i][0],scheduled=types[i][3],
               depart=trips[i]['depart'],request_tick=req.get('n'),actual_change_s=change.get('time'),
               reason=change.get('reason'),first_tick=a.get('first'),clear_tick=a.get('clear'),
               D_tick=passed.get(i),arrival=trips[i]['arrival'],static_steps=a.get('static'),
               peak_s=a.get('peak',0)/5))
    details=dict(config=cfg,fcd_rows_sha256=sha,first=first,
                 timing=timing([r['controller_ms'] for r in logs]) if logs else None,
                 first_fail=next((r for r in logs if r.get('failed')),None),
                 first_short=next((r for r in logs if r.get('insufficient')),None))
    return result,vehicles,details


def report(root):
    out=root/'audit'
    out.mkdir()
    rows,vehicles,details=[],[],{}
    for label in v53.CONFIG['cases']:
        for seed in SEEDS:
            for arm in (('native','legacy','guard') if (root/f'{label}_{seed}_legacy').exists() else ('native','guard')):
                tag=f'{label}_{seed}_{arm}'
                r,v,a=audit(root/tag)
                if arm!='native':
                    assert details[rows[-1]['run']]['config']==a['config']
                rows.append(r)
                vehicles.extend(v)
                details[tag]=a
                print(tag,r['M_D'],r['M_delay'],r['dynamic_events'],flush=True)
            assert details[rows[-2]['run']]['config']==a['config']
    table(out/'network.csv',rows)
    table(out/'ramp.csv',vehicles)
    (out/'network.json').write_text(json.dumps(details,indent=2)+'\n',newline='\n')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    report(p.parse_args().folder)
