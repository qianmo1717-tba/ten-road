"""Audit both repeats before releasing paired tables. Keep developer raw frames local."""
import argparse
import csv
import gzip
import json
import shutil
import zipfile
from collections import Counter,defaultdict
from pathlib import Path
from config62 import DEMAND,SEEDS,ARMS,protocol,encode,sha,save
from measure62 import read,table
from paired62 import contrast,evaluate


def rows(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def same(a,b):
    data=a.read_bytes()
    if data!=b.read_bytes():
        raise ValueError('rerun differs: '+a.parent.name+'/'+a.name)
    return sha(data)


def validate_queue(folder):
    commands=defaultdict(list)
    for r in read(folder/'actions.json'):
        if r['target'] is not None:
            commands[r['n']].append(r)
    previous=()
    changes=[]
    with gzip.open(folder/'cycles.gz','rt') as f:
        for n,line in enumerate(f,1):
            rec=json.loads(line)
            assert rec['n']==n
            if rec['queue'] is None:
                assert n==5100 and not rec['commands']
                continue
            q=rec['queue']
            entries=q['entries']
            ids=[v['id'] for v in entries]
            assert sum(v['search_owner'] for v in entries)==int(bool(ids))
            assert q['as_of_step']==2*n and len(ids)==len(set(ids))
            assert all(v['rank']==j+1 and v['search_owner']==(j==0) for j,v in enumerate(entries))
            assert all(x['x']>=y['x'] for x,y in zip(entries,entries[1:]))
            if tuple(ids[:2])!=previous:
                changes.append(dict(n=n,version=q['revision'],entries=entries[:2]))
                previous=tuple(ids[:2])
            assert sum(r['launch'] for r in commands[n])<=1
            for r in commands[n]:
                if r['role']=='release': continue
                j=int(r['role']=='second')
                assert ids[j]==r['id'] and r['version']==q['revision']
                assert entries[j]['type'].endswith('A') and entries[j]['x']>=-100
                if j:
                    assert not r['launch'] and -3.50001<=(r['target']-r['v'])/.2<=1.00001
    assert n==5100
    return changes


def decision_diff(left,right):
    def steps(folder):
        a=defaultdict(list)
        for r in read(folder/'actions.json'):
            if r['target'] is not None:
                a[r['n']].append((r['id'],r['target'],r['launch']))
        return a
    x,y=steps(left),steps(right)
    keys=sorted(set(x)|set(y))
    first=next((n for n in keys if x[n]!=y[n]),None)
    return dict(first_request_n=first,left=encode(x[first]),right=encode(y[first]))


def pack(z,name,data):
    z.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)


def release(root,out):
    out.mkdir(parents=True,exist_ok=False)
    save(out/'protocol.json',protocol())
    same(root/'L3/local.csv',root/'L4/local.csv')
    shutil.copyfile(root/'L3/local.csv',out/'local.csv')
    local=rows(out/'local.csv')
    assert len(local)==200 and sum(bool(r['fail']) for r in local if r['group']=='original')==13
    pairs=[]
    summary=[]
    incidents=[]
    historical=[]
    stock=[]
    times={}
    repeat={}
    for demand in DEMAND:
        for seed in SEEDS:
            key=f'{demand}_{seed}'
            arms={}
            dirs={}
            regress=[]
            with zipfile.ZipFile(out/(key+'.zip'),'x') as z:
                for arm in ['guard',*ARMS]:
                    tag=key+'_'+arm
                    d=root/'audit'/tag
                    st=read(d/'summary.json')
                    arms[arm]=st
                    events=rows(d/'events.csv')
                    for ev in events:
                        incidents.append(dict(run=tag,**ev))
                    if arm=='guard':
                        regress=[e for e in events if e['scope']=='ramp' and e['code'] in ('dynamic','static')]
                        pack(z,'guard/events.csv',(d/'events.csv').read_bytes())
                        continue
                    extra=arm=='DET0' and not (root/'A'/tag).exists()
                    f=root/('C' if extra else 'A')/tag
                    g=root/('D' if extra else 'B')/tag
                    dirs[arm]=f
                    meta=read(f/'manifest.json')
                    assert meta['seed']==seed and meta['demand']==demand and meta['initial_vehicles']==[]
                    assert meta['inputs']==arms['guard']['inputs'] and st['modes']==[[31,1621]]
                    assert meta['config_hash']==sha(encode(protocol()['development'][arm]).encode())
                    check={k:same(f/k,g/k) for k in ('cycles.gz','manifest.json','handoff.json','actions.json')}
                    for k in ('vehicles.csv','requests.csv','events.csv','summary.json'):
                        check[k]=same(d/k,root/'auditB'/tag/k)
                        pack(z,arm+'/'+k,(d/k).read_bytes())
                    for k in ('manifest.json','handoff.json'):
                        pack(z,arm+'/'+k,(f/k).read_bytes())
                    handoff=validate_queue(f)
                    pack(z,arm+'/queue_changes.json',encode(handoff))
                    check['fcd']=st['fcd']
                    repeat[tag]=check
                    times[tag]=[read(h/'times.json') for h in (f,g)]
                    v=rows(d/'vehicles.csv')
                    st['cohort']=sha(encode([(r['id'],r['type'],r['due']) for r in v]).encode())
                    st['api_failure']=st['accepted']!=st['speed_requests'] or st['lane_api']!=st['lane_requests']
                    m,r=st['M'],st['R']
                    for src,rec in st['stock'].items():
                        stock.append(dict(run=tag,source=src,scheduled=st[src]['n'],**rec))
                    ec=st['events']
                    summary.append(dict(run=tag,M=m['passed'],R=r['passed'],flow=6*(m['passed']+r['passed']),
                        main_delay=m['delay'],entry_main_s=m['outside_s'],entry_ramp_s=r['outside_s'],
                        ramp_dynamic=ec.get('ramp_dynamic',0),main_dynamic=ec.get('main_dynamic',0),
                        extended_dynamic=ec.get('extended_dynamic',0),static_cars=len(st['static']),
                        collisions=len(st['collisions']),gap2=sum(n for k,n in ec.items() if k.endswith('_gap2')),
                        sweep=sum(n for k,n in ec.items() if k.endswith('_sweep')),
                        incomplete=len(st['issues']),updated=st['updates'].get('updated',0),changes=len(handoff),
                        mrm_ids=len({x['id'] for x in st['failures'] if x['failed']}),
                        **{k:st[k] for k in ('speed_requests','accepted','match','lane_requests','lane_api',
                                          'onset','traci_ids','pre','mrm','timeouts','slow10')}))
                    for ev in regress:
                        matching=[e['start'] for e in events if e['scope']=='ramp' and e['code']==ev['code']
                              and {ev['rear'],ev['front']}=={e['rear'],e['front']}]
                        historical.append(dict(seed_pair_id=key,arm=arm,code=ev['code'],rear=ev['rear'],
                              front=ev['front'],original_tick=ev['start'],same_ids_again=encode(matching)))
                for a,b in [('MIX62','DET62'),('NO_PRE62','DET0'),('MIX62','NO_PRE62'),('DET62','DET0')]:
                    delta=contrast(key,a,b,arms[a],arms[b])
                    pairs.append(dict(**delta,seed=seed,demand_group=demand,
                                      **decision_diff(dirs[a],dirs[b])))
    assert len(historical)==96
    for name,data in [('runs',summary),('pairs',pairs),('stock',stock),('events',incidents),('regressions',historical)]:
        table(out/(name+'.csv'),data)
    save(out/'repeat.json',repeat)
    save(out/'timing.json',times)
    save(out/'eligibility.json',evaluate([r for r in pairs if r['policy_id']=='NO_PRE62'],[],SEEDS))
    print('verified',len(repeat),'double runs and',len(local),'double local conditions')


if __name__=='__main__':
    if not __debug__: raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    release(args.root,args.out)
