"""Deliberate failures, kept out of the fresh set."""
from bridge import HERE, Car, measured, W
from motion import inspect, reference, cubic, move, project, curve, BRAKE
from geometry import adjacency, scan
from handoff import timeout, save, simulate


def cutin():
    r = simulate(3,'M2')
    f,t = reference(r)
    pair = adjacency(f[t])
    reveal = t+4
    e = f[reveal][1]
    for n,g in enumerate(f):
        g[8] = Car(8,e.x+1.+(n-reveal)*e.v/10,e.v,W-cubic(max(0,n-reveal)/10),
                   progress=-1 if n==reveal else 0)
    state = curve(.4)
    alternatives = {}
    for delay in (0,30):
        def policy(j):
            return (0. if j<=reveal+delay else -BRAKE),curve((j-reveal)/10,state,-W)[0]
        withdrawal = project(f[reveal],reveal,reveal+100,policy)
        alternatives[str(delay)] = inspect(withdrawal,reveal)

    result = inspect(f,0,t,pair)
    first = min(info['step'] for info in result['first'].values())
    return dict(code='competing_entry',synthetic=True,check=result,
                previous=measured(f[first-1],800003,first-1),state=measured(f[first],800003,first),
                withdrawal_checks=alternatives,reveal_step=reveal,backup='unverified_do_not_execute',allow_execution=False)


def reversal():
    # Rebuilt ordering test. The ramp vehicle stays in its own lane.
    f = {0:Car(0,0.,22.),1:Car(1,4.1,18.,-W),2:Car(2,60.,22.),3:Car(3,-60.,18.)}
    rows = []
    for n in range(21):
        rows.append([n,f[0].x,f[1].x,*adjacency(f)])
        f = {i:move(c,0.,c.y) for i,c in f.items()}
    return dict(source='R0009_like_reconstruction',rows=rows,allow_execution=False)


def regress():
    f = {0:Car(0,220.,20.),1:Car(1,252.,20.,-W),2:Car(2,290.,20.)}
    return dict(cut=cutin(),reversal=reversal(),insufficient_road=scan(f,10),
                timeout_no_exit=timeout(f,20),budget=scan(f,10,budget=0))


if __name__=='__main__':
    save(HERE/'regress.json',regress())
