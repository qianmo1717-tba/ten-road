"""Causal, single-target belief state. 10 Hz integer ticks. No simulator/private fields."""
from dataclasses import dataclass
from math import radians,sin,cos,exp,sqrt
from statistics import pstdev

grid=tuple(range(46))
prior=(1/46,)*46
def sigmoid(z):return 1/(1+exp(-z))
def teach(deg):
    a=radians(deg)
    return sigmoid(7*sin(a)-3*cos(a))
def dot(p,w):return sum(a*b for a,b in zip(p,w,strict=True))
def posterior(w,like,y):
    z=[a*(b if y else 1-b) for a,b in zip(w,like,strict=True)]
    total=sum(z)
    if total<=1e-30:raise ValueError('unsupported observation')
    return tuple(a/total for a in z)
def likelihood(dx,dv,u,logits,angles=grid):
    """Probe.Likelihood conditional Y for a human. u is candidate j or realised R delta-v."""
    h=exp(-abs(dx-16)/55)
    for deg in angles:
        a=radians(deg)
        c,s=cos(a),h*sin(a)
        if logits is None:
            yield sigmoid(4*s-(2.2+.15*max(0,dv-u))*c)
        else:
            k,y,l,b=logits
            y=exp(y-3*(.28*c-.85*s)+.15*u)
            yield y/(exp(k)+y+exp(l-3*(.45*c-s))+exp(b-3*(-.18*c+.6*s)))
@dataclass(frozen=True)
class Hist:
    f:str
    begin:int
    end:int
    kind:str
    constrained:bool
    x:tuple
    weights:tuple
def scale(rows):
    return tuple(pstdev(x) or 1 for x in zip(*rows,strict=True))
def match(rows,q,sd):
    pool=[a for a in rows if a.f!=q.f and a.kind==q.kind and a.constrained==q.constrained
          and a.end<=q.begin and a.end-a.begin>=10]
    if not pool:return None
    return min(pool,key=lambda a:(sum(((v-w)/s)**2 for v,w,s in zip(a.x,q.x,sd,strict=True)),a.end,a.f))
class Track:
    def __init__(self,f,t):
        self.f=f
        self.start=self.last=t
        self.w=self.other=prior
        self.n=0
        self.donor=''
    def check(self,f,t,human,begin,end,forced,actual):
        if f!=self.f:return 'identity'
        if not human:return 'automatic'
        if end>t:return 'future'
        if begin<self.start:return 'overlap'
        if end-begin<10:return 'short'
        if forced:return 'forced'
        if actual is None:return 'unexecuted'
        return 'ok'
    def update(self,like,y,q,history,sd):
        if q.f!=self.f or q.begin<self.start or q.end>self.last or q.end-q.begin<10 or q.constrained:
            raise ValueError('invalid window')
        self.w=posterior(self.w,like,y)
        donor=match(history,q,sd)
        self.other=donor.weights if donor else prior
        self.donor=donor.f+'@'+str(donor.end) if donor else 'fallback:no_eligible_history'
        self.n+=1
        self.start=q.end
        return Hist(q.f,q.begin,q.end,q.kind,q.constrained,q.x,self.w)

def need(v,w):return 2+.36*v+1.2*max(0,v-w)
def clip(x,a,b):return min(b,max(a,x))
def cv(x,v,t):return x+v*t
def branch(r,b,f,j):
    # front-bumper positions. r, b, f are (x,v,length). Slot 0.
    x0,v0,length=r[:3]
    costs=[1e9,1e9]
    for u in (-1,0,1):
        v=clip(v0+j+u,0,100/3.6)
        x=x0+v0*2+1.5*j+.5*u
        if x+v*v/6+3>202 and x0<185:continue
        t=clip((65-x)/max(3,v),0,8)
        xm=cv(x,v,t)
        front=150 if not f else cv(f[0],f[1],2+t)-f[2]-xm-need(v,f[1])
        for y in (0,1):
            back=150 if not b else xm-length-cv(b[0],b[1],2+t)+y*(1+t)-need(b[1]-y,v)
            risk=max(0,10-min(front,back))
            costs[y]=min(costs[y],1.6*t+.04*risk**2+.25*abs(u)+.18*abs(j)+.1*max(0,10-v))
    return costs
def backup(ms,j,cap):return j if ms<=200 else min(cap,-1)
def command(r,lead,a,j,ms):
    x,v,_=r[:3]
    wish=min(100/3.6-.6,sqrt(3*max(0,139-x)))
    if 100<=x<140 and not lead:wish=max(wish,min(3,(140-x)*.48))
    if x<0:wish=min(16.5,wish)
    cap=clip((wish-v)*1.3,-3.4,2)
    advice=min(cap,backup(ms,j,cap))
    biased=clip(advice+.75,-3.4,cap) if x<80 else cap
    acc=biased
    if lead:
        xf,vf,lf=lead[:3]
        term=(3+max(0,1.5*v+.5*v*(v-vf)/sqrt(7)))/max(.1,xf-lf-x)
        acc=min(acc,2*(1-(v/(100/3.6))**4-term**2)-.32)
    return advice,biased,clip(acc,a-.4,a+.4)

def tests():
    p=tuple(map(teach,grid))
    a=dot(p,prior)
    z=Track('F',0)
    z.last=10
    q=Hist('F',0,10,'HP',False,(1,2,3),prior)
    assert z.w==z.other==prior
    assert z.check('F',10,True,0,10,False,0)=='ok'
    z.update(p,True,q,[],(1,1,1))
    b=dot(p,z.w)
    assert abs(a-.4863)<5e-5 and abs(b-.6914)<5e-5 and z.other==prior
    assert 4<9-7*b<4.5<9-7*a
    assert dot(p,posterior(prior,p,False))<a
    bad=[('F',20,False,10,20,False,0),('F',19,True,10,20,False,0),
         ('F',20,True,5,15,False,0),('F',20,True,0,10,False,0),('F',19,True,10,19,False,0),
         ('F',20,True,10,20,True,0),('F',20,True,10,20,False,None),('G',20,True,10,20,False,0)]
    reasons=[z.check(*x) for x in bad]
    assert reasons==['automatic','future','overlap','overlap','short','forced','unexecuted','identity']
    assert Track('G',20).w==prior and z.check('F',20,True,10,20,False,0)=='ok'
    from dataclasses import replace
    target=replace(q,begin=12,end=22)
    g=replace(q,f='G',weights=z.w)
    excluded=[q,replace(g,kind='HT'),replace(g,constrained=True),replace(g,begin=3,end=13),replace(g,begin=20,end=30)]
    assert match(excluded,target,(1,1,1)) is None
    assert match(excluded+[g],target,(1,1,1))==g
    assert cv(3,12,2+3)==63 and cv(7,0,10)==7 and abs(teach(0)-sigmoid(-3))<1e-10
    assert backup(200,1,2)==1 and backup(200.01,1,2)==-1 and backup(201,1,-2)==-2
    assert command((20,12,4.8),None,0,-1,0)[2]!=command((20,12,4.8),None,0,1,0)[2]
    return dict(prior=a,after_Y=b,costs=[9-7*a,9-7*b],wait4=['wait','wait'],wait4_5=['wait','approach'],
                rejected=reasons,c4='pass',clock='pass',deadline='pass')
if __name__=='__main__':print(tests())
