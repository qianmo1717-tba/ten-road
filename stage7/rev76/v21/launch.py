import os,sys,json,subprocess,hashlib,time,concurrent.futures as cf
from road import Path,read,write,flow,header,sha,D
from collections import defaultdict,Counter
from start import go
idx=read('stage2_340.csv')
plan={x['run_id']:x for x in read('plan76b/runs.csv') if x['batch'] in ('ORG','CTRL','L3')}
assert len(idx)==len(plan)==len({x['run_id'] for x in idx})==340
blocks=defaultdict(list)
for i in idx:
 r=plan[i['run_id']];key=i['block']
 assert all(i[a]==r[b] for a,b in zip('q arm gain rule planner seed case batch'.split(),'q_main strategy l3_gain l3_rule planner seed case batch'.split()))
 assert r['M4_info']==r['M5_info']=='C2' and r['world']=='UNIF'
 assert key=='-'.join([i['batch'],i['q'],i['seed']])
 assert all(float(r[k])==v for k,v in D['defaults'].items() if k!='l3_gain')
 blocks[key].append(r)
for j,(phase,count) in enumerate([('ORG',8),('L3',6),('CTRL',4)],1):
 assert {int(r['seed']) for r in plan.values() if r['batch']==phase}==set(range(1760001+j*1000,1760011+j*1000))
 assert all(len(rows)==count for k,rows in blocks.items() if k.startswith(phase))
assert len(blocks)==50
first='ORG-3000-1761001'
def prepare(key):
 rows=blocks[key];ref=None
 for r in rows:
  s,q,t=map(int,[r['seed'],r['q_main'],r['q_ramp']])
  req=sorted(flow(s,q,'M',r)+flow(s,t,'R',r),key=lambda x:x[9])
  if ref is None:ref=req
  assert req==ref and len(req)==len({x[2] for x in req})
 p=Path('requests')/f'{q}_{s}_{t}.csv';p.parent.mkdir(exist_ok=True)
 if not p.exists():write(p,header('reservations')+['initial_lane','private_theta','event_seed'],req)
 assert [list(map(str,x)) for x in req]==[list(x.values()) for x in read(p)]
 return sha(p)
def run(r,folder='raw'):
 uid=r['run_id'];arm=r['strategy'][1:]
 if r['batch']=='ORG':
  assert sha(Path('step.cs'))==json.loads(Path('link_freeze.json').read_text())['checksums']['step.cs'] and r['planner']=='TREE'
  d=go(uid+'/attempt_01',folder,r['q_main'],r['seed'],r['q_ramp'],arm,r['step_s'],3000)
 else:
  from special import execute
  d=execute(r,folder)
 p=Path('requests')/(json.loads((d/'timing.json').read_text())['demand']+'.csv')
 (d/'config.json').write_text(json.dumps(dict(run=r,input_hash=sha(p)),indent=2))
 with (d/'deep.log').open('w') as f:subprocess.run(['model/deep.exe',str(d)],stdout=f,stderr=f,check=True)
 print('AUDIT',uid,(d/'extra.csv').read_text().splitlines()[-1],flush=True)
 return d
if __name__=='__main__':
 import engine
 with cf.ThreadPoolExecutor(4) as pool:
  for key in sys.argv[1:]:
   print(key,prepare(key),flush=True)
   list(pool.map(run,blocks[key]))
