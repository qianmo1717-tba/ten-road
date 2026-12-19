"""E1/E3/E4/E5. Local synthetic world, fixed random numbers, no SUMO authority."""
import sys, random, csv, json, hashlib, itertools
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'stage5/rev51'))
import revision as r
from geometry import W, Car, lanes
from response import Online,base

ANGLES=np.arange(0.,61.,5.)
PRIOR=np.ones(len(ANGLES))
PRIOR[[0,-1]]=.5
PRIOR/=PRIOR.sum()
MODEL=Online()

def table(file,rows):
    with file.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def likelihood(s,u,self_cost=1.,other_cost=1.):
    w=MODEL.weights(s,u)
    m=base.predict(s,u,w)
    x,p=base.features(s,u)
    theta=np.deg2rad(ANGLES[:,None])
    costs=self_cost*np.cos(theta)*[0,.28,.45,-.18]+other_cost*np.sin(theta)*p*[0,-.85,-1.,.6]
    score=x@w-3*costs
    mask=np.array(m['mask'])
    L=np.zeros_like(score)
    if mask.any():
        z=score[:,mask]
        q=np.exp(z-z.max(axis=1,keepdims=True))
        L[:,mask]=q/q.sum(axis=1,keepdims=True)
    if self_cost==other_cost==1:
        assert np.allclose(L[::6],m['likelihood'])
    return L,m

def curves():
    s=r.observe(r.scene(710000),0,710000)['state']
    s.update(v=22.,a=-.35,kind='car',front=55.,back=55.,df=0.,db=0.,lead_a=0.,
             dx=10.,half=5.,lf=50.,lb=50.,dlf=0.,dlb=0.,room=True,width=2.,cut=False)
    u=dict(code='gentle',speed=23.,delay=0.)
    rows=[]
    for label,update in [('free',{}),('closed',dict(lf=3.,room=False)),
                         ('forced',dict(front=11.,df=-2.)),('behind',dict(dx=-10.))]:
        for own,other in itertools.product((.5,1.,2.),repeat=2):
            L,m=likelihood(dict(s,**update),u,own,other)
            for a,q in zip(ANGLES,L):
                rows.append(dict(scene=label,own=own,other=other,degrees=int(a),
                   mask=''.join(k for k,t in zip(base.MODES,m['mask']) if t),
                   flat=int(np.ptp(L,axis=0).max()<=.001),**dict(zip(base.MODES,q))))
    return rows

def oracle(s,u,m,latent):
    # Exact conditional probabilities for experiment.world, without the random draw.
    py=max(.05,min(.8,.12+.37*latent+.09*(u['speed']-s['v'])))
    out=np.zeros(4)
    remaining=1.
    for k,w in [('Y',py),('A',.14),('L',.09),('K',1.)]:
        if k in m['paths']:
            out[base.MODES.index(k)]=min(remaining,w)
            remaining-=out[base.MODES.index(k)]
    if remaining>0 and m['paths']:
        # world() falls back to the first path in a sorted JSON mapping.
        out[base.MODES.index(min(m['paths']))]+=remaining
    return out

def plan(f,tick,seed,p,truth=None):
    snap=r.observe(f,tick,seed)
    s=snap['state']
    candidates=[]
    for u in r.actions(f):
        L,m=likelihood(s,u)
        q=oracle(s,u,m,truth) if truth is not None else p@L
        branches=[dict(probability=float(prob),observation_value=k,posterior_after=None)
                  for k,prob in zip(base.MODES,q)]
        candidates.append(dict(pre_action=u,status=m['status'],L=L,
            target_response_paths={k:v['points'] for k,v in sorted(m['paths'].items())},
            arms={'M2':dict(branches=branches)}))
    rows=r.predict_options(f,tick,dict(snapshot=snap,candidates=candidates),'M2')
    return rows,candidates,s

def overlap(f):
    return [(a.id,b.id) for a,b in itertools.combinations(f.values(),2)
            if abs(a.x-b.x)<(a.length+b.length)/2 and abs(a.y-b.y)<(a.width+b.width)/2]

def realized(f,u,c,tr,noise):
    # Post-step audit only. Compare the measured response against each possible path.
    for mode,target in c['target_response_paths'].items():
        g=r.advance(f,5,r.ACTIONS[u['code']],target)[-1][0]
        z=tr[-1][0]
        if abs(g.y-z.y)<1e-8 and abs(g.v+noise-z.v)<1e-8:
            return mode
    raise ValueError('unmatched response')

def simulate(seed,arm,stratum='base',roomy=False):
    f=r.scene(seed)
    if stratum!='base':
        truck,closed,cut=map(int,stratum)
        f.pop(6,None)
        b=f[0]
        f[0]=b._replace(length=12. if truck else 5.,width=2.5 if truck else 2.)
        f[4]=f[4]._replace(x=b.x+(10 if closed else 54))
        if roomy: f[2]=f[2]._replace(x=b.x+60.)
        if cut: f[6]=Car(6,b.x+30.,b.v,W)
    sig=hashlib.sha256(repr(sorted(f.items())).encode()).hexdigest()
    initial=r.adjacency(f)
    rng=random.Random(seed+10**6)
    latent=rng.random()
    p=PRIOR.copy()
    path,acts,obs,frames=[],[],[],[f]
    updates=0
    modes=[]
    for tick in (0,5):
        draw=(latent,rng.random(),rng.uniform(-.07,.07))
        erased=rng.random()<r.DROP
        if f[0].progress:
            tr=r.advance(f,5)
            code='hold'
            obs.append('-')
            modes.append('-')
        else:
            rows,cs,s=plan(f,tick,seed,p,latent if arm=='B7' else None)
            pick=r.choose(rows)
            if not pick: break
            if arm=='B4':
                pick=next((x for x in rows if x['action']=='hold' and x['score'] is not None),pick)
            code=pick['action']
            c=next(z for z in cs if z['pre_action']['code']==code)
            tr=r.world(f,c['pre_action'],c,draw)
            modes.append(realized(f,c['pre_action'],c,tr,draw[2]))
            k=r.classify(s,tr,erased)
            obs.append(k)
            if arm in ('B4','B5') and k!='?' and c['status']=='choice':
                z=p*c['L'][:,base.MODES.index(k)]
                if z.sum()>0 and not np.allclose(p,z/z.sum()):
                    p=z/z.sum()
                    updates+=1
        acts.append(code)
        r.trace(path,tr,r.ACTIONS[code])
        frames.extend(tr[1:])
        f=tr[-1]
    if 6 in f: f={**f,6:f[6]._replace(progress=-1)}
    before=len(path)
    out=r.terminal(f,path,rescue=False)
    sel=out['selected']
    pair=(sel['front_id'],sel['rear_id']) if sel else None
    times={t for w in out['scan']['windows'] for t,_ in w['options']}
    tail=r.advance(f,len(path)-before,0 if sel else -r.BRAKE)
    mismatch=bool(sel and pair!=r.adjacency(tail[round(sel['launch_s']*5)-before]))
    for j,g in enumerate(tail[1:],before):
        g[1]=g[1]._replace(y=path[j][4])
        frames.append(g)
    brake=sum(max(0,a[0].v-b[0].v) for a,b in zip(frames[:10],frames[1:11]))
    # Same two-second horizon. Lane by actual lane occupancy of the target.
    lane_loss=[sum(max(0,a[0].v-b[0].v) for a,b in zip(frames[:10],frames[1:11])
                   if int(a[0].y>=W/2)==i) for i in range(2)]
    hits=[(j,i,k) for j,g in enumerate(frames) for i,k in overlap(g)]
    row=dict(seed=seed,stratum=stratum,arm=arm,snapshot=sig,actions='/'.join(acts),observed=''.join(obs),
        updates=updates,starts=len(times),status=out['status'],merged=int(bool(sel)),
        initial=str(initial),actual=str(pair),launch=sel['launch_s'] if sel else '',
        changed=int(bool(sel and pair!=initial)),mismatch=int(mismatch),
        rejected=sum(a[-1]!='ok' for a in out['scan']['audit']),overlap=int(bool(hits)),
        first_hit=str(hits[0]) if hits else '',ego_hit=int(any(1 in a[1:] for a in hits)),
        rear0=int(initial[1]==0),realized=''.join(modes),
        brake=brake,outer=lane_loss[0],inner=lane_loss[1],observed_s=before/5)
    return row,path

def group(seed):
    scenarios=[('base',a) for a in ('B4','B5','fixed','B7')]
    if seed<710032:
        scenarios+=[(format(x,'03b'),'B5') for x in range(8)]
    return [simulate(seed,a,z) for z,a in scenarios]

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=False)
    table(out/'curves.csv',curves())
    rows=[]
    with (out/'paths.jsonl').open('w') as f, ProcessPoolExecutor(3) as pool:
        for group_rows in pool.map(group,range(710000,710256),chunksize=4):
            for row,path in group_rows:
                rows.append(row)
                f.write(json.dumps([row['seed'],row['stratum'],row['arm'],path])+'\n')
    table(out/'local.csv',rows)
    print(len(rows))
