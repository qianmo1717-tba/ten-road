from diagnose21 import *
from itertools import groupby
from statistics import mean
def auditset(d,uid):
 options=read(d/'set.csv');log=read(d/'choices.csv')
 groups={(t,i):list(g) for (t,i),g in groupby(options,lambda x:(x['t'],x['id']))}
 attempts=read(d/'veto.csv');a=read(d/'actual.csv')
 actions={(x['id'],x['t']):x for x in a}
 merges={x['id']:x for x in read(d/'commands.csv') if x['reason']=='merge'}
 v={x['id']:x for x in read(d/'cars.csv') if x['src']=='R' and x['type']=='AP' and 600<=float(x['request'])<2400}
 c=Counter();last={};real=[];divergent=[];ms=[]
 for x in log:
  t,i=x['t'],x['id'];g=groups.get((t,i),[])
  assert len(g)==int(x['n']) and x['selected']==x[x['planner']]
  c['choices']+=len(g);ms.append(float(x['ms']))
  if not g:
   assert all(x[k]=='none' for k in ['TREE','MPC','FIRST','LARGEST','selected'])
   c['empty']+=1;continue
  assert len({y['key'] for y in g})==len(g)
  for mode,obj in [('MPC','base'),('TREE','expected'),('FIRST','arrival'),('LARGEST','gap')]:
   y=next(y for y in g if y['key']==x[mode])
   calc=max if mode=='LARGEST' else min
   assert float(y[obj])==calc(float(z[obj]) for z in g)
  if float(x['ms'])>200:c['timeout']+=1;continue
  c['chosen']+=1
  if i in merges and float(merges[i]['t'])>float(t):
   m=merges[i];matched=(m['back'],m['front'])==(x['back'],x['front'])
   c['matched_all']+=int(matched)
   if i in v:last[i]=dict(run_id=uid,id=i,pred_t=t,pred_F=x['back'],pred_P=x['front'],actual_t=m['t'],actual_F=m['back'],actual_P=m['front'],matched=int(matched),within10=int(float(m['t'])-float(t)<=10))
  if x['TREE']!=x['MPC']:
   c['different']+=1;cap=float(x['cap'])
   def limit(j):return cap if float(x['x'])>=80 else min(cap,max(-3.4,min(cap,float(j))+.75))
   u,w=limit(x['tj']),limit(x['mj'])
   c['diff_j']+=int(x['tj']!=x['mj']);c['diff_cap']+=int(abs(u-w)>1e-7)
   divergent.append(dict(run_id=uid,t=t,id=i,tree=x['TREE'],mpc=x['MPC'],tree_first=x['tj'],mpc_first=x['mj'],tree_after_cap=u,mpc_after_cap=w,actual=actions.get((i,t),{}).get('a_real','')))
 assert len(log)==len(read(d/'tree.csv'))
 stats=dict(run_id=uid,planner=plan[uid]['planner'],seed=plan[uid]['seed'],calls=len(log),candidates=c['choices'],empty=c['empty'],selected=c['chosen'],different=c['different'],diff_j=c['diff_j'],diff_cap=c['diff_cap'],cohort=len(v),with_prediction=len(last),matched=sum(x['matched'] for x in last.values()),matched_10=sum(x['matched']*x['within10'] for x in last.values()),attempts=len(attempts),veto=sum(x['allowed']=='0' for x in attempts),timeouts=sum(t>200 for t in ms),ms95=sorted(ms)[int(.95*len(ms))])
 return stats,list(last.values()),divergent
def main():
 stats=[];last=[];div=[];matched=[]
 for k,rows in blocks.items():
  if not k.startswith('CTRL'):continue
  sets={}
  for r in rows:
   u=r['run_id'];d=Path('main')/u/'attempt_01'
   a,b,c=auditset(d,u);stats.append(a);last.extend(b);div.extend(c)
   if r['planner'] in ('TREE','MPC'):
    sets[r['planner']]={(y['t'],y['id']):y for y in read(d/'actual.csv')}
  a,b=sets['TREE'],sets['MPC'];common=a.keys()&b.keys()
  for key in common:
   x,y=a[key],b[key]
   if abs(float(x['a_real'])-float(y['a_real']))>1e-5:
    matched.append(dict(seed=r['seed'],id=key[1],t=key[0],a_tree=x['a_real'],a_mpc=y['a_real']))
 save(out/'choice_audit.csv',stats);save(out/'adoption.csv',last)
 if div:save(out/'shadow_divergence.csv',div)
 if matched:save(out/'control_difference.csv',sorted(matched,key=lambda x:(x['seed'],float(x['t']),x['id'])))
 print('matched controls changed',len(matched))
 for m in ('FIRST','LARGEST','MPC','TREE'):
  print(m,{k:sum(y[k] for y in stats if y['planner']==m) for k in stats[0] if k not in ('run_id','planner','seed','ms95')})
if __name__=='__main__':main()
