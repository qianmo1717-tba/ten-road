"""Supplemental target identity test with genuine rear-neighbour changes."""
from rolling import *
from geometry import adjacency

def swap(f,i):
    # Re-index into the legacy target slot for exactly one transition.
    if not i:return f
    return {**f,0:f[i]._replace(id=0),i:f[0]._replace(id=i)}

def run(seed,mode):
    f={i:b._replace(x=b.x-b.v) for i,b in r.scene(seed).items()}
    rng=random.Random(seed+10**6)
    prior={}; actions=[]; targets=[]; dif=0; history=[f]
    p=PRIOR.copy()
    for j,tick in enumerate((0,0,5)):
        _,i=adjacency(f)
        draw=(random.Random(seed*11+(i or 0)).random(),rng.random(),rng.uniform(-.07,.07))
        lost=rng.random()<r.DROP
        targets.append(str(i))
        if mode!='carry':
            p=prior.get(i,PRIOR).copy()
        if i==None or f[i].progress:
            code='hold'; tr=r.advance(f,5)
        else:
            g=swap(f,i)
            c,s,*_=plan(g,tick,seed,p,mode)
            if c is None:
                return dict(seed=seed,arm=mode,targets='/'.join(targets),actions='/'.join(actions),status='no_option',hit=int(any(overlap(z) for z in history)),different=dif)
            code=c['pre_action']['code']
            if mode=='online':
                rows,_,_=orig.plan(g,tick,seed,p)
                assert r.choose(rows)['action']==code
            path=r.world(g,c['pre_action'],c,draw)
            k=r.classify(s,path,lost)
            tr=[swap(h,i) for h in path]
            if mode!='fixed' and k!='?' and c['status']=='choice':
                z=p*c['L'][:,base.MODES.index(k)]
                if z.sum() and not np.allclose(p,z/z.sum()):p=z/z.sum()
            prior[i]=p.copy()
        actions.append(code)
        history.extend(tr[1:]);f=tr[-1]
    if 6 in f:f={**f,6:f[6]._replace(progress=-1)}
    path=[None]*10
    end=r.terminal(f,path,rescue=False)
    for row in path[10:]:
        f=r.advance(f,1,row[1])[-1]
        f[1]=f[1]._replace(y=row[4]);history.append(f)
    return dict(seed=seed,arm=mode,targets='/'.join(targets),actions='/'.join(actions),status=end['status'],hit=int(any(overlap(z) for z in history)),different=dif)

def trial(seed):
    a,b,c,d=[run(seed,k) for k in ('online','gate','carry','fixed')]
    assert all(a[k]==b[k] for k in ('targets','actions','status','hit'))
    for r0 in (a,b,c,d):
        r0['different']=int(r0['actions']!=a['actions'])
    return [a,b,c,d]
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        archive(Path(sys.argv[1]),[r0 for group in pool.map(trial,range(735000,735512),chunksize=4) for r0 in group])
