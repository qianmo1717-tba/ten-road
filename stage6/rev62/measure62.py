"""Read-only audit of all reservations. The stored ID set is never shrunk to successes."""
import argparse
import csv
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean
import xml.etree.ElementTree as ET
from config62 import OLD,ARMS,DEMAND,SEEDS,sha,encode,save,POLICIES
from traffic61 import ORIGIN,inputs,read_types,STEPS
from audit_net import table

LO,HI=600,3600
NA='unchecked'


def read(p):
    return json.loads(p.read_text(encoding='utf8'))


def stock(ids,before,after,entered,left):
    sets=[ids & a for a in (before,after,entered,left)]
    start,end,add,sub=sets
    diff=((start|add)-sub)^end | (sub-(start|add)) | (start&add)
    return dict(begin_stock=len(start),inflow=len(add),outflow=len(sub),end_stock=len(end),
                balance=len(start)+len(add)-len(sub)-len(end),bad_ids=sorted(diff))


def safety(batch,prev,tick,opened,events,counts):
    # Study direction only, including mainline-only pairs. 0.2 s sample, aligned bodies.
    batch.sort()
    hits={}
    for j,(x,i,y,v,l,w,lane,local) in enumerate(batch):
        if j+1==len(batch):
            break
        for z,k,b,u,ll,ww,other,area in batch[j+1:]:
            dx=z-x
            if dx>100:
                break
            dy=b-y
            width=(w+ww)*.5
            if abs(dy)>width+1.2:
                continue
            length=(l+ll)*.5
            gap=dx-length
            scope='main' if i[0]==k[0]=='M' else 'ramp' if local and area else 'extended'
            bound=2+.36*v+1.2*max(0.,v-u)
            errors=[]
            if abs(dy)<=width:
                if gap<bound-1e-8:
                    errors.append(('dynamic',gap,bound))
                if gap<2-1e-8:
                    errors.append(('gap2',gap,2))
                if gap<0:
                    errors.append(('overlap',gap,0))
            if dx<length+12 and i in prev and k in prev:
                px,py=prev[i]
                pz,pb=prev[k]
                if min(dy,pb-py)<=width+.08 and max(dy,pb-py)>=-width-.08:
                    lower=max(0.,min(dx,pz-px))-length-.08
                    if lower<2:
                        errors.append(('sweep',lower,2))
            for code,value,limit in errors:
                key=(scope,code,*sorted((i,k)))
                hits[key]=dict(scope=scope,code=code,start=tick,end=tick,rear=i,front=k,
                        rear_lane=lane,front_lane=other,gap=round(value,4),limit=round(limit,4))
    counts.update({(k[0],k[1]) for k in hits})
    for key in list(opened):
        if key not in hits:
            del opened[key]
    for key,row in hits.items():
        if key not in opened:
            opened[key]=row
            events.append(row)
        opened[key]['end']=tick
    return {i:(x,y) for x,i,y,*_ in batch}


def scan(d,types):
    frames=0
    prev={}
    opened={}
    counts=Counter()
    events=[]
    stocks={}
    vehicle=defaultdict(lambda:dict(first=None,last=None,L1=None,clear=None,D=None,slow=0,
                                    peak=0,static=0,lanes=[],last_y=None,last_v=None))
    digest=hashlib.sha256()
    with gzip.open(d/'track.xml.gz','rb') as fh:
        for raw in fh:
            if b'<timestep ' in raw:
                tick=round(float(raw.split(b'"')[1])*5)
                assert tick==frames
                frames+=1
                batch=[]
                ids=set()
            elif b'<vehicle ' in raw:
                digest.update(raw)
                p=raw.split(b'"')
                assert p[4]==b' y=' and p[10]==b' lane=' and p[8]==b' pos='
                i,lane=p[1].decode(),p[11].decode()
                assert i not in ids
                ids.add(i)
                a=vehicle[i]
                if a['first'] is None:
                    a['first']=tick
                if a['last'] is not None and a['last']+1!=tick:
                    a['gap']=True
                a['last']=tick
                if not a['lanes'] or a['lanes'][-1][1]!=lane:
                    a['lanes'].append((tick,lane))
                if i.startswith('B') or i not in types:
                    continue
                pos,y,v=float(p[9]),float(p[5]),float(p[7])
                _,length,width,_=types[i]
                edge=lane[0]
                if edge=='D' and pos>=500 and a['D'] is None:
                    a['D']=tick
                if i[0]=='R':
                    if a['L1'] is None and y+width/2>-18.75:
                        a['L1']=tick
                    if a['clear'] is None and y-width/2>=-18.75:
                        a['clear']=tick
                    a['slow']=a['slow']+1 if a['L1'] is None and lane=='A_0' and pos>=240 and v<1 else 0
                    a['peak']=max(a['peak'],a['slow'])
                    if v==0 and a['last_v']==0 and min(y,a['last_y'])<-16.875 and abs(y-a['last_y'])>.002:
                        a['static']+=1
                        if a.get('static_end')==tick-1:
                            a['static_event']['end']=tick
                        else:
                            a['static_event']=dict(scope='ramp',code='static',start=tick,end=tick,
                                rear=i,front='-',rear_lane=lane,front_lane='-',gap=0,limit=0)
                            events.append(a['static_event'])
                        a['static_end']=tick
                    a.update(last_y=y,last_v=v)
                local=edge!='K' and not (edge=='U' and pos<550) and not (edge=='D' and pos>150)
                batch.append((ORIGIN.get(edge,1060.)+pos-length/2,i,y,v,length,width,lane,local))
            elif b'</timestep>' in raw:
                if tick in (LO-1,HI-1):
                    stocks[tick]=ids
                prev=safety(batch,prev,tick,opened,events,counts)
    assert frames==STEPS
    return vehicle,events,counts,stocks,digest.hexdigest()


def ledger(d,types,seen,stocks):
    trips={t.get('id'):t.attrib for t in ET.parse(d/'trips.xml').findall('tripinfo')}
    reg=[]
    issues=[]
    ins=set()
    outs=set()
    for i in sorted(types.keys()|trips.keys()|seen.keys()):
        t=trips.get(i,{})
        kind,length,width,due=types.get(i,('unknown',None,None,None))
        a=seen.get(i,{})
        depart=float(t.get('depart',-1))
        arrival=float(t.get('arrival',-1))
        if LO<=round(depart*5)<HI:
            ins.add(i)
        if LO<=round(arrival*5)<HI:
            outs.add(i)
        lanes=a.get('lanes',[])
        edges=''.join(k[0] for _,k in lanes)
        route=''.join(x for j,x in enumerate(edges) if not j or x!=edges[j-1])
        reasons=[]
        if i not in types: reasons.append('unknown_id')
        if not t: reasons.append('missing_trip')
        if depart<0: reasons.append('outside')
        if arrival<0: reasons.append('unfinished')
        if t.get('vaporized'): reasons.append('deleted')
        if int(t.get('rerouteNo','0')): reasons.append('reroute')
        if a.get('gap'): reasons.append('missing_frames')
        if not a or a['first']!=round(depart*5) or a['last']+1!=round(arrival*5):
            reasons.append('frame_clock')
        if route!={'M':'UATDK','R':'RATDK','B':'B'}.get(i[0]): reasons.append('route')
        if t.get('vType')!=kind: reasons.append('type')
        if i[0]!='B' and a.get('D') is None: reasons.append('missing_D')
        if i[0]=='R' and a.get('clear') is None: reasons.append('uncleared')
        if reasons:
            issues.append([i,reasons])
        reg.append(dict(id=i,source=i[0],type=kind,due=due,depart=depart,arrival=arrival,
            departDelay=t.get('departDelay',NA),timeLoss=t.get('timeLoss',NA),
            first_L1=a.get('L1'),clear=a.get('clear'),D_tick=a.get('D'),
            counted=int(a.get('D') is not None and LO<=a['D']<HI),
            static_steps=a.get('static',0),slow_peak=a.get('peak',0),
            status='|'.join(reasons) or 'complete',actual_lanes=encode(lanes)))
    balance={k:stock({i for i in types if i[0]==k},stocks[LO-1],stocks[HI-1],ins,outs) for k in 'MRB'}
    return reg,balance,issues


def receipts(folder,d,types):
    actions=read(folder/'actions.json')
    changes=defaultdict(list)
    for c in ET.parse(d/'changes.xml').findall('change'):
        if c.get('from')=='A_0' and c.get('to')=='A_1':
            changes[c.get('id')].append((round(float(c.get('time'))*5),c.get('reason')))
    modes=set()
    rows=[]
    safety=[]
    for r in actions:
        i,n=r['id'],r['n']
        if r.get('failed') or r.get('reason') in ('deadline','solver_error','timeout') or (
                r.get('immediate',0)<0 and abs(r['y']+3.75)<.02):
            safety.append(dict(id=i,tick=n-1,lane=r['lane'],reason=r['reason'],action=r['action'],
                               failed=r.get('failed',False),immediate=r.get('immediate')))
        if r['target'] is None:
            continue
        modes.add((r['speed_mode'],r['lane_mode']))
        reason=next((v for tick,v in changes[i] if n<=tick<n+20),'')
        rows.append(dict(vehicle_id=i,n=n,role=r['role'],revision=r['version'],lane=r['lane'],
            requested_control=r['action'],speed_request=r['target'],lane_request=r['launch'],
            sumo_accepted=r['sumo_accepted'],speed_api=r['speed_api'],lane_api=r['lane_api'],
            actual_executed=r.get('actual',NA),speed_match=r.get('speed_match',NA),
            lateral_onset=abs(r.get('next_y',r.get('y',0))+3.75)>.02 if r['launch'] else NA,
            change_reason=reason if r['launch'] and reason else NA,
            emergency_override=NA,rejected_reason=r.get('rejected_reason','none')))
    return rows,sorted(modes),safety,changes


def measure(folder,out,old=False):
    d=next((folder/'v53_step').iterdir())
    tag=folder.name
    dest=out/tag
    dest.mkdir(parents=True,exist_ok=False)
    types=read_types(d)
    observed,events,counts,stocks,digest=scan(d,types)
    reg,balance,issues=ledger(d,types,observed,stocks)
    table(dest/'vehicles.csv',reg)
    if events:
        table(dest/'events.csv',events)
    else:
        (dest/'events.csv').write_text('scope,code,start,end,rear,front,rear_lane,front_lane,gap,limit\n')
    collisions=[x.attrib for x in ET.parse(d/'collisions.xml').findall('collision')]
    tally=Counter(e['scope']+'_'+e['code'] for e in events)
    stats=dict(run=tag,fcd=digest,inputs=inputs(d),stock=balance,issues=issues,collisions=collisions,
               events=tally,dynamic_steps=counts['ramp','dynamic'],
               static=[r['id'] for r in reg if r['static_steps']],slow10=sum(r['slow_peak']>=50 for r in reg))
    if old:
        ref=read(OLD/'results/network.json')[tag]
        assert ref['fcd_rows_sha256']==digest and ref['config']==inputs(d)
    else:
        meta=read(folder/'manifest.json')
        arm=meta['policy_id']
        assert meta['status']=='completed' and meta['inputs']==inputs(d)
        assert meta['config_hash']==sha(encode(POLICIES[arm]).encode())
        rows,modes,failures,changes=receipts(folder,d,types)
        for r in rows:
            r.update(policy_id=arm,seed_pair_id=meta['seed_pair_id'])
        table(dest/'requests.csv',rows)
        actual=[r for r in rows if r['speed_request']>=0]
        launched=[r for r in actual if r['lane_request']]
        controls=read(folder/'actions.json')
        stats.update(config_hash=meta['config_hash'],modes=modes,failures=failures,
           speed_requests=len(actual),accepted=sum(r['speed_api']=='ok' for r in actual),
           match=sum(r['speed_match'] is True for r in actual),lane_requests=len(launched),
           lane_api=sum(r['lane_api']=='ok' for r in launched),
           onset=sum(r['lateral_onset'] for r in launched),
           traci_ids=len({r['vehicle_id'] for r in launched if 'traci' in r['change_reason']}),
           pre=sum(r['role']=='second' for r in actual),
           mrm=sum(r.get('failed',False) for r in controls),
           timeouts=sum(r.get('reason') in ('deadline','timeout') for r in controls),
           actions=Counter(r['action'] for r in controls),
           updates=Counter(r['reason'] for r in read(folder/'handoff.json')['updates']),
           static_causes={i:changes[i] for i in stats['static']})
    for prefix in 'MRB':
        cohort=[r for r in reg if r['source']==prefix]
        valid=all(r['status']=='complete' for r in cohort) and len(cohort)>0
        stats[prefix]=dict(n=len(cohort),passed=sum(r['counted'] for r in cohort),
               delay=mean(float(r['timeLoss']) for r in cohort) if valid else None,
               outside_s=sum(float(r['departDelay']) for r in cohort) if valid else None,
               waiting_n=sum(r['depart']>r['due'] for r in cohort if r['due'] is not None),
               no_entry=sum(r['depart']<0 for r in cohort),unfinished=sum(r['arrival']<0 for r in cohort))
    save(dest/'summary.json',stats)
    return tag,len(issues),stats['static'],stats['events']['ramp_dynamic']


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--extra',action='store_true')
    args=p.parse_args()
    if not __debug__: raise RuntimeError('enable assertions')
    args.out.mkdir(parents=True,exist_ok=args.extra)
    for label in DEMAND:
        for seed in SEEDS:
            tag=f'{label}_{seed}_'
            if args.baseline:
                print(measure(args.baseline/(tag+'guard'),args.out,True),flush=True)
            for arm in (('DET0',) if args.extra else ARMS):
                print(measure(args.root/(tag+arm),args.out),flush=True)
