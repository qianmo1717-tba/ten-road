"""Post hoc falsification: a continuous, longitudinal-only plant without KYLA sampling."""
from mechanism import *
from types import FunctionType,SimpleNamespace
from geometry import step

def plant(f,u,c,draw,react):
    # Independent of the planner's mode masks, assumed target paths and SVO.
    b,e=f[0],f[1]
    latent,_,noise=draw
    lead=f[2]
    spacing=lead.x-b.x-(lead.length+b.length)/2
    desired=2.+b.v*(1.6 if b.length>8 else 1.2)
    acc=min(.5,.14*(spacing-desired)+.4*(lead.v-b.v))
    gap=e.x-b.x+.5*(u['speed']+e.v)-b.v-(e.length+b.length)/2
    if react:
        acc-=1.2*latent*max(0.,1-abs(gap-5)/20)
    a=max(-3.,min(1.,acc+noise))
    tr=r.advance(f,5,r.ACTIONS[u['code']])
    for j in range(1,6): tr[j][0]=step(tr[j-1][0],a)
    return tr

def batch(seed):
    items=[]
    for react in (False,True):
        proxy=SimpleNamespace(**vars(r))
        proxy.world=lambda *a:plant(*a,react)
        fn=FunctionType(run.__code__,dict(run.__globals__,r=proxy),argdefs=(None,))
        x,tape=fn(seed,'passive')
        for y in [x,fn(seed,'post')[0],fn(seed,'fixed')[0],fn(seed,'geo')[0],fn(seed,'post',tape)[0]]:
            if not react: assert y['target']==x['target']
            items.append(dict(react=int(react),**{k:y[k] for k in ('seed','arm','actions','merged','brake','overlap','ego_hit','status')}))
    return items

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        archive(Path(sys.argv[1]),[x for rows in pool.map(batch,range(720000,721024),chunksize=4) for x in rows])
