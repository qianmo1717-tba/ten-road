"""Per-run lane histories, ramp events and paired outcomes. Retain censored trips."""
import gzip, os, statistics as st, sys, collections, re
from concurrent.futures import ProcessPoolExecutor
from run import *

def logical(lane):
    edge,idx=lane.split('_')
    return int(idx)+(edge not in ('R','A'))

def actual_at(row,time_s):
    """Lane at a recorded FCD tick. Call only for a vehicle present in that frame."""
    if abs(time_s*5-round(time_s*5))>1e-6:
        raise ValueError("Expected a 0.2 s FCD tick")
    lane=None
    for token in row['laneHistory'].split():
        t,current=token.split(':')
        if float(t)>time_s:break
        lane=current
    return (lane,logical(lane)) if lane else (None,None)

def check(d,arm):
    with zipfile.ZipFile(BASE/'baseline.zip') as z:
        ref=lambda n:z.read('04_运行配置与摘要/'+d.name+'/'+n)
        source=ET.fromstring(ref('flow.rou.xml'))
        original=ET.fromstring(ref('road.net.xml'))
        for n in ('run.sumocfg','det.add.xml'):
            assert ref(n)==(d/n).read_bytes()
    flow=ET.parse(d/'flow.rou.xml').getroot()
    network=ET.parse(d/'road.net.xml').getroot()
    if arm=='limit':
        lanes=original.findall("edge[@id='K']/lane")
        assert len(lanes)==5
        for v in lanes:v.set('speed','3.00')
    assert ET.tostring(original)==ET.tostring(network)
    def normalized(v):
        return dict(v.attrib,type=v.get('type').removeprefix('R_').removeprefix('M_'))
    main=lambda root:[normalized(v) for v in root.findall("vehicle[@route='M']")]
    assert main(flow)==main(source)
    for v in source.findall('vType'):
        assert flow.find("vType[@id='%s']"%v.get('id')).attrib==v.attrib
    expected=[v.attrib for v in source.findall('vehicle') if arm!='no_ramp' or v.get('route')=='M']
    vehicles=flow.findall('vehicle')
    assert [normalized(v) for v in vehicles]==expected
    return flow,digest(json.dumps(main(flow),sort_keys=True).encode())

def event(vid,typ,width,frames):
    run=peak=zero=0
    start=clear=None
    for j,(tick,x,y,v,pos,lane) in enumerate(frames):
        if y+width/2 > -18.75 and start is None:
            start=j
        if start is None:
            if lane=='A_0' and pos>=240 and v<1:
                run+=1
                peak=max(run,peak)
                zero+=v==0
            else:run=0
        elif y-width/2>=-18.75:
            clear=j
            break
    a=frames[start] if start is not None else None
    b=frames[clear] if clear is not None else None
    span=frames[start:clear+1] if b else []
    static=bool(span and max(p[3] for p in span)==0 and a[1]==b[1] and b[2]-a[2]>1)
    # Test all sampled lateral motion around L0/L1, including the approach.
    sliding=steep=0
    for p,q in zip(frames,frames[1:]):
        if min(p[2],q[2])>=-16.875:continue
        dy=abs(q[2]-p[2])
        if dy<=0.002:continue
        dx=abs(q[1]-p[1])
        sliding+=int(dx<=.001 and p[3]==q[3]==0)
        steep+=int(dy>.25*dx+.003)
    return dict(id=vid,type=typ,peakSlow_s=peak/5,slow10=int(peak>=50),zero_s=zero/5,
                first_s=a[0]/5 if a else '',firstLane=a[5] if a else '',
                firstLogical=logical(a[5]) if a else '',firstPos=a[4] if a else '',
                clear_s=b[0]/5 if b else '',uncleared=int(not b),
                dx=round(b[1]-a[1],3) if b else '',dy=round(b[2]-a[2],3) if b else '',
                static=int(static) if b else '',slideSteps=sliding,slopeSteps=steep,
                status='incomplete' if not b else 'reject' if static or sliding else 'review' if steep or peak>=50 else 'screened')

def measure(task, validator=check, observe=None, output=None):
    arm,key=task
    d=Path(os.environ['V5_BASE'])/key if arm=='base' and os.getenv('V5_BASE') else WORK/arm/key
    out=output if output is not None else WORK/'metrics'/arm/key
    flow,fingerprint=validator(d,arm)
    trips={v.get('id'):v.attrib for v in ET.parse(d/'trips.xml').getroot()}
    demand={r['id']:r for r in read(d/'demand.csv')}
    assert set(demand)==set(trips)=={v.get('id') for v in flow.findall('vehicle')}
    widths={v.get('id'):float(v.get('width')) for v in flow.findall('vType')}
    history=collections.defaultdict(list)
    ramp=collections.defaultdict(list)
    cross={}
    tick=-1
    with gzip.open(d/'track.xml.gz') as f:
        for line in f:
            if b'<timestep ' in line:
                tick+=1
                assert tick==round(float(line.split(b'"')[1])*5)
            if b'<vehicle ' not in line:continue
            vid=line[21:26]
            if not history and vid not in (b'M0000',b'R0000'):
                assert vid==line.split(b'"')[1],line
            k=line.index(b' lane="')+7
            lane=line[k:k+3]
            if observe is not None:observe(tick,vid,lane,line)
            hh=history[vid]
            if not hh or hh[-1][1]!=lane:hh.append((tick,lane))
            if vid.startswith(b'R') or (lane.startswith(b'D') and vid not in cross):
                a=line.split(b'"')
                assert (a[1],a[11])==(vid,lane)
                pos=float(a[9])
                if lane.startswith(b'D') and pos>=500 and vid not in cross:
                    cross[vid]=(tick,float(a[7]),lane)
                if vid.startswith(b'R') and lane[:1] in (b'R',b'A',b'T'):
                    ramp[vid.decode()].append((tick,float(a[3]),float(a[5]),float(a[7]),pos,lane.decode()))
    assert tick==5099
    lanes=[]; events=[]
    for i,v in trips.items():
        h=history[i.encode()]
        dep=v['departLane']
        due=demand[i]
        entered=float(v['depart'])>=0
        assert bool(h)==entered
        if h:assert h[0][1].decode()==dep and h[0][0]==round(float(v['depart'])*5)
        cr=cross.get(i.encode())
        if float(v['arrival'])>=0:assert cr
        lanes.append(dict(id=i,type=due['type'],nominalIndex=due['lane'],policy='free' if i[0]=='M' else '0',
                          departLane=dep,actualLogical=logical(dep) if h else '',
                          mismatch=int(dep[-1]!=due['lane']) if h else '',
                          D_lane=cr[2].decode() if cr else '',D_time=cr[0]/5 if cr else '',
                          laneHistory=' '.join(f'{j/5}:{l.decode()}' for j,l in h)))
        if i.startswith('R'):
            events.append(event(i,due['type'],widths[v['vType']],ramp[i]))
    write(out/'lanes.csv',lanes)
    if events:write(out/'events.csv',events)
    passed=[(i,s) for i,(j,s,l) in cross.items() if 600<=j<3600]
    log=(d/'run.log').read_text(errors='ignore')
    assert '1020.000' in log and 'Error:' not in log
    avg=lambda xs:round(st.mean(xs),6) if xs else ''
    summary=dict(arm=arm,case=key,mainHash=fingerprint,vehicles=len(trips),
                 laneDiff=sum(x['mismatch']==1 for x in lanes),D_flow=len(passed)*6,
                 D_main=sum(i.startswith(b'M') for i,s in passed)*6,D_speed=avg([s*3.6 for i,s in passed]),
                 unfinished=sum(float(v['arrival'])<0 for v in trips.values()),
                 undeparted=sum(float(v['depart'])<0 for v in trips.values()),
                 warnings=log.count('Warning:'),collisions=len(ET.parse(d/'collisions.xml').getroot()),
                 teleport=log.lower().count('teleport'),ramps=len(events),
                 slow10=sum(x['slow10'] for x in events),static=sum(x['static']==1 for x in events),
                 slide=sum(x['slideSteps']>0 for x in events),slope=sum(x['slopeSteps']>0 for x in events),
                 uncleared=sum(x['uncleared'] for x in events),peak=max((x['peakSlow_s'] for x in events),default=''))
    for prefix in 'MR':
        group=[v for i,v in trips.items() if i.startswith(prefix)]
        summary[prefix+'_observedLoss']=avg([float(v['timeLoss']) for v in group if float(v['depart'])>=0])
        summary[prefix+'_delay']=avg([float(v['departDelay']) for v in group if float(v['depart'])>=0])
    write(out/'run.csv',[summary])
    return arm,key,summary['static'],summary['slow10']

if __name__=='__main__':
    for a in sys.argv[1:]:
        (WORK/'metrics'/a).mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(5) as pool:
        for row in pool.map(measure,[(a,k) for k in CASES for a in sys.argv[1:]]):
            print(*row,flush=True)
