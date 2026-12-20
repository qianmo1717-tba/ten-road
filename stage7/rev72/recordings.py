"""Private observations stay local. Store anonymous recording totals only."""
from mechanism import *
from response import Belief,Online
from collections import defaultdict
from statistics import mean

def aggregate(split):
    model=Online()
    b=Belief(proxy=True)
    p=Path('work/s4' if split=='E2' else 'work/s41')/(split+'.jsonl')
    spec=orig.json.loads((orig.ROOT/'stage4/rev41'/(split+'.json')).read_text())
    assert hashlib.sha256(p.read_bytes()).hexdigest()==spec['input_sha256']
    tracks=defaultdict(list)
    with p.open(encoding='utf8') as f:
        for row in map(orig.json.loads,f):
            key=row['rec'],row['target']
            t=row['t']
            k,why=base.labels(row)
            e=b.observe(key,t,t+25,row['state'],None,None,k,model.weights,proxy=row['proxy'],usable=why!='constrained')
            assert e['reason'] not in ('unaligned','duplicate_or_overlap')
            m=e['forecast']
            if k=='?' or m['status']=='failure': continue
            fixed,online=np.array(m['probabilities'][1:])
            j=base.MODES.index(k)
            loss=lambda v: -np.log(max(v[j],1e-9))
            brier=lambda v:(v[1]-int(j==1))**2
            tracks[key].append((loss(online)-loss(fixed),brier(online)-brier(fixed)))
    records=defaultdict(list)
    for (rec,target),items in tracks.items():
        records[rec].append(np.mean(items,axis=0))
    out=[]
    for i,rec in enumerate(sorted(records)):
        x=np.array(records[rec])
        out.append(dict(split=split,block=i+1,n=len(x),nll_sum=x[:,0].sum(),brier_sum=x[:,1].sum()))
    return out

if __name__=='__main__':
    table(Path(sys.argv[1]),aggregate('E2')+aggregate('E3'))
