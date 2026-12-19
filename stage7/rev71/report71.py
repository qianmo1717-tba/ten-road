"""Recompute all key comparisons from public archives. Drop no failed runs."""
from scan71 import *
from policy71 import install,DEMAND,ARMS
from config62 import save,sha,encode,SEEDS,POLICIES
from handoff62 import rows
import csv,zipfile
from collections import Counter
from statistics import mean
from itertools import product
from audit7 import csvrows
from measure62 import table

def loadrun(p):
    tag=p.stem
    label,seed,arm=tag.split('_',2)
    q=int(label[4:])
    with zipfile.ZipFile(p) as z:
        def obj(name): return json.loads(z.read(name+'.json'))
        st=obj('summary')
        diag=obj('diag')
        assert diag['fcd']==st['fcd'] and tag==st['run'] and not st['issues']
        vehicles=csvrows(z.read('vehicles.csv'))
        events=csvrows(z.read('events.csv')) if 'events.csv' in z.namelist() else []
        counts=Counter(e['code'] for e in events)
        assert len({r['id'] for r in vehicles})==len(vehicles)
        sources={k:[r for r in vehicles if r['source']==k] for k in 'MRB'}
        assert [len(x) for x in sources.values()]==[q//5,0 if arm=='NORAMP' else 96,q//5]
        assert all(x['status']=='complete' for x in vehicles)
        for k,group in sources.items():
            s=st['stock'][k]
            assert not s['bad_ids'] and not s['balance']
            for field,t in (('begin_stock',120),('end_stock',720)):
                assert sum(float(r['depart'])<t<=float(r['arrival']) for r in group)==s[field]
            for field,col in (('inflow','depart'),('outflow','arrival')):
                assert sum(120<=float(r[col])<720 for r in group)==s[field]
            for r in group:
                assert bool(int(r['counted']))==bool(r['D_tick'] and 600<=int(r['D_tick'])<3600)
        M,R=[sum(int(x['counted']) for x in sources[k]) for k in 'MR']
        cohort=lambda src:sha(encode(sorted((r['id'],r['type'],r['due']) for r in vehicles if r['source'] in src)).encode())
        a=dict(tag=tag,q=q,seed=int(seed),arm=arm,M=M,R=R,flow=6*(M+R),
            delay=mean(float(r['timeLoss']) for r in sources['M']),
            wait=sum(float(r['departDelay']) for r in sources['M']),
            pending720=sum(float(r['due'])<720<=float(r['depart']) for r in sources['M']),
            dynamic=counts['dynamic'],main=sum(x['scope']=='main' and x['code']=='dynamic' for x in events),
            rearM=sum(x['code']=='dynamic' and x['rear'][0]=='M' and x['front'][0]=='R' for x in events),
            static=counts['static'],collisions=len(obj('collisions')),mrm=st.get('mrm'),timeouts=st.get('timeouts'),
            over200=None,failures=len(st.get('failures',[])),updated=st.get('updates',{}).get('updated',0),
            pace=st.get('actions',{}).get('pace71',0),veto=st.get('actions',{}).get('veto71',0),
            cohort=cohort('MRB'),mb=cohort('MB'),input=sha(encode(st['inputs']).encode()),**diag)
        a['ramp_related']=a['dynamic']-a['main']
        cmd={}
        if arm!='NORAMP':
            meta=obj('manifest')
            assert meta['cycles']==7500 and meta['inputs']==st['inputs'] and meta['status']=='completed'
            assert meta['config_hash']==st['config_hash']==sha(encode(POLICIES[arm]).encode())
            assert st['modes']==[[31,1621]] and st['pre']==0 and st['M']['passed']==M and st['R']['passed']==R
            assert abs(a['delay']-st['M']['delay'])<1e-8 and abs(a['wait']-st['M']['outside_s'])<1e-6
            assert st['events']==Counter(e['scope']+'_'+e['code'] for e in events)
            assert st['speed_requests']==st['accepted'] and st['lane_requests']==st['lane_api']
            a['over200']=obj('times')['decision']['over200']
            for r in csvrows(z.read('requests.csv')):
                assert r['vehicle_id'][0]=='R' and r['role'] in ['release','head']
                k=int(r['n']),r['vehicle_id']
                assert k not in cmd
                cmd[k]=(r['speed_request'],r['lane_request'])
        return a,cmd

def network(src,dst):
    install()
    assert read(src/'config.json')=={k:POLICIES[k] for k in ARMS}
    runs,cmd={},{}
    for p in sorted(src.glob('scan*.zip')):
        x,y=loadrun(p)
        k=x['q'],x['seed'],x['arm']
        runs[k],cmd[k]=x,y
    assert len(runs)==36
    table(dst/'runs.csv',list(runs.values()))
    pairs=[]
    for q,s in product(DEMAND,SEEDS):
        ref=q,s,'POST71'
        a=runs[ref]
        assert a['mb']==runs[q,s,'NORAMP']['mb']
        for arm in ARMS[:-1]:
            k=q,s,arm
            b=runs[k]
            assert a['cohort']==b['cohort'] and a['input']==b['input']
            diff=[j for j in sorted(cmd[ref].keys()|cmd[k].keys()) if cmd[ref].get(j)!=cmd[k].get(j)]
            pairs.append(dict(q=q,seed=s,versus=arm,first=diff[0] if diff else '',commands=len(diff),
                same_fcd=int(a['fcd']==b['fcd']),**{'d_'+key:round(a[key]-b[key],8) for key in
                ('flow','M','R','delay','wait','dynamic','ramp_related','static','mrm','brakes','linked')}))
    table(dst/'pairs.csv',pairs)
    old={(int(r['demand']),int(r['seed'])):r for r in rows(HERE.parent/'results/scan.csv')}
    scan=[]
    for s in SEEDS:
        prev=int(old[6500,s]['flow'])
        for q in [*GRID,7500]:
            if q==7500: flow,share=int(old[q,s]['flow']),float(old[q,s]['slow_share'])
            else: flow,share=[runs[q,s,'DET0'][k] for k in ('flow','share')]
            slope=(flow-prev)/250
            scan.append(dict(q=q,seed=s,flow=flow,share=share,slope=slope,screen=int(slope<.5 and share>=.1)))
            prev=flow
    table(dst/'scan.csv',scan)

def local(src,dst):
    with zipfile.ZipFile(src/'local.zip') as z: data=csvrows(z.read('local.csv'))
    assert len(data)==3584
    by={(r['seed'],r['cell'],r['arm']):r for r in data}
    assert len(by)==len(data)
    for r in rows(src/'reselect.csv'):
        assert r['original_trace']==by[r['seed'],r['cell'],'post']['trace']
    with zipfile.ZipFile(HERE.parent/'results/local.zip') as z: old=csvrows(z.read('local.csv'))
    base={(r['seed'],r['stratum']):r for r in old+rows(HERE.parent/'results/roomy.csv') if r['arm']=='B5'}
    results=[]
    switches=[]
    for group in ('old','add','0','1','2'):
        for arm in ('fixed','post','blind','coast'):
            batch=[r for r in data if r['arm']==arm and (('old' if int(r['seed'])<710256 else 'add')
                  if r['cell']=='base' else r['cell'][-1])==group]
            if not batch: continue
            wins=loss=changed=0
            for a in batch:
                key=a['seed'],a['cell']
                b=by[*key,'fixed']
                assert b['initial']==a['initial']
                if group in ('old','0','1'): assert base[key]['snapshot']==a['initial']
                if arm=='post':
                    assert a['actions'].split('/')[0]==b['actions'].split('/')[0]
                    if a['actions']!=b['actions']:
                        assert int(a['updated']) and float(a['gain'])>0
                        switches.append(dict(seed=a['seed'],cell=a['cell'],fixed=b['actions'],post=a['actions'],
                            before=b['merged'],after=a['merged'],mean_deg=a['mean_deg'],gain=a['gain']))
                wins+=a['merged']>b['merged']
                loss+=a['merged']<b['merged']
                changed+=a['actions']!=b['actions']
            results.append(dict(group=group,arm=arm,n=len(batch),vs_fixed=changed,wins=wins,loss=loss,
                 brake=mean(float(r['brake']) for r in batch),unresolved=sum(r['status']=='unresolved' for r in batch),
                 **{k:sum(int(r[k]) for r in batch) for k in ('updated','merged','changed','reselected','overlap','ego_hit','mismatch')}))
    table(dst/'groups.csv',results)
    table(dst/'switches.csv',switches)

def report(src,dst):
    net.verify()
    network(src,dst)
    local(src,dst)

if __name__=='__main__':
    report(HERE/'results',Path(sys.argv[1]))
