from summarize import *
from collections import Counter,defaultdict
from statistics import mean
id=sys.argv[1]
sdir=Path('summary')/id
data=read(sdir/'data.csv')
old=read('../opt1/dev02/summary/pilot06/data.csv') if Path('../opt1/dev02/summary/pilot06/data.csv').exists() else read('previous/data.csv')
ref=read(sys.argv[2]+'/reference.csv')
ref={(v['type'],v['dest'],v['lane']):float(v['seconds']) for v in ref}
outcomes=[];strata=[];actions=[];calls=[];reasons=[];warn=[];proof=[];groups=[];failure=[];previews=[];queues=[];ev=[];roster=[];stages=[];strength=[]
same={};spike=[]
for i,r in enumerate(runs):
 d=Path(id)/r['run_id']/'attempt_01';uid=r['run_id'];v=data[i]
 assert str(i+1)==v['no']
 car=read(d/'cars.csv');inp=read('requests/'+json.loads((d/'timing.json').read_text())['demand']+'.csv')
 by={x['id']:x for x in car};cross={x['id']:float(x['t']) for x in read(d/'nose.csv')}
 sw=read(d/'extra.csv')[0]
 proof.append(dict(no=i+1,**sw))
 assert len(inp)==len(car)==len(by)
 assert not any(int(sw[k]) for k in 'gap overlap stationary order taper strip accel brake stress_frames overspeed ramp_outside_230'.split()),sw
 assert int(v['events'])==0 and float(v['terminal_s'])==0
 src=[(x['id'],x['type'],x['request'],x['dest'],x['source_lane']) for x in car if x['src']=='M']
 key=(r['seed'],r['q_main']);assert same.setdefault(key,src)==src
 cmds=read(d/'commands.csv');starts={(x['id'],x['t'],x['reason']) for x in cmds}
 actual=read(d/'speeds.csv');changes=set()
 for x in actual:
  if float(x['actual'])<float(x['free'])-1e-5:changes.add((x['id'],str(int(float(x['t'])))))
 logged=read(d/'requests_log.csv')
 for x in logged:
  action=x['action'];z=x['id'];s=x['scheme'];done=0
  if action=='lateral':
   assert (z,x['t'],s) in starts
   done=int(float(x['t'])+3<=3000 and not (0<=float(by[z]['arrival'])<float(x['t'])+3))
  if action=='speed':done=int((z,x['t']) in changes)
  x['effect']=done
  calls.append([i+1,*list(x.values())])
 for s in ['S1','S3']:
  a=[x for x in logged if x['scheme']==s]
  actions.append(dict(no=i+1,scheme=s,sent=len(a),delivered=sum(x['status']!='0' for x in a),accepted=sum(x['status']=='2' for x in a),lateral=sum(x['action']=='lateral' for x in a),lane_completed=sum(x['effect'] for x in a if x['action']=='lateral'),speed_orders=sum(x['action']=='speed' for x in a),speed_binding=sum(x['effect'] for x in a if x['action']=='speed'),acted_ids=len({x['id'] for x in a if x['effect']})))
  for k,n in Counter(x['action'] for x in a).items():reasons.append([i+1,s,k,n])
 history=read(d/'warnings.csv');marks=defaultdict(dict)
 for x in history:marks[x['id']][x['marker']]=x['lane']+'>'+x['target']
 seen=defaultdict(list);queues0=defaultdict(list)
 for x in car:
  a=float(x['request']);e=float(x['enter']);g=float(x['merge']);p=float(x['pass']);end=float(x['arrival']);u=x['id'];lane=x['source_lane'];m=x['src']=='M';dest=x['dest']=='X'
  if m:assert 1<=int(lane)<= (3 if x['type'][1]=='T' else 5)
  if e>=0:assert e>=a-1e-6
  if (e<0 or e>a):queues0[lane].append((a,e if e>=0 else 3001))
  status='waiting' if e<0 else 'on_road' if end<0 else 'exit' if x['exited']=='1' else 'passed'
  w=min(600,e-a) if e>=0 else 600
  t=end if dest and x['exited']=='1' else -1 if dest else p
  delay=max(0,(min(600,t-a) if t>=0 else 600)-ref[x['type'],x['dest'],lane]) if m else ''
  sample=int(600<=a<2400)
  outcomes.append([i+1,u,x['type'],x['dest'],inp[int(x['index'])]['initial_lane'],lane,a,e,g,p,cross.get(u,''),end,status,sample,round(w,4),round(delay,4) if m else '',x['wait'],x['lane']])
  if sample:
   seen[lane,x['type']].append((w,delay if m else g-a if g>=0 else 600,float(x['wait']),int(e>=0 and e<=a+600)))
   if dest:
    z=cross[u];reason='pending' if z<0 or z>a+600 else 'exit' if x['exited']=='1' else 'miss'
    ev.append([i+1,u,x['type'],lane,reason,*[marks[u].get(k,'') for k in '1200 2200 3200 3700 3955 4055 4200'.split()],z,round(z-a,4)])
    if reason!='exit':failure.append([i+1,u,x['type'],lane,reason,x['lane'],z,round(z-a,4)])
    assert len(marks[u])==7 or reason=='pending'
 for (l,t),x in sorted(seen.items()):
  strata.append([i+1,l,t,len(x),sum(z[3] for z in x),short(mean(z[0] for z in x)),quant([z[0] for z in x]),short(mean(z[1] for z in x)),short(mean(z[2] for z in x))])
 for l,arr in queues0.items():
  seq=sorted([(t,1) for t,e in arr]+[(e,-1) for t,e in arr]);q=0;peak=0
  for t,n in seq:
   if t>3000:break
   q+=n;peak=max(peak,q)
  queues.append([i+1,l,peak,q,sum(1 for x in car if x['source_lane']==l and 600<=float(x['enter'])<2400)*2])
 for x in read(d/'l3.csv'):stages.append([i+1,*list(x.values())])
 tree=read(d/'tree.csv');model=read(d/'inference.csv')
 strength.append([i+1,len(tree),len(model),len(read(d/'candidates.csv')),sum(float(z['candidates'])==0 for z in tree),quant([float(z['ms']) for z in tree]),sum(1 for x in car if x['src']=='R' and float(x['merge'])<0),sum(float(x['enter'])>=0 for x in car),len(car)])
 print(v['no'],v['q'],v['arm'],v['miss'],v['unknown'],v['M_pending'],v['M_slope_min'])
write(sdir/'cars_all.csv','no id type dest preferred_lane actual_start_lane request enter merge pass nose end conclusion sample entry_wait600 delay600 stopped_s final_lane'.split(),outcomes)
write(sdir/'alerts.csv','no id type start status lane nose elapsed'.split(),failure)
write(sdir/'exit_audit.csv','no id type start status p1200 p2200 p3200 p3700 p3955 p4055 p4200 nose elapsed'.split(),ev)
write(sdir/'l3.csv','no t before share J_hold J_switch gain held freight pending sync after reason'.split(),stages)
write(sdir/'lane_type.csv','no lane type sample entered600 wait_mean wait95 delay_or_ramp_L stopped_full'.split(),strata)
write(sdir/'queues.csv','no lane peak_queue end_queue arrivals_per_hour'.split(),queues)
write(sdir/'actions.csv','no t scheme id ramp status action origin target effect'.split(),calls)
write(sdir/'action_reasons.csv','no scheme reason n'.split(),reasons)
write(sdir/'coverage.csv','no decisions inference candidates no_fit p95_ms background_R_unmerged entered reserved'.split(),strength)
save(sdir/'strategy.csv',actions);save(sdir/'safety.csv',proof)
for k in ('S1','S3'):
 print(k,{f:sum(x[f] for x in actions if x['scheme']==k) for f in list(actions[0])[2:]})
print(Counter(x[-1] for x in stages));print('models',[sum(float(v or 0) for v in z) for z in zip(*strength)])
for x in [data,old]:
 print('total',[(k,sum(float(v[k]) for v in x)) for k in 'R AP merged R_success X miss unknown sw_samples sw_checks wall R_wait_s'.split()])
 print('min/max',min(float(v['min_margin']) for v in x),min(float(v['sw_min_margin']) for v in x),max(float(v['peak_ms']) for v in x))
 for q in ('3000','4000','5400'):
  for a in ('N','000','111'):
   b=[v for v in x if v['q']==q and v['arm']==a]
   row=dict(q=q,arm=a,**{k:round(mean(float(v[k] or 0) for v in b),4) for k in 'L Q W E_lo E_hi M_pending M_slope_min M_in_h M_wait95 R_wait95'.split()})
   if x is data:groups.append(row);print(*row.values())
save(sdir/'groups.csv',groups)

