from audit import *
from summarize import treehash
out=[]
for phase,arm in [('L3','S000'),('CTRL','S111')]:
 r=next(x for x in read('plan76b/runs.csv') if x['run_id'].startswith('PILOT-4000-760101-UNIF-BASE-'+arm))
 r.update(batch=phase)
 if phase=='L3':r['case']='MIX'
 d=run(r,'regression2');audit(r,'regression2')
 for h in read('pilot_hash.csv'):
  if h['run']!=r['run_id'] or phase=='L3' and h['file']=='l3.csv':continue
  p=d/h['file'];v=treehash(p) if p.name=='tree.csv' else sha(p)
  print(phase,p.name,v==h['sha256'],flush=True)
  out.append(dict(**h,observed=v,match=int(v==h['sha256'])))
save('regression.csv',out)
assert all(x['match'] for x in out) and len(out)==23

