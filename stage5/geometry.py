"""Local simulation coordinates: x increases downstream, y=0 outer mainline."""
from typing import NamedTuple
from math import ceil

W, END, DT, LATERAL = 3.75, 270., .2, 15
ACTIONS = {"hold": 0., "gentle": 1., "defer": -1.5, "wait": -3.}
BRAKE = 3.5


class Car(NamedTuple):
    id: int
    x: float
    v: float
    y: float = 0.
    length: float = 5.
    width: float = 2.
    a: float = 0.
    # Signed elapsed lateral ticks + 1. Positive exits O, negative enters O.
    progress: int = 0


def smooth(t):
    q = min(1., t / LATERAL)
    return 3*q*q - 2*q**3


def on(c, center=0.):
    return abs(c.y-center) <= (W+c.width)/2


def lanes(c):
    return [k for k,y in enumerate((-W, 0., W)) if on(c,y)]


def step(c, a=0.):
    t = min(DT, c.v / -a) if a < 0 else DT
    x, v = c.x+c.v*t+.5*a*t*t, max(0., c.v+a*t)
    h = c.progress
    y = c.y
    if h:
        y = W*(smooth(abs(h)) if h>0 else 1-smooth(abs(h)))
        h = 0 if abs(h)>=LATERAL else h+(1 if h>0 else -1)
    return Car(c.id,x,v,y,c.length,c.width,a,h)


def advance(fleet, n, accel=0., response=None):
    """Use the 4.2 tangent samples exactly, rescale lateral displacement for 3.75 m."""
    frames=[fleet]
    origin=fleet[0]
    for j in range(n):
        z={k:step(c,accel if k==1 else 0.) for k,c in frames[-1].items()}
        if response and j<5:
            _,dx,dy,v,_=response[j]
            z[0]=origin._replace(x=origin.x+dx, v=v, a=v-origin.v if j==4 else (v-frames[-1][0].v)*5,
                                 y=W*dy/3.7,progress=j+2 if dy else 0)
        frames.append(z)
    return frames


def adjacency(fleet):
    ego=fleet[1]
    order=sorted((c.x,c.id) for i,c in fleet.items() if i!=1 and on(c))
    front=next((i for x,i in order if x>=ego.x),None)
    rear=next((i for x,i in reversed(order) if x<ego.x),None)
    return (front,rear)


def margin(ego,c):
    front,rear=(ego,c) if ego.x>=c.x else (c,ego)
    return front.x-rear.x-(front.length+rear.length)/2-2-.36*rear.v-max(0.,rear.v-front.v)*1.2


def stopped(ego):
    return ego.x+ego.length/2+ego.v**2/(2*BRAKE)<=END-2.5+1e-8


def exit_path(fleet):
    """Stop from this exact point. Check all other ramp users coasting to stop time."""
    e=fleet[1]
    if not stopped(e):
        return None
    path=[]
    other=[c for i,c in fleet.items() if i!=1 and on(c,-W)]
    for j in range(ceil(e.v/(DT*BRAKE))+1):
        if any(margin(e,c)<0 for c in other):
            return None
        path.append([j,round(e.x,5),round(e.v,5)])
        e=step(e,-BRAKE)
        other=[step(c) for c in other]
    return path


def gate(frames):
    for f in frames:
        e=f[1]
        if not stopped(e):
            return 'stop_distance'
        if any(margin(e,c)<0 for i,c in f.items() if i!=1 and on(c,-W)):
            return 'ramp_conflict'
    return 'ok' if exit_path(frames[-1]) else 'abort_conflict'


def assess(frames,j):
    """Conservative target-lane reservation begins at launch, ends after full crossing."""
    start=frames[j]
    pair=adjacency(start)
    if None in pair:
        return 'unbounded',pair,None
    if start[1].v<5 or not stopped(start[1]):
        return 'no_exit',pair,None
    least=1e6
    for d in range(LATERAL+1):
        row=frames[j+d]
        ego=row[1]
        if ego.x+ego.length/2>END-2.5:
            return 'nose',pair,None
        if adjacency(row)!=pair:
            return 'order_or_occupancy',pair,None
        for i,c in row.items():
            if i==1:
                continue
            if on(c) or (on(c,-W) and smooth(d)*W<=(W+ego.width)/2):
                least=min(least,margin(ego,c))
                if least<0:
                    return 'clearance',pair,None
    return 'ok',pair,least


def scan(fleet, tick, *, span=8, budget=None):
    """tick is absolute in units of 0.2 s. No isolated one-tick windows."""
    if not fleet or 1 not in fleet or 0 not in fleet:
        return dict(status='unchecked',windows=[],audit=[])
    frames=advance(fleet,span+LATERAL)
    audit,windows=[],[]
    for j in range(span+1):
        if budget is not None and j>=budget:
            return dict(status='timeout',windows=[],audit=audit)
        why,pair,m=assess(frames,j)
        if why=='ok' and gate(frames[:j+1])!='ok':
            why='approach_or_exit'
        t=tick+j
        audit.append([t,*pair,why])
        if why!='ok':
            continue
        if not windows or windows[-1]['pair']!=pair or windows[-1]['last']+1!=t:
            windows.append(dict(pair=pair,first=t,last=t,options=[]))
        w=windows[-1]
        w['last']=t
        w['options'].append((t,m))
    windows=[w for w in windows if w['first']<w['last']]
    return dict(status='feasible' if windows else 'infeasible',windows=windows,audit=audit)


def recheck(w,fleet,tick):
    if tick>w['last']:
        return 'expired'
    if tick<w['first']:
        return 'early'
    if tuple(w['pair'])!=adjacency(fleet):
        return 'pair_changed'
    if not exit_path(fleet):
        return 'no_exit'
    return assess(advance(fleet,LATERAL),0)[0]


def union(rows):
    """Rows for one absolute clock. Preserve causes and variants without double counting."""
    out=[]
    for w in sorted(rows,key=lambda z:(z['event'],z['pair'],z['first'])):
        if out and all(out[-1][k]==w[k] for k in ('event','pair')) and out[-1]['last']>=w['first']:
            r=out[-1]
            r['last']=max(r['last'],w['last'])
            for k in ('labels','variants'):
                r[k]=sorted(set(r[k]+w[k]))
        else:
            out.append({k:w[k] for k in ('event','pair','first','last','labels','variants')})
    return out


def handoff(fleet,tick,w,launch):
    if not w['first']<=launch<=w['last']:
        raise ValueError('outside window')
    frames=advance(fleet,launch-tick)
    z=frames[-1]
    if recheck(w,z,launch)!='ok' or gate(frames)!='ok':
        raise ValueError('stale opportunity')
    e=z[1]
    return dict(snapshot_s=tick/5,front_id=w['pair'][0],rear_id=w['pair'][1],ramp_id=1,
                actual_lanes={str(i):lanes(c) for i,c in fleet.items()},
                start_window_s=[w['first']/5,w['last']/5],launch_s=launch/5,
                alignment_position_m=e.x,alignment_speed_mps=e.v,lateral_duration_s=LATERAL/5,
                approach=[[tick/5+i/5,f[1].x,f[1].v] for i,f in enumerate(frames)],
                abort_from_launch=exit_path(z),backup_action='brake_in_lane',
                rear_holds_speed_checked=True,allow_execution=False)
