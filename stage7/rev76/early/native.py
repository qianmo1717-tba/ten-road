"""Independent SUMO source injection regression. This is not a controller comparison."""
from road import *
import sys
def run(q,seed,rate,tag,end,extra=None):
 folder=Path('private')/tag;folder.mkdir(exist_ok=True)
 req=read(Path('private/requests')/f'{q}_{seed}_{rate}.csv')
 a=[list(x.values()) for x in req if float(x['t_request'])<end];b=[]
 for v in a:v[9]=float(v[9]);v[11]=int(v[11]);b.append(v)
 routes(b,folder/'demand.xml')
 cmd=['sumo','-n',str((net/'road.net.xml').resolve()),'-r','demand.xml','--end',str(end),'--step-length','.1','--lanechange.duration','3','--time-to-teleport','-1','--no-step-log','--seed',str(seed),'--fcd-output','traj.xml','--tripinfo-output','trips.xml','--tripinfo-output.write-unfinished','--collision.action','warn']
 if extra:
  j=cmd.index('--lanechange.duration');cmd[j:j+2]=['--lateral-resolution','0.65','--precision','6']
  cmd[cmd.index('--step-length')+1]=str(extra)
 with open(folder/'warn.log','w') as f:subprocess.run(cmd,stderr=f,cwd=folder,check=True)
 last={};issues={};examples={};tot=0
 for _,row in E.iterparse(folder/'traj.xml'):
  if row.tag!='timestep':continue
  cur={};lanes=[[] for i in range(6)];t=float(row.get('time'))
  def alert(kind,k,margin):
   issues.setdefault(kind,set()).add(k);examples.setdefault(kind,[t,k,round(margin,3)])
  for v in row:
   i=v.get('id');truck=v.get('type')[1]=='T';L,W=(16.5,2.5) if truck else (4.8,1.8)
   x=float(v.get('x'));Y=float(v.get('y'));speed=float(v.get('speed'));tot+=1
   cur[i]=x,Y
   if v.get('lane')[0] in 'ATGE':
    h=3.5*max(0,min(1,(320-x)/90 if x<330 else (x-L-3955)/100))
    if Y-W/2+h<-.01:alert('taper',i,Y-W/2+h)
   if i in last and last[i][0]==x and abs(last[i][1]-Y)>.02:alert('static',i,Y-last[i][1])
   for l,center in enumerate(y):
    if abs(Y-center)<(W+(3.5 if not l else 3.75))/2-.01:lanes[l].append((x,i,L,Y,W,speed))
  for lane in lanes:
   lane.sort()
   for (x,i,L,Y,W,s),(z,j,H,A,B,u) in zip(lane,lane[1:]):
    if abs(A-Y)>(B+W)/2:continue
    gap=z-H-x;slack=gap-2-.36*s-1.2*max(0,s-u)
    if slack<-.01:alert('first' if i not in last or j not in last else 'dynamic',i+'_'+j,slack)
    if gap<0:alert('body',i+'_'+j,gap)
  last=cur;row.clear()
 result=dict(tag=tag,end=end,vehicles=len(a),vehicle_steps=tot,unique={k:len(z) for k,z in issues.items()},examples=examples)
 Path(tag+'.json').write_text(json.dumps(result,indent=2));print(result,flush=True)
if __name__=='__main__':
 for r in (0,480):run(3000,760101,r,'native'+str(r),300)
