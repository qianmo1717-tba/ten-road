"""7.6 US-101 rotating test periods. No test-based model selection."""
import numpy as np,torch as t,torch.nn as nn,time,json,hashlib,csv,copy,ast
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from sklearn.mixture import GaussianMixture
t.set_num_threads(2)
ds=[np.load('private/fold%d.npz'%j) for j in range(3)]
p=np.concatenate([np.full(len(d['F']),i) for i,d in enumerate(ds)])
def col(n):return np.concatenate([d[n] for d in ds])
X,y,F,R,T,m,o,tr,forced=map(col,'X y F R t mask off traj forced'.split())
unknown=[ast.literal_eval(x[x.index('{'):x.index('}')+1])['?'] for x in Path('../extract.log').read_text(encoding='utf-8-sig').splitlines() if '{' in x]
def ft(x):return t.as_tensor(x,dtype=t.float32)
weights=Path('weights');weights.mkdir(exist_ok=True)
class Net(nn.Module):
 def __init__(self,kind,out):
  super().__init__();self.kind=kind
  if kind=='MLP':self.back=nn.Sequential(nn.Flatten(),nn.Linear(380,64),nn.GELU(),nn.Dropout(.1))
  elif 'GRU' in kind:self.back=nn.GRU(19,64,batch_first=True)
  elif 'Transformer' in kind:
   self.emb=nn.Linear(19,64);self.pos=nn.Parameter(t.randn(1,20,64)*.02)
   self.back=nn.TransformerEncoder(nn.TransformerEncoderLayer(64,4,128,.1,batch_first=True),2)
  else:self.back=nn.Sequential(nn.Flatten(),nn.Linear(380,64,bias=False))
  self.head=nn.Linear(64,out)
 def forward(self,x):
  if 'Transformer' in self.kind:return self.head(self.back(self.emb(x)+self.pos)[:,-1])
  if 'GRU' in self.kind:return self.head(self.back(x)[0][:,-1])
  return self.head(self.back(x))
class VAE(nn.Module):
 def __init__(self):
  super().__init__();self.enc=nn.Sequential(nn.Linear(21,32),nn.ReLU(),nn.Linear(32,8));self.dec=nn.Sequential(nn.Linear(15,32),nn.ReLU(),nn.Linear(32,10))
 def forward(self,x,r):
  a,b=self.enc(t.cat([x,r],1)).chunk(2,1);b=b.clamp(-8,6)
  return (self.dec(t.cat([x,a+t.randn_like(a)*t.exp(.5*b)],1))-r).square().mean()+.05*(a.square()+b.exp()-b-1).mean()
def tensorhash(x):return hashlib.sha256(np.array(x,dtype=np.int64).tobytes()).hexdigest()
out=open('offline.csv','w',encoding='utf-8-sig',newline='');writer=csv.writer(out)
writer.writerow(Path('plan76b/offline_empty.csv').read_text(encoding='utf-8-sig').strip().split(',')+['masked_truth','n_train','n_valid','epoch','coverage90_long','gap_brier'])
def score(task,name,seed,pred,ms,cp,ep,cover='',gap=''):
 def mean(x):return np.average(x,weights=w)
 a=['']*6;ade=fde=''
 if task!='T06':
  prob=pred[:,1];truth=y[test]==1;hit=pred[np.arange(len(test)),y[test] if task=='T04' else truth.astype(int)]
  bins=(prob*10).astype(int).clip(0,9);ece=sum(abs(((prob-truth)*w*(bins==i)).sum()) for i in range(10))/w.sum()
  a=[mean((prob-truth)**2),sum((prob>=.5)&forced[test]),forced[test].sum(),mean(-np.log(np.clip(hit,1e-9,1))),ece,'']
 else:
  e=np.linalg.norm(tr[test]-pred,axis=2);ade=mean(e.mean(1));fde=mean(e[:,-1])
 writer.writerow([task,fold,name,seed,sh,len(set(F[test])),len(test),unknown[fold],*a[:5],ade,fde,ms,cp,int(sum(~m[test,y[test]])),len(train),len(val),ep,cover,gap]);out.flush()
 print(fold,name,seed,ep,a[0],ade,flush=True)
def trainmodel(model,loss,seed,name):
 opt=t.optim.AdamW(model.parameters(),lr=.001)
 rng=np.random.default_rng(seed);best=np.inf
 for epoch in range(60):
  model.train()
  for b in np.array_split(rng.permutation(train),int(np.ceil(len(train)/64))):
   opt.zero_grad();loss(b).backward();opt.step()
  model.eval()
  with t.no_grad():v=loss(val).item()
  if v<best-1e-6:best,keep,ep=v,copy.deepcopy(model.state_dict()),epoch
  if epoch-ep>=8:break
 model.load_state_dict(keep);cp=weights/f'{fold}_{name}_{seed}.pt';t.save(keep,cp);return str(cp),ep+1
def run(task,name,seed):
 t.manual_seed(seed);binary=task=='T03'
 if name=='LR':
  clf=LogisticRegression(max_iter=1000).fit(z[train].flatten(1).numpy(),y[train]==1)
  cp=weights/f'{fold}_LR.npz';np.savez(cp,coef=clf.coef_,bias=clf.intercept_);ep=0
  def infer(q):return clf.predict_proba(z[q].flatten(1).numpy())
 else:
  model=Net(name,2 if binary else 4)
  def pred(q):
   logits=model(z[q])
   if binary:return logits.softmax(1)
   if 'SVO' in name:return (logits[:,None,:]+off[q]).masked_fill(~mask[q,None,:],-1e8).softmax(-1).mean(1)
   return logits.masked_fill(~mask[q],-1e8).softmax(1)
  def loss(q):return nn.functional.nll_loss(pred(q).clamp(min=1e-9).log(),target[q] if not binary else (target[q]==1).long())
  cp,ep=trainmodel(model,loss,seed,task+name)
  def infer(q):return pred(q).numpy()
 with t.no_grad():
  pr=infer(test);tm=[]
  for i in test[:64]:
   a=time.perf_counter();infer([i]);tm.append((time.perf_counter()-a)*1000)
 score(task,name,seed,pr,np.percentile(tm,95),cp,ep)
def trajtask():
 # Diagnostic conditional on the observed response class. Never fed back to a controller.
 timegrid=np.arange(1,6)/5;cv=np.zeros_like(tr);cv[:,:,0]=X[:,-1,0,None]*timegrid
 ca=cv.copy();ca[:,:,0]+=.5*X[:,-1,1,None]*timegrid**2
 resid=(tr-cv).reshape(len(y),10)
 ctx=np.c_[z[:,-1,[0,1,7,9,13,14,15]].numpy(),np.eye(4)[y]]
 gap=X[test,-1,9]+X[test,-1,7];thr=2+.36*X[test,-1,0]+.5*(X[test,-1,4]+X[test,-1,11])
 def metrics(name,seed,draw,cp='',ep=0):
  pr=draw.mean(1);lo,hi=np.percentile(draw[:,:,-1,0],[5,95],axis=1)
  observed=tr[test,-1,0]-cv[test,-1,0];cover=np.mean((lo<=tr[test,-1,0])&(hi>=tr[test,-1,0]))
  prob=(gap[:,None]-(draw[:,:,-1,0]-cv[test,None,-1,0])>=thr[:,None]).mean(1)
  score('T06',name,seed,pr,'',cp,ep,cover if draw.shape[1]>1 else '',np.mean((prob-(gap-observed>=thr))**2))
 for name,a in [('CV',cv),('CA',ca)]:metrics(name,0,a[test,None])
 for seed in [11,23,47]:
  g=GaussianMixture(4,reg_covar=.005,random_state=seed,max_iter=200).fit(np.c_[ctx[train],resid[train]])
  from scipy.stats import multivariate_normal
  from scipy.special import softmax
  xx=ctx[test];logs=[];draw=[];rng=np.random.default_rng(seed)
  for a,b,c in zip(g.means_,g.covariances_,g.weights_):
   v=b[:11,:11];B=np.linalg.solve(v,b[:11,11:]);mu=a[11:]+(xx-a[:11])@B
   logs.append(np.log(c)+multivariate_normal.logpdf(xx,a[:11],v))
   draw.append(mu[:,None]+rng.multivariate_normal(np.zeros(10),b[11:,11:]-b[11:,:11]@B,(len(test),100)))
  pp=softmax(np.stack(logs,1),axis=1);cat=(rng.random((len(test),100,1))>pp.cumsum(1)[:,None]).sum(2).clip(0,3)
  v=np.array(draw)[cat,np.arange(len(test))[:,None],np.arange(100)].reshape(len(test),100,5,2)
  cp=weights/f'{fold}_GMR_{seed}.npz';np.savez(cp,means=g.means_,cov=g.covariances_,weights=g.weights_)
  metrics('GMR',seed,v+cv[test,None],cp)
  t.manual_seed(seed);model=VAE();u=ft(ctx);r=ft(resid);cp,ep=trainmodel(model,lambda q:model(u[q],r[q]),seed,'CVAE')
  with t.no_grad():v=model.dec(t.cat((u[test,None].expand(-1,100,-1),t.randn(len(test),100,4)),-1)).numpy().reshape(len(test),100,5,2)
  metrics('CVAE',seed,cv[test,None]+v,cp,ep)
off=ft(o);mask=t.tensor(m);target=t.tensor(y,dtype=t.long)
for fold in range(3):
 test=np.where(p==fold)[0];va=[];train=[]
 for j in range(3):
  if j==fold:continue
  idx=np.where(p==j)[0];v=idx[T[idx]>=np.quantile(T[idx],.8)];u=idx[T[idx]<T[v].min()-30]
  forbidden=set(F[v])|set(R[v]);u=[i for i in u if F[i] not in forbidden and R[i] not in forbidden]
  assert not (set(F[u])|set(R[u])) & forbidden and max(T[u])+30<min(T[v]);train.extend(u);va.extend(v)
 train,val=np.array(train),np.array(va);sh=tensorhash(np.r_[train,-1,val,-1,test])
 _,idn,n=np.unique(F[test],return_inverse=True,return_counts=True);w=1/n[idn]
 mu=X[train].mean((0,1));sd=X[train].std((0,1)).clip(1e-6);z=ft(np.clip((X-mu)/sd,-6,6))
 np.savez(weights/f'{fold}_scale.npz',mu=mu,sd=sd)
 run('T03','LR',0);run('T04','SVO',11);trajtask()
 for s in (11,23,47):
  for model in ('MLP','GRU','Transformer'):run('T03',model,s)
  for model in ('Transformer','SVO_GRU','SVO_Transformer'):run('T04',model,s)
out.close()
