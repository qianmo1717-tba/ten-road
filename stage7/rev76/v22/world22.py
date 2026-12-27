from common import *
from itertools import groupby
def background(g):
 q,s,w=g;d=dest(*g,'keep')
 truth={x['id']:x for x in read(d/'truth.csv')}
 req={x['vehicle_id']:x for x in read(request(q,s))}
 assert set(truth)=={x for x in req if req[x]['drive']=='H'}
 a=[float(x['theta']) for x in truth.values()]
 b=[float(x['theta']) for x in truth.values() if x['source']=='M']
 calls=defaultdict(list);scores=Counter()
 sp={(int(float(x['t'])),x['id']) for x in read(d/'speeds.csv') if float(x['actual'])<float(x['free'])}
 samples={}
 bands=defaultdict(Counter)
 for r in read(d/'requests_log.csv'):
  if r['scheme']!='S3' or r['id'] not in truth:continue
  j=r['id'];x=truth[j];t=int(r['t']);theta=float(x['theta'])
  assert req[j]['source']=='M'
  u=int(req[j]['event_seed']);p=1/(1+math.exp(3*math.cos(math.radians(theta))-7*math.sin(math.radians(theta))+7*math.sin(math.pi/8)-3*math.cos(math.pi/8)))
  z=((u+t//10*104729)%2147483647)*48271%2147483647
  outcome=0 if z>=1073741824 else 2 if (z*48271%2147483647)/2147483647<p else 1
  assert int(r['status'])==outcome
  band='low' if theta<15 else 'high' if theta>=30 else 'mid'
  for c in (scores,bands[band]):
   c['req']+=1;c['delivered']+=outcome!=0;c['accept']+=outcome==2;c['speed']+=r['action']=='speed';c['effective']+=r['action']=='speed' and (t,j) in sp;c['lateral']+=r['action']=='lateral'
  if outcome:
   samples.setdefault((j,t//10),dict(F=j,bucket=t//10,theta=theta,prob=p,band=band,accepted=int(outcome==2)))
 for r in samples.values():
  for c in (scores,bands[r['band']]):
   c['units']+=1;c['unit_yes']+=r['accepted'];c['prob']+=r['prob']
 for x in read(d/'tree.csv'):
  if x['F'] not in truth or not 600<=float(req[x['id']]['t_request'])<2400:continue
  calls[x['id'],x['F']].append(round(10*float(x['t'])))
 periods=[]
 for (r,f),ticks in calls.items():
  for k,t in groupby(enumerate(ticks),lambda v:v[1]-2*v[0]):
   pts=[v[1] for v in t];periods.append(len(pts))
 def metrics(c):
  return {k:c[k] for k in 'req delivered accept speed effective lateral units unit_yes prob'.split()}|dict(unit_rate=100*c['unit_yes']/c['units'] if c['units'] else '',expected=100*c['prob']/c['units'] if c['units'] else '')
 meta=dict(group=ident(*g),q=q,seed=s,world=w)
 row=dict(**meta,n_human=len(a),mean=st.mean(a),sd=st.pstdev(a),main_n=len(b),main_mean=st.mean(b),main_sd=st.pstdev(b),**metrics(scores),same_RF_periods=len(periods),eligible_1s=sum(n>=6 for n in periods),eligible_2s=sum(n>=11 for n in periods),elapsed_1s_calls=sum(max(0,n-5) for n in periods),human_calls=sum(periods))
 sub=[dict(**meta,band=k,**metrics(c)) for k,c in sorted(bands.items())]
 return row,sub
if __name__=='__main__':
 a=[];b=[]
 for g in groups:
  d=dest(*g,'keep')
  while not (d/'record.json').exists():time.sleep(6)
  x,y=background(g);a.append(x);b.extend(y)
  print(len(a),x['group'],x['unit_rate'],x['eligible_1s'],flush=True)
  save(out/'worlds.csv',a);save(out/'response_bands.csv',b)

