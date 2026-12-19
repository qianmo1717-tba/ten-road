"""Counterfactual only: remove ramp arrivals, keep selected M/B reservations unchanged."""
from scan71 import *
import xml.etree.ElementTree as ET
import subprocess
from network import inputs,read_types
from measure62 import scan,ledger,table
from config62 import save,SEEDS
DEMANDS=(6500,7000,7500)

def empty(x):
    root,q,seed=x
    c.DEMANDS=DEMANDS
    tag=f'scan{q}_{seed}_NORAMP'
    d=extended(root/tag,'scan'+str(q),seed)
    path=d/'flow.rou.xml'
    xml=ET.parse(path)
    old=read_types(d)
    for v in xml.findall('vehicle'):
        if v.get('id').startswith('R'): xml.getroot().remove(v)
    xml.write(path,encoding='utf8')
    path=d/'demand.csv'
    path.write_bytes(b''.join(s for s in path.read_bytes().splitlines(True) if b',R,' not in s))
    types=read_types(d)
    assert types=={i:v for i,v in old.items() if i[0]!='R'} and len(old)-len(types)==96
    with (root/tag/'run.log').open('wb') as f:
        subprocess.run(['sumo','-c','run.sumocfg'],cwd=d,check=True,stdout=f,stderr=f)
    c.measure62.STEPS=7500
    seen,events,counts,stocks,digest=scan(d,types)
    rows,balance,issues=ledger(d,types,seen,stocks)
    p=root/'audit'/tag
    p.mkdir(parents=True)
    table(p/'vehicles.csv',rows)
    if events: table(p/'events.csv',events)
    save(p/'summary.json',dict(run=tag,fcd=digest,inputs=inputs(d),stock=balance,issues=issues))
    return tag,len(issues)

if __name__=='__main__':
    net.verify()
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(3) as pool:
        for row in pool.map(empty,[(root,q,s) for q in DEMANDS for s in SEEDS]): print(row,flush=True)
