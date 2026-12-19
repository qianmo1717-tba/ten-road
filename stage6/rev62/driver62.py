"""One simulation, one belief store. No access to future demand or trajectories."""
from time import perf_counter
from config62 import POLICIES
from traffic61 import feedback_room,request as guard_request
from guard import W,stop_room,integrate,PERIOD,AMAX,BRAKE,RESERVE,margin,adjacent,on
from queue52 import queue
from response import Online,base


def target_state(f,e,b,cut):
    def near(y,sign):
        dist,c=min((((c.x-b.x)*sign-(c.length+b.length)/2,c)
                    for c in f.values() if c.id not in (e.id,b.id) and on(c,y)
                    and (c.x-b.x)*sign>0),default=(200.,None))
        return dist,c.v-b.v if c else 0.,c.a if c else 0.
    front,df,lead=near(0,1)
    back,db,_=near(0,-1)
    lf,dlf,_=near(W,1)
    lb,dlb,_=near(W,-1)
    return dict(v=b.v,a=b.a,kind='truck' if b.length>=8 else 'car',front=front,back=back,
                df=df,db=db,lead_a=lead,dx=e.x-b.x,half=(e.length+b.length)/2,lf=lf,lb=lb,
                dlf=dlf,dlb=dlb,lateral=b.y,vy=0.,width=b.width,lane='O',room=min(lf,lb)>0,cut=cut)


def step_speed(e,desired,upper=AMAX):
    # Two jerk-limited physical steps. Never accelerate past a lower simulator speed limit.
    a=max(-BRAKE,min(upper,(desired-e.v)/.6))
    j=max(-4.,min(4.,(a-e.a)/.4))
    d=e
    for _ in range(PERIOD):
        d=integrate(d,j)[0]
    return d.v


def select(e,front,b,u,forecast):
    # One-second expected gap deficit. This proxy never authorizes lane changes.
    v=u['speed']
    g=e._replace(x=e.x+.5*(e.v+v),v=v)
    z=front._replace(x=front.x+front.v)
    cost=.12*(v-e.v)**2+max(0,2-margin(g,z))**2
    branches=[(1.,b.x+b.v,b.v)]
    if forecast and forecast['status']!='failure':
        branches=[(w['prob'][2],b.x+w['points'][-1][1],w['points'][-1][3])
                  for w in forecast['paths'].values()]
    for p,x,speed in branches:
        rear=b._replace(x=x,v=speed)
        slack=margin(g,rear) if g.x>rear.x else -abs(g.x-rear.x)-5
        cost+=p*max(0,2-slack)**2
    return cost


class Driver:
    def __init__(self,arm,seed):
        self.cfg=POLICIES[arm]
        self.seed=seed
        self.model=Online()
        self.windows={}
        self.updates=[]
        self.order=[]
        self.rev=0
        self.requested={}
        self.releases=[]


    def close(self,n,f,lanes):
        for i,w in list(self.windows.items()):
            j=w['target']
            if i not in f or j not in f or lanes[i]!='A_0' or not on(f[j]) or adjacent(f,i)!=w['pair']:
                self.updates.append(dict(n=n,i=i,j=j,reason='changed_identity_or_lane'))
                del self.windows[i]
                continue
            e,b=f[i],f[j]
            w['speeds'].append(e.v)
            w['obs'].append(dict(xy=[b.x,b.y],v=b.v,ramp=[e.x,e.y],
                lane='O' if abs(b.y)<.02 else 'transition',clear=e.x-b.x-w['s']['half']))
            if n!=w['n']+5:
                continue
            obs,why=base.labels(dict(state=w['s'],future=w['obs'],cuts=w['s']['cut']))
            speed=sum(w['speeds'])/5
            actual=dict(code='realized',speed=speed,delay=0.)
            log=self.model.belief.observe(w['key'],w['n']*5,n*5,w['s'],w['u'],actual,
                    obs,self.model.weights,usable=obs!='?' and not w['override'])
            self.updates.append(dict(n=n,i=i,j=j,obs=obs,classification=why,action_mean=speed,
                      prior=log['before'],posterior=log['posterior'],reason=log['reason']))
            del self.windows[i]

    def approach(self,r,n,e,f,types):
        pair=adjacent(f,e.id)
        if None in pair or not pair[1].startswith('M') or not types[pair[1]][0].endswith('H'):
            return
        front,b=[f[j] for j in pair]
        if abs(b.y)>.02 or e.x-b.x>65:
            return
        key=('sumo62',self.seed,b.id)
        s=target_state(f,e,b,bool(r.get('veto')))
        opts=[dict(code=str(z),speed=e.v+z,delay=0.) for z in self.cfg['candidate_offsets']]
        modes=self.model.forecast(key,s,opts) if self.cfg['multimode_controller'] else [None]*len(opts)
        scores=[select(e,front,b,u,m) for u,m in zip(opts,modes)]
        best=min(range(len(scores)),key=scores.__getitem__)
        u=opts[best]
        r.update(scores=scores,chosen=u['code'],rear=b.id,action='approach',target=step_speed(e,u['speed']))
        if modes[best]:
            r.update(prior=self.model.belief.get(key).tolist(),prob=modes[best]['probabilities'][2])
            if e.id not in self.windows:
                self.windows[e.id]=dict(n=n,key=key,target=b.id,pair=pair,s=s,u=u,
                                        speeds=[],obs=[],override=False)

    def head(self,n,f,lanes,types,e):
        i=e.id
        r=dict(n=n,id=i,role='head',launch=0,target=None,action='monitor',reason='monitor')
        if not -BRAKE<=e.a<=AMAX:
            return dict(r,reason='outside_accel')
        safety_time=perf_counter()
        room=min(stop_room(e),feedback_room(e))
        r.update(room=room,immediate=min(stop_room(e,0),feedback_room(e,0)))
        r['reserve_ms']=(perf_counter()-safety_time)*1000
        if lanes[i]=='R_0':
            return r
        shifted=abs(e.y+W)>.02
        if i in self.requested and not shifted and n-self.requested[i]>=5:
            self.releases.append(dict(n=n,id=i,reason='no_lateral_onset_reselect'))
            del self.requested[i]
        if not shifted and i not in self.requested and e.v>=5:
            old=guard_request(n,f,lanes,types,set())
            if old:
                assert old['id']==i
                r.update(old)
                r['room']=room
                if old.get('proposal')=='defer' and room>max(35,RESERVE+2.8*e.v) and not old.get('veto'):
                    self.approach(r,n,e,f,types)
        if r['launch']:
            self.requested[i]=n
        # Reserve travel for the nominal lateral transition. Keep controlling speed
        # through low speed and first straddling instead of releasing at 5 m/s.
        length=267.5-e.x-e.length/2
        if not shifted and not r['launch'] and room<RESERVE+2.8*e.v:
            cap=max(0.,(length-3.)/3.6)
            desired=step_speed(e,min(cap,e.v-.7))
            if room<RESERVE:
                desired=step_speed(e,0.)
            r.update(action='buffer',target=min(desired,r['target']) if r['target'] is not None else desired)
        elif shifted or i in self.requested and not r['launch'] or e.v<5:
            r.update(action='track',target=step_speed(e,min(e.v+0.4,max(0.,length/2.8))))
        if r.get('failed'):
            r.update(action='minimum_risk',launch=0,target=step_speed(e,0.))
        return r

    def cycle(self,n,f,lanes,types):
        self.close(n,f,lanes)
        qf={i:c for i,c in f.items() if i[0]=='R' and lanes[i][0] in 'RA' and on(c,-W)}
        order=sorted(qf,key=lambda i:-qf[i].x)
        if order[:2]!=self.order[:2]:
            self.rev+=1
            if self.order and self.order[:1]!=order[:1]:
                old=self.order[0]
                self.releases.append(dict(n=n,id=old,reason='cleared' if old in f and not on(f[old],-W)
                                          else 'order_changed_or_lost'))
            self.order=order
        q=queue(qf,order,self.rev,n*2,self.seed)
        for v in q['entries']:
            v['type']=types[v['id']][0]
            v['kind']='truck' if v['type'].endswith(('TA','TH')) else 'car'
        actions=[]
        for j,i in enumerate(order[:2]):
            c=f[i]
            if c.x<self.cfg['activation_m'] or not types[i][0].endswith('A'):
                continue
            if j==0:
                r=self.head(n,f,lanes,types,c)
            elif (self.cfg['pre'] and -BRAKE<=c.a<=1 and abs(c.y+W)<.02 and c.v>0
                    and min(stop_room(c),feedback_room(c))>RESERVE+3*c.v):
                lead=f[order[0]]
                desired=min(c.v+.6,lead.v+.3*margin(lead,c),16. if lanes[i]=='R_0' else 25.)
                r=dict(n=n,id=i,role='second',action='pre',target=step_speed(c,max(0.,desired),1.),
                       reason='waiting',launch=0)
            else:
                continue
            r.update(version=self.rev,x=c.x,v=c.v,a=c.a,lane=lanes[i],y=c.y)
            actions.append(r)
        assert sum(r['launch'] for r in actions)<=1
        assert all(not r['launch'] or r['id']==order[0] for r in actions)
        return q,actions
