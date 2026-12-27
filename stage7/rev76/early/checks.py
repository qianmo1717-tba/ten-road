from road import *
import numpy as np,sys,gzip
def margin(xf,vf,lf,xb,vb,lb):return xf-xb-(lf+lb)/2-2-.36*vb-1.2*max(0,vb-vf)
def width(front,length):
 if front<=320:return 3.5*min(1,max(0,(320-front)/90))
 return 3.5*min(1,max(0,(front-length-3955)/100))
def smokecheck(base):
 data={}
 for _,e in E.iterparse(base/'single_fcd.xml'):
  if e.tag!='vehicle':continue
  i=e.get('id');x=float(e.get('x'));Y=float(e.get('y'));truck=i[1]=='T' and len(i)>2
  w,L=(2.5,16.5) if truck else (1.8,4.8)
  if 0<=x<=320 or 3900<=x<=4200:
   m=Y-w/2+width(x,L)
   if i not in data or m<data[i][0]:data[i]=(m,x)
  e.clear()
 return [[i,round(v,4),x] for i,(v,x) in data.items()]
def admissible(x,v,t,end):return v>0 and x+v*(t+3)+2.4<=end+1e-9
def check4(x,v,n):return x<3400 and (3400-x)/v>=3*n+3
def decide(pkt,now):
 seen=[q for q in pkt if q['t']+q['delay']<=now and q['expires']>=now]
 return 'hold' if not seen else 'wait' if min(seen,key=lambda z:-z['t'])['gap']<15 else 'request'
def endstate(gain,ticks,hold,clearing,truck,pending,sync):
 if not sync:return 'MIX'
 if clearing>=300 and (truck or pending):return 'MIX'
 if gain>.05 and ticks>=2 and hold>=300:
  return 'CLEAR' if truck or pending else 'PASS'
 return 'MIX'
def valid(a,dt):
 return np.all((np.diff(a[:,1])==0)|(np.diff(a[:,0])>1e-6)) and np.all(a[:,1]-.9+np.minimum(3.5,np.maximum(0,(320-a[:,0]-2.4)*3.5/90))>=-1e-7) and np.max(np.abs(np.diff(a[:,1])))<=3*dt
def regress(src):
 obs=[]
 def record(i,flag,data):
  obs.append([i,dt,'PASS' if flag else 'FAIL',str(data)])
 raw=json.load(gzip.open(src/'work/s6/release/raw/R0009.json.gz'))['frames']
 for dt in (.1,.05):
  speeds=np.linspace(0,27,55)
  def inject(front,rear):
   return [v for v in speeds if all(min(margin(front+15*h,15,16.5,h*v,v,4.8),margin(h*v,v,4.8,rear+29*h,29,4.8))>=0 for h in (0,dt,.2))]
  denied=inject(17,-15);yes=inject(75,-60)
  record('R01',not denied and len(yes)>0,dict(first=len(denied),later=len(yes),retained_ticket=1))
  fx=np.array([[z[1:6] for z in sorted(frame['vehicles'])] for frame in raw])
  seq=[];dual=0;low=999
  for t0 in np.arange(0,len(raw)-1,dt*10):
   j=int(t0);V=fx[j]+(fx[j+1]-fx[j])*(t0-j);X=V[1,0]
   a=[0,2,3];pair=(min([u for u in a if V[u,0]>X],key=lambda u:V[u,0],default=-1),max([u for u in a if V[u,0]<=X],key=lambda u:V[u,0],default=-1))
   if not seq or seq[-1][1:]!=pair:seq.append((round(t0/10,3),*pair))
   if abs(V[1,2]+1.875)<1:dual+=1
   for i in range(4):
    for j in range(i):
     if abs(V[i,2]-V[j,2])>2+.5*dt*3:continue
     front,rear=sorted([i,j],key=lambda u:-V[u,0])
     low=min(low,margin(*V[front,[0,1,3]],*V[rear,[0,1,3]])-dt**2)
  record('R02',seq[0][1:]==(2,0) and seq[1][1:]==(0,3) and dual>0 and low>=0,dict(changes=seq[:2],dual=dual,margin=round(low,3),source='stage6 reconstruction, interpolation at 0.05'))
  ts=np.arange(0,3+dt/2,dt);u=ts/3;arc=(10*u**3-15*u**4+6*u**5)*3.625-1.75
  path=np.c_[100+ts*20,arc];withdraw=np.c_[100+ts*20,-1+(-.75)*(10*u**3-15*u**4+6*u**5)]
  outcomes=[valid(a,dt) for a in [path,withdraw,np.c_[np.ones(len(ts))*100,arc],np.c_[270+ts*15,arc],np.c_[path[:,0],np.where(ts<1,-1.75,1.875)]]]
  record('R03',outcomes==[True,True,False,False,False],outcomes)
  test=[check4(3200,25,n) for n in (1,2)]+[check4(3400,25,1),check4(4200,25,1)]
  record('R04',test==[True,False,False,False],test)
  # A planned gap which closes under a sudden brake must be rejected.
  ts=np.arange(0,2+dt/2,dt)
  m=[margin(25+25*t-3*t*t,25-6*t,4.8,25*t,25,4.8) for t in ts]
  def launch(accept,expiry,ms,minm,cap):return accept and expiry>=1 and ms<=200 and minm>=0 and cap>=25
  checks=[launch(*args) for args in [(1,1,5,1,28),(0,1,5,1,28),(1,0,5,1,28),(1,1,205,1,28),(1,1,5,min(m),28),(1,1,5,1,15)]]
  states=[endstate(.06,2,300,a,b,c,d) for a,b,c,d in [(0,1,0,1),(300,1,0,1),(100,0,0,1),(0,0,0,0)]]
  record('R05',checks==[True]+[False]*5 and states==['CLEAR','MIX','PASS','MIX'],(checks,states))
  pkt=[dict(t=0,delay=.4,expires=1,gap=20,truth=42,route='X'),dict(t=2,delay=0,expires=4,gap=2)]
  altered=[dict(pkt[0],truth=0,route='D'),dict(pkt[1],gap=82)]
  a=[decide(pkt,s) for s in [.4-dt,.4,1.2]]
  record('R06',a==['hold','request','hold'] and decide(altered,.4)==a[1],a)
 write('regressions.csv',['test','step','verdict','observation'],obs)
 print([x for x in obs if x[2]!='PASS'])
def t02():
 rng=np.random.default_rng(76002);rows=[]
 for case in ['normal','reorder','taper','solid']:
  for i in range(50):
   v=rng.uniform(14,28);x=rng.uniform(*dict(normal=(0,55),reorder=(0,110),taper=(160,290),solid=(3120,3370))[case]);end=3400 if case=='solid' else 320
   # Target lane tracks. Pass before or after the closest vehicle, never reverse order during overlap.
   pos=np.array([-100,rng.uniform(-58,-10),rng.uniform(12,64),118]);speeds=rng.uniform(17,29,4)
   if case=='reorder':speeds[1]=31;speeds[2]=14
   for dv in (-1,0,1):
    for slot in (1,2):
     q=v+dv;f=slot+1;b=slot
     def sweep(step):
      t=np.arange(1,7+step/2,step)
      lo=margin(pos[f]+speeds[f]*t,speeds[f],4.8,q*t-.5*dv,q,4.8)
      hi=margin(q*t-.5*dv,q,4.8,pos[b]+speeds[b]*t,speeds[b],4.8)
      n=round(3/step)
      a=np.minimum(lo,hi)
      return bool(np.any((np.lib.stride_tricks.sliding_window_view(a,n+1).min(1)>=0)&(x+q*t[n:]-.5*dv+2.4<=end)))
     def model():
      # Constant post-approach speeds => both endpoint inequalities suffice.
      left=1;right=min(4,(end-x+.5*dv-2.4)/q-3)
      for h in [0,3]:
       for a,d in [(margin(pos[f]+speeds[f]*h,speeds[f],4.8,q*h-.5*dv,q,4.8),speeds[f]-q),(margin(q*h-.5*dv,q,4.8,pos[b]+speeds[b]*h,speeds[b],4.8),q-speeds[b])]:
        if d>0:left=max(left,-a/d)
        elif d<0:right=min(right,-a/d)
        elif a<0:return False
      return math.ceil(left*20-1e-9)<=math.floor(right*20+1e-9)
     z=sweep(.05);y0=sweep(.1);a=model()
     rows.append([case,i,dv,slot,int(z),int(y0),int(a),int(end-x>=100),int((end-x)/v>=5),int(min(pos[f],-pos[b])>=18)])
 write('enumeration.csv',['case','state','dv','slot','dense05','dense10','reachable','distance100','time5','static18'],rows)
 sums=[]
 for col in range(5,10):
  for s0 in ['all','normal','reorder','taper','solid']:
   h=[r for r in rows if r[0]==s0 or s0=='all'];n=sum(r[4] for r in h)
   sums.append([s0,['dense10','reachable','distance100','time5','static18'][col-5],len(h),n,sum(r[4] and not r[col] for r in h),sum(not r[4] and r[col] for r in h)])
 write('T02.csv',['case','method','n','feasible','miss','false_pass'],sums);print(sums[5])
def svo():
 a=np.array(list(csv.reader((P/'svo_reference.csv').open(encoding='utf-8-sig')))[1:],float);p=a[:,5]
 def belief(F,now,events,donor=False):
  y=np.ones(46)/46;end=-np.inf
  for i,start,t0,forced in events:
   if (i!=F)!=donor or forced or start<end or t0>now:continue
   y*=p;y/=y.sum();end=t0
  return y@p
 ev=[(1,0,1,False)];b=belief(1,0,ev);a1=belief(1,1,ev)
 assert np.allclose(p/p.sum(),a[:,6]) and np.isclose(b,belief(2,2,ev)) and np.isclose(a1,belief(1,2,ev+ev+[(1,1,2,True)]))
 assert np.isclose(b,belief(2,.8,ev,True)) and np.isclose(a1,belief(2,1,ev,True))
 assert 9-7*b>4.5>9-7*a1>4
 Path('T05.json').write_text(json.dumps(dict(before=b,after=a1,cost=[9-7*b,9-7*a1],checks=['reset','dedup','forced','causal_donor','action_boundary'])))
 rng=np.random.default_rng(76007);x,z=rng.random((2,10000))
 write('T07.csv',['coverage','acceptance','n','received','accepted'],[[u,v,len(x),int((x<u).sum()),int(((x<u)&(z<v)).sum())] for u in (0,.5,1) for v in (0,.5,1)])
if __name__=='__main__':
 regress(Path(sys.argv[1]));t02();svo()
 h=smokecheck(net);print(min(x[1] for x in h));write('envelope.csv',['vehicle','min_margin','x'],h)
 if Path('private/road_v0').exists():write('envelope_v0.csv',['vehicle','min_margin','x'],smokecheck(Path('private/road_v0')))
