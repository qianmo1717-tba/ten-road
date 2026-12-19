"""Development contrasts and guarded seed-pair bootstrap. Never pool demand levels."""
import math
import numpy as np


def contrast(name,policy,baseline,a,b):
    result=dict(seed_pair_id=name,policy_id=policy,paired_policy_id=baseline,
        paired_status='missing',reason='missing_run',D_flow=None,D_M=None,D_delay=None,
        safety='unchecked',formal=False)
    if a is None or b is None:
        return result
    reasons=[]
    for k in ('inputs','modes','cohort'):
        if not a.get(k) or a.get(k)!=b.get(k):
            reasons.append(k)
    for x in (a,b):
        if x['issues'] or x['M']['delay'] is None:
            reasons.append('incomplete_cohort')
        if any(row['balance'] or row['bad_ids'] for row in x['stock'].values()):
            reasons.append('stock')
    if reasons:
        return dict(result,paired_status='invalid',reason='|'.join(sorted(set(reasons))))
    dm=a['M']['passed']-b['M']['passed']
    dr=a['R']['passed']-b['R']['passed']
    fail=any(x['events'] or x['failures'] or x['collisions'] or x.get('api_failure')
             for x in (a,b))
    return dict(result,paired_status='complete',reason='safety' if fail else 'development_only',
            D_flow=6*(dm+dr),D_M=dm,D_delay=round(a['M']['delay']-b['M']['delay'],9),
            safety='failed' if fail else 'unchecked')


def simultaneous(x,reps=20000):
    arr=np.array(x,dtype=float)
    if arr.ndim!=2 or arr.shape[1]!=3 or len(arr)<30 or not np.isfinite(arr).all():
        raise ValueError('at least 30 complete finite triples required')
    rng=np.random.default_rng(620)
    sample=arr[rng.integers(len(arr),size=(reps,len(arr)))].mean(axis=1)
    q=.05/3
    bounds=[float(np.quantile(sample[:,i],p)) for i,p in enumerate((q,q,1-q))]
    checks=[bounds[0]>0,bounds[1]>=0,bounds[2]<=0]
    return dict(bounds=bounds,confidence=1-q,passes=dict(zip(
        ('total_flow','mainline_release','mainline_delay'),map(bool,checks))))


def evaluate(rows,registered,consumed):
    # IDs are seed numbers, never scenario x vehicle or independent control ticks.
    errors=[]
    seeds=[r.get('seed') for r in rows]
    if len(rows)<30 or len(set(seeds))!=len(rows): errors.append('count_or_duplicate')
    if not registered or set(seeds)!=set(registered) or set(seeds)&set(consumed):
        errors.append('unlocked_or_reused')
    if any(type(s) is not int for s in seeds): errors.append('invalid_seed')
    if len({r.get('demand_group') for r in rows})!=1 or any(not r.get('demand_group') for r in rows):
        errors.append('demand_group')
    if any(r.get('paired_status')!='complete' or r.get('policy_id')!='FULL_AP' or
           r.get('paired_policy_id')!='P3_AP' or not all(r.get(k) is True for k in
           ('formal','authority_verified','near_saturation','fresh')) for r in rows):
        errors.append('eligibility')
    if any(r.get('safety')!='passed' for r in rows): errors.append('safety')
    if any(any(type(r.get(k)) not in (float,int) or not math.isfinite(r[k])
           for k in ('D_flow','D_M','D_delay')) for r in rows):
        errors.append('missing_metric')
    if errors:
        return dict(status='blocked',reasons=errors,intervals='data_insufficient')
    result=simultaneous([[r['D_flow'],r['D_M'],r['D_delay']] for r in rows])
    return dict(status='pass' if all(result['passes'].values()) else 'fail',**result)
