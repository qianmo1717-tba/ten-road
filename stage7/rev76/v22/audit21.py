from launch import *
import math,statistics,traceback
from summarize import save,quant
refs={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in read('reference.csv')}
def audit(r,folder='raw'):
 uid=r['run_id'];d=Path(folder)/uid/'attempt_01'
 get=lambda name:read(d/(name+'.csv'))
 st=get('stat')[0];sw=get('extra')[0];meta=json.loads((d/'timing.json').read_text())
 conf=json.loads((d/'config.json').read_text())
 req=Path('requests')/(meta['demand']+'.csv');rows=read(req)
 assert conf['run']==r and conf['input_hash']==sha(req) and meta['exit']==0 and meta['arm']==r['strategy'][1:]
 code=Path('VCTRL.cs' if r['batch']=='CTRL' else 'VORG.cs')
 assert meta['source_sha']==sha(code) and float(st['time'])==3000 and int(sw['frames'])==30000
 cars=get('cars');queue=get('queue');cmd=get('commands');act=get('requests_log');l3=get('l3');spd=get('speeds');tree=get('tree')
 cross={x['id']:float(x['t']) for x in get('extra_nose')}
 assert len(cars)==len(rows)==len(set(x['id'] for x in cars)) and len(queue)==3000 and len(l3)==50
 counts=Counter();wait=[];ap=[];delay=[];dt=[];dp=[];changes=Counter(x['id'] for x in cmd)
 entry=Counter();gone=Counter();requests=Counter()
 for x in cars:
  a=float(x['request']);e=float(x['enter']);p=float(x['pass']);g=float(x['merge']);end=float(x['arrival']);u=rows[int(x['index'])]
  assert (x['id'],x['src'],x['dest'],x['type'],a)==(u['vehicle_id'],u['source'],u['destination'],u['type'],float(u['t_request']))
  assert int(x['changes'])==changes[x['id']]
  requests[math.ceil(a)]+=1
  if e>=0:
   assert e>=a;entry[math.ceil(e)]+=1
  if end>=0:assert 0<=e<=end;gone[math.ceil(end)]+=1
  m=x['src']=='M';ex=x['dest']=='X'
  counts['Q']+=int(600<=p<2400 and m and not ex)
  counts['M_in']+=int(m and 600<=e<2400)
  if not 600<=a<2400:continue
  if ex:
   counts['X']+=1
   if not a<=cross[x['id']]<=a+600:counts['unresolved']+=1
   elif x['exited']=='0':counts['miss']+=1
  if m:
   t=(end if x['exited']=='1' else -1) if ex else p
   v=max(0,(min(600,t-a) if t>=0 else 600)-refs[x['type'],x['dest'],x['source_lane']])
   delay.append(v);(dt if x['type'][1]=='T' else dp).append(v);wait.append(min(600,e-a) if e>=0 else 600)
  else:
   counts['R']+=1;counts['R_fail']+=int(not a<=g<a+600)
   if x['type']=='AP':ap.append(g-a if a<=g<a+600 else 600)
 total=entered=departed=0
 for i,x in enumerate(queue,1):
  total+=requests[i];entered+=entry[i];departed+=gone[i]
  assert i==int(x['t']) and total==entered+int(x['main_pending'])+int(x['ramp_pending']) and entered==departed+int(x['active']),(i,x,total,entered,departed)
 assert total==len(cars)
 byid={u['vehicle_id']:u for u in rows}
 events=Counter();lateral=Counter();speeds=set();repeated=Counter()
 for x in act:
  s=x['scheme'];u=byid[x['id']];t=float(x['t']);k=int(t*10);v=x['action']
  assert r[s]=='1' and u['route_visible']=='1' and u['type']!='AT'
  if s=='S3':assert u['source']=='M' and u['destination']=='D' and x['ramp'].startswith('R')
  else:assert u['destination']=='X'
  z=((int(u['event_seed'])+int(t)//10*104729)%2147483647)*48271%2147483647
  status=0 if z>=1073741824 else 2 if u['authorization']=='1' or u['drive']=='H' and z*48271%2147483647<1073741824 else 1
  assert int(x['status'])==status and (status==2 or v==('lost' if not status else 'refused'))
  events[s]+=1;events[s+'_'+v]+=1;events[s+'_ok']+=int(status==2)
  if status==2:repeated[x['t'],x['id']]+=1
  if v=='lateral':lateral[x['t'],x['id'],s,x['from'],x['to']]+=1
  if v=='speed':speeds.add((k,x['id']))
 assert lateral==Counter((x['t'],x['id'],x['reason'],x['origin'],x['target']) for x in cmd if x['reason'] in ('S1','S3'))
 effective=set();ticks=set()
 for x in spd:
  k=round(float(x['t'])*10);key=(k//10*10,x['id'])
  assert key in speeds and k%10<=1 and float(x['actual'])==min(float(x['free']),-.5)
  ticks.add(key)
  if float(x['actual'])<float(x['free']):effective.add(key)
 assert ticks=={a for a in speeds if a[0]<30000}
 assert not any(n>1 for n in lateral.values())
 if r['batch']=='ORG':
  assert all((x['reason']!='off')==(r['S2']=='1') for x in l3)
  assert all(bool(events[s])==(r[s]=='1') for s in ('S1','S3'))
 ms=[float(x['ms']) for x in tree]
 assert (ms or not ap) and sum(v>200 for v in ms)==int(st['timeout'])
 risks=sum(float(st[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper collide teleport'.split())+sum(float(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames max_stop_s'.split())
 misses=counts['miss'];unknown=counts['unresolved'];X=counts['X']
 out=dict(run_id=uid,attempt=1,status='COMPLETE',input_hash=conf['input_hash'],policy_hash=meta['source_sha'],actual_end_s=st['time'],n_ap=len(ap),sum_capped_s=round(sum(ap),6),n_merge=sum(x<600 for x in ap),n_main=len(delay),sum_delay_s=round(sum(delay),6),main_pass=counts['Q'],n_exit=X,n_miss=misses,n_unresolved=unknown,n_safety=math.ceil(risks),n_timeouts=int(st['timeout']),n_unverified=int(st['orphan']),audit_path=d.as_posix())
 lanes=hashlib.sha256(str([(x['id'],x['source_lane']) for x in cars]).encode()).hexdigest()
 out.update(batch=r['batch'],q_main=r['q_main'],seed=r['seed'],arm=r['strategy'][1:],case=r['case'],planner=r['planner'],reserved=total,entered=entered,departed=departed,active=entered-departed,pending=total-entered,R=counts['R'],R_fail=counts['R_fail'],source_hash=lanes,L=statistics.mean(ap) if ap else '',Q=counts['Q']*2,W=statistics.mean(delay),E=100*misses/X,E_hi=100*(misses+unknown)/X,W_truck=statistics.mean(dt),W_car=statistics.mean(dp),main_in=counts['M_in']*2,wait95=quant(wait),min_margin=st['min_margin'],sweep_margin=sw['min_margin'],checks=sw['checks'],ms95=quant(ms),msmax=max(ms,default=0),calls=len(ms),no_fit=sum(x['target']=='-1' for x in tree),multi_ok=sum(v>1 for v in repeated.values()),S2_eval=sum(x['reason']!='off' for x in l3),S2_change=sum(x['reason'] in ('passenger','open') for x in l3),S3_effective=len(effective),**{k:events[k] for k in 'S1 S1_ok S1_lateral S1_lost S1_refused S1_blocked S3 S3_ok S3_lateral S3_lost S3_refused S3_busy S3_speed'.split()})
 return out
def check(key,folder='raw'):
 data=[audit(r,folder) for r in blocks[key]]
 save(Path(folder)/(key+'.csv'),data)
 for x in data:print(x['run_id'],*(round(float(x[k]),4) for k in 'reserved entered n_ap n_merge L Q W E n_exit n_miss n_unresolved n_safety n_timeouts n_unverified R_fail S1_lateral S2_eval S2_change S3_lateral S3_speed S3_effective multi_ok'.split()),flush=True)
 for k in ('input_hash','reserved','n_ap','n_exit','n_main','source_hash'):
  if k=='source_hash' and key.startswith('L3'):continue
  assert len(set(x[k] for x in data))==1,k
 assert all(not any(x[k] for k in ('n_unresolved','n_safety','n_timeouts','n_unverified')) for x in data),'HOLD '+key
 print('PASS',key,flush=True)
if __name__=='__main__':check(sys.argv[1])
