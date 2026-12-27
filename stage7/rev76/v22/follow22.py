from common import *
import inspect,road,shutil
def prep():
 scope=vars(road).copy()
 exec(inspect.getsource(road.flow).replace('v>=3000','v>=4500'),scope)
 Path('long').mkdir(exist_ok=True)
 for q,s,w in groups:
  if w!='HOMO':continue
  p=Path('long')/request(q,s).name
  a=sorted([x for m,k in [('M',q),('R',480)] for x in scope['flow'](s,k,m,cfg[uid(q,s)])],key=lambda v:v[9])
  write(p,road.header('reservations')+['initial_lane','private_theta','event_seed'],a)
  assert p.read_bytes().startswith(request(q,s).read_bytes())
def unresolved(d):
 z={x['id']:float(x['t']) for x in read(d/'extra_nose.csv')}
 return [dict(**x,nose=z[x['id']]) for x in read(d/'cars.csv') if x['dest']=='X' and 600<=float(x['request'])<2400 and not 0<=z[x['id']]<=float(x['request'])+600]
def extend(d):
 import engine
 rec=json.loads((d/'record.json').read_text());n=rec['n_unresolved']
 if not n:return
 a=unresolved(d);assert n==len(a)
 e=Path('extra')/rec['study_id']
 if all(x['nose']>=0 for x in a):return
 if (e/'proof.json').exists():return
 q,s,w,_=rec['study_id'].split('_');q=int(q);s=int(s)
 assert not rec['n_timeouts']
 f=Path('long')/request(q,s).name
 if not (e/'stat.csv').exists():
  e.mkdir(parents=True)
  # Append a separate assignment for future arrivals. Do not re-rank the first 3000 seconds.
  tab=read(d/'truth.csv');existing={r['id'] for r in tab}
  future=[x for x in read(f) if x['drive']=='H' and x['vehicle_id'] not in existing]
  future.sort(key=lambda x:float(x['private_theta']))
  def g(t):return 7*math.sin(math.radians(t))-3*math.cos(math.radians(t))
  for i,x in enumerate(future):
   h={'HOMO':22.5,'BIMODAL':0 if i<(len(future)+s%2)//2 else 45,'UNIF':float(x['private_theta'])}[w]
   p=1/(1+math.exp(g(22.5)-g(h)))
   tab.append(dict(id=x['vehicle_id'],type=x['type'],source=x['source'],theta=h,p=p,cut=math.ceil(p*2147483647)))
  save(e/'truth.csv',tab)
  (e/'response.txt').write_text(''.join(x['id']+','+str(x['cut'])+'\n' for x in tab))
  assert (e/'response.txt').read_bytes().startswith((d/'response.txt').read_bytes())
  shutil.copyfile(d/'remove.txt',e/'remove.txt')
  (e/'frames.txt').write_text('45000')
  cmd=[str(Path('Probe.exe').resolve()),'-','-',str(f.resolve()),'0.1','4500','111',str(s)]
  with (e/'output.log').open('w') as log:
   p=engine.execute(cmd,e,os.environ.copy(),log);assert p.returncode==0
   subprocess.run(['./scan.exe',str(e)],stdout=log,stderr=log,check=True)
 nbytes=(d/'states.bin').stat().st_size;h=hashlib.sha256()
 with (e/'states.bin').open('rb') as fh:
  while nbytes:
   b=fh.read(min(nbytes,1048576));assert b;h.update(b);nbytes-=len(b)
 assert rec['states']==h.hexdigest(),d
 z=read(e/'stat.csv')[0];sw=read(e/'extra.csv')[0]
 flag=sum(float(z[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper collide teleport orphan timeout'.split())+sum(float(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames max_stop_s'.split())
 proof=dict(study_id=rec['study_id'],hash3000=h.hexdigest(),input_hash=sha(f),fail=flag,**z,**{'scan_'+k:v for k,v in sw.items()})
 (e/'proof.json').write_text(json.dumps(proof));print(e,'verified',flag,flush=True)
def assemble():
 a=[];b=[];c=[]
 for rec in read(out/'runs.csv'):
  d=Path(rec['audit_path']);e=Path('extra')/rec['study_id'];rows=unresolved(d) if int(rec['n_unresolved']) else []
  if e.exists():
   c.append(json.loads((e/'proof.json').read_text()))
   cars={x['id']:x for x in read(e/'cars.csv')};z={x['id']:float(x['t']) for x in read(e/'extra_nose.csv')}
  ct=Counter()
  for x in rows:
   r=x['id'];m=cars[r] if e.exists() else x;t=z[r] if e.exists() else x['nose']
   status='pending' if t<0 else 'miss' if m['exited']=='0' else 'success'
   ct[status]+=1;a.append(dict(study_id=rec['study_id'],id=r,request=m['request'],enter=m['enter'],nose=t,original_nose=x['nose'],outcome=status))
  b.append(dict(study_id=rec['study_id'],n=len(rows),success=ct['success'],miss=ct['miss'],unresolved=ct['pending'],E_final=100*(int(rec['n_miss'])+ct['miss'])/int(rec['n_exit']) if not ct['pending'] else ''))
 save(out/'followup.csv',a);save(out/'exit_rates.csv',b);save(out/'extended.csv',c)
 print(len(a),len(c),Counter(x['outcome'] for x in a))
if __name__=='__main__':
 prep()
 done=set()
 with cf.ProcessPoolExecutor(2) as pool:
  while True:
   paths=set(Path('raw').glob('*/*/record.json'))
   tasks=sorted(paths-done)
   if tasks:
    list(pool.map(extend,[p.parent for p in tasks]));done.update(tasks)
   elif (out/'runs.csv').exists() and len(done)==len(read(out/'runs.csv')):break
   else:time.sleep(5)
 assemble()

