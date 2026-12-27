from diagnose21 import *
import audit21 as au
from summarize import treehash
pilots=[r for r in read('plan76b/runs.csv') if r['batch']=='PILOT']
def go21(pair):
 r,folder=pair;uid=r['run_id'];name='VCTRL' if r['batch']=='CTRL' else 'VORG'
 d=Path(folder)/uid/'attempt_01'
 if not d.exists():execute(name,d,r,3000)
 rec=au.audit(r,folder)
 rec['label']=rec['planner'] if r['batch']=='CTRL' else rec['arm']
 rec['completion']=100*rec['n_merge']/rec['n_ap'] if rec['n_ap'] else ''
 rec['flag']=','.join(k for k in ('n_safety','n_timeouts','n_unresolved','n_unverified') if rec[k]) or 'clear'
 rec['source_sha']=rec['policy_hash']
 rec['policy_hash']=hashlib.sha256(str([rec['source_sha'],r['strategy'],r['planner'],r['l3_rule'],sha(Path('weights/0_T04SVO_Transformer_11.pt')),sha(Path('weights/0_scale.npz')),sha(Path('engine.py')),sha(Path('fit.py'))]).encode()).hexdigest()
 print(folder,uid,rec['flag'],rec['n_unresolved'],rec['msmax'],flush=True)
 return rec
def pilot(pool):
 for r in pilots:
  s,q,t=map(int,[r['seed'],r['q_main'],r['q_ramp']]);p=Path('requests')/f'{q}_{s}_{t}.csv'
  req=sorted(flow(s,q,'M',r)+flow(s,t,'R',r),key=lambda x:x[9])
  write(p,header('reservations')+['initial_lane','private_theta','event_seed'],req)
 records=list(pool.map(go21,[(r,'pilot') for r in pilots]))
 save(out/'pilot.csv',records)
 hashes={(x['run'],x['file']):x['sha256'] for x in read('pilot_hash.csv')}
 comp=[]
 for r in records:
  if r['arm']!='000':continue
  for k in ['states.bin','cars.csv','commands.csv','l3.csv','queue.csv','speeds.csv','requests_log.csv','tree.csv','warnings.csv','candidates.csv','inference.csv','events.csv']:
   f=Path(r['audit_path'])/k;v=treehash(f) if k=='tree.csv' else digest(f)
   comp.append(dict(run_id=r['run_id'],file=k,match=int(v==hashes[r['run_id'],k]),sha=v))
 save(out/'pilot_compare.csv',comp)
 print('PILOT stable',sum(x['match'] for x in comp),len(comp))
 assert all(x['match'] for x in comp) and all(x['flag']=='clear' for x in records)
 replay=list(pool.map(go21,[(r,'verify') for r in pilots if r['seed']=='760101' and r['q_main']=='3000']))
 cmp=[]
 for x in replay:
  for k in ['states.bin','cars.csv','commands.csv','l3.csv','queue.csv','speeds.csv','requests_log.csv','tree.csv','warnings.csv','candidates.csv','inference.csv','events.csv','rank.csv']:
   func=treehash if k=='tree.csv' else digest
   cmp.append(dict(run_id=x['run_id'],file=k,match=int(func(Path(x['audit_path'])/k)==func(Path('pilot')/x['run_id']/'attempt_01'/k))))
 save(out/'pilot_replay.csv',cmp)
 assert all(x['match'] for x in cmp) and all(x['flag']=='clear' for x in replay)
 print('PILOT PASS',flush=True)
def block(pool,key,folder):
 rows=blocks[key];prepare(key)
 data=list(pool.map(go21,[(r,folder) for r in rows]))
 save(Path(folder)/(key+'.csv'),data)
 for k in ('input_hash','reserved','n_ap','n_exit','n_main','source_hash'):assert len({r[k] for r in data})==1,k
 if any(x['flag']!='clear' for x in data):print('HOLD',key,flush=True)
 else:print('PASS',key,flush=True)
 assert not any(x['n_safety'] or x['n_unverified'] for x in data)
 return data
if __name__=='__main__':
 with cf.ProcessPoolExecutor(int(sys.argv[2])) as pool:
  if sys.argv[1]=='pilot':pilot(pool)
  else:
   assert 'PILOT PASS' in Path('pilot.log').read_text()
   keys=[first]+[k for k in blocks if k.startswith('CTRL')]+[k for k in blocks if k.startswith('ORG') and k!=first]
   for key in keys:
    if not Path('main',key+'.csv').exists():
     data=block(pool,key,'main')
     if key==first:assert all(x['flag']=='clear' for x in data)
     if sys.argv[1]=='first':break
