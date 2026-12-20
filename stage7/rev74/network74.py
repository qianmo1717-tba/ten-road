"""Development channel ablation and fresh demand screen. Never allocates confirmation seeds."""
import sys
from pathlib import Path
HERE74=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE74.parent/'rev71'))
# The simulator imports its own module named network.
sys.path.remove(str(HERE74)) if str(HERE74) in sys.path else None
from scan71 import c,net,extended,validate_queue,ProcessPoolExecutor
from policy71 import install,Driver71
from supply71 import empty
import supply71
from config62 import POLICIES,save
from network import inputs
import json
OLD=(61101,61102)
NEW=(75401,75402,75403)
QA=(6500,7000,7500)
QB=(6000,6250,6500,6750)

class Channel(Driver71):
    def head(self,n,f,lanes,types,e):
        row=super().head(n,f,lanes,types,e)
        if self.cfg['policy_id']=='SPEED':
            if row['launch']:
                self.requested.pop(e.id,None)
                row.update(launch=0,action='speed_only')
        elif self.cfg['policy_id']=='LANE':
            # -1 releases SUMO's external speed setting; it does not impose speed.
            row['target']=-1. if row['launch'] else None
            if row['launch']: row['action']='lane_only'
            if e.id in self.windows: self.windows[e.id]['override']=True
        return row

def setup():
    net.setup()
    install()
    for a in ('SPEED','LANE'):
        POLICIES[a]=dict(POLICIES['POST71'],version='7.4',policy_id=a,display_name=a,
                         authority='ramp automated head '+a,execution_entry='network74.py')
    c.run62.Driver=Channel

def trial(t):
    root,q,s,a=t
    setup()
    c.cfg.SEEDS=OLD+NEW
    c.DEMANDS=QA+QB
    c.run62.STEPS=c.measure62.STEPS=7500
    if a=='NORAMP':
        supply71.DEMANDS=QB
        return empty((root,q,s))
    c.run62.prepare=extended
    tag,*_=c.run62.run((root,'scan'+str(q),s,a,root/'Bridge62.exe'))
    validate_queue(root/tag)
    return c.measure62.measure(root/tag,root/'audit')

if __name__=='__main__':
    net.verify()
    setup()
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    c.run62.compile62(root)
    save(root/'config.json',{a:POLICIES[a] for a in ('SPEED','LANE','CV71','POST71')})
    tasks=[(root,q,s,a) for s in OLD for q in QA for a in ('SPEED','LANE')]
    tasks.extend((root,q,s,a) for s in NEW for q in QB for a in ('CV71','POST71','NORAMP'))
    with ProcessPoolExecutor(4) as pool:
        for res in pool.map(trial,tasks): print(res,flush=True)
