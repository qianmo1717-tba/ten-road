"""Build isolated SUMO cases. Run from this directory with Python 3.12+."""
from pathlib import Path
import csv,random,subprocess,json,sys,concurrent.futures as cf
P=json.loads(Path('protocol.json').read_text(encoding='utf8'))
DT=P['dt']
def table(f,head,rows):
    with open(f,'w',encoding='utf-8-sig',newline='') as o:
        c=csv.writer(o); c.writerow(head.split());c.writerows(rows)
def rows(f):
    with open(f,encoding='utf-8-sig') as o:return list(csv.DictReader(o))
def put(p,s):p.write_text(s+'\n',encoding='utf8')
def cases():
    for g in ('development','holdout'):
        for seed in P[g]:
            for k,vals in P['cases'].items():yield f'{k}_{seed}',seed,g,vals,P['default']
    for k,params in P['sensitivity'].items():
        yield k,P['sensitivity_seed'],'sensitivity',P['cases']['N'],P['default']|params
def build(d,seed,flows,opts,end=1020):
    d.mkdir(exist_ok=True,parents=True)
    L=opts['length']; B=flows[2]
    nodes=dict(u=(0,0),r=(500,-18.75),j=(800,0),a=(800+L,0),b=(890+L,0),k=(1590+L,0),o=(1840+L,0))
    put(d/'road.nod.xml','<nodes>'+''.join(f'<node id="{n}" x="{x}" y="{y}" type="unregulated"/>' for n,(x,y) in nodes.items())+'</nodes>')
    edges=dict(U='uj',R='rj',A='ja',T='ab',D='bk',K='ko')
    cnt=dict(U=5,R=1,A=6,T=5,D=5,K=5)
    e='<edges>\n'
    for m,(f,t) in edges.items():
        x,y=nodes[f];x2,y2=nodes[t]
        if m=='R':y2=y
        e+=f'<edge id="{m}" from="{f}" to="{t}" shape="{x},{y} {x2},{y2}" numLanes="{cnt[m]}" width="3.75" speed="33.333333" length="{x2-x}">\n'
        for i in range(cnt[m]):
            lane=0 if m=='R' else i+(m!='A')
            v= (3.0 if B and m=='K' else (16.666667 if m=='R' else (27.777778 if lane<=3 else 33.333333)))
            perm='passenger' if lane>=4 or lane==3 and opts['restrict'] else 'passenger truck'
            e+=f'<lane index="{i}" speed="{v}" allow="{perm}"/>\n'
        e+='</edge>\n'
    put(d/'road.edg.xml',e+'</edges>')
    c='<connections>\n'
    for f,t,n,i,j in [('U','A',5,0,1),('R','A',1,0,0),('A','T',5,1,0),('T','D',5,0,0),('D','K',5,0,0)]:
        for z in range(n):c+=f'<connection from="{f}" to="{t}" fromLane="{i+z}" toLane="{j+z}"/>\n'
    put(d/'road.con.xml',c+'</connections>')
    subprocess.run(['netconvert','-n','road.nod.xml','-e','road.edg.xml','-x','road.con.xml','--no-internal-links','--offset.disable-normalization','--geometry.remove','false','--junctions.corner-detail','0','--no-turnarounds','-o','road.net.xml'],cwd=d,check=True,stdout=subprocess.DEVNULL)
    det='<additional>\n'
    for m,pos in [('U',600),('R',200),('A',200),('D',500),('K',230)]:
        for i in range(cnt[m]):det+=f'<inductionLoop id="{m}{i}" lane="{m}_{i}" pos="{pos}" period="60" file="loops.xml"/>\n'
    det+=f'<poly id="taper" color="0.6,0.6,0.6" fill="true" layer="-2" shape="{800+L},-18.75 {800+L},-22.5 {890+L},-18.75"/>'
    put(d/'det.add.xml',det+'</additional>')
    vs='<routes>\n'
    for kind in ['CH','CA','TH','TA']:
        h=kind[1]=='H';t=kind[0]=='T'
        vs+=f'<vType id="{kind}" vClass="{"truck" if t else "passenger"}" length="{12 if t else 4.8}" width="{2.5 if t else 1.85}" maxSpeed="{25 if t else 33.33}" speedFactor="{0.95 if t else 0.98}" speedDev="0" accel="{1.3 if t else 2.5}" decel="{3 if t else 4.5}" emergencyDecel="{6 if t else 8}" minGap="2.5" tau="{(1.6 if h else 1.4) if t else (1.3 if h else 1.1)}" sigma="{0.35 if h else 0.05}" actionStepLength="{0.6 if h else 0.2}" carFollowModel="Krauss" laneChangeModel="LC2013" lcCooperative="1" lcSpeedGain="1" lcKeepRight="0.6"/>\n'
    vs+='<route id="M" edges="U A T D K"/><route id="R" edges="R A T D K"/>\n'
    seq=[]
    for origin,q in zip('MR',flows):
        if not q:continue
        rand=random.Random(seed+(origin=='R')*100000)
        for i in range(round(q/5)):
            due=round(int((i+rand.random())*3600/q/DT)*DT,1)
            truck=rand.random()<(opts['truck'] if origin=='M' else .15)
            kind=('T' if truck else 'C')+('A' if rand.random()<opts['auto'] else 'H')
            lane=int(rand.random()*(1 if origin=='R' else ((2 if opts['restrict'] else 3) if truck else 5)))
            seq.append((due,f'{origin}{i:04}',origin,kind,lane))
    seq.sort()
    table(d/'demand.csv','due id source type lane',seq)
    for due,v,o,k,l in seq:vs+=f'<vehicle id="{v}" type="{k}" route="{o}" depart="{due}" departLane="{l}" departSpeed="max"/>\n'
    put(d/'flow.rou.xml',vs+'</routes>')
    put(d/'run.sumocfg',f'''<configuration>
<input><net-file value="road.net.xml"/><route-files value="flow.rou.xml"/><additional-files value="det.add.xml"/></input>
<time><begin value="0"/><end value="{end}"/><step-length value="{DT}"/><step-method.ballistic value="true"/></time>
<processing><time-to-teleport value="-1"/><time-to-teleport.highways value="-1"/><collision.action value="warn"/><lanechange.duration value="3"/></processing>
<output><tripinfo-output value="trips.xml"/><tripinfo-output.write-unfinished value="true"/><tripinfo-output.write-undeparted value="true"/><collision-output value="collisions.xml"/><lanechange-output value="changes.xml"/><lanechange-output.started value="true"/><lanechange-output.ended value="true"/><fcd-output value="track.xml.gz"/><fcd-output.acceleration value="true"/><fcd-output.attributes value="id,x,y,speed,lane,pos,acceleration"/><precision value="3"/></output>
<random_number><seed value="{seed}"/></random_number>
<report><no-step-log value="true"/><duration-log.statistics value="true"/></report>
</configuration>''')
    with open(d/'run.log','w') as log:subprocess.run(['sumo','-c','run.sumocfg'],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True)
def run(case):
    k,s,g,q,o=case
    build(Path('runs')/k,s,q,o)
    print('SUMO',k,flush=True)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(4) as ex:list(ex.map(run,[i for i in cases() if not sys.argv[1:] or i[0] in sys.argv[1:]]))
