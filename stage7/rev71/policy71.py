"""Paired ramp-head prototypes. Preserve the simulator's authority and all 6.2 gates."""
from scan71 import net,c
from driver62 import Driver,step_speed,target_state,adjacent,on,W,BRAKE,AMAX,margin
from config62 import POLICIES,match
from statistics import median

ARMS=('NO_PRE62','CV71','FIX71','POST71')
DEMAND=(6500,7000,7500)

def install():
    for a in ARMS[1:]:
        src='DET0' if a=='CV71' else 'NO_PRE62'
        POLICIES[a]=dict(POLICIES[src],policy_id=a,display_name=a,version='7.1',
            authority='auto ramp head only, speed and lateral request, native SUMO safety',
            safety='6.2 + queue speed matching, cut-in and rear veto',execution_entry='policy71.Driver71',
            svo_update='frozen' if a=='FIX71' else POLICIES[src]['svo_update'])
    for a in ARMS[1:]: match(POLICIES['POST71'],POLICIES[a])
    c.run62.Driver=Driver71

def conflict(e,b,t=1.5):
    return margin(e._replace(x=e.x+t*e.v),b._replace(x=b.x+t*b.v))

def rank(e,front,b,u,m):
    # Speed command proxy over one second then coast to the lane boundary.
    v=u['speed']
    g=e._replace(x=e.x+.5*e.v+v,v=v)
    h=front._replace(x=front.x+1.5*front.v)
    branches=[(1.,b)]
    if m and m['status']!='failure':
        branches=[]
        for path in m['paths'].values():
            _,dx,_,speed,_=path['points'][-1]
            branches.append((path['prob'][2],b._replace(x=b.x+dx+.5*speed,v=speed)))
    cost=.12*(v-e.v)**2
    for p,z in branches:
        if z.x<g.x<h.x:
            rear,lead=margin(g,z),margin(g,h)
            cost+=p*(max(0,2-rear)**2+max(0,2-lead)**2+.3*max(0,z.v-v)**2)
        else:
            cost+=p*(100+max(0,z.x-g.x,g.x-h.x)**2)
    return float(cost)

class Driver71(Driver):
    def approach(self,r,n,e,f,types):
        if self.cfg['policy_id']=='NO_PRE62':
            return super().approach(r,n,e,f,types)
        pair=adjacent(f,e.id)
        if None in pair or not pair[1].startswith('M') or not types[pair[1]][0].endswith('H'): return
        front,b=[f[i] for i in pair]
        if abs(b.y)>.02 or e.x-b.x>65: return
        key=('sumo71',self.seed,b.id)
        s=target_state(f,e,b,False)
        opts=[dict(code=str(z),speed=e.v+z,delay=0.) for z in self.cfg['candidate_offsets']]
        modes=self.model.forecast(key,s,opts) if self.cfg['multimode_controller'] else [None]*len(opts)
        scores=[rank(e,front,b,u,m) for u,m in zip(opts,modes)]
        best=min(range(len(scores)),key=scores.__getitem__)
        u=opts[best]
        r.update(scores=scores,chosen=u['code'],rear=b.id,action='approach',target=step_speed(e,u['speed']))
        if modes[best]:
            r.update(prior=self.model.belief.get(key).tolist(),prob=modes[best]['probabilities'][2])
            if self.cfg['svo_update']=='online' and e.id not in self.windows:
                self.windows[e.id]=dict(n=n,key=key,target=b.id,pair=pair,s=s,u=u,speeds=[],obs=[],override=False)

    def head(self,n,f,lanes,types,e):
        r=super().head(n,f,lanes,types,e)
        if self.cfg['policy_id']=='NO_PRE62' or r.get('failed') or not -BRAKE<=e.a<=AMAX: return r
        if abs(e.y+W)>.02 or e.id in self.requested and not r['launch']: return r
        if r['launch']:
            _,rear=adjacent(f,e.id)
            risky=[b.id for b in f.values() if b.id!=e.id and on(b,W) and b.y<W-.02
                    and min(conflict(e,b,t) for t in (1.,1.5,2.,3.))<0]
            if risky or rear and min(conflict(e,f[rear],t) for t in (1.,1.5,2.,3.))<2.:
                self.requested.pop(e.id,None)
                r.update(launch=0,action='veto71',risk71=risky,reason='cut_or_rear',
                         target=min(r['target'],step_speed(e,e.v)))
            else: return r
        # Avoid rushing into a stopped outer lane. Do not relax emergency braking.
        ahead=[b.v for b in f.values() if b.id[0]=='M' and on(b) and -10<b.x-e.x<100]
        if len(ahead)>=2 and e.x<160 and e.v>max(5.,median(ahead)+2.):
            target=step_speed(e,max(5.,median(ahead)+2.))
            if r['target'] is None or target<r['target']:
                r.update(action='pace71',target=target)
                if e.id in self.windows: self.windows[e.id]['override']=True
        return r
