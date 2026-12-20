"""7.2 synthetic interventions, using the unchanged 7.0 policy and terminal checks."""
from pathlib import Path
import sys,random,hashlib,zipfile,csv,io
from concurrent.futures import ProcessPoolExecutor
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import local7 as orig
from local7 import r,PRIOR,base,table,overlap

def draws(seed):
    rng=random.Random(seed+10**6)
    latent=rng.random()
    return [((latent,rng.random(),rng.uniform(-.07,.07)),rng.random()<r.DROP) for _ in range(2)]

def sensitivity(rows,cs,p,L):
    vectors=[]
    for row,c in zip(rows,cs):
        if row['score'] is None: continue
        by={z['obs']:z['value'] for z in row['branches'] if z['obs']!='?'}
        v=c['L']@np.array([by.get(k,0.) for k in base.MODES])-.022*r.ACTIONS[row['action']]**2
        assert abs(v@p-row['score'])<1e-9
        vectors.append(v)
    v=np.array(vectors)
    ref=int(np.argmax(v@PRIOR))
    d=v-v[ref]
    possible=[PRIOR]
    for l in L.T:
        z=PRIOR*l
        if z.sum()>0: possible.append(z/z.sum())
    any_gain=d.max()
    one=max((d@x).max() for x in possible)
    real=(d@p).max()
    assert real<=one+1e-9 and one<=any_gain+1e-9
    return dict(replan=1,any_gain=round(float(any_gain),12),one_gain=round(float(one),12),
                actual_gain=round(float(real),12),updated=int(not np.allclose(p,PRIOR)),
                score_shift=int(np.max(np.abs(v@(p-PRIOR)))>1e-9))

def geometry(f,tick,rows):
    def score(row):
        a=r.ACTIONS[row['action']]
        z=r.advance(f,5,a)[-1]
        if tick==0:
            tr=r.advance(z,5)
            if r.gate(tr)!='ok': return -.022*a*a
            z=tr[-1]
        return r.best(r.scan(z,10)['windows'],10)[0]-.022*a*a
    return max((x for x in rows if x['score'] is not None),key=score,default=None)

def run(seed,arm,tape=None):
    f=r.scene(seed)
    frames=[f]
    path,acts,observations=[],[],[]
    p=PRIOR.copy()
    L=np.ones((13,4))
    diag=dict(replan=0,any_gain='',one_gain='',actual_gain='',updated=0,score_shift=0)
    for j,(draw,lost) in enumerate(draws(seed)):
        tick=j*5
        if f[0].progress:
            code='hold'
            tr=r.advance(f,5)
            obs='-'
        else:
            rows,cs,s=orig.plan(f,tick,seed,p,draw[0] if arm=='truth' else None)
            pick=r.choose(rows)
            if not pick: break
            if arm=='passive':
                pick=next((x for x in rows if x['action']=='hold' and x['score'] is not None),pick)
            if arm=='geo': pick=geometry(f,tick,rows)
            if tick and arm=='post' and tape is None: diag=sensitivity(rows,cs,p,L)
            code=pick['action']
            c=next(x for x in cs if x['pre_action']['code']==code)
            if tape is None:
                tr=r.world(f,c['pre_action'],c,draw)
            else:
                # Intervention is confined to the plant, after the current choice.
                tr=r.advance(f,5,r.ACTIONS[code])
                for i,g in enumerate(tr[1:],1): g[0]=tape[tick+i]
            obs=r.classify(s,tr,lost)
            if tick==0:
                L=c['L']
                if arm in ('post','passive') and obs!='?' and c['status']=='choice':
                    z=p*L[:,base.MODES.index(obs)]
                    if z.sum() and not np.allclose(p,z/z.sum()): p=z/z.sum()
        if tape is not None:
            assert all(g[0]==tape[tick+i] for i,g in enumerate(tr))
        observations.append(obs)
        acts.append(code)
        r.trace(path,tr,r.ACTIONS[code])
        frames.extend(tr[1:])
        f=tr[-1]
    assert len(path)==10
    targets=[g[0] for g in frames]
    if 6 in f: f={**f,6:f[6]._replace(progress=-1)}
    out=r.terminal(f,path,rescue=False)
    sel=out['selected']
    for i,row in enumerate(path[10:],11):
        f=r.advance(f,1,row[1])[-1]
        assert abs(f[1].x-row[2])<1e-7
        f[1]=f[1]._replace(y=row[4])
        frames.append(f)
    hits=[pair for z in frames for pair in overlap(z)]
    brake=sum(max(0.,a.v-b.v) for a,b in zip(targets,targets[1:]))
    return dict(seed=seed,arm=arm+('_replay' if tape is not None else ''),actions='/'.join(acts),
                obs=''.join(observations),merged=int(bool(sel)),status=out['status'],
                launch=sel['launch_s'] if sel else '',brake=round(brake,9),
                target=hashlib.sha256(repr(targets).encode()).hexdigest()[:24],
                overlap=int(bool(hits)),ego_hit=int(any(1 in k for k in hits)),**diag),targets

def group(seed):
    first,tape=run(seed,'passive')
    rows=[first]
    for arm in ('post','fixed','geo','truth'):
        x,t=run(seed,arm)
        rows.append(x)
        if arm in ('post','geo'):
            y,_=run(seed,arm,tape)
            assert y['target']==first['target']
            rows.append(y)
    return rows

def archive(path,rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    with zipfile.ZipFile(path,'x') as z:
        z.writestr(zipfile.ZipInfo(path.stem+'.csv'),buf.getvalue(),compress_type=8,compresslevel=9)

if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        data=[x for g in pool.map(group,[*range(710000,710256),*range(720000,721024)],chunksize=4) for x in g]
    archive(Path(sys.argv[1]),data)
