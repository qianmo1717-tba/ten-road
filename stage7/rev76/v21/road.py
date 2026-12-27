"""M1 five through lanes plus acceleration/deceleration lanes. Coordinates in metres."""
from pathlib import Path
import csv,json,random,math,hashlib,subprocess
import xml.etree.ElementTree as E
P=Path('plan76b');D=json.loads((P/'design.json').read_text())
def read(f):
 with open(f,encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
def write(f,header,rows):
 with open(f,'w',encoding='utf-8-sig',newline='') as g:
  w=csv.writer(g);w.writerow(header);w.writerows(rows)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def header(file):return (P/(file+'_empty.csv')).read_text(encoding='utf-8-sig').strip().split(',')
runs=[x for x in read(P/'runs.csv') if x['batch']=='PILOT']
net=Path('network');net.mkdir(exist_ok=True)
# Logical lane 0 is the auxiliary, 1 through 5 are mainline lanes.
y=[-1.75]+D['geometry_m']['lane_centers']
edges={'U':(-2000,0,range(1,6)),'R':(-400,0,[0]),'A':(0,230,range(6)),'T':(230,320,range(6)),'M':(320,3400,range(1,6)),'S':(3400,3955,range(1,6)),'G':(3955,4055,range(6)),'E':(4055,4200,range(6)),'X':(4200,4600,[0]),'D':(4200,5200,range(1,6))}
def build():
 root=E.Element('net',version='1.20',junctionCornerDetail='0')
 E.SubElement(root,'location',netOffset='0,0',convBoundary='-2000,-15,5200,45',origBoundary='-2000,-15,5200,45',projParameter='!')
 incoming={};outgoing={};nodes={}
 for edge,(a,b,ls) in edges.items():
  st,end='n'+str(a),'n'+str(b)
  e=E.SubElement(root,'edge',{'id':edge,'from':st,'to':end,'priority':'1'})
  outgoing.setdefault(st,[]).append(edge)
  for j,l in enumerate(ls):
   ident=edge+'_'+str(j);Y=y[l]
   lane=E.SubElement(e,'lane',id=ident,index=str(j),speed=str((60 if l==0 and edge in ('X','R') else 120 if l>=4 else 100)/3.6),length=str(b-a),width='3.50' if l==0 else '3.75',shape=f'{a},{Y} {b},{Y}')
   if l in (4,5):lane.set('disallow','truck')
   if edge=='G' and l==1:lane.set('changeRight','authority')
   if edge in ('S','G','E') and l in (3,4):lane.set('changeLeft' if l==3 else 'changeRight','authority')
   incoming.setdefault(end,[]).append(ident)
  nodes[st]=a;nodes[end]=b
 for n,a in nodes.items():
  E.SubElement(root,'junction',id=n,type='unregulated' if n in outgoing and n in incoming else 'dead_end',x=str(a),y='0',incLanes=' '.join(incoming.get(n,[])),intLanes='',shape=f'{a},-3.5 {a},19.25')
 for edge,(a,b,ls) in edges.items():
  for to in outgoing.get('n'+str(b),[]):
   for l in ls:
    tl=edges[to][2]
    if l in tl:E.SubElement(root,'connection',{'from':edge,'to':to,'fromLane':str(ls.index(l)),'toLane':str(tl.index(l)),'dir':'s','state':'M'})
 E.ElementTree(root).write(net/'road.net.xml',encoding='utf-8')
def flow(seed,q,source,c):
 if not q:return []
 rng=random.Random(int(seed)*100000+int(q)*2+(source=='R'));a=[];v=0
 while True:
  v+=rng.expovariate(q/3600)
  if v>=3000:return a
  truck=rng.random()<float(c['p_truck_main' if source=='M' else 'p_truck_ramp'])
  av=rng.random()<float(c['p_av']);exit=rng.random()<float(c['p_exit_main' if source=='M' else 'p_exit_ramp'])
  typ=('A' if av else 'H')+('T' if truck else 'P')
  origin='R' if source=='R' else 'M'
  lane=0 if source=='R' else rng.randint(1,3 if truck else 5)
  a.append([f'{q}_{seed}_{origin}',seed,origin+str(len(a)).zfill(5),source,'X' if exit else 'D',typ,'A' if av else 'H',int(typ=='AP'),int(rng.random()<.85),round(v,5),origin+str(len(a)),lane,round(rng.random()*45,5) if not av else -1,rng.getrandbits(32)])
def routes(a,path):
 rt=E.Element('routes')
 for t in ['HP','HT','AP','AT']:
  truck=t[1]=='T';v=D['vehicles']['truck' if truck else 'passenger']
  E.SubElement(rt,'vType',id=t,length=str(v['length']),width=str(v['width']),accel=str(v['amax']),decel=str(-v['amin']),emergencyDecel='7',speedFactor='1',speedDev='0',minGap='2',tau=str(v['T']),carFollowModel='IDM',maxSpeed=str((90 if truck else 120)/3.6),vClass='truck' if truck else 'passenger',lcMaxSpeedLatStanding='0',lcStrategic='1',lcCooperative='0',lcSpeedGain='0')
 for s in 'MR':
  for d in 'DX':
   E.SubElement(rt,'route',id=s+d,edges=('U' if s=='M' else 'R')+' A T M S G E '+d)
 for r in a:
  E.SubElement(rt,'vehicle',id=r[2],type=r[5],route=r[3]+r[4],depart=f'{r[9]:.4f}',departSpeed='desired',departLane=str(max(0,r[11]-1)))
 E.ElementTree(rt).write(path,encoding='utf-8')
def smoke():
 rows=[]
 for j,(s,d) in enumerate([('M','D'),('M','X'),('R','D'),('R','X')]*4):
  v=flow(760101,480,s,runs[0])[0];v[4]=d;v[5]=['AP','HT','HP','AT'][j//4];v[9]=j*500;v[11]=1;v[2]=v[5]+s+d;rows.append(v)
 routes(rows,net/'single.xml')
 result=subprocess.run(['sumo','-n','road.net.xml','-r','single.xml','--step-length','0.1','--lanechange.duration','3','--time-to-teleport','-1','--no-step-log','--end','8000','--tripinfo-output','smoke.xml','--fcd-output','single_fcd.xml','--tripinfo-output.write-unfinished'],cwd=net,capture_output=True,text=True)
 print(result.stderr[:350]);result.check_returncode()
 ts=[(v.get('id'),v.get('arrival'),v.get('arrivalLane')) for v in E.parse(net/'smoke.xml').findall('tripinfo')]
 write('paths.csv',['route','arrival','lane'],ts);print(ts)
 assert len(ts)==16 and all(float(a)>0 and l[0]==i[-1] for i,a,l in ts)
if __name__=='__main__':
 build();folder=Path('private/requests');folder.mkdir(parents=True,exist_ok=True)
 pairs=[];outputs={}
 for c in runs:
  seed=int(c['seed']);q=int(c['q_main']);r=int(c['q_ramp']);ident=f'{q}_{seed}_{r}'
  a=flow(seed,q,'M',c);b=flow(seed,r,'R',c);req=sorted(a+b,key=lambda x:x[9]);file=folder/(ident+'.csv')
  assert len(req)==len({z[2] for z in req})
  write(file,header('reservations')+['initial_lane','private_theta','event_seed'],req)
  if ident in outputs:assert outputs[ident]==sha(file)
  outputs[ident]=sha(file)
  sampled=[x for x in req if 600<=x[9]<2400]
  pairs.append([c['run_id'],ident,sha(file),hashlib.sha256(str(a).encode()).hexdigest(),len(req),len(a),len(b),sum(x[3]=='R' and x[5]=='AP' for x in sampled),sum(x[4]=='X' for x in sampled)])
 write('requests.csv',['run_id','block','input_hash','main_hash','all','main','ramp','cohort_R_AP','cohort_exit'],pairs)
 assert len(outputs)==12 and len(set(x[3] for x in pairs))==6
 smoke()
