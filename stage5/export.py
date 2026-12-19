"""Expand conditional windows for an individual synthetic query. Offline only."""
from geometry import (ACTIONS, advance, adjacency, scan, gate, exit_path, handoff, union, on)
from policy import PairedSession, actions, observe, base
from experiment import scene
from run import OUT, save


def expand(f,tick,seed):
    if f[0].progress:
        raise ValueError('track existing lateral motion before querying 4.2 again')
    snap=observe(f,tick,seed)
    batch=PairedSession().forecast(snap,actions(f))
    forced=base.natural(snap['state'])[1]
    plans={}
    for c in batch['candidates']:
        u=c['pre_action']
        k=u['code']
        for mode,points in c['target_response_paths'].items():
            prefix=advance(f,5,ACTIONS[k],points)
            status=gate(prefix)
            state=prefix[-1]
            check=scan(state,tick+5) if status=='ok' else dict(windows=[],audit=[],status='unchecked')
            plans[k,mode]=(prefix,check,status)
    rows=[]
    options=[]
    def available(k,m,pair,t):
        if (k,m) not in plans:
            return None
        return any(w['pair']==pair and w['first']<=t<=w['last'] for w in plans[k,m][1]['windows'])
    for (k,mode),(prefix,result,status) in plans.items():
        z=prefix[-1]
        alt=advance(z,8)
        for w in result['windows']:
            causes={}
            for t,_ in w['options']:
                labels=[]
                pair=w['pair']
                same=available(k,'K',pair,t)
                if same:
                    labels.append('natural')
                    if k!='hold' and available('hold','K',pair,t) is False:
                        labels.append('timing')
                if same is False and mode=='Y' and not forced and pair[1]==0:
                    labels.append('longitudinal')
                if mode=='L' and same is False and not on(alt[t-tick-5][0]):
                    labels.append('lateral')
                causes[t]=labels or ['other']
            record=handoff(z,tick+5,w,w['first'])
            record.update(origin_s=tick/5,pre=k,conditional=mode,causes_by_tick=causes,
                          prior_prefix=[[tick+j,g[1].x,g[1].v] for j,g in enumerate(prefix)],
                          origin_lanes=snap['roster'][1]['laneletIds'])
            options.append(record)
            rows.append(dict(event=seed,pair=pair,first=w['first'],last=w['last'],
                             labels=sorted({v for a in causes.values() for v in a}),variants=[k+'/'+mode]))
    return dict(ref=snap['ref'],conditional=options,unique=union(rows),raw=len(rows),
                checks={k+'/'+m:dict(prefix=status,search=r['status'],audit=r['audit'],
                                     exit_after_prefix=exit_path(p[-1])) for (k,m),(p,r,status) in plans.items()},
                allow_execution=False)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('seed',type=int)
    arg=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    save(OUT/f'conditional_{arg.seed}.json',expand(scene(arg.seed),0,arg.seed))
