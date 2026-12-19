"""5.1 local policy and numerical replay. No change to 5.0 or the response model."""
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from geometry import (ACTIONS, BRAKE, LATERAL, advance, adjacency, exit_path, gate,
                      handoff, recheck, scan)
from policy import (DROP, PairedSession, actions, best, choose, classify, close,
                    observe, predict_options)
from experiment import scene, trace, world

TRIM = {**ACTIONS, "ease": -.5, "slow": -1., "brake2": -2., "brake25": -2.5, "nudge": .5}
EPS = .001
ERRORS = (0., -.1, .1)


def guard(frozen, online, eps=EPS):
    """Switch only for more than eps expected advantage over the frozen action."""
    left, right = choose(frozen), choose(online)
    if not left or not right:
        raise ValueError('no common candidate')
    by_code = lambda rows: {r['action']: r for r in rows if r['score'] is not None}
    a, b = by_code(frozen), by_code(online)
    if a.keys() != b.keys():
        raise ValueError('different action masks')
    ref, raw = left['action'], right['action']
    gain = right['score'] - b[ref]['score']
    gap = left['score'] - a[raw]['score']
    veto = ref != raw and gain <= eps
    return b[ref] if veto else right, dict(frozen=ref, raw=raw, advantage=gain,
        frozen_gap=gap, veto=veto, crossing=gap/(gain+gap) if gain+gap else None)


def decide(f, tick, batch, arm, drop=DROP, eps=EPS):
    rows = predict_options(f, tick, batch, arm, drop)
    pick = choose(rows)
    audit = None
    if tick == 5 and arm == 'M2' and pick:
        fixed = predict_options(f, tick, batch, 'M1', drop)
        pick, audit = guard(fixed, rows, eps)
    return pick, rows, audit


def options(f, a):
    """Check approach and same-pair launch options within the original deadline."""
    frames = advance(f, 5, a)
    reason = gate(frames)
    if reason != 'ok':
        return {}, reason
    result = scan(frames[-1], 15, span=3)
    return {(w['pair'], t): m for w in result['windows'] for t,m in w['options']}, result['status']


def recover(f, errors=ERRORS):
    # Only called at tick 10 after an infeasible coast scan. Never use future draws.
    choices, audit = [], []
    for code, a in TRIM.items():
        if not a:
            continue
        scans = [options(f, a+d) for d in errors]
        common = set.intersection(*(set(x) for x,_ in scans))
        robust = sorted((p,t) for p,t in common if (p,t-1) in common or (p,t+1) in common)
        audit.append(dict(action=code, checks=[s for _,s in scans],
                          nominal=len(scans[0][0]), persistent=robust))
        for pair,t in robust:
            reserve = min(x[pair,t] for x,_ in scans)
            score = 1 - .045*(t-10) + .028*min(10.,reserve) - .022*a*a
            first = last = t
            while (pair,first-1) in common:
                first -= 1
            while (pair,last+1) in common:
                last += 1
            choices.append(dict(score=score, code=code, pair=pair, launch=t,
                                first=first, last=last, reserve=reserve))
    return max(choices, key=lambda x:x['score'], default=None), audit


def finish(f, path, plan, error=0.):
    """Reobserve at tick 15. Reject a stale plan; require a fresh full check."""
    a = TRIM[plan['code']] + error
    prefix = advance(f, 5, a)
    if gate(prefix) != 'ok':
        return None, 'approach_rejected'
    z, t = prefix[-1], plan['launch']
    result = scan(z, 15, span=3)
    w = next((w for w in result['windows'] if w['pair']==plan['pair']
              and w['first']<=t<=w['last']), None)
    trace(path, prefix, a)
    if not w:
        return None, 'window_lost'
    w = dict(w, first=max(w['first'],plan['first']), last=min(w['last'],plan['last']))
    if w['first']>=w['last']:
        return None, 'insufficient_duration'
    frames = advance(z, t-15+LATERAL)
    if recheck(w, frames[t-15], t) != 'ok':
        return None, 'launch_rejected'
    selected = handoff(z,15,w,t)
    selected.update(recovery_from_s=2., recovery_accel=a,
                    recovery_path=[[2+j/5,g[1].x,g[1].v] for j,g in enumerate(prefix)],
                    worst_sample_reserve_m=plan['reserve'])
    trace(path, frames, 0., t-15)
    return selected, 'ok'


def terminal(f, path, rescue=True, error=0.):
    tick = len(path)
    result = scan(f,tick) if tick==10 else dict(status='unchecked',windows=[],audit=[])
    _, pair, t = best(result['windows'], tick)
    plan, audit, selected, reason = None, [], None, result['status']
    if pair:
        w = next(w for w in result['windows'] if w['pair']==pair and w['first']<=t<=w['last'])
        selected = handoff(f,tick,w,t)
        trace(path, advance(f,t-tick+LATERAL), 0., t-tick)
    elif rescue and result['status']=='infeasible':
        plan, audit = recover(f)
        if plan:
            selected, reason = finish(f, path, plan, error)
    if selected:
        status = 'merged'
    else:
        stop_from = advance(f,5,TRIM[plan['code']]+error)[-1] if len(path)>tick else f
        fallback = exit_path(stop_from)
        status = 'stopped' if fallback else 'unresolved'
        if fallback:
            trace(path, advance(stop_from,len(fallback)-1,-BRAKE), -BRAKE)
    return dict(selected=selected, status=status, path=path, scan=result, plan=plan,
                recovery_audit=audit, reason=reason, completion_s=len(path)/5 if selected else None)


def simulate(seed, arm, *, drop=DROP, eps=EPS, rescue=True, offset=(0.,0.)):
    f = scene(seed)
    f[1] = f[1]._replace(x=f[1].x+offset[0], v=f[1].v+offset[1])
    initial, session = f, PairedSession()
    rng = random.Random(seed+10**6)
    latent = rng.random()
    history, path = [], []
    for tick in (0,5):
        draw = (latent,rng.random(),rng.uniform(-.07,.07))
        erased = rng.random()<drop
        if f[0].progress:
            history.append(dict(tick=tick,pre='hold',reason='lateral_in_progress'))
            frames = advance(f,5)
            trace(path,frames,0.)
            f = frames[-1]
            continue
        snap = observe(f,tick,seed)
        batch = session.forecast(snap,actions(f))
        pick, rows, audit = decide(f,tick,batch,arm,drop,eps)
        if not pick:
            history.append(dict(tick=tick,pre=None,reason='no_admissible_action',rows=rows))
            break
        code = pick['action']
        c = next(c for c in batch['candidates'] if c['pre_action']['code']==code)
        u = c['pre_action']
        frames = world(f,u,c,draw)
        trace(path,frames,ACTIONS[code])
        mode = classify(snap['state'],frames,erased)
        event = close(session,batch,u,mode)
        info = event['audit'] if arm=='M2' else {}
        history.append(dict(tick=tick, pre=code, observed=mode, rows=rows,
            guard=audit, prior=batch['beliefs'][arm], post=info.get('posterior'),
            likelihood=info.get('likelihood'), reason=event['reason'] if arm=='M2' else 'frozen'))
        f = frames[-1]
    if 6 in f:
        f = dict(f)
        f[6] = f[6]._replace(progress=-1)
    delta = f[0].x+f[0].v*(33-len(path))/5-initial[0].x-initial[0].v*6.6
    return dict(seed=seed,arm=arm,initial=initial,history=history,decision_state=f,
                mainline_delta_m=delta,**terminal(f,path,rescue))
