from audit import *
import numpy as np
from itertools import groupby
from statistics import mean
out=Path('tables');out.mkdir(exist_ok=True)
cols=['L','Q','W','E','E_hi','completion','W_car','W_truck','main_in','pending']
def load(folder='raw'):
 results={}
 for p in sorted(Path(folder).glob('*-*-*.csv')):
  for x in read(p):
   assert x['run_id'] not in results
   x['completion']=100*int(x['n_merge'])/int(x['n_ap'])
   x['condition']='stress' if x['q_main']=='5400' else 'regular'
   x['label']=x[{'ORG':'arm','L3':'case','CTRL':'planner'}[x['batch']]]
   x['flag']=','.join(k for k in ['n_safety','n_timeouts','n_unverified','n_unresolved'] if float(x[k])) or 'clear'
   x['source_sha']=x['policy_hash']
   cfg=plan[x['run_id']]
   meta=[x['source_sha'],sha(Path('engine.py')),sha(Path('fit.py')),sha(Path('weights/0_T04SVO_Transformer_11.pt')),sha(Path('weights/0_scale.npz')),{k:v for k,v in cfg.items() if k not in ('run_id','seed','status','phase','q_main')}]
   x['policy_hash']=hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()
   results[x['run_id']]=x
 return results
def group(data,fn):
 return [(k,list(g)) for k,g in groupby(sorted(data,key=fn),fn)]
def calc(results,tag=''):
 con=[x for x in read('plan76b/contrasts.csv') if x['run_id'] in plan]
 pairs=[];summary=[];av=[]
 for (k,b),rs in group(con,lambda x:(x['contrast_id'],x['block_id'])):
  if not all(x['run_id'] in results for x in rs):continue
  assert sum(int(x['coefficient']) for x in rs)==0
  rows=[results[x['run_id']] for x in rs];assert len({x['input_hash'] for x in rows})==1
  vals={j:math.fsum(int(x['coefficient'])*float(results[x['run_id']][j]) for x in rs) for j in cols}
  bounds=[]
  for upper in (False,True):
   bounds.append(math.fsum(int(x['coefficient'])*float(results[x['run_id']]['E_hi' if (int(x['coefficient'])>0)==upper else 'E']) for x in rs))
  pairs.append(dict(E_min=bounds[0],E_max=bounds[1],contrast_id=k,block_id=b,batch=k.split('_')[0],q_main=k.split('_')[1],seed=rs[0]['seed'],contrast=''.join(('+' if int(x['coefficient'])==1 else '-')+x['arm'] for x in rs).lstrip('+'),flag=int(any(x['flag']!='clear' for x in rows)),**vals))
 resample=np.random.default_rng(7612026).integers(0,10,(20000,10))
 for k,rows in group(pairs,lambda x:x['contrast_id']):
  if len(rows)!=10:continue
  assert len({x['seed'] for x in rows})==10
  a=np.array([[x[j] for j in cols] for x in rows]);z=a[resample].mean(1);lo,hi=np.quantile(z,[.025,.975],axis=0)
  d={j:rows[0][j] for j in ('batch','q_main','contrast','contrast_id')}
  d.update(E_min=mean(x['E_min'] for x in rows),E_max=mean(x['E_max'] for x in rows),n=10,flag_pairs=sum(x['flag'] for x in rows))
  for i,j in enumerate(cols):d.update({j:a[:,i].mean(),j+'_lower':lo[i],j+'_upper':hi[i],j+'_neg':int((a[:,i]<0).sum()),j+'_zero':int((a[:,i]==0).sum())})
  summary.append(d)
 for (batch,q,label),rows in group(results.values(),lambda x:(x['batch'],x['q_main'],x['label'])):
  a=dict(batch=batch,q_main=q,label=label,n=len(rows),flags=sum(x['flag']!='clear' for x in rows))
  a.update({j:mean(float(x[j]) for x in rows) for j in cols+['wait95','ms95']})
  a.update({j:sum(int(x[j]) for x in rows) for j in 'n_ap n_merge n_exit n_miss n_unresolved n_safety n_timeouts n_unverified R_fail calls no_fit S1_lateral S3_speed S3_effective S3_lateral S2_eval S2_change'.split()})
  av.append(a)
 for name,data in [('contrasts',summary),('means',av),('results',list(results.values()))]+[(b.lower()+'_pairs',[x for x in pairs if x['batch']==b]) for b in ('ORG','L3','CTRL')]:
  if data:save(out/(tag+name+'.csv'),data)
 for x in summary:
  if x['contrast'] in ('111-000','111-101','011-010-001+000') or x['batch']!='ORG':
   print(x['q_main'],x['contrast'],*(f"{x[j]:.4f}[{x[j+'_lower']:.4f},{x[j+'_upper']:.4f}]" for j in cols[:4]))
if __name__=='__main__':calc(load())


