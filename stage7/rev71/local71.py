"""Synthetic development pairs with observation-only cut-in hypotheses and frozen controls."""
import sys,hashlib,random,math,json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import local7 as old
from local7 import r,Car,W,PRIOR,base,likelihood,overlap,table
from geometry import on,margin
A={**r.ACTIONS,**{k:v for k,v in r.TRIM.items() if k not in r.ACTIONS}}
from types import FunctionType
world=FunctionType(r.world.__code__,dict(r.world.__globals__,ACTIONS=A))

def threat(f):
    # Observable geometry only. The same configuration can also be a decoy.
    return next((i for i,b in f.items() if i!=1 and on(b,W) and not on(b)
                 and 15<=b.x-f[0].x<=45 and abs(b.v-f[0].v)<2),None)

def forecast(f,tick,seed,p,alert):
    s=r.observe(f,tick,seed)['state']
    risk=threat(f) if alert else None
    choices=[]
    for code,a in A.items():
        if r.gate(r.advance(f,5,a))!='ok': continue
        u=dict(code=code,speed=f[1].v+a,delay={'defer':1.,'wait':2.}.get(code,0.))
        L,m=likelihood(s,u)
        if m['status']=='failure': continue
        paths={k:v['points'] for k,v in sorted(m['paths'].items())}
        values=[]
        mass={}
        for k,prob in zip(base.MODES,p@L):
            value=0.
            if k in paths:
                tr=r.advance(f,5,a,paths[k])
                z=tr[-1]
                if tick==0:
                    coast=r.advance(z,5)
                    if r.gate(coast)!='ok':
                        values.append(0.)
                        continue
                    z=coast[-1]
                scenarios=[z]
                if risk is not None: scenarios.append({**z,risk:z[risk]._replace(progress=-1)})
                for scene in scenarios:
                    wins=r.scan(scene,10)['windows']
                    val,pair,t=r.best(wins,10)
                    if pair:
                        lag=r.advance(scene,t-10)[-1]
                        rear=lag[pair[1]]
                        # Excess closing speed of the projected actual rear, not a driver label.
                        val-=.04*max(0.,rear.v-lag[1].v)**2
                        mass[pair]=mass.get(pair,0.)+float(prob)/len(scenarios)
                    value+=val/len(scenarios)
            values.append(value)
        penalty=.022*a*a
        choices.append(dict(u=u,L=L,paths=paths,score=float((p@L)@values)-penalty,
            frozen=float((PRIOR@L)@values)-penalty,pair=max(mass,key=mass.get,default=None)))
    return choices,s,risk

def run(seed,cell,arm):
    f=r.scene(seed)
    if cell!='base':
        truck,close,entry=map(int,cell)
        b=f[0]
        f[0]=b._replace(length=12. if truck else 5.,width=2.5 if truck else 2.)
        f[4]=f[4]._replace(x=b.x+(10 if close else 54))
        f[2]=f[2]._replace(x=b.x+60.)
        f.pop(6,None)
        if entry: f[6]=Car(6,b.x+30.,b.v,W)
    initial=r.adjacency(f)
    sig=hashlib.sha256(repr(sorted(f.items())).encode()).hexdigest()
    rng=random.Random(seed+10**6)
    latent=rng.random()
    p=PRIOR.copy()
    path,frames,acts,obs=[],[f],[],[]
    pred=None
    updates=flag=0
    gain=0.
    for tick in (0,5):
        draw=(latent,rng.random(),rng.uniform(-.07,.07))
        erased=rng.random()<r.DROP
        if f[0].progress:
            tr=r.advance(f,5)
            code='hold'
            obs.append('-')
        else:
            menu,s,risk=forecast(f,tick,seed,p,arm!='blind')
            flag|=int(risk is not None)
            if not menu: break
            ref=max(menu,key=lambda x:x['frozen'])
            pick=max(menu,key=lambda x:x['score'])
            gain=pick['score']-ref['score']
            if gain<=1e-9: pick=ref
            u=pick['u']
            code=u['code']
            pred=pick['pair']
            tr=world(f,u,dict(target_response_paths=pick['paths']),draw)
            k=r.classify(s,tr,erased)
            obs.append(k)
            if tick==0 and arm!='fixed' and k!='?':
                z=p*pick['L'][:,base.MODES.index(k)]
                if z.sum()>0 and not old.np.allclose(p,z/z.sum()):
                    p=z/z.sum()
                    updates=1
        r.trace(path,tr,A[code])
        acts.append(code)
        frames.extend(tr[1:])
        f=tr[-1]
    # Entry is realized only after the second action. A 2 is a non-entering decoy.
    if 6 in f and not cell.endswith('2'): f={**f,6:f[6]._replace(progress=-1)}
    before=len(path)
    out=r.terminal(f,path,rescue=arm!='coast')
    sel=out['selected']
    actual=(sel['front_id'],sel['rear_id']) if sel else None
    bad=False
    for j,row in enumerate(path[before:],before):
        f=r.advance(f,1,row[1])[-1]
        assert abs(f[1].x-row[2])<1e-6
        if sel and j+1==round(sel['launch_s']*5): bad=r.adjacency(f)!=actual
        f[1]=f[1]._replace(y=row[4])
        frames.append(f)
    if sel and round(sel['launch_s']*5)==before: bad=r.adjacency(frames[before])!=actual
    brake=sum(max(0,z[0].v-w[0].v) for z,w in zip(frames[:10],frames[1:11]))
    hits=[pair for z in frames for pair in overlap(z)]
    return dict(seed=seed,cell=cell,arm=arm,initial=sig,first=str(initial),actions='/'.join(acts),
        observed=''.join(obs),updated=updates,mean_deg=round(float(p@old.ANGLES),8),
        gain=round(gain,11),flag=flag,predicted=str(pred),actual=str(actual),
        changed=int(bool(sel and actual!=initial)),reselected=int(bool(sel and pred and actual!=pred)),
        recovery=out['plan']['code'] if out['plan'] else '',merged=int(bool(sel)),status=out['status'],
        launch=sel['launch_s'] if sel else '',brake=round(brake,8),mismatch=int(bad),
        overlap=int(bool(hits)),ego_hit=int(any(1 in k for k in hits)),
        trace=hashlib.sha256(json.dumps(path).encode()).hexdigest())

def group(seed):
    cases=[('base',a) for a in ('fixed','post')]
    if seed<710032:
        cases+=[(str(i)+str(j)+str(k),a) for i in range(2) for j in range(2) for k in range(3)
                for a in ('blind','coast','post','fixed')]
    return [run(seed,z,a) for z,a in cases]

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(3) as pool:
        rows=[x for g in pool.map(group,range(710000,711024),chunksize=2) for x in g]
    table(out/'local.csv',rows)
    print(len(rows))
