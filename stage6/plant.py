"""Local Frenet traffic simulator. IDs and centre reference inherited from 5.2."""
import sys
from pathlib import Path
from math import sqrt, comb
from itertools import combinations
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
S52 = HERE.parent / 'stage5' / 'rev52'
sys.path.insert(0, str(S52))
from bridge import Car, lanes, restore, measured, W, clock
from motion import STOP, BRAKE, cubic, move, on
from geometry import END, margin

H, PERIOD, HORIZON, BUDGET = .1, 2, 100, 200.
JMAX, AMAX, VMAX = 4., 2., 35.
LAT_V, LAT_A = 3., 4.


def clamp(x, lo, hi):
    return max(lo, min(x, hi))


def integrate(c, request, h=H):
    """Constant jerk clipped for the whole step. Brake until first zero then hold."""
    j = clamp(request, max(-JMAX, (-BRAKE-c.a)/h), min(JMAX, (AMAX-c.a)/h))
    if c.v == 0 and c.a == 0 and j < 0:
        j = 0.
    a, v = c.a, c.v
    t = h
    low = -a/j if j>0 and 0 < -a/j < h else h
    stopped = v+a*low+.5*j*low**2 <= 0 and (v>0 or a<0 or j<0)
    if stopped:
        t = 2*v/(-a+sqrt(max(0., a*a-2*j*v))) if v else 0.
    x = c.x+v*t+.5*a*t*t+j*t**3/6
    return c._replace(x=x, v=0. if stopped else v+a*t+.5*j*t*t,
                      a=0. if stopped else a+j*t), j, t, stopped


def braking_room(c):
    # Exact continuous ramp to -BRAKE, then hold. Acceleration bound reached
    # inside a step can lengthen this ideal distance, so also roll out the plant.
    t = max(0., (c.a+BRAKE)/JMAX)
    t = min(t, (c.a+sqrt(c.a*c.a+2*JMAX*c.v))/JMAX)
    v = c.v+c.a*t-JMAX*t*t/2
    return STOP-c.length/2-c.x-c.v*t-c.a*t*t/2+JMAX*t**3/6-v*v/(2*BRAKE)


class Arc(NamedTuple):
    start: int
    total: int
    goal: float
    values: tuple
    vmax: float
    amax: float
    ymin: float
    ymax: float

    def at(self, n):
        return self.values[min(self.total, max(0, n-self.start))]

    def ends(self):
        return self.start+self.total

    def valid(self, width):
        return (self.vmax <= LAT_V and self.amax <= LAT_A and
                self.ymin-width/2 >= -1.5*W and self.ymax+width/2 <= .5*W)


def quintic(n, initial=(-W,0.,0.), goal=0., steps=30):
    """Quintic in Bernstein form, with interval hulls for d, d' and d''."""
    y,v,a = initial
    T = steps*H
    b = [y,y+v*T/5,y+2*v*T/5+a*T*T/20,goal,goal,goal]
    def derivative(p):
        return [(r-l)*(len(p)-1)/T for l,r in zip(p,p[1:])]
    def value(p,u):
        m = len(p)-1
        return sum(z*comb(m,k)*u**k*(1-u)**(m-k) for k,z in enumerate(p))
    vel = derivative(b)
    acc = derivative(vel)
    jerk = derivative(acc)
    data = tuple(tuple(value(p,i/steps) for p in (b,vel,acc)) for i in range(steps+1))
    # Distance to nearest sample <= H/2. Use derivative hulls to bound variation.
    ma = max(abs(x[2]) for x in data)+max(map(abs,jerk))*H/2
    mv = max(abs(x[1]) for x in data)+ma*H/2
    return Arc(n,steps,goal,data,mv,ma,min(x[0] for x in data)-ma*H*H/8,
               max(x[0] for x in data)+ma*H*H/8)


def adjacent(f, actor):
    x = f[actor].x
    order = sorted((c.x,i) for i,c in f.items() if i!=actor and on(c))
    return (next((i for s,i in order if s>=x),None),
            next((i for s,i in reversed(order) if s<x),None))


def traffic(f, n, shifts, controlled, js, active, arc):
    """Synchronous update. Only the ramp controller can set ramp jerk."""
    g, applied = {}, {}
    for i,c in f.items():
        if i in controlled:
            d,j,t,stop = integrate(c,js[i])
            applied[i] = (j,t,stop)
            g[i] = d._replace(y=arc.at(n+1)[0]) if i==active and arc else d
            continue
        front = None
        for k in f.values():
            if k.x>c.x and (front is None or k.x<front.x) and (
                (on(c) and on(k)) or (on(c,W) and on(k,W)) or (on(c,-W) and on(k,-W))):
                front = k
        a = 0.
        if front and c.v>front.v:
            dv = c.v-front.v
            gap = front.x-c.x-(c.length+front.length)/2
            if gap <= 2+.36*c.v+1.2*dv+dv*dv/4+dv*H:
                a = -min(2.,dv/H)
        y = c.y
        if i in shifts:
            start,direction = shifts[i]
            z = cubic((n+1-start)*H)
            y = z if direction>0 else W-z
        g[i] = move(c,a,y)
    return g,applied


def audit(f, g, ramp, unfinished):
    """Sample events plus conservative step bounds for axis-aligned rectangles."""
    hits = []
    low = 1e6
    for i in ramp:
        c = g[i]
        if i in unfinished and c.x+c.length/2 > STOP+1e-8:
            hits.append(('road',i))
        if not (0<=c.v<=VMAX and -BRAKE-1e-8<=c.a<=AMAX+1e-8):
            hits.append(('limits',i))
    for a,b in combinations(g.values(),2):
        p,q = f[a.id], f[b.id]
        dy0,dy1 = p.y-q.y,a.y-b.y
        w = (a.width+b.width)*.5
        # Relative acceleration at most 8 m/s². Linear interpolation error <= M h²/8.
        if min(dy0,dy1)>w+.010001 or max(dy0,dy1)<-w-.010001:
            continue
        length = (a.length+b.length)*.5
        if abs(dy1)<=w:
            d = abs(a.x-b.x)-length
            if d<0:
                hits.append(('collision',a.id,b.id))
            if d<2:
                hits.append(('gap2',a.id,b.id))
            if margin(a,b)<-1e-8:
                hits.append(('dynamic',a.id,b.id))
        x0,x1 = p.x-q.x,a.x-b.x
        bound = (min(abs(x0),abs(x1)) if x0*x1>0 else 0.)-length-.01
        low = min(low,bound)
        if bound<2:
            hits.append(('swept2',a.id,b.id))
    return hits,low
