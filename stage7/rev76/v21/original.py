from diagnose21 import *
from statistics import mean
import struct,mmap,math
def init():
 for u,x in orig.items():
  d=W/x['audit_path']
  assert sha(W/'requests'/(x['q_main']+'_'+x['seed']+'_480.csv'))==x['input_hash']
  assert sha(W/({'ORG':'step','CTRL':'CTRL','L3':'L3'}[x['batch']]+'.cs'))==x['source_sha']
 assert len([x for x in orig.values() if x['flag']!='clear'])==65
 assert sum(int(x['multi_ok']) for x in orig.values() if x['batch']=='ORG')==38555
 print('340 inputs, policies, 65 flags, 38555 accepted multi-request groups')
def candidate():
 sums=[];bad=[]
 for uid,r in orig.items():
  if r['batch']!='CTRL':continue
  d=W/r['audit_path'];calls=read(d/'tree.csv');avail=Counter()
  for row in read(d/'candidates.csv'):avail[row['t'],row['id']]+=int(row['feasible'])
  for x in calls:
   assert avail[x['t'],x['id']]==int(x['candidates'])
   if x['target']=='-1':bad.append(dict(run_id=uid,**x))
  sums.append(dict(run_id=uid,method=r['planner'],calls=len(calls),available=sum(avail.values()),no_fit=sum(v==0 for v in avail.values())))
 save(out/'initial_planners.csv',sums);save(out/'initial_empty.csv',bad)
 print('old no fit',Counter(x['run_id'].split('-')[-1] for x in bad))
def rollback():
 # independent measurement using raw float32 states, not the controller's internal predicates
 rows=[]
 for uid,e in to.items():
  d=Path('diag')/uid;assert json.loads((d/'prefix.json').read_text())['match']
  q=read(d/'extra.csv')[0];st=read(d/'stat.csv')[0];ev=[x for x in read(d/'tree.csv') if float(x['ms'])>200]
  assert len(ev)==1 and all(e[k]==ev[0][k] for k in ['id','t','advice','dv','ms']) and float(ev[0]['dv'])==-1
  cars=read(d/'cars.csv');car=next(x for x in cars if x['id']==e['id']);k0=round(float(e['t'])*10);k1=round(float(car['merge'])*10)
  assert k1>k0
  u=[];br=[];dyn=[];s=[]
  with (d/'states.bin').open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
   offset=0
   for k in range(1,k1+1):
    n=struct.unpack_from('<i',m,offset)[0];offset+=4
    if k>=k0-2:
     a=list(struct.iter_unpack('<ifffB',m[offset:offset+17*n]));i,x,y,v,l=next(z for z in a if z[0]==int(car['index']))
     s.append(v);ls=[]
     for j,w,h,z,b in a:
      truck=cars[j]['type'][1]=='T'
      if i==j or abs(h-y)<(.9+(1.25 if truck else .9)):ls.append((w,z,16.5 if truck else 4.8,2.5 if truck else 3.5,j))
     ls.sort()
     for (a1,v1,len1,b1,j1),(a2,v2,len2,b2,j2) in zip(ls,ls[1:]):
      if i not in (j1,j2):continue
      gap=a2-a1-len2;dyn.append(gap-2-.36*v1-1.2*max(0,v1-v2));br.append(gap-2-v1*v1/(2*b1)+v2*v2/(2*b2))
    offset+=17*n
  acc=[10*(v-u) for u,v in zip(s,s[1:])];jerk=max(abs(10*(b-a)) for a,b in zip(acc,acc[1:]))
  ok=not any(float(q[k]) for k in 'stress_frames gap order strip overlap brake overspeed stationary taper accel ramp_outside_230'.split()) and not float(st['events']) and min(br)>=0 and min(dyn)>=0 and min(acc)>-3.501 and max(acc)<2.001 and jerk<4.001
  rows.append(dict(run_id=uid,t=e['t'],R=e['id'],injected_ms=e['ms'],command=e['advice'],a1=acc[2],a2=acc[3],merge=car['merge'],min_dynamic=min(dyn),min_brake=min(br),min_acc=min(acc),peak_jerk=jerk,frames=k1-k0+1,full_sweep=q['min_margin'],verified=int(ok)))
 save(out/'faults.csv',rows);print('faults',rows)
def follow():
 cache={};rows=[];counts=Counter()
 for x in un:
  uid=x['run_id'];d=Path('diag')/uid
  if x['classification']=='late_nose':
   t=float(x['nose']);car=x
  else:
   if uid not in cache:
    assert json.loads((d/'prefix.json').read_text())['match']
    cache[uid]=({i['id']:i for i in read(d/'cars.csv')},{i['id']:float(i['t']) for i in read(d/'extra_nose.csv')})
   car=cache[uid][0][x['id']];t=cache[uid][1][x['id']]
  end='pending' if t<0 else 'success' if car['exited']=='1' else 'miss'
  rows.append(dict(run_id=uid,id=x['id'],original=x['classification'],request=x['request'],deadline=x['deadline'],enter=car['enter'],queue_s=float(car['enter'])-float(x['request']),travel_to_nose_s=t-float(car['enter']) if t>=0 else '',nose=t,arrival=car['arrival'],outcome=end))
  counts[uid,end]+=1
 save(out/'followup.csv',rows)
 stats=[]
 for u,x in orig.items():
  n=int(x['n_unresolved']);a,b,c=[counts[u,j] for j in ['success','miss','pending']];assert a+b+c==n
  stats.append(dict(run_id=u,q=x['q_main'],label=x['label'],seed=x['seed'],E=x['E'],E_hi=x['E_hi'],n=n,late_exit=a,late_miss=b,remaining=c,E_final=100*(int(x['n_miss'])+b)/int(x['n_exit'])))
 save(out/'extended_rates.csv',stats)
 print(Counter((x['run_id'].split('-')[0],x['outcome']) for x in rows))
 for label in ['000','111','110','001','PASS','MIX']:
  z=[x for x in stats if x['label']==label and (x['q']=='5400' or label in ('PASS','MIX'))]
  print(label,mean(x['E_final'] for x in z))
if __name__=='__main__':
 if 'follow' in sys.argv:follow()
 else:init();candidate();rollback()
