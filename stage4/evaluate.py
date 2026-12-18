"""Evaluate frozen model. Public aggregates only. No raw observations in results/."""
from collections import Counter
import hashlib,json
from pathlib import Path
import numpy as np
from model import HERE,MODES,GRID,PRIOR,Filter,load,labels,predict
from extract import SPLIT,OUT

RES=HERE/"results"
RES.mkdir(exist_ok=True)
W=load()
def save(name,x):
    (RES/(name+".json")).write_bytes((json.dumps(x,indent=2,allow_nan=False)+"\n").encode())
def ratio(a,b):
    return a/b if b else None
def fp(y,guess):
    non=int(sum(y!=1))
    pos=int(sum(guess==1))
    bad=int(sum((guess==1)&(y!=1)))
    return dict(nonY=non,predictedY=pos,falseY=bad,FPR=ratio(bad,non),false_share=ratio(bad,pos))
def metrics(y,p):
    top=p.argmax(1)
    matrix=np.zeros((4,4),int)
    np.add.at(matrix,(y,top),1)
    conf=p.max(1)
    acc=(y==top)
    idx=np.minimum((conf*10).astype(int),9)
    bins=[]
    ece=0.
    for i in range(10):
        h=idx==i
        if not h.any():continue
        a,c=float(acc[h].mean()),float(conf[h].mean())
        bins.append([i,int(sum(h)),c,a])
        ece+=h.mean()*abs(c-a)
    nll=-np.log(np.maximum(1e-9,p[np.arange(len(y)),y]))
    return dict(n=len(y),accuracy=float(acc.mean()),recall=[ratio(int(x[i]),int(x.sum())) for i,x in enumerate(matrix)],
                matrix=matrix.tolist(),NLL=float(nll.mean()),Brier=float(((p-np.eye(4)[y])**2).sum(1).mean()),
                ECE=float(ece),bins=bins,**fp(y,top)),nll

def real():
    filt=Filter(proxy=True)
    counted=Counter()
    why=Counter()
    reasons=Counter()
    ids=set()
    ramps=set()
    seen=set()
    examples={}
    rows=[]
    trajectory=[]
    last={}
    with (OUT/"log.jsonl").open("w") as log:
        for r in map(json.loads,(OUT/"E2.jsonl").open()):
            key=(r["rec"],r["target"])
            a=(r["rec"],r["ramp"])
            ids.add(key)
            ramps.add(a)
            t=r["t"]
            assert (key,t) not in seen
            seen.add((key,t))
            k,tag=labels(r)
            why[k+"_"+tag]+=1
            s=r["state"]
            has=key in filt.by_id
            if key in last and last[key]!=a:counted["changed_ramp"]+=1
            last[key]=a
            event=filt.observe(key,t,t+25,s,None,None,k,W,proxy=r["proxy"],usable=tag!="constrained")
            reasons[event["reason"]]+=1
            r.update(tag=tag,audit=event)
            log.write(json.dumps(r,allow_nan=False)+"\n")
            model=event["forecast"]
            counted["total"]+=1
            counted["cut_events"]+=len(r["cuts"])
            counted["known"]+=k!="?"
            if model["status"]=="failure":
                counted["failure"]+=1
                counted["failed_known"]+=k!="?"
                continue
            ps=np.array(model["probabilities"])
            assert np.allclose(ps.sum(1),1) and not ps[:,~np.array(model["mask"])].any()
            if tag!="target_censored":
                truth=np.array([q["xy"] for q in r["future"]])
                errs={}
                for m,obj in model["paths"].items():
                    dist=np.linalg.norm(np.array([pt[1:3] for pt in obj["points"]])-truth,axis=1)
                    errs[m]=[dist.mean(),dist[-1]]
                trajectory.append([errs[MODES[j]] for j in ps.argmax(1)]+[np.min(list(errs.values()),axis=0)])
            if k=="?":continue
            group=[r["rec"],r["site"],int(s["kind"]=="truck"),int(has),int(tag=="constrained")]
            rows.append((MODES.index(k),ps,group))
            delta=float(np.log(max(1e-9,ps[1,MODES.index(k)])/max(1e-9,ps[2,MODES.index(k)])))
            typ="improved" if delta< -1e-10 else "worse" if delta>1e-10 else "same"
            counted[typ]+=1
            # Publish diagnostic summaries only; raw events remain in the local log.
            if typ not in examples or abs(examples[typ]["delta"])<abs(delta):
                examples[typ]=dict(site=r["site"],kind=s["kind"],label=k,reason=tag,
                  prior_updated=has,prob_true=ps[:,MODES.index(k)].tolist(),delta=delta)
    y,p,g=map(np.array,zip(*rows))
    summaries=[]
    losses=[]
    for i in range(3):
        summ,nll=metrics(y,p[:,i])
        summ["top_ADE_FDE"]=np.mean(trajectory,axis=0)[i].tolist()
        summ["proxy_groups"]={}
        for name,h in [("following_brake",g[:,4]==1),("truck_limited",(g[:,4]==1)&(g[:,2]==1))]:
            summ["proxy_groups"][name]=fp(y[h],p[h,i].argmax(1))
        summ["proxy_groups"]["downstream"]=None
        losses.append(nll)
        summaries.append(summ)
    losses=np.array(losses).T
    def group(h):
        if not h.any():return {"n":0}
        x=losses[h].mean(0)
        return dict(n=int(h.sum()),nll=x.tolist(),delta=float(x[2]-x[1]))
    groups={name:group(h) for name,h in [("site2",g[:,1]==2),("site5",g[:,1]==5),("truck",g[:,2]==1),
          ("other",g[:,2]==0),("no_history",g[:,3]==0),("history",g[:,3]==1)]}
    records={r:group(g[:,0]==r) for r in SPLIT["E2"]}
    count=np.array([x["n"] for x in records.values()])
    cost=np.array([x.get("nll",[0]*3) for x in records.values()])*count[:,None]
    idx=np.random.default_rng(64000).integers(0,len(count),(2000,len(count)))
    means=cost[idx].sum(1)/count[idx].sum(1)[:,None]
    ci={}
    for m,n in [(2,1),(1,0),(2,0)]:
        ci[f"M{m}-M{n}"]=[float(losses[:,m].mean()-losses[:,n].mean()),*np.percentile(means[:,m]-means[:,n],[2.5,97.5]).tolist()]
    res=dict(counts=counted,targets=len(ids),ramps=len(ramps),labels=why,updates=reasons,
        models=summaries,groups=groups,recordings=records,delta_ci=ci,examples=examples,
        trajectory_n=len(trajectory),best_ADE_FDE=np.mean(trajectory,axis=0)[3].tolist(),
        preference_truth=None,active_yield_truth=None)
    save("holdout",res)
    print(counted,why,reasons,ci)
    save("inputs",{k:hashlib.sha256((OUT/(k+".inputs")).read_bytes()).hexdigest() for k in SPLIT})

def scenario():
    return dict(v=24.,a=0.,kind="car",front=58.,df=0.,lead_a=0.,back=45.,db=0.,
                lf=42.,lb=48.,dlf=0.,dlb=0.,dx=10.,lateral=.1,vy=.05,width=2.,lane="O",room=True,half=5.)
def action(code="maintain",speed=24.,delay=0.):
    return dict(code=code,speed=speed,delay=delay)

def simulation():
    s=scenario()
    actions=[action(),action("slower",20.),action("later",24.,2.5)]
    constrained=dict(s,front=20.,lead_a=-1.)
    save("requests",[dict(state=z,candidates=[dict(u=u,result=predict(z,u,W)) for u in actions]) for z in [s,constrained,dict(s,back=0.)]])
    results=[]
    cond=[]
    with (OUT/"simulation.jsonl").open("w") as w:
        for seed in range(64001,64301):
            rng=np.random.default_rng(seed)
            truth=(seed-64001)%3
            f=Filter()
            run=0
            hit=None
            for t in range(30):
                state=dict(s,dx=float(rng.uniform(0,17)),a=float(rng.uniform(-.65,.65)),
                           lateral=float(rng.uniform(-.4,1.4)),vy=float(rng.uniform(-.35,1.)))
                plan=actions[0]
                u=actions[int(rng.integers(2))]
                pred=predict(state,u,W)
                j=int(rng.choice(4,p=pred["likelihood"][truth]))
                e=f.observe((seed,1),25*t,25*(t+1),state,plan,u,MODES[j],W)
                cond.append((j,e["forecast"]["probabilities"]))
                w.write(json.dumps(dict(seed=seed,target=1,state=state,theta=int(GRID[truth]),audit=e,
                      generated_path=pred["paths"][MODES[j]]["points"]))+"\n")
                run=run+1 if e["posterior"][truth]>=.8 else 0
                if run>=3 and hit is None:hit=t+1
            results.append([int(GRID[truth]),float(GRID@e["posterior"]),e["ci95"],hit])
    def describe(rows):
        times=[z for _,_,_,z in rows if z is not None]
        return dict(n=len(rows),MAE_deg=float(np.mean([abs(x-y) for x,y,_,_ in rows])),
            coverage=float(np.mean([a<=x<=b for x,_,(a,b),_ in rows])),
            identified=len(times),unidentified=1-len(times)/len(rows),median_s=float(np.median(times)) if times else None)
    y,p=map(np.array,zip(*cond))
    performance=[metrics(y,p[:,j])[0] for j in range(3)]
    stress={}
    for name,z in [("leading_brake",constrained),("truck_limited",dict(s,kind="truck",front=17.)),("downstream",dict(s,throttle=True))]:
        pred=np.array([np.argmax(predict(dict(z,dx=i/10),actions[0],W)["probabilities"],axis=1) for i in range(100)])
        stress[name]=[fp(np.zeros(100),pred[:,j]) for j in range(3)]
    save("synthetic",dict(online=describe(results),prior=describe([[x,30,[0,60],None] for x,*_ in results]),
         by_theta={str(int(x)):describe([r for r in results if r[0]==x]) for x in GRID},
         constrained=stress,models=performance))
    print(describe(results))
if __name__=="__main__":
    real()
    simulation()
