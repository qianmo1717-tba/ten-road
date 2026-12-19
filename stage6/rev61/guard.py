"""6.1 observable risk screen and actuator-consistent stop reserve."""
import sys
from pathlib import Path
from functools import lru_cache

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from plant import (H, W, STOP, JMAX, PERIOD, integrate, on, margin, quintic,
                   braking_room, adjacent, BUDGET, BRAKE, AMAX)
from control import Plan, rollout
from time import perf_counter

RESERVE = 2.0
DURATIONS = (30, 34, 38, 42, 46)
recovery = lru_cache(maxsize=512)(quintic)


def stop_room(c, delay=PERIOD):
    """Hold acceleration during one update, then brake to zero on the plant grid."""
    if not -BRAKE-1e-8 <= c.a <= AMAX+1e-8:
        raise ValueError("acceleration outside plant")
    for k in range(delay+160):
        c = integrate(c, 0. if k < delay else -JMAX)[0]
        if k >= delay and c.v == 0:
            return STOP-c.x-c.length/2
    raise ValueError("unresolved stopping time")


def threats(e, fleet, seconds=3.):
    """CV longitudinal conflict if an observed inner neighbour moves outward."""
    out = []
    for i,d in fleet.items():
        if i == e.id or not on(d,W) or on(d):
            continue
        dx, dv = d.x-e.x, d.v-e.v
        # Check the closest longitudinal approach including changes of order.
        t = min(seconds,max(0.,-dx/dv)) if dv else 0.
        slack = margin(e._replace(x=e.x+e.v*t),d._replace(x=d.x+d.v*t))
        if slack < 0:
            out.append((i,round(t,4),round(slack,4)))
    return out


def conflicts(e,fleet,risk):
    # An uncertain forecast alone cannot veto a window. Require inward motion
    # (observable lateral displacement) or longitudinal body overlap at the nominal 1.5 s lane boundary.
    return [i for i,_,_ in risk if fleet[i].y < W-.01 or
            abs(e.x-fleet[i].x+1.5*(e.v-fleet[i].v)) < (e.length+fleet[i].length)/2]


def solve(s, fault=None, *, broad=False):
    start = perf_counter()
    def elapsed():
        return (perf_counter()-start)*1000
    head = s.head
    e = s.f.get(head)
    trials = []
    def test(p):
        out = rollout(s,p)
        if 'cost' in out and e and not s.arc and p.name.startswith(('defer','old_rechecked')):
            c = e
            for _ in range(PERIOD):
                c = integrate(c, out['sequence'][0][head])[0]
            room_next = stop_room(c,0)
            if room_next < RESERVE:
                out = dict(reject='brake_buffer',at=s.n+PERIOD,room_next=room_next)
        trials.append(dict(name=p.name,**{k:v for k,v in out.items() if k!='sequence'}))
        return (out['cost'],p,out['sequence']) if 'cost' in out else None

    def best(plans):
        return min(filter(None,(test(p) for p in plans)),key=lambda x:x[0],default=None)

    def backup():
        if not e:
            return test(Plan('safe_follow'))
        if s.arc and s.arc.goal==0:
            for duration in DURATIONS:
                back = recovery(s.n, s.arc.at(s.n), -W, duration)
                alt = test(Plan(f'return_stop_{duration}',back,brake_after=0))
                if not alt and back.valid(e.width):
                    alt = test(Plan(f'return_coast_{duration}',back,speed=e.v,brake_after=duration))
                if alt:
                    return alt
            return None
        return test(Plan('stop',s.arc,brake_after=0))

    room = braking_room(e) if e else None
    pair = adjacent(s.f,head) if e else ()
    reserve = stop_room(e) if e else None
    risk = threats(e,s.f) if e and (not s.arc or s.arc.goal==0) else []
    veto = risk if broad else conflicts(e,s.f,risk)
    urgent = e and not s.arc and reserve < RESERVE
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
            blocked = (not s.arc and (veto or urgent or not standby or s.n<s.earliest or e.v<5 or
                       None in pair or min(margin(e,s.f[i]) for i in pair)<0))
            if s.arc and veto and standby:
                reason = 'adjacent_return'
                choice = standby
            elif not blocked:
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
                          'upstream_brake' if urgent else 'adjacent_risk' if veto else
                          'waiting' if s.n<s.earliest else 'below_launch_speed' if e.v<5
                          else 'no_gap' if blocked else 'path_rejected')
                if not s.arc and standby and not urgent:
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
        if s.old and not urgent:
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
                      risk=risk, veto=veto, delayed_room=reserve, last_brake_s=e.x+room if e else None,
                      trials=trials,chosen=p.name,issued=seq[0],failed=failed,ms=elapsed())
