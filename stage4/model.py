"""Release 4.0. One-second behavioural forecasts, never control commands."""
import json, math
from pathlib import Path
import numpy as np

MODES="KYLA"
GRID=np.array([0.,30.,60.])
PRIOR=np.ones(3)/3
HERE=Path(__file__).parent

def natural(s):
    v=s["v"]
    desired=2+v*(1.6 if s["kind"]=="truck" else 1.2)
    constrained=s["front"]<desired and (s["lead_a"]<-.35 or s["df"]<-1. or s["front"]<.55*desired)
    car_follow=min(0.,.1*(s["front"]-desired)+.32*s["df"]+.4*s["lead_a"])
    return max(-3.,min(1.5,.65*s["a"],car_follow)),constrained

def features(s,u):
    a,forced=natural(s)
    v=s["v"]
    dv=u["speed"]-v
    gap=s["dx"]+dv-.5*a-s["half"]
    press=math.exp(-abs(gap)/25-u["delay"]/2)
    return [1,(v-25)/10,s["a"],a,s["kind"]=="truck",min(2,s["front"]/60),
            s["df"]/10,s["lead_a"],min(s["lf"],s["lb"],80)/40,
            s["lateral"],s["vy"],s["dx"]/50,dv/10,press,forced],press

def labels(row):
    """Offline only. Neither a future nor an observed choice enters forecast()."""
    s=row["state"]
    y=row["future"]
    a,forced=natural(s)
    if any(q["xy"] is None for q in y):return "?","target_censored"
    if any(q["ramp"] is None for q in y):return "?","ramp_censored"
    if row["cuts"]:return "?","competing_entry"
    if any(not q["lane"] for q in y):return "?","outside_lane_map"
    z=y[-1]
    change=z["v"]-s["v"]
    extra=change-a
    dx=z["ramp"][0]-z["xy"][0]
    gain=dx-s["dx"]
    if forced:
        return ("K","constrained") if z["lane"]=="O" and change<=.15 else ("?","constrained_other")
    if z["lane"]=="L":
        # Compare observed rear clearance on O with the original gap.
        if s["room"] and 0<=dx<=60 and z['clear']>s['dx']-s['half']+.3 and s["df"]>=-2 and s["front"]>s["v"]:
            return "L","vacated"
        return "?","other_left"
    if any(q["lane"]!="O" for q in y) or s["lane"]!="O":return "?","transition"
    if s["front"]>s["v"]*(1.6 if s['kind']=='truck' else 1.2)+2 and change<-.20 and change-min(0.,.1*(s['front']-2-(1.6 if s['kind']=='truck' else 1.2)*s['v'])+.32*s['df']+.4*s['lead_a'])<-.20 and gain>.3 and 0<dx<65:
        return "Y","extra_decel_opening"
    if (change>.3 and extra>.18 and s["front"]>1.3*s["v"] and s["lead_a"]<.3
        and gain<-.3 and -8<=s["dx"]<=15 and dx<0):
        return "A","ahead"
    if abs(extra)<=.38:return "K","following"
    return "?","ambiguous"

def screen(s,u):
    a,forced=natural(s)
    v=s["v"]
    why={k:[] for k in MODES}
    acc=[a,max(-3.,a-.6),a,max(.5,a+.45)]
    for k,b in zip(MODES,acc):
        w=why[k]
        if min(v,v+b)<0 or (s["kind"]=="truck" and b>1.3):w.append("capability")
        if k!="K" and (forced or s.get("throttle",False)):w.append("constrained")
        if k=="L":
            if not s["room"] or v<5 or s.get("cut",False):w.append("lateral")
            if min(s["lf"]+min(0,s["dlf"]-.5*b),s["lb"]+min(0,-s["dlb"]+.5*b))<2+.55*v:
                w.append("adjacent")
        if k=="A" and (s["front"]<1.1*v or s["dx"]>18):w.append("space")
        if k=="Y" and (u["delay"]>=2 or s["dx"]+u["speed"]-v< -s["half"]):w.append("unreachable")
        if min(s["front"],s["front"]+s["df"]+.5*(s["lead_a"]-b))<1+.2*v:w.append("front")
        if min(s["back"],s["back"]-s["db"]+.5*b)<1+.2*v:w.append("rear")
    return why,acc

def predict(s,u,weights,prior=PRIOR):
    if s["kind"] not in ("car","truck","van") or s.get("automatic",False):raise ValueError("vehicle domain")
    if any(not math.isfinite(x) for x in [*s.values(),*u.values()] if isinstance(x,(float,int))) or min(u["speed"],u["delay"],s["v"])<0:
        raise ValueError("state")
    if len(prior)!=3 or min(prior)<0 or not np.isclose(sum(prior),1):raise ValueError("prior")
    x,p=features(s,u)
    why,acc=screen(s,u)
    mask=np.array([not why[k] for k in MODES])
    # Relative, dimensionless delay and effort proxies. No survey linkage.
    own=np.array([0,.28,.45,-.18])
    other=p*np.array([0,-.85,-1.,.6])
    rad=np.radians(GRID[:,None])
    offset=-3*(np.cos(rad)*own+np.sin(rad)*other)
    score=np.asarray(x)@weights
    def norm(z):
        prob=np.zeros_like(z)
        if mask.any():
            t=z[...,mask]
            w=np.exp(t-np.max(t,axis=-1,keepdims=True))
            prob[...,mask]=w/w.sum(axis=-1,keepdims=True)
        return prob
    likelihood=norm(score+offset)
    probs=np.array([norm(score),PRIOR@likelihood,np.asarray(prior)@likelihood])
    traj={}
    for j,k in enumerate(MODES):
        if not mask[j]:continue
        path=[]
        for n in range(1,6):
            t=n/5
            # Current velocity tangent; model only the extra lateral deviation.
            shift=(3.7-s["lateral"])*(3*(t/3)**2-2*(t/3)**3) if k=="L" else 0.
            lat=s["lateral"]+s["vy"]*t+shift
            occ=("L" if lat-s["width"]/2>1.85 else "OL" if lat+s["width"]/2>=1.85 else "O")
            path.append([t,s["v"]*t+.5*acc[j]*t*t,shift,s["v"]+acc[j]*t,occ])
        traj[k]=dict(prob=probs[:,j].tolist(),points=path)
    return dict(code=u["code"],mode_order=MODES,why=why,mask=mask.tolist(),likelihood=likelihood.tolist(),
                probabilities=probs.tolist(),paths=traj,status=["failure","forced","choice"][min(2,int(mask.sum()))])

def interval(p):
    return [int(GRID[min(2,np.searchsorted(np.cumsum(p),q))]) for q in (.025,.975)]

class Filter:
    def __init__(self,proxy=False):
        self.proxy=proxy
        self.reset()
    def reset(self):
        self.by_id={}
        self.end={}
    def get(self,key):
        return self.by_id.get(key,PRIOR).copy()
    def observe(self,key,start,end,s,plan,executed,obs,weights,*,proxy=None,aligned=True,usable=True):
        # Caller supplies final command and already closed, target-aligned observation.
        u=proxy if self.proxy and executed is None else executed
        before=self.get(key)
        post=before.copy()
        lik=None
        model=None
        if not aligned or end!=start+25:reason="unaligned"
        elif start<self.end.get(key,-1):reason="duplicate_or_overlap"
        elif u is None:reason="missing_execution"
        else:
            self.end[key]=end
            model=predict(s,u,weights,before)
            if model["status"]=="failure":reason="failure"
            elif not usable or obs not in list(MODES):reason="insufficient"
            else:
                lik=np.array(model["likelihood"])[:,MODES.index(obs)]
                z=before@lik
                if z<=0:reason="unsupported"
                elif model["status"]=="forced" or np.ptp(lik)<1e-10:reason="no_information"
                else:
                    post=before*lik/z
                    self.by_id[key]=post.copy()
                    reason="updated"
        return dict(target_key=key,start=start,end=end,plan=plan,executed=executed,
                    used=u,source="proxy" if u and executed is None else "execution" if executed is not None else "missing",
                    obs=obs,before=before.tolist(),likelihood=None if lik is None else lik.tolist(),
                    posterior=post.tolist(),confidence=float(max(post)),ci95=interval(post),
                    reason=reason,forecast=model)

def load():
    return np.array(json.loads((HERE/"weights.json").read_text())["weights"])
