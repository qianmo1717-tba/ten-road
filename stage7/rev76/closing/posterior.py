"""A05. Frozen held-period replay of observable responses. Does not score counterfactual actions."""
from pathlib import Path
exec(Path('fit.py').read_text(encoding='utf8').split("out=open('offline.csv'")[0])
from scipy.special import softmax
def replay(j,seed):
 d=ds[j];X,y,F,R,T,m,o,forced=[d[k] for k in 'X y F R t mask off forced'.split()]
 scaler=np.load(weights/f'{j}_scale.npz')
 z=ft(np.clip((X-scaler['mu'])/scaler['sd'],-6,6))
 model=Net('SVO_Transformer',4);model.load_state_dict(t.load(weights/f'{j}_T04SVO_Transformer_{seed}.pt',weights_only=True));model.eval()
 with t.no_grad():g=model(z).numpy()
 lk=softmax(np.where(m[:,None,:],g[:,None,:]+o,-np.inf),axis=-1)
 # Exact 22.5 degree offset by correcting the symmetric interpolation of sine and cosine.
 mid=softmax(np.where(m,g+(o[:,22]+o[:,23])/(2*np.cos(np.deg2rad(.5))),-np.inf),axis=-1)
 assert (np.diff(T)>=0).all()
 prior=np.ones(46)/46;hist={};donors={};outputs=[];same=0;ok=0;matched=0
 for i,who in enumerate(F):
  b=hist.get(who,prior);don=prior
  if who in hist:
   same+=1
   pool=[k for k in donors.values() if F[k]!=who and T[k]+10<=T[i] and X[i,-1,6]==X[k,-1,6] and (m[i,1:]==m[k,1:]).all()]
   if pool:
    match=min(pool,key=lambda k:float(np.sum((z[i,-1,[0,9,7,13]].numpy()-z[k,-1,[0,9,7,13]].numpy())**2)))
    don=hist[F[match]];matched+=1
  outputs.append([mid[i,1],lk[i,:,1].mean(),b@lk[i,:,1],don@lk[i,:,1]])
  if who not in hist:assert np.allclose(outputs[-1][1:],outputs[-1][1])
  if not forced[i] and m[i,y[i]] and m[i].sum()>1:
   if who in hist:assert T[donors[who]]+10<=T[i]
   a=b*lk[i,:,y[i]];hist[who]=a/a.sum();donors[who]=i;ok+=1
 pr=np.array(outputs);_,idn,n=np.unique(F,return_inverse=True,return_counts=True)
 scores=np.average((pr-(y==1)[:,None])**2,axis=0,weights=1/n[idn])
 return [j,seed,len(n),len(y),ok,same,matched,int(sum(abs(pr[:,1]-pr[:,2])>1e-6)),int(sum((pr[:,1]>=.5)!=(pr[:,2]>=.5))),*scores]
with open('posterior.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('fold seed tracks windows updated_rows prior_history donor_found changed_probability changed_class brier_C1 brier_C2 brier_C3 brier_C4'.split())
 for j in range(3):
  for s in [11,23,47]:w.writerow(replay(j,s));f.flush()
