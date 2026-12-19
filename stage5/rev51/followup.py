"""Supplementary investigation after opening new results. Keep original failures."""
import json
from collections import Counter
from audit import HERE, OUT, fleet, save, simulate, compare, step, on, adjacency, margin
from geometry import DT


def replay(r, following):
    # Fixed ego replay from t=2. No outcome or stop flag enters the follower rule.
    f = fleet(r['decision_state'])
    hits, violations = [], []
    t = round(5*r['selected']['launch_s']) if r['selected'] else 999
    active = False
    for j,_,x,v,y,*_ in r['path'][10:]:
        lead, rear = f[0], f[3]
        gap = lead.x-rear.x-(lead.length+rear.length)/2
        closing = rear.v-lead.v
        acc = 0.
        if following and on(lead) and gap>0 and closing>0 and gap<=2+.36*rear.v+closing**2/4+closing*DT:
            acc = -min(2.,closing/DT)
            active = True
        f = {i:step(c,acc if i==3 else 0.) for i,c in f.items()}
        f[1] = f[1]._replace(x=x,y=y,v=v)
        if j>=t:
            sel = r['selected']
            if (adjacency(f)!=(sel['front_id'],sel['rear_id']) or
                any(margin(f[1],c)<0 for i,c in f.items() if i!=1 and on(c))):
                violations.append(j)
        for k,c in f.items():
            for l,d in f.items():
                if k<l and abs(c.y-d.y)<(c.width+d.width)/2 and abs(c.x-d.x)<(c.length+d.length)/2:
                    hits.append([j,k,l])
    return dict(first=hits[0] if hits else None, hits=len(hits), changed=active,
                reservation_errors=len(violations), loss3_m=r['decision_state']['3'][1]+
                r['decision_state']['3'][2]*(len(r['path'])-10)/5-f[3].x)


def main():
    cases, totals, detail, trucks = {}, Counter(), {}, Counter()
    with (OUT/'new.jsonl').open('rb') as fp:
        for line in fp:
            event = json.loads(line)
            runs = event['runs']
            r = runs['M2']
            group = 'truck' if r['initial']['0'][4]>8 else 'car'
            trucks[group]+=1
            trucks[group+'_rescued']+=int(bool(r['plan']))
            a,b = replay(r,False),replay(r,True)
            totals['runs']+=1
            totals['baseline_hits']+=a['hits']
            totals['follow_hits']+=b['hits']
            totals['follow_changed']+=int(b['changed'])
            totals['follow_lost_distance_m']+=b['loss3_m']
            totals['follow_reservation_errors']+=b['reservation_errors']
            if a['hits'] or b['hits'] or b['reservation_errors']:
                cases[r['seed']]=dict(original=a,follow=b,status=r['status'],
                    state=r['decision_state'],other_arms={k:replay(z,False)['first'] for k,z in runs.items()})
            if compare(runs['M1'],r)['first_diff_s'] is not None:
                hidden=[simulate(r['seed'],arm,drop=1.) for arm in ('M1','M2')]
                detail[r['seed']]=dict(masked=compare(*hidden),
                    runs={k:{key:runs[k][key] for key in ('initial','history','path','scan','status',
                        'recovery_audit','decision_state')} for k in ('M1','M2')})
    assert totals['runs']==2048
    save(HERE/'followup.json',dict(totals=totals,cases=cases,control=detail,by_target=trucks))
    print(totals,trucks)


if __name__=='__main__':
    main()
