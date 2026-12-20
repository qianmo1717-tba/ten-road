"""Exploratory two-step preview with re-observation. No plant draws in plan()."""
from competition import *
from geometry import gate
from local71 import run as old_run

def plan(f,h):
    who=threat(f)
    def candidate(z,a):
        tr=r.advance(z,5,A[a])
        return tr[-1] if gate(tr)=='ok' else None
    options={}
    for x in A:
        y=candidate(f,x)
        if not y: continue
        for second in (A if h==0 else (None,)):
            z=candidate(y,second) if second else y
            if not z: continue
            v=value(z)
            w=value(branch(z,who,True)) if who is not None else v
            c=.022*(A[x]**2+(A[second]**2 if second else 0))
            options[x,second]=(v,w,c)
    def key(k,arm):
        v,w,c=options[k]
        if arm=='ignore': return (v-c,)
        if arm=='mean': return ((v+w)/2-c,)
        return (int(min(v,w)>0),int(v>0),int(w>0),min(v,w)-c,(v+w)/2-c)
    return {m:max(options,key=lambda k:key(k,m))[0] for m in ('retain','mean','ignore')}

def actual(seed,f,m,first,second):
    rng=draws(seed)
    x=first[m]
    tr=step(f,x,rng[0][0],seed,0)
    z=tr[-1]
    if z[0].progress: y='hold'
    else:
        if x not in second: second[x]=plan(z,1)
        y=second[x][m]
    t=step(z,y,rng[1][0],seed,5)
    return x,y,tr,t

def trial(task):
    seed,i,j=task
    f=fleet(seed,i,j)
    first=plan(f,0)
    second={}
    row=dict(seed=seed,truck=i,close=j)
    for m in ('ignore','mean','retain','post71'):
        if m=='post71':
            a,b=[old_run(seed,str(i)+str(j)+k,'coast') for k in ('2','1')]
            assert a['actions']==b['actions'] and a['initial']==b['initial']
            row[m+'_code']=a['actions']
            row[m+'_brake']=a['brake']
            for obs,d in [('stay',a),('cut',b)]:
                row[m+'_'+obs]=d['merged']
                row[m+'_'+obs+'_hit']=d['overlap']
                row[m+'_'+obs+'_unresolved']=int(d['status']=='unresolved')
        else:
            x,y,tr,t=actual(seed,f,m,first,second)
            row[m+'_code']=x+'/'+y
            row[m+'_brake']=round(sum(max(0.,a[0].v-b[0].v) for seq in [tr,t] for a,b in zip(seq,seq[1:])),9)
            for idx,k in enumerate(('stay','cut')):
                ok,bad,unresolved=judge(t[-1],6,idx,True)
                row[m+'_'+k]=ok
                row[m+'_'+k+'_hit']=int(bad or any(overlap(z) for z in tr+t))
                row[m+'_'+k+'_unresolved']=unresolved
        row[m+'_both']=min(row[m+'_stay'],row[m+'_cut'])
    return row

if __name__=='__main__':
    tasks=list(itertools.product(range(722000,722128),range(2),range(2)))
    with ProcessPoolExecutor(4) as pool:
        archive(Path(sys.argv[1]),list(pool.map(trial,tasks,chunksize=2)))
