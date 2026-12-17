"""Stated-choice prototype. SI units. Not an execution or collision-avoidance controller."""
from dataclasses import dataclass, asdict
from math import cos, sin, radians, exp, isfinite
import itertools

ACTIONS='KYLA'
T=3.
ACC={'K':0.,'Y':-1.,'L':0.,'A':.8}

@dataclass(frozen=True)
class State:
    vehicle:str='CH'
    speed:float=20.
    front:float=26.
    back:float=40.
    lead_a:float=0.
    adjacent:bool=False
    left_front:float=38.
    left_back:float=38.
    cut:bool=False
    lateral_ok:bool=True
    remaining:float=125.
    cost:float=2.
    benefit:float=6.

@dataclass(frozen=True)
class Approach:
    code:str='U0'
    wait:float=8.
    available:float=4.5
    delta_speed:float=0.

def reasons(s,u,b):
    """Exact minimum of constant-acceleration gap margins over [0,T]."""
    def minimum(c,v,a):
        times=[0.,T]
        if a and 0 < -v/a < T:times.append(-v/a)
        return min(c+v*t+.5*a*t*t for t in times)
    f=[]
    a=ACC[b]
    if s.vehicle not in ('CH','TH'):raise ValueError('HDV only')
    vmax,accel,decel={'CH':(33.33,5.,4.5),'TH':(25.,1.3,3.)}[s.vehicle]
    if a>accel or -a>decel or min(s.speed,s.speed+a*T)<0 or max(s.speed,s.speed+a*T)>vmax:f.append('capability')
    if minimum(s.front-2.5-.9*s.speed,-.9*a,s.lead_a-a)<-1e-8:f.append('front')
    if minimum(s.back-2.5-.9*s.speed,0.,a)<-1e-8:f.append('rear')
    if b=='L':
        if not s.adjacent:f.append('closed')
        if s.cut:f.append('cut_conflict')
        if min(s.left_front,s.left_back)<2.5+.9*s.speed:f.append('adjacent_gap')
        if not s.lateral_ok or s.speed<5 or s.remaining<T*s.speed:f.append('lateral')
    if b in 'YL' and (u.available<T or s.remaining<T*(s.speed+u.delta_speed)):f.append('too_late')
    return f

def evaluate(s,u=Approach(),theta=0.,lam=3.,style=0.,scale=10.):
    vals=[x for x in [*asdict(s).values(),*asdict(u).values(),theta,lam,style,scale] if isinstance(x,(int,float))]
    if not all(map(isfinite,vals)) or not(-30<=theta<=75 and 0<lam<=20 and scale>0 and style>=0
       and min(s.cost,s.benefit,u.available,u.wait,s.remaining,s.speed,s.speed+u.delta_speed)>=0):
        raise ValueError('invalid state or parameter')
    why={b:reasons(s,u,b) for b in ACTIONS}
    active=[b for b in ACTIONS if not why[b]]
    # Delay relative to following. Speeding up saves one second in this stated scenario.
    own={'K':0.,'Y':s.cost,'L':1.5,'A':-1.}
    other={'K':u.wait,'Y':max(0.,u.wait-s.benefit),'L':1.,'A':u.wait+2.}
    effort={'K':0.,'Y':1.,'L':1.5,'A':.8}
    ci={b:(own[b]+style*effort[b])/scale for b in ACTIONS}
    ce={b:other[b]/scale for b in ACTIONS}
    j={b:cos(radians(theta))*ci[b]+sin(radians(theta))*ce[b] for b in active}
    p=dict.fromkeys(ACTIONS,0.)
    if active:
        low=min(j.values())
        w={b:exp(-lam*(j[b]-low)) for b in active}
        for b in active:p[b]=w[b]/sum(w.values())
    valid=len(active)>1 and len({(ci[b],ce[b]) for b in active})>1
    return dict(action_id=u.code,modes=''.join(active),prob=p,why=why,cut=s.cut,
                state='failure' if not active else 'forced' if len(active)==1 else 'choice',
                informative=valid,opportunity=any(b in active for b in 'YL') and any(b in active for b in 'KA'),
                own=own,other=other,Ci=ci,Ce=ce,J=j)

def label(result,choice):
    if choice not in result['modes']:return 'invalid'
    if not result['informative']:return 'forced_or_no_contrast'
    if not result['opportunity']:return 'no_YL' if not any(b in result['modes'] for b in 'YL') else 'only_YL'
    return 'opportunity_not_taken' if choice in 'KA' else 'yield_mode_motive_unknown'

def population(s,u=Approach()):
    return {b:sum(evaluate(s,u,theta=t)['prob'][b] for t in (0,30,60))/3 for b in ACTIONS}

def design():
    # Seven independent binary attributes, partitioned into 16 orthogonal eight-card blocks.
    for i,(cost,benefit) in enumerate(itertools.product([2,4],[3,6])):
        yield 'C'+str(i+1),-1,State(cost=cost,benefit=benefit)
    yield 'F1',-1,State(back=22.)
    yield 'F2',-1,State(front=24.,lead_a=-1.)
    for block in range(16):
        for i in range(8):
            c,b,l=[i>>j&1 for j in range(3)]
            a,h,f,x=[v^(block>>j&1) for j,v in enumerate((c^b,c^l,b^l,c^b^l))]
            yield f'B{block:02d}-{i+1}',block,State(vehicle='TH' if h else 'CH',cost=2+2*c,benefit=3+3*b,
                       front=46. if a else 26.,lead_a=-float(f),adjacent=bool(l),cut=bool(x))
