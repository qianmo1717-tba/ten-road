"""Use frozen 7.3 pair selection and labels, extend it with 20 causal frames and target motion."""
from pathlib import Path
import sys,inspect,hashlib,json,collections
import numpy as np
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'stage7/rev73'))
import transfer as tr
from transfer import pd,base
raw=root/'dataset/ngsim_us101'
assert tr.manifest(raw)==json.loads((root/'stage7/rev73/inputs.json').read_text())
Path('data_manifest.json').write_text(json.dumps(tr.manifest(raw),indent=2))
def enrich(i,s,a,t,frames,k,why,future):
    if k=='?':return None
    z=frames[t];b=z[i]
    leader=min((w for w in z.values() if w.id!=i and w.lane==5 and w.y>=b.y),key=lambda w:w.y,default=None)
    X=[]
    for h in range(-19,1):
        frame=frames.get(t+h,{})
        f,r=frame.get(i),frame.get(a.id)
        p=frame.get(leader.id) if leader else None
        if not f or not r:return None
        X.append([f.v,f.a,f.y-b.y,f.x,f.length,f.lane,f.kind==3,r.v-f.v,r.a,r.y-f.y,r.x-f.x,r.length,r.lane,
        (p.y-f.y-(p.length+f.length)/2) if p else 200,p.v-f.v if p else 0,p.a if p else 0,p.length if p else 0,p.lane if p else 0,p is None])
    u=dict(speed=a.v,delay=0.)
    why0,acc=base.screen(s,u)
    mask=np.array([not why0[m] for m in base.MODES])
    if not mask.any():return None
    _,pressure=base.features(s,u)
    angles=np.deg2rad(np.arange(46))[:,None]
    off=-3*(np.cos(angles)*np.array([0,.28,.45,-.18])+np.sin(angles)*pressure*np.array([0,-.85,-1.,.6]))
    return X,base.MODES.index(k),i,a.id,t,why=='constrained',mask,off,[q['xy'] for q in future]
# Instrument a hash-pinned copy of the existing evaluator; exclude incomplete histories separately.
src=inspect.getsource(tr.samples)
assert src.count('group.append(')==1 and 'range(t-12,t-10)' in src
src=src.replace('d[keep].groupby','d.groupby').replace('range(t-12,t-10)','range(t-32,t-30)').replace('group.append((i,s,dict(code=\'velocity\',speed=a.v,delay=0.),k,why))','group.append((k,why,enrich(i,s,a,t,frames,k,why,future)))')
assert 'enrich(' in src
exec(src)
for j,path in enumerate(tr.files(raw)):
    rows=[];counts=collections.Counter()
    for t,group in samples(path):
        for k,why,val in group:
            counts[why]+=1;counts[k]+=1
            if val is not None:rows.append(val)
    data={k:np.array(v) for k,v in zip('X y F R t forced mask off traj'.split(),zip(*rows))}
    np.savez_compressed('private/fold%d.npz'%j,**data)
    print(j,len(rows),len(set(data['F'])),dict(counts),np.bincount(data['y'],minlength=4),flush=True)
