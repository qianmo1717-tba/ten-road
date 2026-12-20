"""No future entry flag to planner. Cross the two plant branches after a shared 2 s prefix."""
from mechanism import *
import itertools
sys.path.insert(0,str(HERE.parent/'rev71'))
from local71 import A,world,threat,Car,W,forecast

def fleet(seed,i,j):
    f=r.scene(seed)
    b=f[0]
    f[0]=b._replace(length=12. if i else 5.,width=2.5 if i else 2.)
    f[4]=f[4]._replace(x=b.x+(10 if j else 54))
    f[2]=f[2]._replace(x=b.x+60.)
    f[6]=Car(6,b.x+30.,b.v,W)
    assert threat(f)==6
    return f

def branch(z,who,cut):
    return {**z,who:z[who]._replace(progress=-1)} if cut else z

def value(z):
    return r.best(r.scan(z,10)['windows'],10)[0]

def best_prefix(f):
    # The planner sees the initial scene only. Forecast background at constant speed.
    who=threat(f)
    pred={}
    for x,a in A.items():
        tr=r.advance(f,5,a)
        if r.gate(tr)!='ok': continue
        for y,b in A.items():
            t=r.advance(tr[-1],5,b)
            if r.gate(t)!='ok': continue
            v,w=[value(branch(t[-1],who,c)) for c in (False,True)]
            effort=.022*(a*a+b*b)
            pred[x,y]=(v,w,effort)
    def score(pair,mode):
        v,w,c=pred[pair]
        if mode=='ignore': return (v-c,)
        if mode=='mean': return ((v+w)/2-c,)
        # Prefer retention in both scenarios, then protect the non-entry fallback.
        return (int(min(v,w)>0),int(v>0),int(w>0),min(v,w)-c,(v+w)/2-c)
    return {m:max(pred,key=lambda k:score(k,m)) for m in ('ignore','mean','retain')}

def step(f,code,draw,seed,tick):
    if f[0].progress: return r.advance(f,5) if code=='hold' else None
    u=dict(code=code,speed=f[1].v+A[code],delay={'defer':1.,'wait':2.}.get(code,0.))
    s=r.observe(f,tick,seed)['state']
    m=base.predict(s,u,orig.MODEL.weights(s,u))
    if m['status']=='failure': return None
    paths={k:v['points'] for k,v in sorted(m['paths'].items())}
    tr=world(f,u,dict(target_response_paths=paths),draw)
    return tr if r.gate(tr)=='ok' else None

def judge(g,who,cut,check):
    z=branch(g,who,cut)
    val,pair,t=r.best(r.scan(z,10)['windows'],10)
    if not check: return int(bool(pair))
    path=[None]*10
    out=r.terminal(z,path,rescue=False)
    assert bool(pair)==bool(out['selected'])
    bad=False
    for row in path[10:]:
        z=r.advance(z,1,row[1])[-1]
        z[1]=z[1]._replace(y=row[4])
        bad|=bool(overlap(z))
    return int(bool(pair)),int(bad),int(out['status']=='unresolved')

def cell(task):
    seed,i,j=task
    f=fleet(seed,i,j)
    selected=best_prefix(f)
    rng=draws(seed)
    # A reference with exactly the same no-rescue deadline: 7.1 online mode.
    u=f
    p=PRIOR.copy()
    codes=[]
    for h,(draw,lost) in enumerate(rng):
        if u[0].progress: code='hold'
        else:
            menu,s,_=forecast(u,h*5,seed,p,True)
            ref=max(menu,key=lambda x:x['frozen'])
            a=max(menu,key=lambda x:x['score'])
            if a['score']-ref['score']<=1e-9: a=ref
            code=a['u']['code']
        tr=step(u,code,draw,seed,5*h)
        if h==0:
            k=r.classify(s,tr,lost)
            if k!='?':
                z=p*a['L'][:,base.MODES.index(k)]
                if z.sum()>0 and not np.allclose(p,z/z.sum()): p=z/z.sum()
        codes.append(code)
        u=tr[-1]
    selected['post71']=tuple(codes)
    outcome={}
    prefix={}
    for x in A:
        tr=step(f,x,rng[0][0],seed,0)
        if not tr: continue
        for y in A:
            t=step(tr[-1],y,rng[1][0],seed,5)
            if not t: continue
            z=t[-1]
            # Off-policy enumeration is isolated from selected plans.
            outcome[x,y]=tuple(judge(z,6,c,False) for c in (False,True))
            if (x,y) in selected.values() or (y=='hold' and x in {a[0] for a in selected.values()}):
                prefix[x,y]=(tr,t)
    row=dict(seed=seed,truck=i,close=j,valid=len(outcome),
             upper_stay=max(t[0] for t in outcome.values()),upper_cut=max(t[1] for t in outcome.values()),
             upper_both=max(min(t) for t in outcome.values()))
    for m,(x,y) in selected.items():
        if (x,y) not in outcome: y='hold'
        tr,t=prefix[x,y]
        row[m+'_code']=x+'/'+y
        row[m+'_brake']=round(sum(max(0.,a[0].v-b[0].v) for seq in [tr,t] for a,b in zip(seq,seq[1:])),9)
        for idx,k in enumerate(('stay','cut')):
            ok,bad,unresolved=judge(t[-1],6,idx,True)
            row[m+'_'+k]=ok
            row[m+'_'+k+'_hit']=int(bad or any(overlap(z) for z in tr+t))
            row[m+'_'+k+'_unresolved']=unresolved
        row[m+'_both']=min(outcome[x,y])
    return row

if __name__=='__main__':
    tasks=list(itertools.product([*range(710000,710032),*range(720000,720064)],range(2),range(2)))
    with ProcessPoolExecutor(3) as pool:
        archive(Path(sys.argv[1]),list(pool.map(cell,tasks,chunksize=2)))
