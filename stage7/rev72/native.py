"""Supplemental background audit. Same network, routes and clocks, no speed or lateral API."""
from pathlib import Path
import sys,csv,json,zipfile,hashlib,subprocess,io
from collections import Counter
from statistics import mean
import xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rev71'))
from supply71 import extended,DEMANDS,SEEDS,c,net,read_types,inputs,scan,ledger,ProcessPoolExecutor
from handoff62 import pack
from measure62 import table
OLD=HERE.parent/'rev71/results'

def task(args):
    root,q,s=args
    c.DEMANDS=DEMANDS
    tag=f'scan{q}_{s}'
    d=extended(root/tag,'scan'+str(q),s)
    with zipfile.ZipFile(OLD/(tag+'_POST71.zip')) as z:
        assert inputs(d)==json.loads(z.read('summary.json'))['inputs']
    with (root/tag/'run.log').open('wb') as log:
        subprocess.run(['sumo','-c','run.sumocfg'],cwd=d,stdout=log,stderr=log,check=True)
    c.measure62.STEPS=7500
    types=read_types(d)
    seen,events,counts,stocks,h=scan(d,types)
    reg,balance,issues=ledger(d,types,seen,stocks)
    meta=dict(tag=tag,inputs=inputs(d),fcd=h,stock=balance,issues=issues,
              collisions=len(ET.parse(d/'collisions.xml').findall('collision')))
    table(root/tag/'events.csv',events)
    table(root/tag/'vehicles.csv',reg)
    with zipfile.ZipFile(root/(tag+'.zip'),'x') as z:
        for f in ['events.csv','vehicles.csv']: pack(z,f,(root/tag/f).read_bytes())
        pack(z,'summary.json',json.dumps(meta,sort_keys=True))
    return tag,len(issues)

def summary(src,dst):
    output=[]
    for q in DEMANDS:
        for s in SEEDS:
            tag=f'scan{q}_{s}'
            with zipfile.ZipFile(src/(tag+'.zip')) as z,zipfile.ZipFile(OLD/(tag+'_POST71.zip')) as ref:
                def rows(file,k): return list(csv.DictReader(file.read(k+'.csv').decode().splitlines()))
                def read(file): return json.loads(file.read('summary.json'))
                def cohort(reg): return sorted((x['id'],x['type'],float(x['due'])) for x in reg)
                a=read(z)
                assert a['inputs']==read(ref)['inputs'] and a['tag']==tag
                assert all(not x['balance'] and not x['bad_ids'] for x in a['stock'].values())
                r=rows(z,'vehicles')
                assert cohort(r)==cohort(rows(ref,'vehicles'))
                e=rows(z,'events')
                def tally(ev):
                    return Counter((x['scope'],x['code'],x['rear'],x['front'],x['start'],x['end']) for x in ev)
                same=tally(e)&tally(rows(ref,'events'))
                m=[x for x in r if x['source']=='M']
                output.append(dict(run=tag,n=len(r),issues=len(a['issues']),M=sum(int(x['counted']) for x in m),
                    flow=6*sum(int(x['counted']) for x in r if x['source']!='B'),
                    delay=mean(float(x['timeLoss']) for x in m) if not a['issues'] else '',
                    dynamic=sum(x['code']=='dynamic' for x in e),
                    main=sum(x['code']=='dynamic' and x['scope']=='main' for x in e),
                    static=sum(x['code']=='static' for x in e),collisions=a['collisions'],
                    identical_dynamic=sum(v for k,v in same.items() if k[1]=='dynamic'),fcd=a['fcd']))
    table(dst/'native.csv',output)

if __name__=='__main__':
    net.verify()
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(3) as pool:
        for res in pool.map(task,[(root,q,s) for q in DEMANDS for s in SEEDS]): print(res,flush=True)
    summary(root,root)
