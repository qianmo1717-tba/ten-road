"""Boundary audit, never subtracts counterexamples from acceptance counts."""
import gzip,zipfile,io,json,csv,sys
from pathlib import Path
from collections import Counter,defaultdict
from windows import channel
import xml.etree.ElementTree as ET
D=Path(__file__).resolve().parent
def summarize(work):
    events=defaultdict(list)
    with zipfile.ZipFile(D/'windows.zip') as z:
        for e in csv.DictReader(io.TextIOWrapper(z.open('windows.csv'))):events[e['tag']].append(e)
    output=[]
    for tag,items in events.items():
        old=tag.endswith('POST71')
        root='s71net' if old else 's72native' if tag[-1].isdigit() else 's74net'
        code,seed,*arm=tag.split('_')
        _,_,vehicles,_,_=channel(work,int(code[4:]),int(seed),arm[0] if arm else 'native')
        departure={v['id']:round(float(v['depart'])*5) for v in vehicles}
        changes=defaultdict(list)
        path=next((work/root/tag).glob('v53_step/*/changes.xml'))
        for v in ET.parse(path).findall('change'):
            if v.get('from')=='A_0' and v.get('to')=='A_1':
                changes[v.get('id')].append((round(float(v.get('time'))*5),v.get('reason')))
        want=defaultdict(set)
        for e in items:
            for t in range(int(e['from_tick']),int(e['to_tick'])+1):want[t].update([e['rear'],e['front']])
        history={}
        with gzip.open(work/'buffers74'/(tag+'.gz')) as f:
            for line in f:
                t,z,cmd=json.loads(line)
                for i in want[t]:
                    if i in z:history[t,i]=z[i]
        c=Counter()
        for e in items:
            a,b=e['rear'],e['front']
            t=int(e['start']);last=int(e['end'])
            if e['code']=='static':
                rows=[history[n,a] for n in range(t-1,last+1)]
                assert all(z[2]==0 for z in rows)
                c['stopped']+=1
                c['body_cross']+=len({z[1]+z[4]/2>-18.75 for z in rows})>1
                c['lane_changed']+=len({z[5] for z in rows})>1
                reason=next((v for n,v in changes[a] if t-15<=n<=last+15),'')
                c['strategic']+='strategic' in reason
                c['via_api']+='traci' in reason
                continue
            c['dynamic']+=1
            def lateral(n):
                p,q=history[n,a],history[n,b]
                return abs(p[1]-q[1])-(p[4]+q[4])/2
            if (t-1,a) not in history or (t-1,b) not in history:
                assert departure[a]==t
                c['unseen']+=1
                c['upstream']+=e['rear_lane'].startswith('U')
                x,_,v,l,_,_=history[t,a]
                z,_,u,ll,_,_=history[t,b]
                gap=z-x-(l+ll)/2
                # One-frame feasibility only. Never write this hypothetical speed to SUMO.
                cap=min((gap-2)/.36,(gap-2+1.2*u)/1.56)
                assert cap<v and cap>=0 and gap+1e-8>=2+.36*cap+1.2*max(0.,cap-u)
                c['sum_drop']+=v-cap
                c['max_drop']=max(c['max_drop'],v-cap)
                c['multi_tick']+=last>t
            elif lateral(t-1)>0:
                c['new_body']+=1
            else:
                c['already']+=1
            c['rear_brake']+=any((n-1,a) in history and (n,a) in history and history[n-1,a][2]-history[n,a][2]>=.6 for n in range(t-14,t+1))
        output.append(dict(tag=tag,**{k:c[k] for k in 'dynamic new_body already unseen upstream sum_drop max_drop multi_tick rear_brake stopped body_cross lane_changed strategic via_api'.split()}))
    # Preserve the original subset alongside the added admission-speed diagnostic.
    cols=[k for k in output[0] if k not in ('upstream','sum_drop','max_drop','multi_tick')]
    if not (D/'boundary.csv').exists():
        with (D/'boundary.csv').open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore',lineterminator='\n')
            w.writeheader(); w.writerows(output)
    with (D/'insertion.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]),lineterminator='\n')
        w.writeheader();w.writerows(output)

if __name__=='__main__':summarize(Path(sys.argv[1]))
