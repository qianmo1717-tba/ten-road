from common import *
import numpy as np
from itertools import groupby
def split(a,*ks):
 f=lambda x:tuple(x[k] for k in ks)
 return [(k,list(b)) for k,b in groupby(sorted(a,key=f),f)]
def diff(worlds):
 a=[]
 for (q,s),rows in split(worlds,'q','seed'):
  by={x['world']:x for x in rows}
  for active,ref in [('UNIF','HOMO'),('BIMODAL','HOMO'),('BIMODAL','UNIF')]:
   r,b=by[active],by[ref]
   rec=dict(q=q,seed=s,contrast=active+'-'+ref)
   for k in 'unit_rate effective L Q W W_car W_truck E E_hi E_final'.split():
    rec[k]=float(r[k])-float(b[k]) if r[k]!='' and b[k]!='' else ''
   rec.update(E_low=float(r['E'])-float(b['E_hi']),E_high=float(r['E_hi'])-float(b['E']))
   a.append(rec)
 return a
def summarize(a,keys,cols):
 res=[]
 for k,rs in split(a,*keys):
  rs=sorted(rs,key=lambda x:x['seed'])
  assert len(rs)==len(set(x['seed'] for x in rs))
  n=len(rs);draw=np.random.default_rng(7612026).integers(0,n,(20000,n))
  for col in cols:
   y=np.array([float(x[col]) for x in rs if x[col]!=''])
   m=len(y)
   if not m:continue
   r=draw if m==n else np.random.default_rng(7612026).integers(0,m,(20000,m))
   lo,hi=np.quantile(y[r].mean(axis=1),[.025,.975]);loo=(y.sum()-y)/(m-1) if m>1 else y
   res.append(dict(**dict(zip(keys,k)),metric=col,n=m,mean=y.mean(),lower=lo,upper=hi,negative=(y< -1e-8).sum(),zero=(abs(y)<=1e-8).sum(),positive=(y>1e-8).sum(),min_value=y.min(),max_value=y.max(),loo_min=loo.min(),loo_max=loo.max()))
 return res
def analyze():
 runs=read(out/'runs.csv');cases=read(out/'pairs.csv');arms=read(out/'arms.csv');wr=read(out/'worlds.csv');ext={x['study_id']:x for x in read(out/'exit_rates.csv')}
 assert len(wr)==60 and len(cases)==len(read(out/'prefix.csv')) and len(arms)==2*len(cases)
 base={x['study_id'][:-5]:x for x in runs if x['arm22']=='keep'}
 assert len(base)==60
 for r in wr:
  m=base[r['group']]
  r.update({k:m[k] for k in 'L Q W E E_hi W_car W_truck n_unresolved S1_lateral S2_change S3_effective'.split()})
  r['E_final']=ext[m['study_id']]['E_final']
 save(out/'baseline.csv',wr)
 for r in cases:
  a,b=[ext[r['group']+'_'+t]['E_final'] for t in ('keep',r['window'])]
  r['E_final']=float(a)-float(b) if a!='' and b!='' else ''
  r['flags']=','.join(t for t in ('keep',r['window']) if next(x['flag'] for x in runs if x['study_id']==r['group']+'_'+t)!='clear') or 'clear'
  r['action_source']='takeover' if int(r['takeover']) else 'speed_changed' if int(r['physical']) else 'no_extra_brake'
  r['gap_flip']=int(float(r['use10'])!=0)
  r['affected_others']=int(float(r['other_AP_changed'])>0)
  r['affected_R']=int(abs(float(r['target_L']))>1e-8)
  r['affected_any']=int(float(r['affected_others']) or float(r['affected_R']))
  r['takeover_effective']=int(int(r['effective']) and int(r['takeover']))
  r['fully_same']=int(r['identical'])
  r['target_saved_s']=max(-float(r['target_L']),0.)
  assert not (r['fully_same'] and r['affected_any'])
 save(out/'causal.csv',cases)
 v=diff(wr);save(out/'distribution_pairs.csv',v)
 save(out/'distribution_ci.csv',summarize(v,['q','contrast'],'unit_rate effective L Q W W_car W_truck E E_hi E_low E_high E_final'.split()))
 cols='effective takeover physical fully_same keep_use10 drop_use10 use10 gap_flip use30 same_ever formed10 newly10 hold10 hold_s10 formed30 hold30 vF2 vF10 vF100 aF space10 space100 xF10 xF100 xR100 slow10 slow30 pending_s10 pending_s30 target_L affected_R other_AP_sum affected_others L Q W W_car W_truck E E_hi E_low E_high E_final'.split()
 save(out/'paired_ci.csv',summarize(cases,['q','world','window'],cols))
 # Correlations between worlds and timing windows are retained via seed-level means.
 collapsed=[]
 for (q,k,s),rows in split(cases,'q','window','seed'):
  if len(rows)!=3:continue
  collapsed.append(dict(q=q,window=k,seed=s,**{j:st.mean(float(x[j]) for x in rows) if all(x[j]!='' for x in rows) else '' for j in cols}))
 save(out/'clustered_ci.csv',summarize(collapsed,['q','window'],cols))
 support=[]
 for (q,w,k),a in split(cases,'q','world','window'):
  c=Counter(x['action_source'] for x in a)
  support.append(dict(q=q,world=w,window=k,n=len(a),**{j:sum(float(x[j]) for x in a) for j in 'effective takeover takeover_effective physical fully_same keep_use10 drop_use10 gap_flip affected_R affected_others'.split()},unchanged_no_takeover=c['no_extra_brake'],L=st.mean(float(x['L']) for x in a),target_L=st.mean(float(x['target_L']) for x in a)))
 save(out/'support.csv',support)
 counts=[]
 for (q,k,s),rows in split(cases,'q','window','seed'):
  counts.append(dict(q=q,window=k,seed=s,worlds=len(rows),same_event=int(len(rows)==3 and len({tuple(x[j] for j in ['t','R','F','P']) for x in rows})==1)))
 save(out/'same_event.csv',counts)
 # Excel and PowerShell compare field names without case
 for fn in ('causal','arms','trace','pairs','baseline'):
  z=read(out/(fn+'.csv'))
  def rename(k):return {'q':'demand','p':'accept_probability'}.get(k,k)
  z=[{rename(k):v for k,v in x.items()} for x in z]
  assert len(set(k.lower() for k in z[0]))==len(z[0])
  save(out/(fn+'_display.csv'),z)
 for keys,a in split(cases,'q','window'):
  print(keys,len(a),[sum(float(x[k]) for x in a) for k in 'physical takeover fully_same affected_R affected_others keep_use10 drop_use10 gap_flip use30'.split()])
 print('checks',len(runs),Counter(x['flag'] for x in runs),sum(int(x['n_unresolved']) for x in runs))
if __name__=='__main__':
 while not all((out/(f+'.csv')).exists() for f in ['exit_rates','extended','prefix','worlds','pairs']) or len(read(out/'worlds.csv'))!=60 or len(read(out/'pairs.csv'))!=len(read(out/'prefix.csv')):time.sleep(10)
 time.sleep(2);analyze()

