"""External observational transport check. No trajectory IDs in the output."""
from freeze import *
import numpy as np,pandas as pd
from collections import Counter,defaultdict
sys.path.insert(0,str(ROOT/'stage4/rev41'))
from response import Online,Belief,base

def samples(path):
    cols='id t x y length width kind v a lane'.split()
    d=pd.read_csv(path,sep=r'\s+',header=None,usecols=[0,1,4,5,8,9,10,11,12,13],names=cols)
    assert not d.duplicated(['t','id']).any()
    d=d.sort_values(['t','id'])
    for k in 'x y length width v a'.split(): d[k]*=.3048
    d.y-=d.length/2
    d['entered']=d.lane.eq(7).groupby(d.id).cummax()
    d['cut']=d.lane.eq(5)&d.groupby('id').lane.shift().eq(4)
    keep=d.t.mod(2).eq(0)|d.cut
    frames={}
    for t,g in d[keep].groupby('t'):
        frames[t]={q.id:q for q in g.itertuples(index=False)}
        for u in range(t-12,t-10): frames.pop(u,None)
        t-=10
        if t%10 or t not in frames: continue
        z=frames[t]
        pairs={}
        for a in z.values():
            if not(a.entered and a.lane in (6,7) and a.v>1): continue
            near=[(abs(a.y-b.y),b.id) for b in z.values() if not b.entered and b.lane==5 and b.v>1 and -8<=a.y-b.y<=100]
            if not near: continue
            dist,i=min(near)
            if i not in pairs or dist<pairs[i][0]:pairs[i]=(dist,a)
        group=[]
        for i,(_,a) in pairs.items():
            b=z[i]
            def gap(lane,sgn):
                return min(((q.y-b.y)*sgn-(q.length+b.length)/2,q.v-b.v,q.a) for q in z.values()
                    if q.id!=i and q.lane==lane and (q.y-b.y)*sgn>=0) if any(q.id!=i and q.lane==lane and (q.y-b.y)*sgn>=0 for q in z.values()) else (200.,0.,0.)
            f,df,la=gap(5,1); back,db,_=gap(5,-1)
            lf,dlf,_=gap(4,1); lb,dlb,_=gap(4,-1)
            s=dict(v=b.v,a=b.a,kind='truck' if b.kind==3 else 'car',front=f,df=df,lead_a=la,back=back,db=db,
                   lf=lf,lb=lb,dlf=dlf,dlb=dlb,dx=a.y-b.y,lateral=0.,vy=0.,width=b.width,lane='O',
                   room=lf>0 and lb>0,half=(a.length+b.length)/2,cut=False)
            future=[]
            cuts=False
            for h in range(1,11):
                w=frames.get(t+h,{})
                p,q=w.get(i),w.get(a.id)
                cuts|=any(c.cut and c.id!=i and abs(c.y-(p.y if p else b.y+b.v*h/10))<=60 for c in w.values())
                if h%2: continue
                clear=min((q.y-c.y-(q.length+c.length)/2 for c in w.values() if q and c.id not in (i,a.id) and c.lane==5 and c.y<=q.y),default=200.)
                future.append(dict(clear=clear,xy=(p.y-b.y,b.x-p.x) if p else None,v=p.v if p else None,
                    lane={4:'L',5:'O',6:'R',7:'R'}.get(p.lane) if p else None,ramp=(q.y-b.y,b.x-q.x) if q else None))
            k,why=base.labels(dict(state=s,future=future,cuts=cuts))
            group.append((i,s,dict(code='velocity',speed=a.v,delay=0.),k,why))
        if group: yield t//10*25,group

def test(path):
    model=Online(); b=Belief(proxy=True)
    tally=Counter(); labels=Counter(); tracks=defaultdict(list); ids=set()
    # Build donor pool only from other tracks seen by this time.
    for t,group in samples(path):
        prev={i:b.get(i) for i in sorted(ids|{x[0] for x in group})}
        keys=list(prev)
        for i,s,u,k,why in group:
            ids.add(i)
            donor=keys[(keys.index(i)+1)%len(keys)]
            e=b.observe(i,t,t+25,s,None,None,k,model.weights,proxy=u,usable=why!='constrained')
            m=e['forecast']
            tally['windows']+=1; tally[e['reason']]+=1; labels[why]+=1
            if k=='?' or m['status']=='failure': continue
            q=np.vstack([m['probabilities'],prev[donor]@np.asarray(m['likelihood']) if donor!=i else m['probabilities'][1]])
            tally['scored']+=1; tally[k]+=1
            tally['changed_prior']+=int(not np.allclose(prev[i],base.PRIOR))
            tally['masked_label']+=int(q[1,base.MODES.index(k)]==0)
            tracks[i].append(np.r_[-np.log(np.maximum(1e-9,q[:,base.MODES.index(k)])),(q[:,base.MODES.index('Y')]-int(k=='Y'))**2])
    vals=np.array([np.mean(group,axis=0) for group in tracks.values()])
    assert len(vals)
    return dict(counts=dict(tally),tracks=len(ids),scored_tracks=len(vals),labels=dict(labels),scores=vals.mean(axis=0).tolist()),vals

if __name__=='__main__':
    root=Path(sys.argv[1])
    assert manifest(root)==json.loads((HERE/'inputs.json').read_text())
    result=dict(order=['noSVO','fixed','online','donor'],metrics=['NLL','Brier_Y'])
    data=[]
    for p in files(root):
        result[p.stem],v=test(p)
        print(p.stem,result[p.stem],flush=True); data.append(v)
    x=np.vstack(data)
    result['pooled']=x.mean(axis=0).tolist()
    rng=np.random.default_rng(735)
    for j in [0,4]:
        dif=x[:,j+2]-x[:,j+1]
        result['online_fixed_'+str(j)]=np.percentile([rng.choice(dif,len(dif)).mean() for _ in range(5000)],[2.5,97.5]).tolist()
    with (HERE/'transfer.json').open('x') as f: json.dump(result,f,indent=2)
