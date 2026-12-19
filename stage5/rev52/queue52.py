"""Two real simulated ramp actors. Tokens authorize search only, never actuation."""
from bridge import measured, restore, Car
from motion import W, on, move, curve, BRAKE, margin, inspect
from geometry import scan


def queue(f, order, version, step, seed, suspended=False):
    actual = sorted((i for i,c in f.items() if on(c,-W)),key=lambda i:-f[i].x)
    if list(order)!=actual:
        raise ValueError('missing or stale ramp order')
    entries = []
    for j,i in enumerate(order):
        c = f[i]
        lead = f[order[j-1]] if j else None
        entries.append(dict(id=i,rank=j+1,x=c.x,speed=c.v,length=c.length,width=c.width,
            kind='truck' if c.length>8 else 'car',entry_eta_s=0. if c.x>=0 else -c.x/c.v if c.v else None,
            gap=None if not lead else lead.x-c.x-(lead.length+c.length)/2,
            search_owner=not j and not suspended,pre_accel_bounds=[-BRAKE,1.],
            allow_execution=False))
    return dict(seed=seed,revision=version,as_of_step=step,entries=entries,allow_execution=False)


def search(snap,q,actor,revision):
    f = restore(snap)
    seed = q['seed']
    if snap['time']['origin']!=['simulation','local5',seed,seed,'recording_frame_0']:
        raise ValueError('different scenario')
    if (q['revision']!=revision or q['as_of_step']!=snap['time']['step'] or
            not q['entries'] or q['entries'][0]['id']!=actor or
            not q['entries'][0]['search_owner'] or snap['time']['tick'] is None):
        raise ValueError('stale or unauthorized')
    expected = queue(f,[v['id'] for v in q['entries']],revision,q['as_of_step'],seed)
    if expected!=q:
        raise ValueError('stale queue state')
    # 5.0 scan uses local ego index 1. Invert this exact permutation on output.
    def swap(i):
        return actor if i==1 else 1 if i==actor else i
    g = {swap(i):c._replace(id=swap(i)) for i,c in f.items()}
    result = scan(g,snap['time']['tick'])
    return dict(actor=actor,version=revision,step=q['as_of_step'],status=result['status'],
                windows=[dict(pair=[swap(i) for i in w['pair']],start=w['first']/5,end=w['last']/5)
                         for w in result['windows']],allow_execution=False)


def fixture(pre=.5, fail=False):
    if not -BRAKE<=pre<=1:
        raise ValueError('pre-adjustment bound')
    f = {1:Car(1,95.,20.,-W),7:Car(7,2.,14.,-W),
         2:Car(2,135.,20.),0:Car(0,65.,20.),3:Car(3,-45.,14.)}
    q = queue(f,[1,7],1,0,700001)
    initial = measured(f,700001,0)
    first = search(initial,q,1,1)
    assert first['windows'][0]['start']==0.
    frames = [f]
    for n in range(1,61 if fail else 31):
        g = {i:move(c,0.,c.y) for i,c in f.items()}
        g[1] = move(f[1],-BRAKE if fail else 0.,-W if fail else curve(n/10)[0])
        g[7] = move(f[7],-BRAKE if fail else pre if n<=10 else 0.,-W)
        if margin(g[1],g[7])<0:
            raise ValueError('unsafe queue')
        frames.append(g)
        f = g
    step = len(frames)-1
    final = measured(f,700001,step)
    if fail:
        assert f[1].v==0 and f[7].v==0
        nextq = queue(f,[1,7],2,step,700001,True)
        handoff = None
    else:
        assert f[1].y==0 and not on(f[1],-W)
        nextq = queue(f,[7],2,step,700001)
        handoff = search(final,nextq,7,2)
    return dict(initial=initial,queue=q,search=first,pre_mps2=None if fail else pre,
                status='head_stopped' if fail else 'head_complete',actual=final,
                next_queue=nextq,recomputed=handoff,check=inspect(frames),
                positions=[[n,f[1].x,f[1].v,f[1].y,f[7].x,f[7].v] for n,f in enumerate(frames)],
                allow_execution=False)
