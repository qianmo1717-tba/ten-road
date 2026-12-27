from batch import *
from road import write
from collections import Counter
# Additional diagnostics are outside the pilot summary.
def synth(seed,generate,dt,arm,duration,tag):
 target=Path('requests')/f'4000_{seed}_0.csv'
 write(target,generate[0].keys(),[list(r.values()) for r in generate])
 d=go(tag,'extras3',4000,seed,0,arm,dt,duration)
 return d
def profile(seed,share,name,h):
 a=read('requests/4000_760101_0.csv')
 for i,r in enumerate(a):
  t=float(r['t_request'])
  if t<share:
   r.update(type='HP',initial_lane=str(i%5+1),private_theta='22.5',drive='H',authorization='0')
  else:r.update(type='HT',initial_lane=str(i%3+1),private_theta='22.5',drive='H',authorization='0')
 d=synth(seed,a,h,'111',1500,name)
 print(name,read(d/'stat.csv'),[(x['t'],x['reason']) for x in read(d/'l3.csv') if x['before']!=x['after']])
def blind():
 src=read('requests/3000_760101_480.csv')
 for dt,id in [(.1,0),(.05,1)]:
  rec=[]
  for r in src:
   if float(r['t_request'])>300:
    r.update(destination='X' if r['destination']=='D' else 'D',private_theta='39')
   rec.append(r)
  d=synth(889991+id,rec,dt,'000',300,'blind'+str(id))
  out=[]
  for n in ['tree','commands','cars','inference','candidates','queue','events']:
   def clean(p):return [{k:v for k,v in x.items() if k!='ms'} for x in read(p/(n+'.csv'))]
   out.append([n,clean(d)==clean(Path('diag')/('mix_'+str(id)))])
  print('future',dt,out)
  write(d/'blind.csv',['file','identical'],out)
  assert all(v for _,v in out)
if __name__=='__main__':
 for j,h in enumerate([.1,.05]):profile(890000+j,590,'switch'+str(j),h)
 blind()


