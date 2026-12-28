"""Read only the 2.2 keep evidence selected by study_id. No response/truth data."""
from pathlib import Path
import csv,struct,hashlib
from collections import defaultdict,Counter
from bisect import bisect_right
from model import *
BASE=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def tick(a):return round(float(a['t'])*10)
def key(a):return (tick(a),a['id'])
def load(root,run):
    rec=next(x for x in read(BASE/'v22/tables/runs.csv') if x['study_id']==run+'_keep')
    d=root/'v22'/rec['audit_path']
    manifest={Path(x['path']).name:x['sha256'] for x in read(BASE/'v22/tables/inventory.csv')
              if x['path'].startswith(rec['audit_path']+'/')}
    assert manifest['states.bin']==rec['states'] and sha(BASE/'v22/Probe.cs')==rec['policy_hash']
    def file(n):
        assert sha(d/n)==manifest[n],n
        return d/n
    def rows(k):return read(file(k+'.csv'))
    cars=rows('cars')
    ids=[x['id'] for x in cars]
    assert [int(x['index']) for x in cars]==list(range(len(cars)))
    kind={x['id']:x['type'] for x in cars}
    length={i:16.5 if k[1]=='T' else 4.8 for i,k in kind.items()}
    calls=rows('tree')
    assert len(calls)==int(rec['calls'])==len(set(map(key,calls)))
    gaps={(tick(x),x['R']):x for x in rows('gap')}
    logits={(tick(x),x['R'],x['F'],x['P']):tuple(float(x[j]) for j in 'KYLA') for x in rows('inference')}
    opts=defaultdict(list)
    for x in rows('candidates'):opts[key(x)].append(x)
    ranks=[x for x in rows('rank') if x['scheme']=='S3' and x['resource'].startswith('A/')]
    commands=rows('commands')
    merge={x['id']:x for x in commands if x['reason']=='merge'}
    speed={key(x):x for x in rows('speeds')}
    moves=defaultdict(set)
    for x in commands:
        for t in range(tick(x)+1,tick(x)+31):moves[t].add(x['id'])
    queue={tick(x):x for x in rows('queue')}
    req=sorted(float(x['request']) for x in cars)
    out=sorted(float(x['arrival']) for x in cars if float(x['arrival'])>=0)
    wanted=defaultdict(set)
    for z in calls:
        t,r=key(z)
        g=gaps[t,r]
        assert (z['F'],z['P'])==(g['F'],g['P'])
        for u in (t-1,t,t+1):wanted[u].update([r,z['F'],z['P'],g['lead']])
    index={i:n for n,i in enumerate(ids)}
    states={}
    fmt=struct.Struct('<ifffB')
    with file('states.bin').open('rb',buffering=1<<20) as f:
        for t in range(1,30001):
            n=struct.unpack('<i',f.read(4))[0]
            buf=f.read(n*fmt.size)
            if t%10==0:
                q=queue[t]
                pending=int(q['main_pending'])+int(q['ramp_pending'])
                assert n==int(q['active']) and bisect_right(req,t/10)==pending+n+bisect_right(out,t/10)
            if t in wanted:
                select={index[i] for i in wanted[t] if i}
                for m,x,y,v,l in fmt.iter_unpack(buf):
                    if m in select:states[t,ids[m]]=(x,v,length[ids[m]],l)
        assert not f.read(1)
    assert not rows('events') and not rows('rollback') and rec['n_safety']==rec['n_unverified']=='0'
    stats=rows('stat')[0]
    assert float(stats['peak_ms'])<=200 and float(stats['min_margin'])>0
    return dict(kind=kind,states=states,gaps=gaps,calls=calls,opts=opts,ranks=ranks,logits=logits,
                speed=speed,moves=moves,merge=merge,results={x['id']:x['merge'] for x in cars},
                rec=rec,stats=stats)

def context(d,t,r):
    s=d['states']
    g=d['gaps'][t,r]
    f,p=g['F'],g['P']
    a,b=s[t,r],s[t,f]
    if p:
        front=s[t,p][0]-s[t,p][2]-b[0]
        dv=s[t,p][1]-b[1]
        la=(s[t,p][1]-s[t-1,p][1])*10
    else:front,dv,la=200.,0.,0.
    D=2+b[1]*(1.6 if b[2]>5 else 1.2)
    forced=front<D and (la<-.35 or dv<-1 or front<.55*D)
    cf=min(0.,.1*(front-D)+.32*dv+.4*la)
    natural=max(-3.,min(1.5,.65*(b[1]-s[t-1,f][1])*10,cf))
    x=(b[1],a[0]-a[2]-b[0],a[1]-b[1])
    return x,forced,cf,natural,front>D

def evidence(d,r,f,t):
    """Consume (t-10,t] only after all five actual decision intervals."""
    t0=t-10
    s=d['states']
    p=d['gaps'][t0,r]['P']
    for u in range(t0,t+1,2):
        g=d['gaps'].get((u,r))
        if not g or g['F']!=f:return 'identity',None
        if g['P']!=p:return 'leader_change',None
        if s[u,f][3]!=1 or f in d['moves'][u] or r in d['moves'][u]:return 'transition',None
        if context(d,u,r)[1]:return 'forced',None
    x,_,cf,natural,space=context(d,t0,r)
    dv=s[t,f][1]-s[t0,f][1]
    gain=(s[t,r][0]-s[t,f][0])-(s[t0,r][0]-s[t0,f][0])
    dx=s[t,r][0]-s[t,f][0]+(s[t,f][2]-s[t,r][2])/2
    if space and dv<-.20 and dv-cf<-.20 and gain>.3 and 0<dx<65:label='Y'
    elif abs(dv-natural)<=.38:label='K'
    else:return 'ambiguous',None
    return label,s[t,r][1]-s[t0,r][1]

def training(root):
    d=load(root,'4000_1761002_HOMO')
    rows=[]
    for z in d['calls']:
        f=z['F']
        if f and d['kind'][f][0]=='H':
            x,forced,*_=context(d,*key(z))
            if not forced:rows.append(x)
    return len(rows),scale(rows)
