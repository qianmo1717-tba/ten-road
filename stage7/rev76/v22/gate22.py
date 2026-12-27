from common import *
from itertools import groupby
def gate():
 plan=[r for r in read('plan76b/runs.csv') if r['batch'] in ['INFO','LAYER']]
 assert len(set(x['run_id'] for x in plan))==len(plan)==210
 grid=[]
 for s in range(764001,764011):
  for w in ('HOMO','BIMODAL','UNIF'):
   a=[r for r in plan if r['world']==w and int(r['seed'])==s]
   assert len(a)==7 and all((r['strategy'],r['planner'],r['q_main'])==('S111','TREE','4000') for r in a)
   arm={(r['M4_info'],r['M5_info']):r['run_id'] for r in a}
   row=dict(seed=s,world=w,**{k:arm[k,k] for k in ['C0','C1','C2','C3','C4']},A=arm['C2','C2'],B=arm['C2','C3'],C=arm['C3','C2'],D=arm['C3','C3'],status='PLANNED_ONLY')
   grid.append(row)
 save(out/'stage3_grid.csv',grid)
 v=[1/(1+math.exp(3*math.cos(math.radians(x))-7*math.sin(math.radians(x)))) for x in range(46)]
 b=st.mean(v);u=sum(p*p for p in v)/sum(v);print('T05',b,u,9-7*b,9-7*u);assert abs(b-.486)<.002 and abs(u-.691)<.003
 # Generous necessary condition. Relax p independently per candidate, including candidates sharing F.
 # For nonhuman F, Likelihood is fixed at zero. For human F, subtract roundoff cushion.
 rows=[];details=[]
 for s in range(1763001,1763011):
  d=next((V/'main').glob('CTRL-4000-'+str(s)+'-*-TREE/attempt_01'))
  choices=read(d/'choices.csv');a=read(d/'set.csv');human={x['id'] for x in read(d/'cars.csv') if x['type'].startswith('H')}
  g={(t,i):list(z) for (t,i),z in groupby(a,key=lambda x:(x['t'],x['id']))}
  c=Counter()
  for x in choices:
   z=g.get((x['t'],x['id']),[])
   assert len(z)==int(x['n'])
   if not z:continue
   c['nonempty']+=1
   hi=min(float(y['base']) for y in z);cap=float(x['cap'])
   def mapped(j):return cap if float(x['x'])>=80 else min(cap,max(-3.4,min(cap,j)+.75))
   def low(y):
    base=float(y['base']);p=float(y['p']);ce=float(y['expected'])
    assert ce<=base+1e-8
    if y['back'] not in human:return base
    # Max safety penalty = 4 because shared filters require g1,g2>0.
    return base-4 if p<1e-8 else min(base,base+(ce-base)/p-1e-11*(1+abs(base))/p)
   options=[y for y in z if low(y)<=hi+1e-8]
   assert x['TREE'] in [y['key'] for y in options]
   j=int(x['tj'])
   key=any(y['key']!=x['TREE'] for y in options)
   first=any(int(y['key'].split('/')[1])!=j for y in options)
   advice=any(abs(mapped(int(y['key'].split('/')[1]))-mapped(j))>1e-7 for y in options)
   c['maybe_choice']+=key;c['maybe_first']+=first;c['maybe_advice']+=advice
   if key:details.append(dict(seed=s,t=x['t'],id=x['id'],chosen=x['TREE'],maybe_first=int(first),maybe_advice=int(advice),possible='|'.join(y['key'] for y in options)))
  rows.append(dict(seed=s,calls=len(choices),**dict(c)))
 save(out/'bounds.csv',rows);save(out/'possible.csv',details)
 print({k:sum(x[k] for x in rows) for k in rows[0] if k!='seed'})
if __name__=='__main__':gate()

