"""B06 BASE only. Python 3.12 Windows, rev76 restored, full three-thousand second runs."""
from pathlib import Path
import sys,os,json,hashlib,subprocess,csv,time,collections,statistics
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True,exist_ok=False)
os.chdir(ROOT/'v22')
sys.path.insert(0,str(Path.cwd()))
from road import read,write,sha,flow,header
import engine
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
meta=json.loads((ROOT/'archive/manifest.json').read_bytes())['files']
for k in ['v21/VORG.cs','v21/scan.cs','v22/engine.py','v22/fit.py','v22/road.py','v22/reference.csv','v22/weights/0_scale.npz','v22/weights/0_T04SVO_Transformer_11.pt','work/plan76b/runs.csv']:
    assert sha(ROOT/k)==meta[k]['sha256'],k
for name in ['VORG','scan']:
    subprocess.run([str(csc),'/nologo','/optimize+','/out:'+str(OUT/(name+'.exe')),str(ROOT/'v21'/(name+'.cs'))],check=True)
subprocess.run([str(OUT/'VORG.exe'),'test'],check=True,cwd=OUT)
refs={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in read('reference.csv')}
def audit(d,r,req):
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
            if not a<=cross[x['id']]<=a+600:unresolved+=1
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
    assert int(sw['frames'])==30000 and float(st['time'])==3000 and b==len(req)
    return dict(run_id=r['run_id'],input_hash=sha(OUT/'5400_765001_480.csv'),policy_hash=sha(ROOT/'v21/VORG.cs'),
        reserved=b,entered=e,departed=z,n_ap=len(ap),fail=fail,n_main=len(delays),n_exit=out,miss=miss,unresolved=unresolved,
        L=statistics.mean(ap) if ap else None,Q=2*passed,W=statistics.mean(delays),E=100*miss/out,E_hi=100*(miss+unresolved)/out,
        events=int(st['events']),timeout=int(st['timeout']),peak_ms=float(st['peak_ms']),sweep=safety,margin=float(sw['min_margin']),checks=int(sw['checks']),states=sha(d/'states.bin'))
plan=[x for x in read(ROOT/'work/plan76b/runs.csv') if x['batch']=='STRESS' and x['seed']=='765001' and x['case']=='BASE']
assert len(plan)==2 and {x['strategy'] for x in plan}=={'S000','S111'}
results=[]
for r in sorted(plan,key=lambda r:r['strategy']):
    assert r['phase']=='DEV' and r['M4_info']==r['M5_info']=='C2'
    req=sorted(flow(765001,5400,'M',r)+flow(765001,480,'R',r),key=lambda a:a[9])
    if results:assert req==first
    first=req
    src=OUT/'5400_765001_480.csv'
    if not src.exists():write(src,header('reservations')+['initial_lane','private_theta','event_seed'],req)
    d=OUT/r['strategy'];d.mkdir()
    (d/'frames.txt').write_text('30000')
    (d/'config.json').write_text(json.dumps(r,indent=2))
    cmd=[str(OUT/'VORG.exe'),'-','-',str(src),'0.1','3000',r['strategy'][1:],r['seed']]
    with (d/'log.txt').open('wb') as f:
        assert engine.execute(cmd,d,os.environ.copy(),f).returncode==0
        subprocess.run([str(OUT/'scan.exe'),str(d)],stdout=f,check=True)
    rec=audit(d,r,req)
    print(rec,flush=True);results.append(rec)
    (d/'result.json').write_text(json.dumps(rec,indent=2))
write(OUT/'base.csv',list(results[0]),[list(r.values()) for r in results])
