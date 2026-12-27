from review import *
from trace import trace
def close(data):
 assert len(data)==340 and set(data)==set(plan)
 for key,rows in blocks.items():
  for col in ['input_hash','n_ap','n_exit','n_main','reserved']:
   assert len({data[r['run_id']][col] for r in rows})==1
 for batch in ['ORG','L3','CTRL']:
  p=out/'results.csv';metric=out/('results_'+batch+'_metrics.csv')
  if metric.exists():
   if (out/(metric.stem+'_prior.csv')).exists():continue
   metric.rename(out/(metric.stem+'_prior.csv'))
  proc=subprocess.run([sys.executable,'-B','plan76b/check_plan.py',str(p),batch],capture_output=True,text=True)
  msg=proc.stdout+proc.stderr
  (out/(batch+'_check.log')).write_text(msg)
  print(batch,proc.returncode,msg[:400])
  assert 'Missing 0 ' in proc.stdout and 'Input mismatches 0' in proc.stdout
  rows=[x for x in data.values() if x['batch']==batch]
  assert sum(x['flag']!='clear' for x in rows)==int(proc.stdout.split('Flags ')[1].split()[0])
  assert (proc.returncode==0)==all(x['flag']=='clear' for x in rows)
  print(Counter(x['flag'] for x in rows))
 assert len(read(out/'contrasts.csv'))==47
 assert len(read(out/'org_pairs.csv'))==390
 assert len(read(out/'l3_pairs.csv'))==50 and len(read(out/'ctrl_pairs.csv'))==30
def aggregate(data):
 print('counts')
 for g,r in group(data.values(),lambda x:(x['batch'],x['q_main'])):
  print(g,len(r),[sum(int(x[k]) for x in r) for k in 'reserved entered n_ap n_merge n_exit n_miss n_unresolved n_safety n_timeouts n_unverified R_fail S1_lateral S3_lateral S3_speed S3_effective S2_eval S2_change'.split()],min(float(x['min_margin']) for x in r),min(float(x['sweep_margin']) for x in r))
 for x in read(out/'means.csv'):
  if x['batch']=='ORG' and x['label'] not in ('111','000'):continue
  print(x['q_main'],x['label'],*(round(float(x[k]),4) for k in 'L Q W E E_hi pending n_unresolved n_timeouts ms95 no_fit'.split()))
 for key,rows in group(read(out/'ctrl_audit.csv'),lambda x:x['planner']):
  n=sum(int(r['attempts']) for r in rows);v=sum(int(r['veto']) for r in rows)
  ms=[float(x['ms']) for r in rows for x in read(Path(data[r['run_id']]['audit_path'])/'tree.csv')]
  print(key,n,v,v/n,quant(ms),len(ms))
if __name__=='__main__':
 data=load();calc(data);details(data);trace(data);close(data);aggregate(data)
