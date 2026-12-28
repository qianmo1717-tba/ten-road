"""Exploratory availability audit only. No change to inference or policy."""
import sys, csv, gzip, struct
from collections import Counter,defaultdict
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import inputs as m
assert __debug__
raw=Path(sys.argv[1])
def dump(name,data):
    with (here/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(data[0]));w.writeheader();w.writerows(data)
summary=[];detail=[];reject=[]
for seed in (1761001,1761003,1761004,1761005):
    for group in ('HOMO','BIMODAL','UNIF'):
        name=f'4000_{seed}_{group}'
        folder=raw/'v22/raw'/name/'keep'
        d=m.load(raw,name)
        gaps=d['gaps']
        # End at first TREE observation, before its first prospective interval.
        first={}
        for z in d['calls']:
            t,r=m.key(z)
            if r not in first:first[r]=(t,z['F'])
        segments=[];wanted=defaultdict(set)
        for r,(t,f) in first.items():
            if not f or d['kind'][f][0]!='H':continue
            u=t
            while gaps.get((u-2,r),{}).get('F')==f:u-=2
            segments.append((r,f,u,t))
            for j in range(u,t+1,2):
                for v in (j-1,j):wanted[v].update([r,f,gaps[j,r]['P']])
        ids=list(d['kind'])
        ix={i:k for k,i in enumerate(ids)}
        fmt=struct.Struct('<ifffB')
        with (folder/'states.bin').open('rb') as stream:
            for j in range(1,30001):
                n=struct.unpack('<i',stream.read(4))[0]
                if j not in wanted:stream.seek(n*fmt.size,1);continue
                select={ix[i] for i in wanted[j] if i}
                for k,x,y,v,l in fmt.iter_unpack(stream.read(n*fmt.size)):
                    if k in select:d['states'][j,ids[k]]=(x,v,16.5 if d['kind'][ids[k]][1]=='T' else 4.8,l)
        req=m.read(folder/'requests_log.csv')
        # Only use request timestamps and identities. Never inspect acceptance or action.
        for r,f,u,t in segments:
            ts=sorted(m.tick(z) for z in req if z['scheme']=='S3' and z['ramp']==r and z['id']==f and u<=m.tick(z)<t)
            labels=Counter()
            for j in range(t,u+9,-10):
                label,_=m.evidence(d,r,f,j)
                labels[label]+=1
                detail.append(dict(seed=seed,group=group,R=r,F=f,begin=j-10,end=j,first_TREE=t,reason=label,request_seen_before_start=int(bool(ts and ts[0]<=j-10))))
            summary.append(dict(seed=seed,group=group,R=r,F=f,start=u,first_TREE=t,history_seconds=(t-u)/10,
                                request_ticks=len(set(ts)),windows=sum(labels.values()),K=labels['K'],Y=labels['Y']))
            if seed==1761001 and r=='R00189':
                assert f=='M01457' and t==13624
                s=d['states']
                for j in (13634,13644,13654,13664):
                    b=j-10
                    label,_=m.evidence(d,r,f,j)
                    _,_,cf,nat,space=m.context(d,b,r)
                    dv=s[j,f][1]-s[b,f][1]
                    gain=(s[j,r][0]-s[j,f][0])-(s[b,r][0]-s[b,f][0])
                    dx=s[j,r][0]-s[j,f][0]+(s[j,f][2]-s[j,r][2])/2
                    assert label==('ambiguous' if j<13664 else 'K')
                    reject.append(dict(group=group,begin=b,end=j,reason=label,dv=dv,residual_cf=dv-cf,space=int(space),gain=gain,dx=dx,abs_residual_K=abs(dv-nat)))
        print(name,len(segments),flush=True)
assert len(reject)==12
dump('prefirst.csv',summary);dump('prewindows.csv',detail);dump('R00189.csv',reject)
