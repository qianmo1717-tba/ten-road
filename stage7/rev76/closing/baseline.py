from batch import *
from collections import Counter
from road import write
old=Path('../opt1/dev02')
unknown=[];miss=[];source=[]
for r in runs:
 u=r['run_id'];d=old/'pilot06'/u/'attempt_01';a=read(d/'cars.csv');cross={v['id']:float(v['t']) for v in read(d/'nose.csv')}
 cmd=read(d/'commands.csv');x=read(Path('requests')/(json.loads((d/'timing.json').read_text())['demand']+'.csv'));by={v['vehicle_id']:v for v in x}
 outcomes=Counter();wait=Counter();at=Counter()
 for z in a:
  i=z['id'];q=float(z['request']);e=float(z['enter']);l=by[i]['initial_lane']
  if e<0:wait[l]+=1
  if not 600<=q<2400 or z['dest']!='X':continue
  t=cross[i];h=q+600
  if t<0 or t>h:
   why='queue' if e<0 or e>h else 'in_network'
   unknown.append([u,i,z['type'],l,q,e,h,t,z['lane'],why])
  elif z['exited']=='0':
   why='miss'
   last=[f for f in cmd if f['id']==i and float(f['t'])<t]
   miss.append([u,i,z['type'],l,e,t,z['lane'],len(last),last[-1]['reason'] if last else 'none'])
  else:why='ok'
  outcomes[l,why]+=1
  if why=='miss':at[z['lane']]+=1
 source.append([u,*[wait[str(j)] for j in range(6)]])
 if r['seed']=='760101':print(u[:33],wait,at)
 if r['q_ramp']=='0' and r['q_main']=='3000':print(outcomes)
print(Counter(x[-1] for x in unknown),len(miss))
write('old_pending.csv','uid id type lane request enter deadline nose final reason'.split(),unknown)
write('old_misses.csv','uid id type initial enter nose final changes last'.split(),miss)
write('old_queue.csv','uid R L1 L2 L3 L4 L5'.split(),source)
