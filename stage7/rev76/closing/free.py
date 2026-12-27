from batch import *
import xml.etree.ElementTree as ET
from road import write
src='3000_760101_0'
target='3000_900000_0'
xs=read('requests/'+src+'.csv')


out=[]
for typ in ('HP','HT','AP','AT'):
 for dest in ['D','X']:
  for ln in range(1,4 if typ.endswith('T') else 6):
   a=next(k for k in xs if k['type']==typ).copy()
   i=len(out);a.update(scenario_id='3000_900000_M',seed='900000',vehicle_id=f'M{i:05}',destination=dest,initial_lane=ln,t_request=i*440+1)
   out.append(list(a.values()))


write('requests/'+target+'.csv',list(xs[0]),out)
d=go('single',sys.argv[1],3000,900000,0,'000',.1,len(out)*440)
ref=[]
for x,r in zip(read(d/'cars.csv'),out):
 t=float(x['pass' if x['dest']=='D' else 'arrival'])-float(x['request'])
 assert 0<t<440 and (x['dest']=='D' or x['exited']=='1'),x
 ref.append([x['type'],x['dest'],r[11],round(t,3)])
assert len(ref)==32
write(d.parent/'reference.csv',['type','dest','lane','seconds'],ref)

