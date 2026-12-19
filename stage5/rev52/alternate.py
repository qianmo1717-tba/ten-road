"""Exploratory second withdrawal, after seeing the primary check. No new holdout claim."""
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from check52 import OUT, HERE, NEW, simulate, reference, save
from motion import W, curve, BRAKE, STOP, project, inspect, margin, on, H, cubic, ceil


def coast_then_stop(frames, n, k, detail=False):
    # Stay at speed during return; check remaining stopping distance before committing.
    f = dict(frames[n])
    e = f[1]
    for i,c in f.items():
        if i!=1 and 0<c.y<W:
            phase = min(range(16),key=lambda j:abs(cubic(j*.2)-c.y))
            f[i] = c._replace(progress=phase+1 if i!=6 else -(16-phase))
    lateral = curve(k*.2)
    def profile(j):
        return (0. if j<=n+30 else -BRAKE),curve((j-n)*H,lateral,-W)[0]
    end = n+30+ceil(e.v/(H*BRAKE))
    path = project(f,n,end,profile)
    failure = dict(inspect(path,n)['first'])
    for j,g in enumerate(path):
        ego = g[1]
        if ego.y < -1.5*W+ego.width/2 or ego.y>W/2-ego.width/2:
            failure.setdefault('lateral_bounds',dict(step=n+j,ids=(1,)))
        if ego.x+ego.length/2+ego.v**2/(2*BRAKE)>STOP+1e-7:
            failure.setdefault('stop_distance',dict(step=n+j,ids=(1,)))
        for i,c in g.items():
            if i!=1 and any(on(c,y) and on(ego,y) for y in (-W,0.)) and margin(c,ego)<0:
                failure.setdefault('exit_clearance',dict(step=n+j,ids=(1,i)))
    assert path[-1][1].v<1e-7 and path[-1][1].y==-W
    alt = dict(k=k,step=n,remaining_m=STOP-e.x-e.length/2,brake_mps2=BRAKE,
               coast_s=3.,status='infeasible' if failure else 'sampled_only',
               failure=failure,return_boundary=lateral,end_step=end,allow_execution=False)
    if detail:
        alt['path'] = [[n+j,g[1].x,g[1].v,g[1].y] for j,g in enumerate(path)]
    return alt


def examine(args):
    seed,failed = args
    frames,l = reference(simulate(seed,'M2'))
    differences = [coast_then_stop(frames,l+2*k,k) for k in failed]
    return dict(seed=seed,original=failed,remaining=[a['k'] for a in differences if a['failure']],
                causes=Counter(c for a in differences for c in a['failure']))


if __name__=='__main__':
    tasks = []
    with (OUT/'checks.jsonl').open('rb') as fp:
        for line in fp:
            z = json.loads(line)
            r = z['row']
            if r['arm']=='M2' and r['split']=='fresh' and z['review']['failed']:
                tasks.append((r['seed'],z['review']['failed']))
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(examine,tasks))
    summary = dict(retested=len(rows),remaining=sum(bool(r['remaining']) for r in rows),
                   before_end=sum(any(k<15 for k in r['remaining']) for r in rows),
                   original_steps=sum(len(r['original']) for r in rows),
                   remaining_steps=sum(len(r['remaining']) for r in rows))
    save(HERE/'alternate.json',dict(counts=summary,events=rows))
    print(summary)
