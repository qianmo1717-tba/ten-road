"""Development only. No formal seed allocation."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import capacity7 as c
from clear7 import extended
from handoff62 import read,defaultdict,json,gzip
def validate_queue(folder):
    commands=defaultdict(list)
    for r in read(folder/'actions.json'):
        if r['target'] is not None:
            commands[r['n']].append(r)
    previous=()
    changes=[]
    with gzip.open(folder/'cycles.gz','rt') as f:
        for n,line in enumerate(f,1):
            rec=json.loads(line)
            assert rec['n']==n
            if rec['queue'] is None:
                assert n==7500 and not rec['commands']
                continue
            q=rec['queue']
            entries=q['entries']
            ids=[v['id'] for v in entries]
            assert sum(v['search_owner'] for v in entries)==int(bool(ids))
            assert q['as_of_step']==2*n and len(ids)==len(set(ids))
            assert all(v['rank']==j+1 and v['search_owner']==(j==0) for j,v in enumerate(entries))
            assert all(x['x']>=y['x'] for x,y in zip(entries,entries[1:]))
            if tuple(ids[:2])!=previous:
                changes.append(dict(n=n,version=q['revision'],entries=entries[:2]))
                previous=tuple(ids[:2])
            assert sum(r['launch'] for r in commands[n])<=1
            for r in commands[n]:
                if r['role']=='release': continue
                j=int(r['role']=='second')
                assert ids[j]==r['id'] and r['version']==q['revision']
                assert entries[j]['type'].endswith('A') and entries[j]['x']>=-100
                if j:
                    assert not r['launch'] and -3.50001<=(r['target']-r['v'])/.2<=1.00001
    assert n==7500
    return changes



import network7 as net
GRID=(6750,7000,7250)
def job(args):
    root,q,seed,arm=args
    c.DEMANDS=GRID+(6500,7500,8500,5400)
    c.run62.prepare=extended
    c.run62.STEPS=c.measure62.STEPS=7500
    if arm!='DET0':
        from policy71 import install
        install()
    tag,*_=c.run62.run((root,'scan'+str(q),seed,arm,root/'Bridge62.exe'))
    validate_queue(root/tag)
    return c.measure62.measure(root/tag,root/'audit')

if __name__=='__main__':
    net.verify()
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    c.run62.compile62(root)
    if len(sys.argv)==2:
        matrix=[(root,q,s,'DET0') for q in GRID for s in c.cfg.SEEDS]
    else:
        from policy71 import install,ARMS,DEMAND
        install()
        c.cfg.save(root/'config.json',{a:c.cfg.POLICIES[a] for a in ARMS})
        matrix=[(root,q,s,a) for q in DEMAND for s in c.cfg.SEEDS for a in ARMS]
    with ProcessPoolExecutor(3) as pool:
        for res in pool.map(job,matrix): print(res,flush=True)
