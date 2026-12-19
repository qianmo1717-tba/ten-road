"""Finite-set receding horizon controller. Never actuates outside the local simulator."""
from dataclasses import dataclass
from time import perf_counter
from plant import (H, PERIOD, HORIZON, BUDGET, W, BRAKE, STOP, JMAX, on, audit, traffic,
                   clamp, braking_room, adjacent, quintic, margin)

WEIGHTS = dict(alignment=1., delay=.35, comfort=.08, mainline=.4, takeover=.5)


@dataclass
class Plan:
    name: str
    arc: object = None
    pair: tuple = ()
    speed: float = 0.
    brake_after: int = -1
    prefix: object = None


@dataclass
class State:
    f: dict
    n: int
    shifts: dict
    ramp: tuple
    queue: list
    cruise: dict
    pre: bool = False
    arc: object = None
    pair: tuple = ()
    duration: int = 30
    earliest: int = 0
    reference: object = None
    old: object = None

    @property
    def head(self):
        return self.queue[0] if self.queue else None


def command(c, target, fleet, upper=2.):
    desired = clamp((target-c.v)*.85, -BRAKE, upper)
    for d in fleet.values():
        if d.x>c.x and ((on(c) and on(d)) or (on(c,-W) and on(d,-W))):
            gap = d.x-c.x-(c.length+d.length)/2
            if gap < 4+1.1*c.v+max(0.,c.v-d.v)*2:
                desired = min(desired, .38*(gap-4-.9*c.v)+.95*(d.v-c.v))
    return clamp((desired-c.a)/.4,-JMAX,JMAX)


def controls(s, f, plan, k):
    if plan.prefix is not None and k//2<len(plan.prefix):
        return plan.prefix[k//2]
    out = {}
    for i in s.ramp:
        c = f[i]
        upper = 2.
        target = s.cruise[i]
        if i==s.head:
            if 0<=plan.brake_after<=k:
                out[i] = -JMAX
                continue
            target = plan.speed
        elif i in s.queue:
            if plan.brake_after>=0 and k>=plan.brake_after:
                out[i] = -JMAX
                continue
            target += 2. if s.pre else 0.
            upper = 1.
        out[i] = command(c,target,f,upper)
    return out


def rollout(s, p):
    """100 steps or first violated constraint. Store every intended 0.2 s command."""
    arc, actor, f = p.arc, s.head, s.f
    if arc and not arc.valid(f[actor].width):
        return dict(reject='lateral_limits',at=s.n)
    if p.pair and (None in p.pair or adjacent(f,actor)!=p.pair):
        return dict(reject='order',at=s.n)
    terms = dict.fromkeys(WEIGHTS,0.)
    end_room = None
    sequence = []
    least = 1e6
    for k in range(HORIZON):
        if k%PERIOD==0:
            js = controls(s,f,p,k)
            sequence.append(js)
            terms['comfort'] += sum(j*j for j in js.values())*PERIOD*H
        n = s.n+k
        g,_ = traffic(f,n,s.shifts,s.ramp,js,actor,arc)
        crossing = arc and arc.goal==0. and n<arc.ends()
        pending = s.queue[1:] if arc and arc.goal==0. and not crossing else s.queue
        hits,low = audit(f,g,s.ramp,pending)
        if hits:
            return dict(reject=hits[0][0],at=n+1,ids=hits[0][1:])
        least = min(least,low)
        if crossing:
            if adjacent(g,actor)!=p.pair:
                return dict(reject='order',at=n+1)
            e = g[actor]
            if any(margin(e,d)<0 for i,d in g.items() if i!=actor and on(d)):
                return dict(reject='reservation',at=n+1)
            front,rear = (g[i] for i in p.pair)
            mid = (front.x-front.length/2+rear.x+rear.length/2)/2
            terms['alignment'] += H*((e.x-mid)/10)**2
            if n+1==arc.ends():
                end_room = STOP-e.x-e.length/2
        for i,c in g.items():
            if i not in s.ramp:
                terms['mainline'] += H*c.a**2
            else:
                terms['delay'] += H*max(0.,s.cruise[i]-c.v)
                terms['comfort'] += H*c.a**2
        if len(s.queue)>1 and (not arc or n<arc.ends()):
            b = g[s.queue[1]]
            terms['takeover'] += H*(max(0.,s.cruise[b.id]+2-b.v)**2+
                                    max(0.,10-margin(g[actor],b))**2)
        f = g
    if p.brake_after>=0 and any(f[i].v>1e-7 for i in s.queue):
        return dict(reject='not_stopped',at=s.n+HORIZON)
    return dict(cost=sum(terms[k]*w for k,w in WEIGHTS.items()),terms=terms,
                lower=least,sequence=sequence,end_room=end_room)


def solve(s, fault=None):
    start = perf_counter()
    def elapsed():
        return (perf_counter()-start)*1000
    head = s.head
    e = s.f.get(head)
    trials = []
    def test(p):
        out = rollout(s,p)
        trials.append(dict(name=p.name,**{k:v for k,v in out.items() if k!='sequence'}))
        return (out['cost'],p,out['sequence']) if 'cost' in out else None

    def best(plans):
        return min(filter(None,(test(p) for p in plans)),key=lambda x:x[0],default=None)

    def backup():
        if not e:
            return test(Plan('safe_follow'))
        if s.arc and s.arc.goal==0:
            back = quintic(s.n,s.arc.at(s.n),-W,30)
            return (test(Plan('return_stop',back,brake_after=0)) or
                    test(Plan('return_coast',back,speed=e.v,brake_after=30)))
        return test(Plan('stop',s.arc,brake_after=0))

    room = braking_room(e) if e else None
    pair = adjacent(s.f,head) if e else ()
    reason = None
    choice = None
    if not fault:
        if not e:
            choices = [Plan('follow')]
            if s.old:
                choices.append(Plan('follow_old',prefix=s.old))
            choice = best(choices)
        elif s.arc and s.arc.goal!=0:
            choice = backup()
        else:
            standby = backup()
            ref = s.reference
            blocked = (not s.arc and (not standby or s.n<s.earliest or e.v<5 or
                       None in pair or min(margin(e,s.f[i]) for i in pair)<0))
            if not blocked:
                target_pair = s.pair if s.arc else pair
                arc = s.arc or quintic(s.n,steps=s.duration)
                speeds = [s.cruise[head],s.f[target_pair[0]].v,
                          (s.f[target_pair[0]].v+s.f[target_pair[1]].v)/2]
                if ref and s.n<=ref['end'] and pair==ref['pair']:
                    speeds.insert(0,ref['speed'])
                name = 'continue' if s.arc else 'launch'
                choice = best([Plan(name+str(j),arc,target_pair,v)
                               for j,v in enumerate(dict.fromkeys(speeds))])
            if not choice:
                reason = ('continue_rejected' if s.arc else 'no_stop' if not standby else
                          'waiting' if s.n<s.earliest else 'below_launch_speed' if e.v<5
                          else 'no_gap' if blocked else 'path_rejected')
                if not s.arc and standby:
                    speed = ref['speed'] if ref and s.n<=ref['end'] else s.cruise[head]
                    choice = test(Plan('defer',speed=speed,brake_after=10))
                    if not choice and e.v>0:
                        choice = test(Plan('defer_short',speed=speed,brake_after=2))
                choice = choice or standby
    else:
        reason = fault

    if fault or elapsed()>BUDGET:
        reason = fault or 'deadline'
        choice = None
        if s.old:
            choice = test(Plan('old_rechecked',s.arc,s.pair,s.cruise.get(head,0.),
                               0 if e and (not s.arc or s.arc.goal!=0) else -1,s.old))
        if not choice:
            choice = backup()
    failed = choice is None
    if failed:
        # A failure is terminal for performance accounting, even if no impact is observed.
        p = Plan('minimum_risk',s.arc,s.pair,brake_after=0)
        seq = [{i:-JMAX for i in s.ramp}]
    else:
        _,p,seq = choice
    return p,seq,dict(step=s.n,head=head,pair=pair,room=room,reason=reason,
                      last_brake_s=e.x+room if e else None,
                      trials=trials,chosen=p.name,issued=seq[0],failed=failed,ms=elapsed())
