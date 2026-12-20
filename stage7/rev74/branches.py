"""Two-step scenario tree with common first action, recourse and sampled execution."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'rev72'))
from competition import *
from geometry import adjacency,margin
from collections import Counter

def bounds(z):
    a=adjacency(z)
    e=z[1]
    return [round((z[i].x-e.x)*(1-2*k)-(z[i].length+e.length)/2,3) if i!=None else '' for k,i in enumerate(a)]+[round(z[a[1]].v-e.v,3) if a[1]!=None else '']

def revisit(old):
    seed,i,j=[int(old[k]) for k in ('seed','truck','close')]
    f=fleet(seed,i,j)
    draw=draws(seed)
    options={}
    reasons=Counter()
    for x in A:
        tr=step(f,x,draw[0][0],seed,0)
        if not tr: continue
        for y in A:
            t=step(tr[-1],y,draw[1][0],seed,5)
            if not t: continue
            z=t[-1]; cut=branch(z,6,True)
            v,w=[r.scan(g,10) for g in (z,cut)]
            reasons.update(row[-1] for row in w['audit'] if row[-1]!='ok')
            both=int(bool(v['windows'] and w['windows']))
            # Vary the launch deadline alone, holding the crossing duration fixed.
            extra=both or int(all(r.scan(g,10,span=13)['windows'] for g in (cut,z)))
            options[x+'/'+y]=(both,extra,z,w)
    hits=[k for k,v in options.items() if v[0]]
    y=old['post71_code']; x=y.split('/')[0]
    both,_,z,w=options[y]
    assert len(options)==int(old['valid']) and bool(hits)==bool(int(old['upper_both'])) and both==int(old['post71_both'])
    status='caught' if both else 'first_action' if hits and not any(k.startswith(x+'/') for k in hits) else 'second_action' if hits else 'no_pair'
    gf,gb,dv=bounds(branch(z,6,True))
    return dict(seed=seed,truck=i,close=j,status=status,post=y,example=next(iter(hits),''),joint=len(hits),
        small=int(any(all(a in r.ACTIONS for a in k.split('/')) for k in hits)),extra=max(v[1] for v in options.values()),
        front=gf,back=gb,closing=dv,cut_launch_ticks=sum(len(m['options']) for m in w['windows']),
        frequent_cut_reject=reasons.most_common(1)[0][0] if reasons else '')

def enter(z,n):
    # n is elapsed lateral ticks at t=2. Only modify competitors' actual motion.
    if n<0:return z
    g=z.copy()
    for i in (6,7):
        if i not in g:continue
        start=g[i]._replace(progress=-1,x=g[i].x-.2*n*g[i].v)
        g[i]=r.advance({0:g[0],i:start},n)[-1][i]
    return g

def predict(f,first=None):
    scores={}
    for x in (A if first is None else [first]):
        tr=r.advance(f,5,A[x]) if first is None else [f]
        if r.gate(tr)!='ok':continue
        for y in A:
            t=r.advance(tr[-1],5,A[y])
            if r.gate(t)!='ok':continue
            scores[x,y]=tuple(value(enter(t[-1],n)) for n in (-1,3))
    return scores

def decision(scores,mode,signal=None):
    # A fixed cap takes whole first-action groups, preserving both branches.
    p=.5 if signal==None else .85 if signal else .15
    if mode=='cv': p=0.
    if mode=='equal': p=.5
    def reward(k,p):
        a,b=scores[k]
        c=.022*sum(A[i]**2 for i in k)
        return (1-p)*a+p*b-c
    if signal!=None:
        return max(scores,key=lambda k:reward(k,p))[1]
    def first(x):
        group=[k for k in scores if k[0]==x]
        if mode in ('cv','equal'):return max(reward(k,p) for k in group)
        if mode=='robust':
            return max(min(scores[k])-.022*sum(A[i]**2 for i in k) for k in group)
        return .5*sum(max(reward(k,q) for k in group) for q in (.15,.85))
    return max(dict.fromkeys(k[0] for k in scores),key=first)

def cell74(seed):
    i=seed%2; j=(seed//2)%2
    f=fleet(seed,i,j)
    two=(seed//4)%2
    if two:f[7]=Car(7,f[0].x+80,f[0].v,W)
    rng=draws(seed)
    scores=predict(f)
    first={}; cache={}; runs={}; out=[]
    for budget in (4,9):
        pool={k:v for k,v in scores.items() if k[0] in list(A)[:budget]}
        for mode in ('cv','equal','tree','robust'):
            x=decision(pool,mode)
            if x not in first:
                a=step(f,x,rng[0][0],seed,0)
                assert a
                first[x]=a,predict(a[-1],x)
            a,replan=first[x]
            for signal in (0,1):
                y='hold' if a[-1][0].progress else decision(replan,mode,signal)
                if (x,y) not in cache:
                    b=step(a[-1],y,rng[1][0],seed,5)
                    assert b
                    cache[x,y]=b
                b=cache[x,y]
                for n in (-1,5,3,1):
                    key=x,y,n
                    if key not in runs:
                        seq=a+b[1:]
                        seq=seq[:6]+[enter(z,n-5+h) for h,z in enumerate(seq[6:],1)]
                        z=seq[-1]
                        path=[None]*10
                        end=r.terminal(z,path,rescue=False)
                        for row in path[10:]:
                            z=r.advance(z,1,row[1])[-1]
                            z[1]=z[1]._replace(y=row[4])
                            seq.append(z)
                        hits=[p for g in seq for p in overlap(g)]
                        runs[key]=dict(merge=int(bool(end['selected'])),unresolved=int(end['status']=='unresolved'),
                            hit=int(bool(hits)),ego=int(any(1 in p for p in hits)),
                            brake=round(sum(max(0.,l[0].v-h[0].v) for l,h in zip(seq[:10],seq[1:11])),6))
                    out.append(dict(seed=seed,truck=i,close=j,two=two,budget=budget,mode=mode,signal=signal,
                        elapsed=n,first=x,next=y,evaluated=len(pool)+len(replan),**runs[key]))
    return out

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        with zipfile.ZipFile(D.parent/'rev72/results/competition.zip') as z:
            old=[t for t in csv.DictReader(io.TextIOWrapper(z.open('competition.csv'))) if int(t['seed'])>=720000]
        assert len(old)==256
        archive(D/'revisit.zip',list(pool.map(revisit,old,chunksize=4)))
        archive(D/'tree.zip',[v for vs in pool.map(cell74,range(744000,744128)) for v in vs])
