"""Mechanism witnesses. Tick 100 starts at 20 s on an artificial clock."""
from geometry import (W, Car, advance, adjacency, scan, on, recheck, union, lanes, handoff,
                      ACTIONS, gate, exit_path)
from policy import observe, PairedSession, actions, predict_options, base
from run import HERE, encode


def sample(dx=24.,dv=0.):
    return {0:Car(0,0.,20.),1:Car(1,dx,20.+dv,-W),2:Car(2,54.,20.),
            3:Car(3,-46.,20.),4:Car(4,55.,20.,W),5:Car(5,-53.,20.,W)}


def replay():
    rows,paths,checks=[],{},{}
    def run(name,event,f,mode,code='hold',span=8):
        snap=observe(f,100,7)
        batch=PairedSession().forecast(snap,actions(f))
        c=next(z for z in batch['candidates'] if z['pre_action']['code']==code)
        path=c['target_response_paths'][mode]
        prefix=advance(f,5,ACTIONS[code],path)
        after=prefix[-1]
        result=scan(after,105,span=span)
        frames=prefix+advance(after,span+15)[1:]
        paths[name]=dict(event=event,code=code,mode=mode,forced=base.natural(snap['state'])[1],
                         gate=gate(prefix),initial=f,scan=result,
                         frames=[[100+j,*adjacency(g),g[1].x,g[1].v,g[0].x,g[0].y,
                                  lanes(g[0]),lanes(g[6]) if 6 in g else None] for j,g in enumerate(frames)])
        for w in result['windows']:
            for t,m in w['options']:
                assert recheck(w,frames[t-100],t)=='ok'
        paths[name]['handoff']=[handoff(after,105,w,w['first']) for w in result['windows']]
        return result['windows']
    def add(event,name,wins,labels):
        for w in wins:
            rows.append(dict(event=event,variants=[name],labels=labels,**w))
    simple=sample()
    natural=run('coast',1,simple,'K')
    assert natural
    add(1,'coast',natural,['natural'])
    alt=run('early',1,simple,'K','gentle')
    add(1,'early',alt,['natural'])
    # Same approach, only the target trajectory changes.
    y=sample(13.1,.35)
    assert not run('Y_control',2,y,'K')
    wins=run('extra_braking',2,y,'Y')
    assert wins and not paths['extra_braking']['forced']
    add(2,'extra_braking',wins,['longitudinal'])
    early=run('earlier_arrival',2,y,'K','gentle')
    assert early
    add(2,'earlier_arrival',early,['timing'])
    f=sample(6.)
    assert not run('L_control',3,f,'K')
    wins=run('release',3,f,'L')
    clear=next(z[0] for z in paths['release']['frames'] if 1 not in z[7])
    assert wins and wins[0]['first']>=clear and wins[0]['pair']==(2,3)
    checks['first_fully_clear_tick']=clear
    add(3,'release',wins,['lateral'])
    f=sample(12.5)
    assert not run('timing_control',4,f,'K')
    wins=run('advance',4,f,'K','gentle')
    assert wins
    add(4,'advance',wins,['timing'])
    # A previously unannounced cut-in becomes visible at tick 105.
    old=run('before_entry',5,simple,'K')
    g=advance(simple,5)[-1]
    g[6]=Car(6,g[1].x+2.,20.,W,progress=-1)
    frames=advance(g,23)
    enters=next(105+j for j,z in enumerate(frames) if on(z[6]))
    checks['competitor']=dict(id=6,first_occupancy_tick=enters,
        stale_reason=recheck(old[0],g,105),at_entry=recheck(old[0],frames[enters-105],enters),
        after_expiry=recheck(old[0],frames[9],114),rescan=scan(g,105),
        frames=[[105+j,*adjacency(z),z[6].x,z[6].y,lanes(z[6])] for j,z in enumerate(frames)])
    assert not checks['competitor']['rescan']['windows']
    assert checks['competitor']['stale_reason']=='order_or_occupancy'
    add(5,'before_entry',old,['natural','competition_invalidated'])
    # Hold, acceleration-first, unavailable neighbor, and constrained braking.
    for name,mode in [('rear_keeps','K'),('rear_accelerates','A')]:
        run(name,6,sample(15.),mode)
    blocked=sample()
    blocked[4]=Car(4,8.,20.,W)
    forced=sample(9.)
    forced[2]=Car(2,20.,20.,a=-1.)
    for name,f in [('adjacent_blocked',blocked),('forced',forced)]:
        s=observe(f,100,8)
        batch=PairedSession().forecast(s,actions(f))
        c=batch['candidates'][0]
        checks[name]=dict(mask=c['mask'],reasons=c['reasons'],forced=base.natural(s['state'])[1])
    assert not checks['adjacent_blocked']['mask'][2] and checks['forced']['mask']==[True,False,False,False]
    checks['exit']={}
    for code,a in ACTIONS.items():
        prefix=advance(simple,5,a)
        checks['exit'][code]=dict(gate=gate(prefix),stop=exit_path(prefix[-1]))
    checks['states']=[scan(None,100)['status'],scan(simple,100,budget=1)['status'],
                      scan(sample(1.),100)['status']]
    return dict(paths=paths,checks=checks,raw=rows,unique=union(rows))


if __name__=='__main__':
    result=replay()
    print(result['unique'])
    (HERE/'witnesses.json').write_bytes((encode(result)+'\n').encode())
