"""Paired numerical experiments. Only the environment uses exogenous draws."""
import random
from geometry import (W, DT, Car, ACTIONS, BRAKE, LATERAL, advance, step, lanes, adjacency,
                      scan, recheck, handoff, exit_path, smooth, margin, on)
from policy import (ARMS, DROP, PairedSession, base, observe, actions, predict_options,
                    choose, classify, close, best)


def scene(seed):
    r=random.Random(seed)
    v=r.uniform(17,25)
    x=r.uniform(3,30)
    truck=r.random()<.5
    length,width=(12.,2.5) if truck else (5.,2.)
    dx=r.uniform(-6,30)
    gap=r.uniform(24,60)+length/2
    back=r.uniform(30,62)+length/2
    f={0:Car(0,x,v,0.,length,width,r.uniform(-.4,.15)),
       1:Car(1,x+dx,v+r.uniform(-4,4),-W),
       2:Car(2,x+gap,v+r.uniform(-.8,1.)),
       3:Car(3,x-back,v+r.uniform(-1.,.6)),
       4:Car(4,x+r.choice([10.,54.]),v,W),5:Car(5,x-52.,v,W)}
    if gap>48 and f[4].x-x>50 and r.random()<.45:
        f[6]=Car(6,x+gap*.5,v,W)
    return f


def world(f,u,c,draw):
    """Independent response rule with scenario-level heterogeneity. No SVO truth."""
    latent,z,noise=draw
    allowed=c['target_response_paths']
    # Use physical mask only. Speed signalling changes the response threshold.
    py=max(.05,min(.8,.12+.37*latent+.09*(u['speed']-f[0].v)))
    modes=[('Y',py),('A',.14),('L',.09),('K',1.)]
    for mode,weight in modes:
        if mode in allowed:
            if z<weight:
                break
            z-=weight
    else:
        mode=next(iter(allowed))
    target=allowed[mode]
    frames=advance(f,5,ACTIONS[u['code']],target)
    # Small unmodelled longitudinal perturbation while traversing the second.
    for j,g in enumerate(frames[1:],1):
        b=g[0]
        g[0]=b._replace(x=b.x+.5*noise*(j/5)**2,v=b.v+noise*j/5,a=b.a+noise)
    return frames


def trace(path,frames,a,launch=None):
    for j,g in enumerate(frames[1:],1):
        e=g[1]
        if launch is not None and j>=launch:
            e=e._replace(y=W*(smooth(j-launch)-1))
        path.append([len(path)+1,a,e.x,e.v,e.y,lanes(e),g[0].x,g[0].v,g[0].y])


def play(seed,arm,drop=DROP,force=None):
    f=scene(seed)
    initial=f
    session=PairedSession()
    rng=random.Random(seed+10**6)
    latent=rng.random()
    history,path=[],[]
    background=[]
    def monitor(frames):
        for g in frames[1:]:
            cars=[c for i,c in g.items() if i!=1]
            for j,c in enumerate(cars):
                for d in cars[:j]:
                    if abs(c.y-d.y)<(c.width+d.width)/2 and abs(c.x-d.x)<(c.length+d.length)/2:
                        background.append([c.id,d.id])
    for tick in (0,5):
        draw=(latent,rng.random(),rng.uniform(-.07,.07))
        erased=rng.random()<drop
        if f[0].progress:
            # Already observed partial movement. Never restart the 4.2 lateral path.
            history.append(dict(tick=tick,pre='hold',reason='lateral_in_progress',rank=[]))
            frames=advance(f,5)
            monitor(frames)
            trace(path,frames,0.)
            f=frames[-1]
            continue
        snap=observe(f,tick,seed)
        batch=session.forecast(snap,actions(f))
        rows=predict_options(f,tick,batch,arm,drop)
        selected=choose(rows)
        if force and tick==0:
            selected=next((r for r in rows if r['action']==force and r['score'] is not None),None)
        if not selected:
            history.append(dict(tick=tick,pre=None,reason='no_admissible_action',rank=[],rows=rows))
            break
        code=selected['action']
        c=next(x for x in batch['candidates'] if x['pre_action']['code']==code)
        u=c['pre_action']
        frames=world(f,u,c,draw)
        monitor(frames)
        trace(path,frames,ACTIONS[code])
        mode=classify(snap['state'],frames,erased)
        event=close(session,batch,u,mode)
        info=event['audit']
        # The shared 4.2 session tracks a shadow M2. Frozen arms can read only their own column.
        prior=batch['beliefs'][arm]
        post=info['posterior'] if arm=='M2' else prior['posterior'] if prior else None
        history.append(dict(tick=tick,pre=code,rank=[k for k,p in selected['ranking']],
                            rows=rows,prior=prior,observed=mode,available_tick=tick+5,
                            likelihood=info['likelihood'] if arm=='M2' else None,
                            post=post,reason=event['reason'] if arm=='M2' else 'frozen'))
        f=frames[-1]
    tick=len(path)
    # An independently moving neighbor becomes visible as starting its entry now.
    if 6 in f:
        f=dict(f)
        f[6]=f[6]._replace(progress=-1)
    result=scan(f,tick) if tick==10 else dict(status='unchecked',windows=[],audit=[])
    candidates=[handoff(f,tick,w,w['first']) for w in result['windows']]
    _,pair,t=best(result['windows'],tick)
    chosen=None
    if pair:
        w=next(w for w in result['windows'] if w['pair']==pair and w['first']<=t<=w['last'])
        chosen=handoff(f,tick,w,t)
        frames=advance(f,t-tick+LATERAL)
        assert recheck(w,frames[t-tick],t)=='ok'
        trace(path,frames,0.,t-tick)
        assert path[-1][5]==[1] and adjacency(frames[-1])==pair
        status='merged'
    elif exit_path(f):
        frames=advance(f,len(exit_path(f))-1,-BRAKE)
        trace(path,frames,-BRAKE)
        status='stopped'
    else:
        status='unresolved'
    # Evaluate mainline travel displacement at common 6.6 s, also for early terminations.
    b=f[0]
    displacement=b.x+b.v*(33-tick)/5-initial[0].x-initial[0].v*6.6
    monitor(advance(f,33-tick))
    return dict(seed=seed,arm=arm,initial=initial,history=history,path=path,background_overlap=background,
                decision_state=f,candidates=candidates,scan=result,selected=chosen,status=status,
                mainline_delta_m=displacement,completion_s=len(path)/5 if pair else None)


def compare(left,right):
    a,b=left['history'],right['history']
    steps=list(zip(a,b))
    assert left['seed']==right['seed'] and left['initial']==right['initial']
    def fixed(r):
        return next((z for z in r.get('rows',[]) if z['action']=='hold'),{})
    changed=False
    rank=False
    for l,r in steps:
        x,y=fixed(l),fixed(r)
        if x and y and x['gate']==y['gate']=='ok':
            changed|=any(abs(q-y['probabilities'].get(k,0.))>1e-10 for k,q in x['probabilities'].items())
            rank|=[k for k,p in x['ranking']]!=[k for k,p in y['ranking']]
        if l['pre']!=r['pre']:
            break
    def commands(run):
        return [(x[1],round(x[4],6)) for x in run['path']]
    p,q=commands(left),commands(right)
    first=next((j for j,(i,k) in enumerate(zip(p,q)) if i!=k),None)
    if first is None and len(p)!=len(q):
        first=min(len(p),len(q))
    def cost(run):
        return run['completion_s'] if run['status']=='merged' else 8.
    return dict(seed=left['seed'],prediction=changed,ranking=rank,
                prefix_changed=a[0]['pre']!=b[0]['pre'],first_diff_s=None if first is None else first/5,
                lateral=(left['selected'] or {}).get('launch_s')!=(right['selected'] or {}).get('launch_s'),
                success=int(right['status']=='merged')-int(left['status']=='merged'),
                gain_s=round(cost(left)-cost(right),6),
                mainline_m=right['mainline_delta_m']-left['mainline_delta_m'])
