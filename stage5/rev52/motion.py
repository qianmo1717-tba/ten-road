"""5.2 offline plant. A 5.1 proposal is a reference, never an execution receipt."""
from itertools import combinations
from math import hypot, ceil
from bridge import W, lanes
from geometry import BRAKE, END, adjacency, margin, on

H = .1
STOP = END-2.5
FOLLOW = 2.


def curve(t, start=(-W,0.,0.), goal=0., duration=3.):
    y,v,a = start
    q = min(1.,max(0.,t/duration))
    if q==1:
        return goal,0.,0.
    b,c = v*duration,a*duration**2/2
    d = goal-y
    p,r,s = 10*d-6*b-3*c, -15*d+8*b+3*c, 6*d-3*b-c
    return (y+q*(b+q*(c+q*(p+q*(r+q*s)))),
            (b+q*(2*c+q*(3*p+q*(4*r+q*5*s))))/duration,
            (2*c+q*(6*p+q*(12*r+q*20*s)))/duration**2)


def move(c,a,y):
    h = min(H,c.v/(-a)) if a<0 else H
    v = max(0.,c.v+a*h)
    return c._replace(x=c.x+c.v*h+.5*a*h*h,v=v,a=a if v else 0.,y=y,progress=0)


def cubic(t):
    q = max(0.,min(1.,t/3))
    return W*q*q*(3-2*q)


def initial_frames(r):
    # Split the two observed seconds with the same segment acceleration and lateral law.
    f = r['initial']
    frames = [f]
    lat = None
    for j,a,ex,ev,ey,_,bx,bv,by in r['path'][:10]:
        acc = (bv-f[0].v)/.2
        if by and lat is None:
            lat = (j-1)*2
        for n in (2*j-1,2*j):
            f = {i:move(c,acc if i==0 else a if i==1 else 0.,
                         cubic((n-lat)*H) if i==0 and lat is not None else c.y)
                 for i,c in f.items()}
            frames.append(f)
        assert max(abs(f[0].x-bx),abs(f[0].v-bv),abs(f[0].y-by),abs(f[1].x-ex),abs(f[1].v-ev))<1e-7
    assert len(frames)==21
    frames[-1] = r['decision_state']
    return frames


def react(c, fleet):
    # Use only the current positions and speeds. Respond to the nearest vehicle
    # sharing a lane, including the ramp car during and after its crossing.
    front = min((d for d in fleet.values() if d.x>c.x and
                 any(on(c,y) and on(d,y) for y in (-W,0.,W))),key=lambda d:d.x,default=None)
    if front is None:
        return 0.
    gap = front.x-c.x-(front.length+c.length)/2
    dv = c.v-front.v
    if dv>0 and gap<=2+.36*c.v+1.2*dv+dv*dv/(2*FOLLOW)+dv*H:
        return -min(FOLLOW,dv/H)
    return 0.


def project(f, start, end, profile, following=True):
    # Deterministic continuation of lateral motion already visible at start.
    shifts = {i:c.progress for i,c in f.items() if c.progress and i!=1}
    out = [f]
    for n in range(start+1,end+1):
        g = {}
        for i,c in f.items():
            if i==1:
                a,y = profile(n)
                if a is None:
                    a = react(c,f) if following else 0.
            else:
                a,y = react(c,f) if following else 0.,c.y
                if i in shifts:
                    h = shifts[i]
                    z = cubic((abs(h)-1)*.2+(n-start)*H)
                    y = z if h>0 else W-z
            g[i] = move(c,a,y)
        out.append(g)
        f = g
    return out


def reference(r,following=True):
    prefix = initial_frames(r)
    sel = r['selected']
    launch = round(sel['launch_s']*10) if sel else None
    def profile(n):
        a = r['path'][(n-1)//2][1] if n<=2*len(r['path']) else 0.
        if launch is not None and n>launch+30:
            return None,0.
        return a,curve((n-launch)*H)[0] if launch is not None else -W
    horizon = max(100,len(r['path'])*2)
    return prefix[:20]+project(prefix[-1],20,horizon,profile,following),launch


def inspect(frames, start=0, launch=None, pair=None):
    # Axis-aligned instantaneous body test, plus a separate swept-box warning.
    # A box is a broad-phase screen only, not a collision certificate.
    counts = {}
    first = {}
    active = set()
    minimum = None
    comparisons = 0
    def note(code, ids):
        tag = code,ids
        touched.add(tag)
        row = counts.setdefault(code,dict(samples=0,events=0,coarse=0))
        row['samples']+=1
        row['coarse']+=int(n%2==0)
        row['events']+=int(tag not in active)
        first.setdefault(code,dict(step=n,ids=ids))
    for j,f in enumerate(frames):
        n = j+start
        touched = set()
        e = f[1]
        boxes = {}
        for i,c in f.items():
            p = frames[max(0,j-1)][i]
            dx,dy = abs(c.x-p.x),abs(c.y-p.y)
            norm = hypot(dx,dy)
            sin,cos = (dy/norm,dx/norm) if norm else (0.,1.)
            hx = max(c.length,cos*c.length+sin*c.width)/2
            hy = max(c.width,cos*c.width+sin*c.length)/2
            boxes[i] = (min(c.x,p.x)-hx,max(c.x,p.x)+hx,min(c.y,p.y)-hy,max(c.y,p.y)+hy)
        for a,b in combinations(f.values(),2):
            comparisons+=1
            ids = tuple(sorted((a.id,b.id)))
            x = abs(a.x-b.x)-(a.length+b.length)/2
            y = abs(a.y-b.y)-(a.width+b.width)/2
            if y<0:
                minimum = x if minimum is None else min(x,minimum)
                if x<0:
                    note('overlap',ids)
                if x<2:
                    note('gap_under_2m',ids)
                if margin(a,b)<0:
                    note('dynamic_gap',ids)
            l,h,u,v = boxes[a.id]
            L,R,U,V = boxes[b.id]
            if j and l<R and L<h and u<V and U<v:
                note('sweep_warning',ids)
        if (launch is None or n<=launch+30) and e.x+e.length/2>STOP+1e-7:
            note('road_end',(1,))
        if launch is not None and launch<=n<=launch+30:
            if adjacency(f)!=pair:
                note('changed_pair',(1,))
            for i,c in f.items():
                if i!=1 and (on(c) or (on(e,-W) and on(c,-W))) and margin(e,c)<0:
                    note('reservation',(1,i))
        active = touched
    return dict(steps=len(frames)-1,comparisons=comparisons,minimum_gap_m=minimum,
                violations=counts,first=first,continuous_envelope='unverified')


def retreat(frames,launch,k,detail=False):
    # Branch from the actual sampled state, independent of the subsequent ego plan.
    n = launch+2*k
    f = frames[n]
    e = f[1]
    lateral = curve(k*.2)
    assert abs(e.y-lateral[0])<1e-7
    # Preserve all ongoing background shifts via their observed lateral positions.
    f = dict(f)
    for i,c in f.items():
        if i!=1 and 0<c.y<W:
            elapsed = min(range(31),key=lambda j:abs(cubic(j*H)-c.y))
            if i==6:
                elapsed = 30-elapsed
            assert elapsed%2==0
            f[i] = c._replace(progress=(1 if i!=6 else -1)*(1+elapsed//2))
    duration = 3.
    def profile(j):
        return -BRAKE,curve((j-n)*H,lateral,-W,duration)[0]
    end = n+max(30,ceil(e.v/(H*BRAKE)))
    path = project(f,n,end,profile)
    check = inspect(path,n)
    failure = dict(check['first'])
    for j,g in enumerate(path):
        ego = g[1]
        if ego.y < -1.5*W+ego.width/2 or ego.y>W/2-ego.width/2:
            failure.setdefault('lateral_bounds',dict(step=n+j,ids=(1,)))
        if ego.v<1e-8 and abs(ego.y+W)>1e-7:
            failure.setdefault('stopped_before_return',dict(step=n+j,ids=(1,)))
        for i,c in g.items():
            if i!=1 and any(on(c,y) and on(ego,y) for y in (-W,0.)) and margin(c,ego)<0:
                failure.setdefault('exit_clearance',dict(step=n+j,ids=(1,i)))
    if path[-1][1].v>1e-7 or abs(path[-1][1].y+W)>1e-7:
        failure['incomplete'] = dict(step=end,ids=(1,))
    row = dict(k=k, step=n, remaining_m=STOP-e.x-e.length/2, brake_mps2=BRAKE,
               status='infeasible' if failure else 'sampled_only',failure=failure,
               return_boundary=lateral, end_step=end,allow_execution=False)
    if detail:
        row['path'] = [[n+j,g[1].x,g[1].v,g[1].y] for j,g in enumerate(path)]
    return row
