"""Exploratory fallback. Same deadline, allow longitudinal adjustment through lateral motion."""
from local71 import *
from geometry import assess,gate,exit_path,smooth

def windows(f,a):
    # Re-evaluate the same action at each possible launch. All 15 lateral steps are checked.
    tr=r.advance(f,23,a)
    valid={}
    for j in range(9):
        if gate(tr[:j+1])!='ok' or not 5<=tr[j][1].v<=33.33: continue
        if not 5<=tr[j+15][1].v<=33.33: continue
        why,pair,m=assess(tr,j)
        if why!='ok': continue
        # Explicit Y replay and all-pair body check.
        for k,z in enumerate(tr[:j+16]):
            z={**z,1:z[1]._replace(y=W*(smooth(max(0,k-j))-1))}
            if overlap(z): break
        else: valid[pair,j]=m
    return {key:m for key,m in valid.items() if any((key[0],key[1]+d) in valid for d in (-1,1))}

def supplement(f,path,**kw):
    if len(path)==10: captured.append(f)
    return r.terminal(f,path,**kw)

def trial(seed,cell):
    global captured
    captured=[]
    replay=FunctionType(run.__code__,dict(run.__globals__,r=Proxy()))
    baseline=replay(seed,cell,'post')
    row=dict(seed=seed,cell=cell,baseline=baseline['merged'],original_trace=baseline['trace'],
             status='unchanged',pair='',launch='',accel='',reserve='',changed='',trace='')
    if baseline['merged'] or not captured: return row
    f=captured[0]
    # Observe a lateral displacement first. No simulation flag as an input.
    obs=r.advance(f,1)
    if gate(obs)!='ok': return row
    g=obs[-1]
    if not any(i!=1 and c.y>0 and f[i].y-c.y>.01 for i,c in g.items()): return row
    # One tick used. Work on the remaining 7 launch steps by removing later options.
    choices=[]
    for a in (-2.,-1.5,-1.,-.5,0.,.5,1.):
        tests=[windows(g,a+d) for d in (-.1,0.,.1)]
        common=set.intersection(*map(set,tests))
        for pair,t in sorted(common):
            if t>7 or not any(0<=t+j<=7 and (pair,t+j) in common for j in (-1,1)): continue
            least=min(z[pair,t] for z in tests)
            choices.append((1-.045*t-.022*a*a+.028*min(least,10.),a,pair,t,least))
    row.update(status='no_window')
    if not choices: return row
    _,a,pair,t,m=max(choices)
    tr=r.advance(g,t+15,a)
    assert r.adjacency(tr[t])==pair and exit_path(tr[t]) and assess(tr,t)[0]=='ok'
    for j,z in enumerate(tr):
        z[1]=z[1]._replace(y=W*(smooth(max(0,j-t))-1))
        assert not overlap(z)
    row.update(status='recovered',pair=str(pair),launch=(11+t)/5,accel=a,reserve=m,
        changed=int(pair!=r.adjacency(f)),trace=hashlib.sha256(repr(tr).encode()).hexdigest())
    return row

class Proxy:
    terminal=staticmethod(supplement)
    def __getattr__(self,name): return getattr(r,name)

if __name__=='__main__':
    table(Path(sys.argv[1]),[trial(seed,f'{x}{y}1') for seed in range(710000,710032)
                             for x in range(2) for y in range(2)])
