from common import *
import mmap,struct,numpy as np
fmt=np.dtype([('idx','<i4'),('x','<f4'),('y','<f4'),('v','<f4'),('lane','u1')])
def boolean(x):return int(bool(x))
def frames(d,cars,t,R,F,P):
 pos=0;ct=Counter();res={};trace=[]
 ramp=np.array([x['src']=='R' for x in cars.values()])
 rid,fid=[int(cars[i]['index']) for i in (R,F)];pid=int(cars[P]['index']) if P else -1
 assert all(i==int(x['index']) for i,x in enumerate(cars.values()))
 with (d/'states.bin').open('rb') as file,mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as m:
  for k in range(1,t*10+301):
   n=struct.unpack_from('<i',m,pos)[0];pos+=4
   j=k-t*10
   if j>=0:
    a=np.frombuffer(m,dtype=fmt,offset=pos,count=n)
    mask=ramp[a['idx']]&(a['x']>=-400)&(a['x']< -90)&(a['lane']==0)
    slow=int(np.count_nonzero(mask&(a['v']<5)))
    if j<300:ct['slow30']+=slow
    if j<100:ct['slow10']+=slow
    if j in [0,1,2,10,100,300]:
     ids={v:i for i,v in enumerate(a['idx'])}
     r=a[ids[rid]];f=a[ids[fid]]
     xF,vF,xR,vR=map(float,(f['x'],f['v'],r['x'],r['v']))
     space=float(a[ids[pid]]['x'])-xF-(16.5 if cars[P]['type'][1]=='T' else 4.8) if pid in ids else ''
     trace.append(dict(dt=j/10,xF=xF,vF=vF,xR=xR,vR=vR,space=space,slow=slow))
     if j in [0,2,10,100,300]:
      res['vF'+str(j)]=vF;res['xR'+str(j)]=xR;res['xF'+str(j)]=xF
      res['space'+str(j)]=space
     del r,f
    del a
   pos+=17*n
 res['aF']=(res['vF2']-res['vF0'])/.2
 return dict(**res,slow10=ct['slow10']*.1,slow30=ct['slow30']*.1),trace
def arm(d,e):
 t=int(e['t']);R,F,P=[e[j] for j in ('R','F','P')]
 cars={x['id']:x for x in read(d/'cars.csv')};r=cars[R]
 def capped(x):
  a=float(x['request']);g=float(x['merge']);return min(600,g-a) if g>=a else 600
 shift=next((x for x in read(d/'commands.csv') if x['id']==R and x['reason']=='merge'),None)
 dt=float(shift['t'])-t if shift else 9999
 same=bool(shift and (shift['back'],shift['front'])==(F,P))
 assert dt>=0
 speeds=[x for x in read(d/'speeds.csv') if x['id']==F and t<=float(x['t'])<t+.2]
 eff=any(float(x['free'])>float(x['actual']) for x in speeds)
 owners=[x['ramp'] for x in read(d/'requests_log.csv') if x['scheme']=='S3' and int(x['t'])==t and x['id']==F and x['action']=='speed']
 assert len(owners)<=1
 gaps=[]
 with (d/'gap.csv').open(encoding='utf-8-sig') as f:
  for x in csv.DictReader(f):
   h=float(x['t'])-t
   if h>30:break
   if x['R']!=R or h<0:continue
   if (x['F'],x['P'])!=(F,P) or abs(h-.2*len(gaps))>1e-5:break
   gaps.append(x)
 assert gaps[0]==e
 z,trace=frames(d,cars,t,R,F,P)
 truth=next(x for x in read(d/'truth.csv') if x['id']==F)
 res=dict(R=R,F=F,P=P,t=t,x=e['x'],v=e['v'],theta=truth['theta'],p=truth['p'],type=truth['type'],owner=owners[0] if owners else '',effective=int(eff),origin_gap_open=int(min(float(e['lo']),float(e['hi']))>=0),target_L=capped(r),target_merge=r['merge'],start=dt if shift else '',merge_F=shift['back'] if shift else '',merge_P=shift['front'] if shift else '',same_ever=int(same),**z)
 q=read(d/'queue.csv')
 for u in (10,30):
  a=gaps[:5*u+1];best=-10000;longest=streak=0;initial=None;opened=-1
  for i,x in enumerate(a):
   m=min(float(x['lo']),float(x['hi']));best=max(m,best)
   streak=streak+1 if m>=0 else 0;longest=max(longest,streak)
   if m>=0 and opened<0:opened=i*.2
  for key,val in dict(use=int(same and dt<=u),continuous=int(same and dt<=u and dt<=(len(a)-1)*.2+1e-6),formed=int(best>=0),newly=int(best>=0 and not res['origin_gap_open']),hold=int(longest>=6),hold_s=round(max(0,longest-1)*.2,1),track_s=round((len(a)-1)*.2,1),first_gap_s=opened,peak_margin=best,pending_s=sum(int(x['ramp_pending']) for x in q[t-1:t-1+u])).items():res[key+str(u)]=val
 a=json.loads((d/'record.json').read_text())
 for k in ['L','Q','W','E','E_hi','W_car','W_truck','n_unresolved','n_ap','n_main','n_exit','min_margin','sweep_margin','n_safety','n_unverified','n_timeouts','msmax']:res[k]=a[k]
 aps={x['id']:capped(x) for x in cars.values() if x['type']=='AP' and x['src']=='R' and 600<=float(x['request'])<2400}
 assert abs(st.mean(aps.values())-float(a['L']))<1e-7
 return res,trace,aps
def event(p):
 k=p.parent.name;g=p.parent.parent;ref=json.loads(p.read_text())
 e=json.loads((g/'keep/targets.json').read_text())[k]
 q,s,w=g.name.split('_');meta=dict(group=g.name,window=k,q=q,seed=s,world=w)
 x,ta,a=arm(g/'keep',e);y,tb,b=arm(g/k,e)
 assert x['owner']==e['R'] and y['owner']!=e['R'] and a.keys()==b.keys()
 diff={i:a[i]-b[i] for i in a}
 res=dict(**meta,R=e['R'],F=e['F'],P=e['P'],t=e['t'],x=e['x'],type=x['type'],theta=x['theta'],p=x['p'],identical=ref['identical'],effective=x['effective'],takeover=int(bool(y['owner'])),new_owner=y['owner'],initial_open=x['origin_gap_open'],other_AP_changed=sum(abs(v)>1e-7 for i,v in diff.items() if i!=e['R']),other_AP_sum=sum(v for i,v in diff.items() if i!=e['R']))
 assert abs(st.mean(diff.values())-(x['L']-y['L']))<1e-7
 for j in 'target_L use10 use30 same_ever continuous10 continuous30 formed10 formed30 newly10 newly30 hold10 hold30 hold_s10 hold_s30 aF vF2 vF10 vF100 vF300 xF2 xF10 xF100 xR10 xR100 space2 space10 space100 slow10 slow30 pending_s10 pending_s30 L Q W E E_hi W_car W_truck'.split():
  res[j]=float(x[j])-float(y[j]) if x[j]!='' and y[j]!='' else ''
  if isinstance(res[j],float) and abs(res[j])<1e-9:res[j]=0
 for j in ('use10','use30','formed10','hold10','same_ever','target_L'):
  res['keep_'+j]=x[j];res['drop_'+j]=y[j]
 res.update(E_low=x['E']-y['E_hi'],E_high=x['E_hi']-y['E'],physical=int(abs(res['vF2'])>1e-5))
 if ref['identical']:assert not any(res[k] for k in ['physical','target_L','L','Q','W','E','use10','slow30'])
 records=[dict(**meta,branch=k2,**r) for k2,r in [('keep',x),('drop',y)]]
 trace=[dict(**meta,branch=k2,**r) for k2,ts in [('keep',ta),('drop',tb)] for r in ts]
 return res,records,trace
if __name__=='__main__':
 done=set();a=[];b=[];c=[]
 while True:
  paths=set(Path('raw').glob('*/*/prefix.json'))
  for p in sorted(paths-done):
   x,r,t=event(p);a.append(x);b.extend(r);c.extend(t);done.add(p)
   print(len(a),x['group'],x['window'],x['physical'],x['target_L'],x['use10'],flush=True)
  if paths:save(out/'pairs.csv',a);save(out/'arms.csv',b);save(out/'trace.csv',c)
  if (out/'prefix.csv').exists() and len(done)==len(read(out/'prefix.csv')):break
  time.sleep(10)

