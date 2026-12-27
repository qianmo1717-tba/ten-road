"""Extract exact synthetic examples, separate near-stop warnings from no forward movement."""
from road import *
from collections import defaultdict
import sys
out=[];slices=[];risk=[];summary=[]
for file in sorted(Path('.').glob('audit_sl*.json')):
 z=json.loads(file.read_text());name=file.stem[6:];folder=Path('private')/name
 dt=.1 if '10_' in name else .05
 selected={key:(x[0],set(x[1].split('/'))) for key,x in z['worst'].items()}
 print(name,flush=True)
 seen={};station=defaultdict(list);brakes=set();solid=set();mins=999;pair=''
 printlegs=[]
 for _,row in E.iterparse(folder/'traj.xml'):
  if row.tag!='timestep':continue
  tm=float(row.get('time'));fresh={}
  watched=set().union(*(ids for t,ids in selected.values() if abs(tm-t)<=2))
  for v in row:
   i=v.get('id');typ=v.get('type');x=float(v.get('x'));y0=float(v.get('y'));u=float(v.get('speed'))
   w,L=(2.5,16.5) if typ[1]=='T' else (1.8,4.8)
   fresh[i]=x,y0,u,L
   if i in seen:
    xx,yy,uu,ll=seen[i]
    if abs(x-xx)<1e-6 and u==0 and uu==0 and abs(y0-yy)>.001:
     station[i].append([tm,x,yy,y0,abs(y0-yy)])
    if (u-uu)/dt<(-2.5 if typ[1]=='T' else -3.5)-.001:brakes.add(i)
   if x>=3400 and x-L<=4200 and y0-w/2<11.75 and y0+w/2>11.25:solid.add(i)
   if i in watched:slices.append([name,tm,i,typ,x,y0,u,v.get('lane')])
  for k,(t,ids) in selected.items():
   if abs(t-tm)<1e-4 and k=='body_margin':
    i,j=z['worst'][k][1].split('/')
    x,Y,u,_=fresh[i];a,B,v,H=fresh[j];gap=a-H-x;need=2+.36*u+1.2*max(u-v,0)
    risk.append([name,tm,i,j,gap,need,gap-need,z['worst'][k][-1]])
  seen=fresh;row.clear()
 for i,vals in station.items():
  out.append([name,i,len(vals),round(len(vals)*dt,3),vals[0][0],vals[-1][0],vals[0][1],round(sum(v[-1] for v in vals),5)])
 trips=E.parse(folder/'trips.xml').findall('tripinfo')
 summary.append([name,dt,len(trips),z['ids'],z['ramp_entered'],len(station),len(brakes),len(solid),*[z['unique'].get(k,0) for k in ['envelope','body_margin','dual_margin','overlap']],z['min_margin'],round(sum(float(v.get('waitingTime')) for v in trips if v.get('id')[0]=='R'),3)])
write('audit_matrix.csv','variant dt trips entered ramp_entered stopped_lateral_ids hard_brakes strip_ids taper_ids body_margin_pairs dual_margin_pairs overlap_pairs worst_dual_bound_m ramp_wait_SUMO_s'.split(),summary)
write('stops.csv','variant vehicle n_steps duration_s first last initial_x sum_lat_abs_m'.split(),out)
write('margin_check.csv','variant t rear lead gap_m required_m point_margin_m interval_bound_m'.split(),risk)
write('risk_windows.csv','variant time vehicle type x y speed lane'.split(),slices)

