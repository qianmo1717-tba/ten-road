"""exiD v2.0. Run from repository root. Private JSONL only."""
import json, math, sys, hashlib
from pathlib import Path
import pandas as pd

DIR=Path("dataset/exid/extracted/data")
OUT=Path("work/s4")
SPLIT={"E1":[*range(53,61),*range(78,93)],"E2":[*range(39,53),*range(73,78)]}
# Parallel approach, outer mainline, immediate left. Local Lanelet2 identifiers.
LANES={
 3:({1479,1415,1525,1531,1530},{1403,1405,1474,1412,1414,1524,1528,1422},
    {1402,1404,1475,1411,1413,1523,1527,1421}),
 6:({1455,1460,1514,1512,1513},{1448,1454,1459,1463,1467,1472},
    {1449,1453,1458,1462,1466,1471}),
 2:({1495,1500,1503,1566,1567},{1489,1493,1499,1502,1574,1509},
    {1488,1492,1498,1501,1504,1508}),
 5:({1448,1409,1412,1483},{1480,1477,1473,1447,1450,1408,1411,1414,1418},
    {1479,1476,1401,1446,1451,1407,1410,1413,1417})}
FIELDS="frame trackId xCenter yCenter xVelocity yVelocity lonVelocity lonAcceleration length width laneletId leadId rearId latLaneCenterOffset laneWidth".split()
def read(r,split):
    files=[DIR/f"{r:02}_{k}.csv" for k in ("recordingMeta","tracksMeta","tracks")]
    meta=pd.read_csv(files[0]).iloc[0]
    site=int(meta.locationId)
    assert meta.recordingId==r and meta.frameRate==25 and site in ((3,6) if split=="E1" else (2,5))
    cls=pd.read_csv(files[1]).set_index("trackId")["class"].to_dict()
    d=pd.read_csv(files[2],usecols=FIELDS,dtype={k:str for k in FIELDS[-3:]+["laneletId"]})
    assert not d.duplicated(["trackId","frame"]).any()
    n=len(d)
    def lanes(z):
        ids=set(map(int,z.split(";")))
        return "".join(k for k,a in zip("ROL",LANES[site]) if ids&a)
    d["lane"]=d.laneletId.map({k:lanes(k) for k in d.laneletId.unique()})
    d=d.sort_values(["trackId","frame"])
    prev=d.groupby("trackId").lane.shift()
    enter=d.lane.str.contains("O") & (prev=="L") & (d.groupby("trackId").frame.diff()==1)
    cuts={}
    for q in d[enter].itertuples():
        cuts.setdefault(q.frame,[]).append(q.trackId)
    d["was_ramp"]=(d.lane=="R").groupby(d.trackId).cummax()
    # Retain only frames needed by this fixed clock and by cut-in checks.
    keep=(d.frame%5==0)|d.frame.isin(set(cuts)|{t-1 for t in cuts})
    frames={}
    for q in d[keep].itertuples(index=False):
        frames.setdefault(q.frame,{})[q.trackId]=q
    count=0
    for t in sorted(f for f in frames if f%25==0):
        fleet=frames[t]
        ramps=[a for a in fleet.values() if a.lane=="R" and a.lonVelocity>1]
        if not ramps: continue
        pairs={}
        for a in ramps:
            def delta(b):
                return ((a.xCenter-b.xCenter)*b.xVelocity+(a.yCenter-b.yCenter)*b.yVelocity)/max(.1,math.hypot(b.xVelocity,b.yVelocity))
            near=[(abs(delta(b)),b.trackId,delta(b)) for b in fleet.values()
                  if b.lane in ("O","OL") and not b.was_ramp and b.lonVelocity>1 and -8<=delta(b)<=100]
            if near:
                dist,i,dx=min(near)
                if i not in pairs or dist<pairs[i][0]:pairs[i]=(dist,a,dx)
        for i,(_,a,dx) in pairs.items():
            b=fleet[i]
            speed=math.hypot(b.xVelocity,b.yVelocity)
            ux,uy=b.xVelocity/speed,b.yVelocity/speed
            def proj(q):
                x,y=q.xCenter-b.xCenter,q.yCenter-b.yCenter
                return x*ux+y*uy,y*ux-x*uy
            def neighbour(lane,sign):
                cand=[(sign*proj(q)[0]-(q.length+b.length)/2,q.trackId) for q in fleet.values()
                      if q.trackId!=i and lane in q.lane and sign*proj(q)[0]>=0]
                if not cand:return 200.,0.,0.,-1
                gap,j=min(cand)
                return gap,fleet[j].lonVelocity-speed,fleet[j].lonAcceleration,j
            f,df,la,lead=neighbour("O",1)
            back,db,_,rear=neighbour("O",-1)
            lf,dlf,_,_=neighbour("L",1)
            lb,dlb,_,_=neighbour("L",-1)
            def off(q):
                for k,v in zip(q.laneletId.split(";"),q.latLaneCenterOffset.split(";")):
                    if int(k) in LANES[site][1]:return float(v)
                return None
            offset=off(b)
            past=frames.get(t-10,{}).get(i)
            prev_off=off(past) if past else None
            vy=0 if None in (prev_off,offset) else max(-2.,min(2.,(offset-prev_off)/.4))
            state=dict(v=speed,a=b.lonAcceleration,kind=cls[i],front=f,df=df,lead_a=la,
                       back=back,db=db,lf=lf,lb=lb,dlf=dlf,dlb=dlb,dx=dx,
                       lateral=offset or 0.,vy=vy,width=b.width,lane=b.lane,
                       room=lf>0 and lb>0 and offset is not None,half=(a.length+b.length)/2)
            # One-second continuation of observed speed; no future information.
            approach=dict(code=f"proxy-{r}-{a.trackId}-{t}",speed=a.lonVelocity,delay=0.)
            future=[]
            for h in range(5,26,5):
                z=frames.get(t+h,{})
                p=z.get(i)
                q=z.get(a.trackId)
                clear=None
                if q and p:
                    # Rear clearance available to the ramp after target vacates O (observed FOV).
                    gaps=[proj(q)[0]-proj(c)[0]-(q.length+c.length)/2 for c in z.values()
                          if c.trackId not in (i,a.trackId) and "O" in c.lane and proj(c)[0]<=proj(q)[0]]
                    clear=min(gaps,default=200.)
                future.append(dict(clear=clear,h=h,xy=proj(p) if p else None,v=p.lonVelocity if p else None,
                    acc=p.lonAcceleration if p else None,lane=p.lane if p else None,
                    ramp=proj(q) if q else None,ramp_lane=q.lane if q else None,
                    lead=p.leadId if p else None,rear=int(p.rearId) if p else None))
            events=[]
            for j in range(t+1,t+26):
                for k in cuts.get(j,[]):
                    z=frames[j]
                    old=frames[j-1].get(i)
                    if i in z and old and k!=i and abs(proj(z[k])[0]-proj(z[i])[0])<=60:
                        events.append([j,k,old.leadId,int(old.rearId),z[i].leadId,int(z[i].rearId)])
            count+=1
            yield dict(site=site,rec=r,t=t,target=i,ramp=a.trackId,seed=None,
                       front_id=lead,rear_id=rear,state=state,executed=None,plan=None,proxy=approach,
                       source="observed_speed_proxy",cuts=events,future=future)
    print(r,site,n,count,flush=True)
    with (OUT/f"{split}.inputs").open("a") as w:
        for p in files:w.write(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n")

if __name__=="__main__":
    split=sys.argv[1]
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/f"{split}.inputs").write_text("")
    with (OUT/f"{split}.jsonl").open("w") as w:
        for rid in SPLIT[split]:
            for row in read(rid,split):w.write(json.dumps(row,allow_nan=False)+"\n")
