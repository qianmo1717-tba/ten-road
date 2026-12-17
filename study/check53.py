"""Audit inputs, call the V5.1 event engine and count longitudinal braking."""
import collections, json, statistics, sys
from concurrent.futures import ProcessPoolExecutor
from v53 import *
from measure import measure

def validate(d,arm):
    key=d.name
    name=arm.removeprefix('v53_')
    if arm=='space':name='reference'
    req=sequence(key)
    assert req==read(d/'demand.csv')
    label,seed=key.split('_N_')
    template=key if key in CASES else label+'_N_51101'
    with zipfile.ZipFile(BASE/'baseline.zip') as z:
        def source(f):return z.read(f'04_运行配置与摘要/{template}/{f}')
        for f in ('road.net.xml','det.add.xml','run.sumocfg'):
            expected=source(f)
            if f=='run.sumocfg':
                expected=expected.replace(b'seed value="51101"',f'seed value="{seed}"'.encode())
            assert expected==(d/f).read_bytes(),(key,f)
        orig=ET.fromstring(source('flow.rou.xml'))
    flow=ET.parse(d/'flow.rou.xml').getroot()
    assert [v.attrib for v in flow.findall('route')]==[v.attrib for v in orig.findall('route')]
    types={v.get('id'):v.attrib for v in orig.findall('vType')}
    expect=dict(types)
    for prefix in ('M_','R_'):
        for name0,src in types.items():
            ident=prefix+name0
            row=dict(src,id=ident)
            if prefix=='M_':row['lcKeepRight']='0'
            for pre,change in PARAMS[name].items():
                if ident.startswith(pre):row.update(change)
            expect[ident]=row
    if name=='probe':expect['probe_TH']=dict(types['TH'],id='probe_TH',actionStepLength='0.2')
    assert {v.get('id'):v.attrib for v in flow.findall('vType')}==expect
    vehicles=flow.findall('vehicle')
    assert len(vehicles)==len(req)
    for v,r in zip(vehicles,req):
        ident=r['source']+'_'+r['type']
        if name=='probe' and r['id']=='R0035':ident='probe_TH'
        assert v.attrib==dict(id=r['id'],type=ident,depart=r['due'],route=r['source'],
                             departLane='free' if r['source']=='M' else '0',departSpeed='max')
    return flow,digest(json.dumps(req,sort_keys=True).encode())

class Observation:
    def __init__(self):
        self.last={}
        self.hard=collections.Counter()
        self.traces=[]
    def __call__(self,tick,vid,lane,line):
        if b' acceleration="-' in line:
            a=float(line.split(b'"')[13])
            if a<=-3:
                if tick!=self.last.get(vid,-2)+1:self.hard[vid[:1]]+=1
                self.last[vid]=tick
        if vid==b'R0035' and lane.startswith(b'A'):
            a=line.split(b'"')
            self.traces.append(dict(t=tick/5,x=a[3].decode(),y=a[5].decode(),speed=a[7].decode(),
                                   pos=a[9].decode(),lane=lane.decode(),accel=a[13].decode()))

def assess(task):
    arm,key=task
    code='space' if arm=='reference' and key in CASES else 'v53_'+arm
    obs=Observation()
    # A separate output tree protects the V5.1/5.2 archive and existing work tables.
    out=WORK/'metrics'/('v53_'+arm)/key
    measure((code,key),validate,obs,output=out)
    d=WORK/code/key
    row=read(out/'run.csv')[0]
    ev=read(out/'events.csv')
    assert len(ev)==96
    if code=='space':
        for file in ['events.csv','lanes.csv']:
            assert (out/file).read_bytes()==(WORK/'metrics'/'space'/key/file).read_bytes()
    row.update(arm=arm,brakeM=obs.hard[b'M'],brakeR=obs.hard[b'R'],
               rejected=sum(r['status']=='reject' for r in ev),
               th=sum(r['type']=='TH' for r in ev),
               thStatic=sum(r['type']=='TH' and r['static']=='1' for r in ev),
               thSlow=sum(r['type']=='TH' and r['slow10']=='1' for r in ev),
               thTail=sum(r['type']=='TH' and r['firstPos']!='' and float(r['firstPos'])>=240 for r in ev))
    changes=[v for v in ET.parse(d/'changes.xml').findall('change') if v.get('from')=='A_0' and v.get('to')=='A_1']
    idx={r['id']:r for r in ev}
    assert len(changes)==len({v.get('id') for v in changes})
    for r in ev:
        for f in ('time','speed','pos','leaderGap','leaderSecureGap','followerGap','followerSecureGap'):r['center_'+f]=''
    for v in changes:
        r=idx[v.get('id')]
        for f in v.attrib:
            if 'center_'+f in r:r['center_'+f]=v.get(f)
    row['thSpeed']=round(statistics.mean(float(r['center_speed']) for r in ev if r['type']=='TH' and r['center_speed']),4)
    row['thPos']=round(statistics.mean(float(r['center_pos']) for r in ev if r['type']=='TH' and r['center_pos']),4)
    row['inputSHA256']=digest((d/'flow.rou.xml').read_bytes())
    row['trajectorySHA256']=digest((d/'track.xml.gz').read_bytes())
    write(out/'cross.csv',ev)
    write(out/'summary.csv',[row])
    if key==DEV[0]:write(out/'trace.csv',obs.traces)
    return arm,key,row['static'],row['slow10'],row['slide'],row['warnings']

if __name__=='__main__':
    batch,*arms=sys.argv[1:]
    keys={'pilot':DEV,'old':CASES,'new':NEW,'single':[DEV[0]]}[batch]
    for a in arms:(WORK/'metrics'/('v53_'+a)).mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for i,result in enumerate(pool.map(assess,[(a,k) for k in keys for a in arms]),1):
            print(i,*result,flush=True)
