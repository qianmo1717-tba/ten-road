"""Conservative dual occupancy screening. Independent of native SUMO following."""
import sys,math,collections
from road import *
def inspect(tag,dt):
 path=Path('private')/tag/'traj.xml';prev={};stats={};eg={};traces=[];ct=0;ids=set();delay=0;earliest={};merges={};unique={};pmin=99
 def flag(k,key,obs):
  nonlocal stats
  unique.setdefault(k,set()).add(key)
  if k not in stats or stats[k]>obs[-1]:stats[k]=obs[-1];eg[k]=[t,key,*obs]
 for _,row in E.iterparse(path):
  if row.tag!='timestep':continue
  t=float(row.get('time'));lanes=[[] for i in range(6)];frame={}
  for v in row:
   i=v.get('id');typ=v.get('type');L,w,a=(16.5,2.5,2.5) if typ[1]=='T' else (4.8,1.8,3.5)
   x=float(v.get('x'));Y=float(v.get('y'));u=float(v.get('speed'));last=prev.get(i,(x,Y,u));x0,y0,u0=last
   frame[i]=(x,Y,u);ids.add(i);ct+=1
   if i.startswith('R') and Y>w/2 and x<320:merges.setdefault(i,t)
   if 284<t<292 and -80<x<450:traces.append((t,i,typ,x,Y,u,v.get('lane')))
   if i in prev:
    acc=(u-u0)/dt
    if acc<-a-.001:flag('braking',i,[typ,x,Y,u0,u,acc])
    if min(u0,u)<.01 and abs(y0-Y)>.001:flag('stationary_or_stopping_lateral',i,[x,Y,u,-abs(y0-Y)])
    if x>=3400 and x0-L<4200 and min(y0,Y)-w/2<11.75 and max(y0,Y)+w/2>11.25:flag('solid_strip',i,[x,Y,-1])
   if 0<x<320 or 3900<x<4200:
    width=3.5*max(0,min(1,(320-x)/90 if x<330 else (x-L-3955)/100))
    if Y-w/2+width<-.001:flag('envelope',i,[x,Y,Y-w/2+width])
   for l,c in enumerate(y):
    half=(3.5 if not l else 3.75)/2+w/2
    if max(Y,y0)>c-half and min(Y,y0)<c+half:lanes[l].append((x,i,L,Y,u,w,x0,u0,y0))
  for l in lanes:
   l.sort()
   for (x,i,L,Y,u,w,x0,u0,y0),(z,j,B,A,v,W,z0,v0,a0) in zip(l,l[1:]):
    gap=z-B-x;g0=z0-B-x0;M=min(gap,g0)-dt*dt-2-.36*max(u0,u)-1.2*max(0,u-v,u0-v0)
    pmin=min(pmin,M)
    if M<0:
     key=i+'/'+j;physical=max(Y-A,y0-a0)>=-(w+W)/2 and min(Y-A,y0-a0)<=(w+W)/2
     flag('dual_margin',key,[x,Y,A,gap,M])
     if physical:
      flag('body_margin',key,[x,Y,A,gap,M])
      if min(gap,g0)<0:flag('overlap',key,[x,Y,A,gap,min(gap,g0)])
  prev=frame;row.clear()
 data=dict(steps=ct,ids=len(ids),ramp_entered=sum(k.startswith('R') for k in ids),ever_inside_L1_before320=len(merges),min_margin=pmin,unique={k:len(v) for k,v in unique.items()},worst=eg)
 Path('audit_'+tag+'.json').write_text(json.dumps(data,indent=2))
 write('trace_'+tag+'.csv',['time','id','type','xfront','ycenter','speed','lane'],traces)
 print(tag,data,flush=True)
if __name__=='__main__':
 for tag,dt in [('sl10',.1),('sl05',.05)]:inspect(tag+'_3000_760101_480_300',dt)
