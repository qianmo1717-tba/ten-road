from paired21 import *
import numpy as np
def boot(v):
 a=np.array(list(v));assert len(a)==10
 sample=np.random.default_rng(7612026).integers(0,10,(20000,10));lo,hi=np.quantile(a[sample].mean(axis=1),[.025,.975])
 return [a.mean(),lo,hi]
def zones():
 x=read(out/'old_zones.csv');values=defaultdict(dict);records=[];stats=[]
 for v in x:
  u=v['run_id'];i=v['id'];k=v['zone']
  values[u][i,k]=v
 for key,rs in blocks.items():
  if not key.startswith('ORG'):continue
  labels={r['strategy'][1:]:r['run_id'] for r in rs}
  for a,b in [('111','110'),('001','000')]:
   on,off=values[labels[a]],values[labels[b]];assert on.keys()==off.keys() and len(on)==5*int(orig[labels[a]]['n_ap'])
   for zone in '01234':
    rec=dict(q=key.split('-')[1],pair=a+'-'+b,seed=key[-7:],zone=zone)
    for label,col,f in [('time_s','ticks',.1),('slow_s','slow_s',1),('stop_s','stop_s',1),('v','mean_v',1)]:
     for gr,z in [('on',on),('off',off)]:rec[gr+'_'+label]=f*st.mean(float(z[i,k][col]) for i,k in z if k==zone)
     rec['diff_'+label]=rec['on_'+label]-rec['off_'+label]
    records.append(rec)
 save(out/'zones_paired.csv',records)
 for (q,p,j),a in by(records,lambda x:(x['q'],x['pair'],x['zone'])):
  r=dict(q=q,pair=p,zone=j)
  for k in ['time_s','slow_s','stop_s','v']:
   r[k],r[k+'_lo'],r[k+'_hi']=boot(x['diff_'+k] for x in a)
   r[k+'_on']=st.mean(x['on_'+k] for x in a);r[k+'_off']=st.mean(x['off_'+k] for x in a)
  stats.append(r)
  if q=='5400':print(p,j,[round(r[k],4) for k in ['time_s','time_s_lo','time_s_hi','slow_s','stop_s','v']])
 save(out/'zones_mean.csv',stats)
def extstats(file,tag):
 rows=read(out/file);rates={x['run_id']:float(x['E_final']) for x in rows};outrows=[]
 for a,b in [('111','000'),('111','110'),('001','000'),('OPT','PASS')]:
  if a=='OPT' and tag=='new_':continue
  vals=[]
  for k,v in blocks.items():
   if k.startswith('L3') and a=='OPT':arms={x['case']:x['run_id'] for x in v}
   elif k.startswith('ORG-5400') and a!='OPT':arms={x['strategy'][1:]:x['run_id'] for x in v}
   else:continue
   vals.append(rates[arms[a]]-rates[arms[b]])
  m,l,h=boot(vals);outrows.append(dict(pair=a+'-'+b,diff=m,lower=l,upper=h))
 save(out/(tag+'extended_pairs.csv'),outrows);print(outrows)
if __name__=='__main__':zones();extstats('extended_rates.csv','old_')
