"""Fit only E1. No held-out data required or read here."""
from collections import Counter
import json, hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from model import MODES,HERE,features,labels,screen

def fit():
    source=Path("work/s4/E1.jsonl")
    rows=list(map(json.loads,source.open()))
    groups=Counter()
    xy=[]
    for r in rows:
        k,reason=labels(r)
        groups[k+"_"+reason]+=1
        why,_=screen(r["state"],r["proxy"])
        if k=="?" or why[k]:continue
        xy.append((features(r["state"],r["proxy"])[0],[not why[m] for m in MODES],MODES.index(k)))
    x,mask,y=map(np.array,zip(*xy))
    target=np.eye(4)[y]
    def loss(w):
        W=w.reshape(-1,4)
        z=np.where(mask,x@W,-np.inf)
        norm=logsumexp(z,axis=1)
        nll=(norm-z[np.arange(len(x)),y]).sum()
        g=x.T@(np.exp(z-norm[:,None])-target)
        return nll+.5*w@w,g.ravel()+w
    result=minimize(loss,np.zeros(x.shape[1]*4),method="L-BFGS-B",jac=True,options={"ftol":1e-12,"maxiter":1000})
    assert result.success,result.message
    out=dict(version="4.0",n=len(rows),groups=groups,train_counts=target.sum(0).astype(int).tolist(),
             weights=result.x.reshape(-1,4).round(9).tolist())
    (HERE/"weights.json").write_bytes((json.dumps(out,indent=2)+"\n").encode())
    print(groups,out["train_counts"])
if __name__=="__main__":fit()
