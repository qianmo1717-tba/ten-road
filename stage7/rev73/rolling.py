"""Receding horizon, bounded elimination of response branches, same tie rule."""
import sys,time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'rev72'))
from mechanism import *

def plan(f,tick,seed,p,mode):
    s=r.observe(f,tick,seed)['state']
    winner=None
    high=-np.inf
    scans=skips=0
    vectors=[]
    for u in r.actions(f):
        a=r.ACTIONS[u['code']]
        if r.gate(r.advance(f,5,a))!='ok': continue
        L,m=orig.likelihood(s,u)
        if m['status']=='failure': continue
        c=dict(pre_action=u,L=L,status=m['status'],target_response_paths={k:v['points'] for k,v in sorted(m['paths'].items())})
        q=p@L
        ids=[i for i,v in enumerate(q) if v>0] if mode!='geo' else [0]
        cost=.022*a*a
        v=np.zeros(4)
        score=-cost
        rem=1.
        for j,i in enumerate(ids):
            if mode=='gate' and score+1.28*rem<high-1e-9:
                skips+=len(ids)-j
                break
            path=None if mode=='geo' else c['target_response_paths'][base.MODES[i]]
            g=r.advance(f,5,a,path)[-1]
            tr=r.advance(g,5 if tick==0 else 0)
            val=r.best(r.scan(tr[-1],10)['windows'],10)[0] if tick or r.gate(tr)=='ok' else 0.
            assert 0<=val<=1.28+1e-12
            scans+=1
            v[i]=val
            mass=q[i] if mode!='geo' else 1.
            score+=val*mass
            rem-=mass
        else:
            if score>high: high,winner=score,c
            if mode=='online': vectors.append(L@v-cost)
    d=delta=''
    if vectors:
        V=np.array(vectors)
        diff=V-V[np.argmax(V@PRIOR)]
        d=round(float(diff.max()),10)
        delta=round(float((diff@p).max()),10)
    return winner,s,scans,skips,d,delta

def simulate(seed,mode,stress='base',history=None):
    f={i:b._replace(x=b.x-b.v) for i,b in r.scene(seed).items()}
    rng=random.Random(seed+10**6)
    theta=rng.random()
    p=PRIOR.copy()
    hist=[]
    acts=[]; obs=[]; frames=[f]
    scans=skip=updates=0
    logs={}
    for j,tick in enumerate((0,0,5)):
        u,noise,drop=rng.random(),rng.uniform(-.07,.07),rng.random()
        lost=drop<(.5 if stress=='loss' else r.DROP)
        if stress=='drift' and j==1: theta=1-theta
        if stress=='reset' and j==1: p=PRIOR.copy()
        hist.append(p.copy())
        if f[0].progress:
            code='hold'; k='-'; tr=r.advance(f,5)
            d=gain=''
        else:
            sensed=f
            if stress=='error':
                sign=(-1)**(j+seed)
                sensed={**f,0:f[0]._replace(x=f[0].x+.5*sign,v=f[0].v+.25*sign)}
            c,s,n,b,d,gain=plan(sensed,tick,seed,history[j] if history else p,mode)
            scans+=n; skip+=b
            if c is None:
                return None,hist
            code=c['pre_action']['code']
            # Paths are relative to the target. A velocity sensing error is removed from plant initial speed.
            if sensed is not f:
                s=r.observe(f,tick,seed)['state']
                _,m=orig.likelihood(s,c['pre_action'])
                c=dict(c,target_response_paths={k:v['points'] for k,v in sorted(m['paths'].items())})
                if m['status']=='failure': return None,hist
            tr=r.world(f,c['pre_action'],c,(theta,u,noise))
            k=r.classify(s,tr,lost)
            if mode in ('online','gate') and k!='?' and c['status']=='choice':
                z=p*c['L'][:,base.MODES.index(k)]
                if z.sum() and not np.allclose(p,z/z.sum()): p=z/z.sum(); updates+=1
        logs['any'+str(j)]=d; logs['gain'+str(j)]=gain
        acts.append(code); obs.append(k)
        frames.extend(tr[1:]); f=tr[-1]
    if 6 in f: f={**f,6:f[6]._replace(progress=-1)}
    path=[None]*10
    res=r.terminal(f,path,rescue=False)
    for row in path[10:]:
        f=r.advance(f,1,row[1])[-1]
        f[1]=f[1]._replace(y=row[4]); frames.append(f)
    return dict(seed=seed,stress=stress,arm=mode,act='/'.join(acts),obs=''.join(obs),updates=updates,
                status=res['status'],merged=int(bool(res['selected'])),hit=int(any(overlap(z) for z in frames)),
                brake=round(sum(max(0.,a[0].v-b[0].v) for a,b in zip(frames[:15],frames[1:16])),9),
                scans=scans,skipped=skip,**logs),hist

def pair(seed):
    out=[]
    for stress in ('base','loss','drift','reset','error'):
        m=['gate','online'] if seed%2 else ['online','gate']
        rows={}
        for a in m:
            row,h=simulate(seed,a,stress)
            assert row is not None,(seed,stress,a)
            rows[a]=row
            if a=='online' and stress=='base': hist=h
        x,y=rows['online'],rows['gate']
        assert all(x[k]==y[k] for k in ('act','obs','updates','status','hit','brake'))
        assert x['scans']==y['scans']+y['skipped']
        out.extend([x,y])
    for a in ('geo','fixed'):
        row,_=simulate(seed,a); assert row; out.append(row)
    f=r.scene(seed)
    return out,hist,(int(f[0].length>7),int(6 in f))

def shuffled(task):
    seed,h=task
    return simulate(seed,'shuffle',history=h)[0]

def benchmark():
    for a in ('online','gate'): plan(r.scene(735000),0,735000,PRIOR,a)
    times={'online':[],'gate':[]}
    for seed in range(735000,735512):
        f=r.scene(seed)
        for a in list(times)[::1 if seed%2 else -1]:
            t=time.perf_counter_ns()
            c,*_=plan(f,0,seed,PRIOR,a)
            times[a].append((time.perf_counter_ns()-t)/1e6)
    print({a:np.percentile(t,[50,95]).tolist() for a,t in times.items()})

if __name__=='__main__':
    if sys.argv[1]=='bench': benchmark(); sys.exit()
    seeds=list(range(735000,735512))
    with ProcessPoolExecutor(3) as pool:
        data=list(pool.map(pair,seeds,chunksize=4))
        jobs=[]
        for k in sorted({x[2] for x in data}):
            ids=[i for i,(_,_,g) in enumerate(data) if g==k]
            assert len(ids)>1
            random.Random(735).shuffle(ids)
            jobs.extend((seeds[i],data[j][1]) for i,j in zip(ids,ids[1:]+ids[:1]))
        rows=[r for group,_,_ in data for r in group]+list(pool.map(shuffled,jobs,chunksize=8))
        archive(Path(sys.argv[1]),rows)
