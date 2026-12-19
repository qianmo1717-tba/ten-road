"""Development only. Reuse the frozen simulator and safety layer in isolated workers."""
import sys, json, argparse
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'stage6/rev62'
sys.path.insert(0,str(BASE))
import config62 as cfg
import run62, driver62, measure62
from handoff62 import validate_queue

# (parent, change)
VARIANTS={'B0native':('DET0','native'),'B2prob':('NO_PRE62','no_svo'),
          'B3binary':('NO_PRE62','binary'),'BIAS':('NO_PRE62','bias'),
          'LAG':('NO_PRE62','lag'),'CAPmix':('NO_PRE62','cap'),'CAPdet':('DET0','cap')}
prepare62=run62.prepare
raw_table=measure62.table

def table(path,items):
    if not items and path.name=='requests.csv':
        path.write_bytes(b'vehicle_id,n,role,lane_request\n')
    else:
        raw_table(path,items)

def setup():
    for arm,(old,change) in VARIANTS.items():
        p=dict(cfg.POLICIES[old],version='7.0',policy_id=arm,display_name=arm,
               base=old,change=change,execution_entry='network7.py')
        if change=='native':
            p.update(authority='native SUMO only',active_approach=False,safety='SUMO native',
                     prediction_model='SUMO',gap_selection='SUMO',candidate_offsets=[])
        if change in ('no_svo','binary'):
            p.update(svo_mode='none',svo_update='none',prediction_model=change)
        if change=='cap': p['supply']='D lanes 15 m/s'
        if change=='bias': p['approach_rear_bias_m']=2
        if change=='lag': p['approach_lag_ticks']=2
        cfg.POLICIES[arm]=p
    measure62.table=table

class Driver7(driver62.Driver):
    def __init__(self,arm,seed):
        super().__init__(arm,seed)
        self.change=self.cfg['change']
        self.history={}
        if self.change in ('no_svo','binary'):
            self.model.forecast=self.forecast7

    def forecast7(self,key,s,opts):
        out=[]
        for u in opts:
            m=driver62.base.predict(s,u,self.model.weights(s,u))
            # No preference offsets. Binary rule thresholds the Y probability,
            # splitting all other behaviour into the most likely non-Y trajectory.
            q=m['probabilities'][0][:]
            if self.change=='binary' and any(q):
                win=1 if q[1]>=.5 else max((0,2,3),key=q.__getitem__)
                q=[float(i==win) for i in range(4)]
            for k,path in m['paths'].items():
                path['prob'][2]=q[driver62.base.MODES.index(k)]
            m['probabilities'][2]=q
            out.append(m)
        return out

    def approach(self,r,n,e,f,types):
        pair=driver62.adjacent(f,e.id)
        if self.change=='bias' and pair[1] is not None:
            # Keep observed identity. Apply bias to response state and ranking only.
            b=f[pair[1]]
            if e.x-b.x<=2:
                r['bias_abstain']=True
                return
            f={**f,b.id:b._replace(x=b.x+2)}
        previous=r['target']
        super().approach(r,n,e,f,types)
        if 'chosen' not in r: return
        if self.change in ('no_svo','binary'):
            self.windows.pop(e.id,None)
            r.pop('prior',None)
        if self.change=='lag':
            self.history[n]=(e.id,pair,r['chosen'])
            old=self.history.get(n-2)
            if old and old[:2]==(e.id,pair):
                r.update(lag_used=True,target=driver62.step_speed(e,e.v+float(old[2])))
            else:
                r.update(lag_used=False,target=previous,action='pace')
            # Forecast window is not equivalent to the requested action.
            if e.id in self.windows:
                self.windows[e.id]['u']=dict(self.windows[e.id]['u'],code='delayed')

    def head(self,n,f,lanes,types,e):
        if self.change=='native':
            return dict(n=n,id=e.id,role='head',action='native',target=None,launch=0,reason='native')
        return super().head(n,f,lanes,types,e)

def cap(folder,label,seed):
    d=prepare62(folder,label,seed)
    path=d/'road.net.xml'
    net=ET.parse(path)
    lanes=net.findall("edge[@id='D']/lane")
    assert len(lanes)==5
    for lane in lanes: lane.set('speed','15.00')
    net.write(path,encoding='utf8')
    return d

def task(t):
    root,seed,arm=t
    setup()
    run62.Driver=Driver7
    run62.prepare=cap if VARIANTS[arm][1]=='cap' else prepare62
    name,*_=run62.run((root,'stress5400',seed,arm,root/'Bridge62.exe'))
    validate_queue(root/name)
    return measure62.measure(root/name,root/'audit')

def verify():
    if not __debug__: raise ValueError('assertions required')
    cfg.check_release()
    for line in (BASE/'SHA256.txt').read_text().splitlines():
        digest,name=line.split()
        assert cfg.sha((BASE/name).read_bytes())==digest,name

if __name__=='__main__':
    verify()
    setup()
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--arms',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    a=p.parse_args()
    root=a.directory.resolve()
    root.mkdir(parents=True,exist_ok=False)
    cfg.save(root/'config.json',cfg.POLICIES)
    run62.compile62(root)
    with ProcessPoolExecutor(a.jobs) as pool:
        for result in pool.map(task,[(root,s,k) for k in a.arms for s in cfg.SEEDS]):
            print(result,flush=True)
