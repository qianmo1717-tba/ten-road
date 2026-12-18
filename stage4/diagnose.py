"""Post-hoc attribution. Does not change the frozen forecasts."""
from collections import Counter,defaultdict
import json, math, statistics
from evaluate import OUT,save
from model import MODES
def diagnose():
    ds=defaultdict(list)
    drivers=Counter()
    first=Counter()
    independent=Counter()
    for r in map(json.loads,(OUT/"log.jsonl").open()):
        e=r["audit"]
        k=e["obs"]
        m=e["forecast"]
        drivers[tuple(e["target_key"])]+=1
        if k=="?" or m["status"]=="failure":continue
        j=MODES.index(k)
        _,p,q=m["probabilities"]
        d=math.log(max(1e-9,p[j])/max(1e-9,q[j]))
        ds[k].append(d)
        if k!="K":ds["YLA"].append(d)
        if k=="Y":
            first[MODES[q.index(max(q))]]+=1
            independent[(r["rec"],r["target"])]+=1
    res={k:dict(n=len(v),mean=statistics.mean(v),sum=sum(v)) for k,v in ds.items()}
    res["windows_per_target"]={"median":statistics.median(drivers.values()),"at_least_15":sum(v>=15 for v in drivers.values())}
    res["Y_predicted"]=first
    res["Y_targets"]=len(independent)
    print(res)
    save("diagnosis",res)
if __name__=="__main__":diagnose()
