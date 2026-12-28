"""Independent B06 readback. Pass the work directory with stress01 and b06*/case_seed blocks."""
from pathlib import Path
import sys,hashlib,statistics as st,collections as co,csv,json,math,io,gzip
from variants import generate
if not __debug__:raise RuntimeError('assertions required')
here=Path(__file__).resolve().parent
root=here.parents[1]
work=Path(sys.argv[1]).resolve()
dest=Path(sys.argv[2]).resolve()
dest.mkdir(parents=True,exist_ok=True)
def read(p):
    with p.open(encoding='utf8-sig'.replace('utf8','utf-8'),newline='') as f:return list(csv.DictReader(f))
def write(name,rows,keys=None):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,keys or list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    b=out.getvalue().encode()
    (dest/name).write_bytes(gzip.compress(b,mtime=0) if name.endswith('.gz') else b)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def outcohort(r):
    return 600<=float(r['request'])<2400
plan=root/'work/plan76b'
expected={r['run_id']:r for r in read(plan/'runs.csv') if r['batch']=='STRESS'}
ref={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in read(root/'v22/reference.csv')}
blocks=[work/'stress01']+[f.parent for f in sorted(work.glob('b06*/*/pair.csv'))]
ledger=[];results=[];timeouts=[];unresolved=[];checks=[];archive=[];delta=[];latency=[];aprows=[]
def collect(block):
    first=block.name=='stress01'
    pair=read(block/('base.csv' if first else 'pair.csv'))
    assert len(pair)==2 and len({x['input_hash'] for x in pair})==1
    for x in pair:
        u=x['run_id'];r=expected[u];strategy=r['strategy'];case=r['case'];seed=r['seed']
        d=block/strategy
        assert json.loads((d/'config.json').read_bytes())==r
        fn=block/('5400_'+seed+'_'+r['q_ramp']+'.csv')
        assert sha(fn)==x['input_hash']
        if not first:
            for k in ('VORG','scan'):
                code=generate((root/'v21'/(k+'.cs')).read_text(encoding='utf8'),k,r)
                assert hashlib.sha256(code.encode()).hexdigest()==sha(block/(k+'.cs'))==x['policy_hash' if k=='VORG' else 'scanner']
        else:assert x['policy_hash']==sha(root/'v21/VORG.cs')
        def table(k):return read(d/(k+'.csv'))
        stat=table('stat')[0];extra=table('extra')[0];rb=table('rollback')
        assert float(stat['time'])==3000 and int(extra['frames'])==round(3000/float(r['step_s']))
        assert not table('events') and all(float(stat[k])==0 for k in 'events stationary terminal_s gap body illegal brake jerk solid taper collide teleport orphan'.split()),u
        assert all(int(extra[k])==0 for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper'.split()) and float(extra['min_margin'])>0,u
        assert len(rb)==int(stat['timeout'])==int(x['timeout'])
        cars=table('cars');by={v['id']:v for v in cars}
        assert len(cars)==len(by)==int(x['reserved'])==len(read(fn))
        assert int(x['entered'])==sum(float(v['enter'])>=0 for v in cars)
        assert int(x['departed'])==sum(float(v['arrival'])>=0 for v in cars)
        stats={};obs=[v for v in cars if outcohort(v)]
        for name in ('HP','HT','AP','AT'):
            sub=[v for v in obs if v['type']==name]
            stats[name+'_n']=len(sub)
            stats[name+'_not_entered']=sum(float(v['enter'])<0 for v in sub)
            stats[name+'_entry_wait']=st.mean(min(600,float(v['enter'])-float(v['request'])) if float(v['enter'])>=0 else 600 for v in sub) if sub else ''
        ap=[];main=[];exits=miss=un=fail=0
        nose={v['id']:float(v['t']) for v in table('extra_nose')}
        for v in obs:
            t=float(v['request']);i=v['id']
            if v['dest']=='X':
                exits+=1;z=nose[i]
                if not t<=z<=t+600:
                    assert z==-1 or z>t+600
                    un+=1
                    unresolved.append(dict(run_id=u,id=i,source=v['src'],type=v['type'],request=t,nose=z,final_x=v['final_x'],reason='late' if z>0 else 'not_observed'))
                else:miss+=int(v['exited']=='0')
            if v['src']=='M':
                end=float(v['pass']) if v['dest']!='X' else float(v['arrival']) if v['exited']=='1' else -1
                main.append(max(0,(end-t if t<=end<=t+600 else 600)-ref[v['type'],v['dest'],v['source_lane']]))
            elif v['type']=='AP':
                m=float(v['merge']);ok=t<=m<=t+600
                ap.append(m-t if ok else 600);fail+=int(not ok)
                aprows.append(dict(run_id=u,id=i,t=t,entered=v['enter'],merged=m,capped=ap[-1]))
        q=sum(v['src']=='M' and v['dest']!='X' and 600<=float(v['pass'])<2400 for v in cars)
        for k,a in dict(n_ap=len(ap),fail=fail,n_main=len(main),n_exit=exits,miss=miss,unresolved=un,Q=2*q,W=st.mean(main),E=100*miss/exits,E_hi=100*(miss+un)/exits).items():
            assert math.isclose(float(x[k]),a,abs_tol=1e-8),(u,k,x[k],a)
        assert (ap and math.isclose(float(x['L']),st.mean(ap))) or (case=='AV0' and not ap and not x['L'])
        for v in rb:
            dec=next(k for k in table('tree') if k['t']==v['t'] and k['id']==v['id'])
            assert float(v['ms'])>200 and float(v['fallback'])<=-1 and abs(float(v['fallback'])-float(dec['advice']))<.0001
            car=by[v['id']]
            timeouts.append(dict(run_id=u,**v,merged=car['merge'],request=car['request'],min_margin=car['min_margin']))
        ms=table('requests_log')
        ctr=co.Counter(y['action'] for y in ms)
        stats.update({k:ctr[k] for k in ('lost','refused','blocked','unsafe','speed','lateral','busy','space','recheck')})
        if case=='DELAY04':
            msgs=table('latency')
            commands={(v['t'],v['id'],v['reason']) for v in table('commands')}
            speeds={(v['t'],v['id']) for v in table('speeds')}
            for v in msgs:
                if v['receive']:assert abs(float(v['receive'])-float(v['send'])-.4)<1e-6
                else:assert v['outcome']=='terminal'
                if v['issue']:
                    assert v['issue']==v['receive']
                    if v['outcome']=='speed':assert (v['issue'],v['target']) in speeds
                    else:assert (v['issue'],v['target'],v['scheme']) in commands
                latency.append(dict(seed=seed,**v))
        qrows=table('queue')
        assert len(qrows)==3000
        stats.update(max_pending=max(int(a['main_pending']) for a in qrows),ramp_max=max(int(a['ramp_pending']) for a in qrows),stress_frames=extra['stress_frames'],worst_pair=extra['pair_step'],frames=extra['frames'])
        for f in sorted(d.iterdir()):
            if f.is_file() and f.suffix in ('.csv','.bin','.json','.txt') and f.name!='log.txt':
                archive.append(dict(run_id=u,file=f.name,bytes=f.stat().st_size,sha256=x['states'] if f.name=='states.bin' else sha(f)))
        for k in ['scanner','case','seed','strategy','alarm']:x.pop(k,None)
        ledger.append(dict(case=case,seed=seed,strategy=strategy,**x,**stats))
        results.append(dict(run_id=u,attempt=1,status='COMPLETE',input_hash=x['input_hash'],policy_hash=x['policy_hash'],actual_end_s=3000,n_ap=len(ap),sum_capped_s=sum(ap),n_merge=len(ap)-fail,n_main=len(main),sum_delay_s=sum(main),main_pass=q,n_exit=exits,n_miss=miss,n_unresolved=un,n_safety=0,n_timeouts=len(rb),n_unverified=0,audit_path=d.relative_to(work).as_posix()))
    a,b=ledger[-2:]
    assert a['strategy']=='S000' and b['strategy']=='S111' and all(a[k]==b[k] for k in ('case','seed','n_ap','n_main','n_exit','input_hash'))
    diff={k:float(b[k])-float(a[k]) if a[k] else '' for k in ['L','Q','W','E','E_hi']}
    delta.append(dict(case=case,seed=seed,**diff,unresolved=sum(int(z['unresolved']) for z in (a,b)),timeouts=sum(int(z['timeout']) for z in (a,b)),E_low_bound=float(b['E'])-float(a['E_hi']),E_high_bound=float(b['E_hi'])-float(a['E'])))
for block in blocks:
    try:collect(block)
    except Exception:
        print('CHECK',block.name);raise
print('runs',len(ledger),'timeouts',len(timeouts),'censored',len(unresolved),'latency',len(latency))
if len(sys.argv)>3:sys.exit()
assert set(expected)=={x['run_id'] for x in results} and len(results)==156
for seed in ('765001','765002','765003'):
    for arm in ('S000','S111'):
        sub=[x for x in ledger if x['seed']==seed and x['strategy']==arm and x['case'].startswith('MSG0_')]
        assert len(sub)==3 and len({x['states'] for x in sub})==1
write('results.csv',results);write('runs.csv',ledger);write('pairs.csv',delta)
write('timeouts.csv',timeouts);write('unresolved.csv.gz',unresolved)
write('inventory.csv.gz',archive);write('latency.csv.gz',latency);write('ap.csv.gz',aprows)
