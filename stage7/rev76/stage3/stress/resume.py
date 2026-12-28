"""B06 paired development blocks. Windows x64/Python 3.12. Never edit frozen files."""
import concurrent.futures as cf, threading, math
from variants import generate
if not __debug__:raise RuntimeError('Assertions must be enabled')
from pathlib import Path
import sys,os,json,hashlib,subprocess,csv,time,collections,statistics
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True,exist_ok=True)
os.chdir(ROOT/'v22')
sys.path.insert(0,str(Path.cwd()))
from road import read,write,sha,flow,header
import engine
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
meta=json.loads((ROOT/'archive/manifest.json').read_bytes())['files']
for k in ['v21/VORG.cs','v21/scan.cs','v22/engine.py','v22/fit.py','v22/road.py','v22/reference.csv','v22/weights/0_scale.npz','v22/weights/0_T04SVO_Transformer_11.pt','work/plan76b/runs.csv']:
    assert sha(ROOT/k)==meta[k]['sha256'],k

globalroot=OUT
refs={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in read('reference.csv')}
def audit(d,r,req,src,policy):
    get=lambda k:read(d/(k+'.csv'))
    st=get('stat')[0];sw=get('extra')[0]
    cars=get('cars');queue=get('queue')
    assert len(cars)==len(req)==len({u['id'] for u in cars}) and len(queue)==3000
    entered=collections.Counter();gone=collections.Counter();booked=collections.Counter()
    cross={x['id']:float(x['t']) for x in get('extra_nose')}
    delays=[];ap=[];out=miss=unresolved=passed=fail=0
    for x in cars:
        a,e,p,g,end=map(float,[x[k] for k in ['request','enter','pass','merge','arrival']])
        row=req[int(x['index'])]
        assert (x['id'],x['src'],x['dest'],x['type'],a)==(*row[2:6],row[9])
        import math
        booked[math.ceil(a)]+=1
        if e>=0:entered[math.ceil(e)]+=1
        if end>=0:gone[math.ceil(end)]+=1
        main=x['src']=='M';ex=x['dest']=='X'
        passed+=int(600<=p<2400 and main and not ex)
        if not 600<=a<2400:continue
        if ex:
            out+=1
            if not a<=cross.get(x['id'],-1)<=a+600:unresolved+=1
            elif x['exited']=='0':miss+=1
        if main:
            finish=(end if x['exited']=='1' else -1) if ex else p
            delays.append(max(0,(min(600,finish-a) if finish>=a else 600)-refs[x['type'],x['dest'],x['source_lane']]))
        elif x['type']=='AP':
            ap.append(g-a if a<=g<=a+600 else 600)
            fail+=int(not a<=g<=a+600)
    b=e=z=0
    for j,q in enumerate(queue,1):
        b+=booked[j];e+=entered[j];z+=gone[j]
        assert int(q['t'])==j and b==e+int(q['main_pending'])+int(q['ramp_pending']) and e==z+int(q['active'])
    safety=sum(int(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper'.split())
    assert int(sw['frames'])==round(3000/float(r['step_s'])) and float(st['time'])==3000 and b==len(req)
    return dict(run_id=r['run_id'],input_hash=sha(src),policy_hash=sha(policy),
        reserved=b,entered=e,departed=z,n_ap=len(ap),fail=fail,n_main=len(delays),n_exit=out,miss=miss,unresolved=unresolved,
        L=statistics.mean(ap) if ap else None,Q=2*passed,W=statistics.mean(delays),E=100*miss/out,E_hi=100*(miss+unresolved)/out,
        events=int(st['events']),timeout=int(st['timeout']),peak_ms=float(st['peak_ms']),sweep=safety,margin=float(sw['min_margin']),checks=int(sw['checks']),states=sha(d/'states.bin'))

plan=[x for x in read(ROOT/'work/plan76b/runs.csv') if x['batch']=='STRESS']
assert len(plan)==156 and all(x['phase']=='DEV' and x['M4_info']==x['M5_info']=='C2' and x['seed'] in ('765001','765002','765003') for x in plan)
stop=threading.Event()
def pair(key):
    if stop.is_set():return
    case,seed=key
    block=globalroot/(case+'_'+str(seed))
    block.mkdir()
    rows=sorted([r for r in plan if (r['case'],int(r['seed']))==key],key=lambda r:r['strategy'])
    assert [r['strategy'] for r in rows]==['S000','S111']
    assert all(rows[0][k]==rows[1][k] for k in rows[0] if k not in ['run_id','strategy','S1','S2','S3','l3_rule'])
    r=rows[0]
    q=int(r['q_ramp'])
    src=block/f'5400_{seed}_{q}.csv'
    for name in ('VORG','scan'):
        code=generate((ROOT/'v21'/(name+'.cs')).read_text(encoding='utf8'),name,r)
        policy=block/(name+'.cs')
        policy.write_bytes(code.encode())
        with (block/(name+'.build')).open('wb') as log:
            subprocess.run([str(csc),'/nologo','/optimize+','/out:'+str(block/(name+'.exe')),str(policy)],stdout=log,stderr=log,check=True)
    subprocess.run([str(block/'VORG.exe'),'test'],check=True,cwd=block)
    results=[]
    for r in rows:
        req=sorted(flow(seed,5400,'M',r)+flow(seed,q,'R',r),key=lambda a:a[9])
        if results:assert req==first
        else:
            first=req
            write(src,header('reservations')+['initial_lane','private_theta','event_seed'],req)
        d=block/r['strategy'];d.mkdir()
        (d/'frames.txt').write_text(str(round(3000/float(r['step_s']))))
        (d/'config.json').write_text(json.dumps(r,indent=2))
        cmd=[str(block/'VORG.exe'),'-','-',str(src),r['step_s'],'3000',r['strategy'][1:],str(seed)]
        print('START',r['run_id'],time.ctime(),flush=True)
        with (d/'log.txt').open('wb') as f:
            assert engine.execute(cmd,d,os.environ.copy(),f).returncode==0
            subprocess.run([str(block/'scan.exe'),str(d)],stdout=f,stderr=f,check=True)
        rec=audit(d,r,req,src,block/'VORG.cs')
        rec.update(scanner=sha(block/'scan.cs'),case=case,seed=seed,strategy=r['strategy'])
        st=read(d/'stat.csv')[0]
        rec['alarm']=any(float(st[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper timeout collide teleport orphan'.split()) or bool(rec['sweep'] or rec['unresolved'] or rec['margin']<=0 or rec['peak_ms']>200)
        results.append(rec)
        (d/'result.json').write_text(json.dumps(rec,indent=2))
        print('DONE',case,seed,r['strategy'],rec['alarm'],rec['L'],rec['Q'],rec['E'],time.ctime(),flush=True)
        if rec['alarm'] and (not rec['unresolved'] or rec['sweep'] or rec['margin']<=0 or rec['peak_ms']>200 or any(float(st[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper timeout collide teleport orphan'.split())):stop.set()
    assert results[0]['input_hash']==results[1]['input_hash']
    write(block/'pair.csv',list(results[0]),[list(x.values()) for x in results])
def guarded(k):
    try:pair(k)
    except Exception:
        stop.set()
        import traceback
        traceback.print_exc()
        raise
if __name__=='__main__':
    cases=sys.argv[2].split(',')
    keys=[(c,i) for i in map(int,sys.argv[3].split(',')) for c in cases if not (c=='BASE' and i==765001) and not any(globalroot.parent.glob(f'b06*/{c}_{i}/pair.csv'))]
    assert keys and len(set(keys))==len(keys)
    with cf.ThreadPoolExecutor(max_workers=int(sys.argv[4])) as pool:list(pool.map(guarded,keys))
    if stop.is_set():raise RuntimeError('Review block before dispatch')
