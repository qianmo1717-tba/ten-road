"""Reconstruct paired runs from archives, or pack the additional SUMO runs."""
import io,sys,csv,gzip,zipfile,json,hashlib
from collections import Counter,defaultdict
from statistics import mean
from pathlib import Path
from network7 import HERE,BASE,VARIANTS,cfg,setup,verify
from handoff62 import pack,validate_queue
from measure62 import table,read
from capacity7 import DEMANDS, ARMS

def csvrows(data):
    return list(csv.DictReader(io.StringIO(data.decode())))

def extra(root,out,group,arms):
    for seed in cfg.SEEDS:
        key=f'{group}_{seed}_'
        for arm in arms:
            tag=key+arm
            d=root/tag
            st=read(root/'audit'/tag/'summary.json')
            acts=read(d/'actions.json')
            with zipfile.ZipFile(out/(tag+'.zip'),'x') as z:
                for file in ['vehicles.csv','requests.csv','summary.json','events.csv']:
                    pack(z,file,(root/'audit'/tag/file).read_bytes())
                for file in ['manifest.json','handoff.json','times.json']:
                    pack(z,file,(d/file).read_bytes())
                pack(z,'queue_changes.json',cfg.encode(validate_queue(d)))
                pack(z,'checks.json',cfg.encode(dict(cycles=cfg.sha((d/'cycles.gz').read_bytes()),
                    actions=cfg.sha((d/'actions.json').read_bytes()),
                    lag_applied=sum(bool(x.get('lag_used')) for x in acts),
                    lag_fallback=sum(x.get('lag_used') is False for x in acts),
                    bias_abstain=sum(bool(x.get('bias_abstain')) for x in acts))))
def inspect_raw(root62,group,seed,arm):
    tag=f'{group}_{seed}_{arm}'
    folder=root62/'A'/tag
    if group.startswith('scan'): folder=root62/tag
    elif not folder.exists(): folder=root62/'C'/tag
    path=next(folder.glob('v53_step/*/track.xml.gz'))
    digest=hashlib.sha256()
    slow=[]
    lanes=Counter()
    prev={}
    with gzip.open(path,'rb') as f:
        for line in f:
            if b'<timestep ' in line:
                tick=round(float(line.split(b'"')[1])*5)
                if 600<=tick<3600: slow.append(0)
            elif b'<vehicle ' in line:
                digest.update(line)
                if not 600<=tick<3600: continue
                p=line.split(b'"')
                lane=p[11].decode()
                if p[1][:1]!=b'M' or lane[0] not in 'UAT': continue
                speed=float(p[7])
                slow[-1]+=speed<5.
                i=p[1]
                if i in prev and prev[i][0]==tick-1 and prev[i][1]-speed>=.6:
                    # A_0 is the ramp. U_0, A_1 and T_0 are the outer through lane.
                    j=int(lane[2:])-int(lane[0]=='A')
                    lanes[j]+=1
                prev[i]=(tick,speed)
    assert len(slow)==3000 and digest.hexdigest()==read(root62/'audit'/tag/'summary.json')['fcd']
    return dict(run=tag,fcd=digest.hexdigest(),peak=max(slow),share5=sum(n>=5 for n in slow)/3000,
                **{f'brake_{i}':lanes[i] for i in range(-1,5)})

def load(out,key,arm):
    old=arm in cfg.ARMS and not key.startswith('scan')
    path=BASE/'results'/(key+'.zip') if old else out/(key+'_'+arm+'.zip')
    prefix=arm+'/' if old else ''
    with zipfile.ZipFile(path) as z:
        def get(k): return z.read(prefix+k)
        s=json.loads(get('summary.json'))
        meta=json.loads(get('manifest.json'))
        vehicles=csvrows(get('vehicles.csv'))
        requests=csvrows(get('requests.csv'))
        events=csvrows(get('events.csv'))
        s['audit_extra']={} if old else json.loads(get('checks.json'))
    assert s['M']['n']==int(''.join(x for x in key.split('_')[0] if x.isdigit()))//5
    assert s['run']==key+'_'+arm and meta['policy_id']==arm and meta['seed_pair_id']==key
    assert meta['status']=='completed' and meta['cycles']==5100 and s['inputs']==meta['inputs']
    assert s['config_hash']==meta['config_hash']==cfg.sha(cfg.encode(cfg.POLICIES[arm]).encode())
    assert len(vehicles)==len({r['id'] for r in vehicles})
    assert s['events']==Counter(e['scope']+'_'+e['code'] for e in events)
    assert all(r['source']==r['id'][0] and ((r['actual_lanes']!='[]' and float(r['depart'])>=0) or (r['actual_lanes']=='[]' and float(r['depart'])<0 and 'outside' in r['status'])) for r in vehicles)
    for src in 'MRB':
        x=[r for r in vehicles if r['source']==src]
        assert len(x)==s[src]['n']
        times={r['id'] for r in x if r['D_tick'] and 600<=int(r['D_tick'])<3600}
        assert times=={r['id'] for r in x if int(r['counted'])} and len(times)==s[src]['passed']
        if not s['issues']:
            assert abs(mean(float(r['timeLoss']) for r in x)-s[src]['delay'])<1e-8
            assert abs(sum(float(r['departDelay']) for r in x)-s[src]['outside_s'])<1e-8
        st=s['stock'][src]
        counts=[sum(0<=float(r['depart'])<t and (float(r['arrival'])<0 or t<=float(r['arrival'])) for r in x) for t in (120,720)]
        assert counts==[st['begin_stock'],st['end_stock']]
        for k,f in [('inflow','depart'),('outflow','arrival')]:
            assert sum(120<=float(r[f])<720 for r in x)==st[k]
    s['cohort']=cfg.sha(cfg.encode(sorted((r['id'],r['type'],r['due']) for r in vehicles)).encode())
    s['api_error']=s['accepted']!=s['speed_requests'] or s['lane_api']!=s['lane_requests']
    s['commands']=defaultdict(list)
    for r in requests:
        s['commands'][int(r['n'])].append((r['vehicle_id'],r['speed_request'],r['lane_request']))
    s['safe']=not any(s[k] for k in ('events','failures','collisions','api_error','timeouts','mrm'))
    return s,events

def contrast(key,group,a,b):
    x,y=a['commands'],b['commands']
    first=next((n for n in sorted(x.keys()|y.keys()) if x.get(n)!=y.get(n)),None)
    errors=[]
    if a['inputs']!=b['inputs'] or a['cohort']!=b['cohort']: errors.append('inputs')
    for s in (a,b):
        if s['issues'] or s['M']['delay'] is None: errors.append('incomplete')
        if s['modes']!=[[31,1621]]: errors.append('mode')
        if any(x['balance'] or x['bad_ids'] for x in s['stock'].values()): errors.append('stock')
    dm,dr=[a[k]['passed']-b[k]['passed'] for k in 'MR']
    return dict(pair=key,comparison=group,left=a['run'][len(key)+1:],right=b['run'][len(key)+1:],
        reason='|'.join(sorted(set(errors))),first_request=first,
        D_flow=None if errors else 6*(dm+dr),D_M=None if errors else dm,D_R=None if errors else dr,
        D_delay=None if errors else round(a['M']['delay']-b['M']['delay'],9),
        safety='review' if a['safe'] and b['safe'] else 'failed')

def make(out):
    runs,stocks,events,pairs,scan,failures=[],[],[],[],[],[]
    prev={}
    slow={x['run']:x for x in csvrows((out/'slow.csv').read_bytes())}
    for group,demand in [*zip(cfg.DEMAND,(3000,4000,5400)),*(('scan'+str(q),q) for q in DEMANDS)]:
        for seed in cfg.SEEDS:
            key=f'{group}_{seed}'
            bank={}
            for arm in (ARMS if demand>5400 else [*cfg.ARMS,*(VARIANTS if demand==5400 else [])]):
                s,ev=load(out,key,arm)
                bank[arm]=s
                m,r=s['M'],s['R']
                if arm in ('NO_PRE62','DET0'): assert slow[s['run']]['fcd']==s['fcd']
                if arm=='DET0':
                    flow=6*(m['passed']+r['passed'])
                    ratio=(flow-prev[seed][0])/(demand-prev[seed][1]) if seed in prev else None
                    share=float(slow[s['run']]['share5'])
                    scan.append(dict(seed=seed,demand=demand,flow=flow,slope=ratio,slow_share=share,
                        candidate=int(ratio is not None and ratio<.5 and share>=.1)))
                    prev[seed]=flow,demand
                for src,v in s['stock'].items():
                    stocks.append(dict(run=s['run'],source=src,n=s[src]['n'],**v))
                events.extend(dict(run=s['run'],**e) for e in ev)
                failures.extend(dict(run=s['run'],detail=cfg.encode(e)) for e in s['failures'])
                q=s['audit_extra']
                runs.append(dict(run=s['run'],M=m['passed'],R=r['passed'],flow=6*(m['passed']+r['passed']),
                    main_delay=m['delay'],waitM=m['outside_s'],waitR=r['outside_s'],missing=len(s['issues']),outsideM=m['no_entry'],
                    **{k:s['events'].get(k,0) for k in ['ramp_dynamic','extended_dynamic','main_dynamic']},
                    collisions=len(s['collisions']),static=len(s['static']),mrm=s['mrm'],timeouts=s['timeouts'],
                    failed_steps=len(s['failures']),api_error=int(s['api_error']),requests=s['lane_requests'],
                    no_immediate_onset=s['lane_requests']-s['onset'],lag_applied=q.get('lag_applied'),
                    lag_fallback=q.get('lag_fallback'),bias_abstain=q.get('bias_abstain'),cohort=s['cohort']))
            groups=[('E6','NO_PRE62','DET0'),('pre','MIX62','NO_PRE62'),('pre_det','DET62','DET0')]
            if demand>5400: groups=[('supplement','NO_PRE62','DET0')]
            if demand==5400:
                groups+=[('supply','CAPmix','CAPdet'),('bias','BIAS','NO_PRE62'),('lag','LAG','NO_PRE62'),
                         ('no_svo','B2prob','NO_PRE62'),('binary','B3binary','B2prob')]
            for label,left,right in groups:
                pairs.append(contrast(key,label,bank[left],bank[right]))
    for file,x in zip(['runs','stock','events','failures','pairs','scan'],[runs,stocks,events,failures,pairs,scan]):
        table(out/(file+'.csv'),x)
    cfg.save(out/'gate.json',dict(formal_pairs=0,formal_aliases_verified=False,development_seeds=list(cfg.SEEDS),
        formal_safety='not_evaluated',development_safety='failed' if any(x['safety']=='failed' for x in pairs) else 'unchecked',
        candidates=[d for d in (4000,5400,*DEMANDS) if all(r['candidate'] for r in scan if r['demand']==d)],
        invalid_pairs=[x for x in pairs if x['reason']],admission=dict(status="blocked",reasons=["development_safety","aliases","no_confirmatory_seeds"],intervals="data_insufficient"),
        confirmed=dict(total_flow=None,main_count=None,main_delay=None)))

if __name__=='__main__':
    verify()
    setup()
    out=Path(sys.argv[1])
    if len(sys.argv)>2:
        net,old,cap=map(Path,sys.argv[2:])
        if not (out/'slow.csv').exists():
            extra(net,out,'stress5400',VARIANTS)
            table(out/'slow.csv',[inspect_raw(old,group,seed,arm) for group in cfg.DEMAND
                for seed in cfg.SEEDS for arm in ARMS])
        rows=csvrows((out/'slow.csv').read_bytes())
        assert len(rows)==12
        for demand in DEMANDS:
            group='scan'+str(demand)
            extra(cap,out,group,ARMS)
            for seed in cfg.SEEDS:
                for arm in ARMS: rows.append(inspect_raw(cap,group,seed,arm))
        table(out/'slow.csv',rows)
    make(out)
