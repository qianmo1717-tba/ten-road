"""Follow-up after inspecting the primary results. Separate plant-law access from latent access."""
from mechanism import *
from types import FunctionType,SimpleNamespace

def population(s,u,m,unused):
    # Uniform latent. Within each interval the conditional mode weights are affine.
    # Saturation of A and L depends on which preceding modes were feasible.
    start=.12+.09*(u['speed']-s['v'])
    boundaries=[.05,.8,1.,1.-.14,1.-.09,1.-.14-.09]
    knots=sorted({0.,1.,*[min(1.,max(0.,(v-start)/.37)) for v in boundaries]})
    q=sum((b-a)*orig.oracle(s,u,m,(a+b)/2) for a,b in zip(knots,knots[1:]))
    assert not m['paths'] or abs(q.sum()-1)<1e-10
    return q

def evaluate(seed):
    # Same four actions and same simulator. Only the scoring probabilities differ.
    plan=FunctionType(orig.plan.__code__,dict(orig.plan.__globals__,oracle=population))
    replay=FunctionType(run.__code__,dict(run.__globals__,orig=SimpleNamespace(plan=plan)),argdefs=(None,))
    row,_=replay(seed,'truth')
    row['arm']='law'
    return row

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        archive(Path(sys.argv[1]),list(pool.map(evaluate,range(720000,721024),chunksize=8)))
