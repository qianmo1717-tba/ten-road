"""Clocked plant and receipt log. A control cycle commits exactly two physics steps."""
from collections import Counter
from guard import solve
from plant import (W, END, H, STOP, Car, lanes, adjacent, audit, traffic, measured,
                   restore, JMAX, BRAKE, AMAX, braking_room)
from control import solve as baseline
from cases import build


def reconstruct(c,d,receipt):
    """Independent moment integral from the applied jerk and active duration."""
    j,h,stop = receipt
    a = c.a+j*h
    v = c.v+(a+c.a)*h/2
    mid = c.v+(c.a+j*h/4)*h/2
    x = c.x+h*(c.v+4*mid+v)/6
    assert abs(j)<=JMAX+1e-8 and -BRAKE-1e-8<=a<=AMAX+1e-8
    assert 0<=h<=H+1e-8 and (not stop or abs(v)<1e-7)
    return max(abs(d.x-x),abs(d.v-v),abs(d.a-(0 if stop else a)))


def run(case, policy=solve):
    s = build(case)
    start = s.n
    reference = s.reference
    if reference:
        reference = dict(reference,earliest=s.earliest,initial_pair=adjacent(s.f,1))
    origin = case.get('seed',case['name'])
    base = {i:c for i,c in s.f.items() if i not in s.ramp}
    ledger = {i:dict(entered=start,grant=None,launches=[],complete=None,line=None,
                     stopped_steps=0,dual_steps=0,first_dual=None,last_dual=None)
              for i in s.ramp}
    if case.get('pending'):
        ledger[7] = dict(entered=None,status='outside',scheduled=0,gate='closed_fixture',
                         outside_wait_s=case['steps']/10)
    cycles, frames, exceptions, changes = [],[],[],[]
    active, counts, spans = set(), Counter(),Counter()
    failure = None
    least = 1e6
    error = 0.
    previous = {}
    def append_frame(receipts,hits,low):
        nonlocal active, least
        f = s.f
        for i,row in ledger.items():
            if i not in f:
                continue
            c = f[i]
            if row['line'] is None and c.x>=END:
                row['line'] = s.n
            if s.n>start:
                row['stopped_steps'] += int(c.v<.1 and row['complete'] is None)
                if len(lanes(c))==2:
                    row['dual_steps']+=1
                    if row['first_dual'] is None:
                        row['first_dual'] = s.n
                    row['last_dual'] = s.n
            if i in s.queue:
                pair = adjacent(f,i)
                if previous.get(i)!=pair:
                    changes.append([s.n,i,*pair])
                previous[i] = pair
        for code in set(x[0] for x in hits):
            counts[code]+=1
        for x in set(hits)-active:
            spans[x[0]]+=1
        active = set(hits)
        least = min(least,low)
        frames.append(dict(n=s.n,vehicles=[[*c,lanes(c)] for c in f.values()],
                           applied=receipts,violations=hits,lower=low,
                           nose_room={i:STOP-f[i].x-f[i].length/2 for i in s.queue},
                           lateral=s.arc.at(s.n) if s.arc else None,queue=list(s.queue)))
    hits,low = audit(s.f,s.f,s.ramp,s.queue)
    append_frame({},hits,low)
    if hits:
        failure = dict(code='initial_violation',state=frames[0])
    for _ in range(case.get('steps',200)//2):
        if failure:
            break
        if s.n==case.get('visible'):
            e = s.f[1]
            s.f[8] = base[8] = Car(8,e.x+case['offset'],e.v,W)
            frames[-1]['vehicles'].append([*s.f[8],lanes(s.f[8])])
        if s.n==case.get('cut') and 8 in s.f:
            s.shifts[8] = (s.n,-1)
        elif s.n==case.get('cut'):
            # New actor first observed in the inner lane, now changing to the outer lane.
            e = s.f[1]
            s.f[8] = base[8] = Car(8,e.x+1,e.v,W,progress=-1)
            s.shifts[8] = (s.n,-1)
            frames[-1]['vehicles'].append([*s.f[8],lanes(s.f[8])])
        if s.head and ledger[s.head]['grant'] is None:
            ledger[s.head]['grant']=s.n
        observed = measured(s.f,origin,s.n)
        try:
            s.f = restore(observed)
        except ValueError as ex:
            failure = dict(code='observation',reason=str(ex),raw=observed)
            break
        assert not s.queue or max(s.queue,key=lambda i:s.f[i].x)==s.head
        if reference and s.n==reference['earliest']:
            reference['actual_at_launch_request'] = adjacent(s.f,1)
        fault = case.get('faults',{}).get(s.n)
        p,seq,r = policy(s,fault)
        r['fault'] = fault
        r['epoch'] = len(s.ramp)-len(s.queue)+1
        if p.arc and not s.arc:
            assert s.head and p.arc.start==s.n and p.pair==adjacent(s.f,s.head)
            ledger[s.head]['launches'].append([s.n,*p.pair])
        if p.arc and s.arc and p.arc.goal!=s.arc.goal:
            assert max(abs(a-b) for a,b in zip(p.arc.at(s.n),s.arc.at(s.n)))<1e-7
            r['withdraw'] = True
        if p.arc:
            r['finish'] = p.arc.ends()
            r['goal'] = p.arc.goal
        s.arc,s.pair,s.old = p.arc,p.pair,seq[1:]
        cycles.append(r)
        if r['failed']:
            failure = dict(code='minimum_risk',state=frames[-1],cycle=r)
        receipts = []
        for _h in range(2):
            f = s.f
            g,applied = traffic(f,s.n,s.shifts,s.ramp,seq[0],s.head,s.arc)
            base,_ = traffic(base,s.n,s.shifts,(),{},None,None)
            for i in s.ramp:
                error = max(error,reconstruct(f[i],g[i],applied[i]))
            receipts.append(applied)
            hits,low = audit(f,g,s.ramp,s.queue)
            s.n+=1
            s.f = g
            append_frame(applied,hits,low)
            if hits and not failure:
                failure = dict(code='violation',state=frames[-1],cycle=r)
            if s.arc and s.n==s.arc.ends():
                assert _h==1
                if s.arc.goal==0:
                    i = s.queue.pop(0)
                    assert lanes(g[i])==[1]
                    ledger[i]['complete']=s.n
                    frames[-1]['queue']=list(s.queue)
                    frames[-1]['nose_room'].pop(i)
                    s.reference = None
                    s.earliest = s.n
                s.arc,s.pair,s.old = None,(),None
        if fault or r['ms']>200 or r['failed']:
            exceptions.append(dict(n=r['step'],reason=r['reason'],ms=r['ms'],
                              action=p.name,requested=seq[0],applied=receipts,
                              verified=not r['failed'],violations=[a['violations'] for a in frames[-2:]],
                              attempts=[[t['name'],t.get('reject','ok')] for t in r['trials']]))
        if (len(s.ramp)==1 and all(row.get('line') is not None for row in ledger.values())
                and s.n-start>=100):
            break
    for i in s.ramp:
        row = ledger[i]
        row['status'] = ('unmerged' if row['complete'] is None else
                         'merged_not_crossed' if row['line'] is None else 'crossed')
        row['follow_incomplete'] = bool(failure and row['line'] is None)
        row['end_s'] = s.f[i].x
        row['end_v'] = s.f[i].v
        row['waiting_s'] = ((row['complete'] or s.n)-start)/10
    main = {}
    for i,c in base.items():
        brake = [row['n'] for row in frames[1:] for v in row['vehicles'] if v[0]==i and v[6]<0]
        main[i] = dict(displacement_loss=c.x-s.f[i].x,brake_steps=len(brake),
                       first_brake=brake[0] if brake else None)
    summary = dict(name=case['name'],start=start,end=s.n,cycles=len(cycles),reference=reference,
                   ledger=ledger,changes=changes,violation_steps=dict(counts),events=dict(spans),
                   min_lower=least,replay_error=error,main=main,exceptions=exceptions,
                   failure=failure and failure['code'])
    return dict(case=case,summary=summary,cycles=cycles,frames=frames,first_failure=failure)
