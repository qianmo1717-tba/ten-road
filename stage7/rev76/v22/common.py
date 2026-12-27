import os,json,math,csv,sys,hashlib,time,subprocess,statistics as st,concurrent.futures as cf
from collections import Counter,defaultdict
from pathlib import Path
from road import read,write
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,a):
 a=list(a);write(p,list(a[0]),[[r[k] for k in a[0]] for r in a])
V=Path('../v21');out=Path('tables');out.mkdir(exist_ok=True)
def uid(q,s):return f'ORG-{q}-{s}-UNIF-BASE-S111-OPT-C2-C2-TREE'
def ident(q,s,w):return f'{q}_{s}_{w}'
def dest(q,s,w,arm):return Path('raw')/ident(q,s,w)/arm
groups=[(q,s,w) for s in range(1761001,1761011) for q in [4000,5400] for w in ('HOMO','UNIF','BIMODAL')]
cfg={x['run_id']:x for x in read('plan76b/runs.csv') if x['batch']=='ORG'}
orig={x['run_id']:x for x in read(V/'results/v21_results.csv')}
assert len(orig)==280
def request(q,s):return V/'requests'/f'{q}_{s}_480.csv'
def response(q,s,w):
 a=[x for x in read(request(q,s)) if x['drive']=='H']
 a.sort(key=lambda x:(float(x['private_theta']),x['vehicle_id']))
 n=(len(a)+s%2)//2
 def g(t):
  z=math.radians(t);return 7*math.sin(z)-3*math.cos(z)
 rows=[]
 for i,x in enumerate(a):
  h={'HOMO':22.5,'UNIF':float(x['private_theta']),'BIMODAL':0 if i<n else 45}[w]
  p=1/(1+math.exp(g(22.5)-g(h)))
  rows.append(dict(id=x['vehicle_id'],type=x['type'],source=x['source'],theta=h,p=p,cut=math.ceil(p*2147483647)))
 return rows
def run(q,s,w,arm,event=None):
 import engine,audit22
 r=cfg[uid(q,s)];req=request(q,s);d=dest(q,s,w,arm)
 if (d/'record.json').exists():return json.loads((d/'record.json').read_text())
 assert sha(req)==orig[uid(q,s)]['input_hash']
 d.mkdir(parents=True)
 a=response(q,s,w);save(d/'truth.csv',a)
 (d/'response.txt').write_text(''.join(i['id']+','+str(i['cut'])+'\n' for i in a))
 (d/'remove.txt').write_text(','.join(event[k] for k in ('t','R','F')) if event else '-1,none,none')
 (d/'frames.txt').write_text('30000')
 cmd=[str(Path('Probe.exe').resolve()),'-','-',str(req.resolve()),'0.1','3000','111',str(s)]
 t=time.time()
 with (d/'output.log').open('w') as f:
  p=engine.execute(cmd,d,os.environ.copy(),f)
  assert p.returncode==0,d
  subprocess.run(['./scan.exe',str(d)],stdout=f,stderr=f,check=True)
 (d/'config.json').write_text(json.dumps(dict(run=r,input_hash=sha(req),world22=w,arm22=arm,event=event)))
 (d/'timing.json').write_text(json.dumps(dict(exit=0,arm='111',demand=req.stem,source_sha=sha('Probe.cs'),wall=time.time()-t)))
 x=audit22.audit(r,d)
 x.update(world22=w,arm22=arm,study_id=ident(q,s,w)+'_'+arm,states=sha(d/'states.bin'),response=sha(d/'response.txt'),flag=','.join(k for k in ('n_safety','n_unverified','n_timeouts','n_unresolved') if x[k]) or 'clear')
 if w=='HOMO' and arm=='keep':
  assert x['states']==sha(V/orig[uid(q,s)]['audit_path']/'states.bin'),d
 (d/'record.json').write_text(json.dumps(x));print(d,x['flag'],x['msmax'],round(time.time()-t,1),flush=True)
 assert x['n_safety']==x['n_unverified']==0,d
 return x
def select(q,s,w):
 d=dest(q,s,w,'keep')
 v={x['id']:x for x in read(d/'cars.csv')}
 a=[x for x in read(d/'rank.csv') if x['scheme']=='S3' and x['result']=='speed' and 600<=int(x['t'])<2400 and v[x['owner']]['type']=='AP' and 600<=float(v[x['owner']]['request'])<2400 and v[x['target']]['type'].startswith('H')]
 gaps={(x['t'],x['R'],x['F']):x for x in read(d/'gap.csv') if float(x['t']).is_integer()}
 choices={}
 for x in sorted(a,key=lambda z:(int(z['t']),z['owner'],z['target'])):
  g=gaps[x['t'],x['owner'],x['target']];key='far' if float(g['x'])< -90 else 'near'
  choices.setdefault(key,g)
 (d/'targets.json').write_text(json.dumps(choices))
 return choices
if __name__=='__main__':
 g=groups[0];run(*g,'keep');events=select(*g);print(events)
 for k,e in events.items():run(*g,k,e)

