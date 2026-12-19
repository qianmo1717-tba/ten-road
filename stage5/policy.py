"""Two-stage receding horizon. Policy receives current observations, never RNG or future state."""
import sys
from pathlib import Path
from collections import defaultdict
from geometry import ACTIONS, W, advance, adjacency, on, scan, gate, lanes

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'stage4'/'handoff42'))
from snapshot import snapshot, ROLES
from adapter import PairedSession, base, WEIGHTS

ARMS=('M0','M1','M2')
DROP=.15


def observe(f,tick,seed,cut=False):
    b=f[0]
    def near(y,sign):
        g,i=min((((c.x-b.x)*sign-(c.length+b.length)/2,i) for i,c in f.items()
                 if i not in (0,1) and on(c,y) and (c.x-b.x)*sign>0),default=(200.,-1))
        return g,i,f[i].v-b.v if i!=-1 else 0.
    front,i,df=near(0,1)
    back,j,db=near(0,-1)
    lf,l,dlf=near(W,1)
    lb,r,dlb=near(W,-1)
    e=f[1]
    state=dict(v=b.v,a=b.a,kind='truck' if b.length>8 else 'car',front=front,back=back,
               df=df,db=db,lead_a=f[i].a if i>=0 else 0.,dx=e.x-b.x,half=(e.length+b.length)/2,
               lf=lf,lb=lb,dlf=dlf,dlb=dlb,lateral=b.y,vy=0.,width=b.width,lane='O',
               room=min(lf,lb)>0,cut=cut)
    row=dict(rec=seed,t=tick*5,target=0,ramp=1,front_id=i,rear_id=j,state=state)
    roster=[]
    for k,c in f.items():
        n=dict.fromkeys(ROLES,-1)
        n.update(left_alongside=[],right_alongside=[])
        if k==0:
            n.update(front=i,rear=j,left_front=l,left_rear=r)
            n['right_front' if e.x>=b.x else 'right_rear']=1
        roster.append(dict(recordingId=seed,frame=tick*5,trackId=k,laneletIds=lanes(c),
                           position_m=[c.x,c.y],heading_deg=0.,velocity_mps=[c.v,0.],
                           speed_mps=c.v,acceleration_mps2=c.a,length_m=c.length,
                           width_m=c.width,neighbors=n))
    return snapshot(row,roster,simulation=dict(scenario='local5',seed=seed),
                    entries=[(tick*5,6)] if cut else [])


def actions(f):
    return [dict(code=k,policy_type=k,speed=f[1].v+a,delay={'wait':2.,'defer':1.}.get(k,0.),
                 source='plan') for k,a in ACTIONS.items() if f[1].v+a>=0]


def best(windows,tick):
    # Prefer an early launch and larger minimum reserve; all constraints are hard.
    return max(((1.-.045*(t-tick)+.028*min(m,10.),w['pair'],t) for w in windows
                for t,m in w['options']), default=(0.,None,None))


def predict_options(f,tick,batch,arm,drop=DROP):
    if not 0<=drop<=1:
        raise ValueError('erasure probability')
    rows=[]
    for c in batch['candidates']:
        u=c['pre_action']
        code=u['code']
        a=ACTIONS[code]
        checked=gate(advance(f,5,a))
        row=dict(action=code,gate=checked,branches=[],ranking=[],score=None)
        rows.append(row)
        if checked!='ok' or c['status']=='failure':
            if c['status']=='failure':
                row['gate']='model_failure'
            continue
        pair_mass=defaultdict(float)
        payoff=0.
        missing=drop
        q={}
        for b in c['arms'][arm]['branches']:
            p=b['probability']
            if not p:
                continue
            mode=b['observation_value']
            q[mode]=p
            traj=c['target_response_paths'][mode]
            path=advance(f,5,a,traj)
            end=path[-1]
            # At t0 reserve a second for a fresh observation and replanning.
            aligned=advance(end,5)[-1] if tick==0 else end
            result=scan(aligned,10)
            wins=result['windows']
            if tick==0 and gate(advance(end,5))!='ok':
                wins=[]
            val,pair,t=best(wins,10)
            for key in {w['pair'] for w in wins}:
                pair_mass[key]+=p
            # The unknown branch uses geometry-only replanning, no inference.
            payoff+=p*val
            visible=classify(batch['snapshot']['state'],path,False)
            if visible=='?':
                missing+=(1-drop)*p
            else:
                assert visible==mode
            row['branches'].append(dict(pre=code,obs=mode,p=0. if visible=='?' else (1-drop)*p,post=b['posterior_after'],
                                        next='delay' if not pair else 'continue' if pair==adjacency(f)
                                        else 'switch',pair=pair,launch_tick=t,value=val,
                                        windows=[[w['pair'],w['first'],w['last']] for w in wins]))
        row['branches'].append(dict(pre=code,obs='?',p=missing,post=None,next='replan_geometry',pair=None))
        assert abs(sum(z['p'] for z in row['branches'])-1)<1e-9
        # Geometry is measured even for '?'. No information bonus.
        row.update(score=payoff-.022*a*a,probabilities=q,
                   ranking=sorted(pair_mass.items(),key=lambda kv:(-kv[1],kv[0])))
    return rows


def choose(rows):
    return max((r for r in rows if r['score'] is not None),key=lambda r:r['score'],default=None)


def classify(s,frames,erased):
    """Estimate from measured increments, never from simulator labels."""
    if erased:
        return '?'
    b,z=frames[0][0],frames[-1][0]
    a,forced=base.natural(s)
    dv=z.v-b.v-a
    if z.y-b.y>.5:
        return 'L'
    if abs(dv)<.16:
        return 'K'
    if not forced and dv<-.4 and frames[-1][1].x-z.x>s['dx']+.3:
        return 'Y'
    if not forced and dv>.3:
        return 'A'
    return '?'


def close(session,batch,u,mode,cut=False):
    ref=batch['snapshot']['ref']
    stamp=dict(ref=ref,end=ref['frame']+25)
    actual=dict(stamp,action=dict(u,source='executed'),final=True)
    obs=dict(stamp,code=u['code'],mode=mode,usable=mode!='?',source='observed',
             competing_entry=cut,available_frame=stamp['end'])
    return session.close(batch,u['code'],actual,obs)
