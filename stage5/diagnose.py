"""Post-freeze diagnostics. Do not pool development, independent and selected examples."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import random
from run import HERE, OUT, SETS, save, encode
from experiment import play, compare, world, scene
from geometry import ACTIONS, advance, scan, gate, adjacency, handoff, exit_path, union
from policy import actions, observe, PairedSession, base
from example import two_gaps


def interventions(seed):
    f=scene(seed)
    s=observe(f,0,seed)
    batch=PairedSession().forecast(s,actions(f))
    rng=random.Random(seed+10**6)
    draw=rng.random(),rng.random(),rng.uniform(-.07,.07)
    result={}
    for c in batch['candidates']:
        u=c['pre_action']
        k=u['code']
        path=c['target_response_paths'].get('K')
        if path is None or gate(advance(f,5,ACTIONS[k]))!='ok':
            continue
        fix=advance(f,5,ACTIONS[k],path)[-1]
        noisy=world(f,u,c,draw)[-1]
        def windows(g):
            p=advance(g,5)
            if gate(p)!='ok':
                return []
            return [(w['pair'],w['first'],w['last']) for w in scan(p[-1],10)['windows']]
        result[k]=dict(pY=c['arms']['M1']['branches'][1]['probability'],
                       response=noisy[0],fixed=windows(fix),reactive=windows(noisy))
    ref=result['hold']
    counts=Counter()
    for k,v in result.items():
        counts[k+'_n']+=1
        counts[k+'_pY']+=v['pY']
        counts[k+'_fixed_available']+=bool(v['fixed'])
        counts[k+'_reactive_available']+=bool(v['reactive'])
        counts[k+'_response_changed']+=v['response']!=ref['response']
        counts[k+'_fixed_changed']+=v['fixed']!=ref['fixed']
        counts[k+'_reactive_changed']+=v['reactive']!=ref['reactive']
    return counts


def inspect(split):
    counts=Counter()
    cases=[]
    with (OUT/(split+'.jsonl')).open() as fp:
        for line in fp:
            z=json.loads(line)
            l,r=z['runs'][1:]
            if z['M1_M0']['gain_s']<0:
                cases.append(r['seed'])
            if len(l['history'])<2 or not l['history'][1].get('rows'):
                counts['no_second_model']+=1
                continue
            x,y=l['history'][1],r['history'][1]
            assert x.get('observed')==y.get('observed') or z['M2_M1']['first_diff_s'] is not None
            def vals(h):
                return {a['action']:a for a in h['rows'] if a['score'] is not None}
            a,b=vals(x),vals(y)
            counts['common_second']+=1
            if 'hold' in a:
                counts['hold_checked']+=1
                diff=b['hold']['probabilities'].get('Y',0)-a['hold']['probabilities'].get('Y',0)
                counts['py_rise']+=diff>1e-10
                counts['py_fall']+=diff< -1e-10
            counts['any_rank_change']+=any([p[0] for p in a[k]['ranking']]!=[p[0] for p in b[k]['ranking']] for k in a)
            counts['multi_pair']+=any(len(v['ranking'])>1 for v in a.values())
            counts['score_changed']+=any(abs(v['score']-b[k]['score'])>1e-10 for k,v in a.items())
            counts['no_expected_window']+=all(not v['ranking'] for v in a.values())
    return dict(counts=counts,negative_M1_M0=cases)


def example_set():
    cases={}
    for label,seed in [('success',3),('switch',1),('failure',0),('boundary',11252)]:
        runs=[play(seed,k) for k in ('M1','M2')]
        for run in runs:
            run['initial_pair']=adjacency(run['initial'])
            run['fallback_at_decision']=exit_path(run['decision_state'])
            for h in run['history']:
                for a in h.get('rows',[]):
                    if a['action']!=h['pre']:
                        a.pop('branches',None)
        cases[label]=dict(pair=compare(*runs),runs=runs)
    return cases


def do():
    with ProcessPoolExecutor(max_workers=4) as pool:
        effects=Counter()
        for d in pool.map(interventions,SETS['dev'],chunksize=4):
            effects.update(d)
    cases=example_set()
    assert cases['boundary']['pair']['gain_s']==-.2
    missing=compare(play(11252,'M1',drop=1),play(11252,'M2',drop=1))
    assert missing['first_diff_s'] is None
    (HERE/'examples.json').write_bytes((encode(cases)+'\n').encode())
    weights=[two_gaps(p) for p in (.30,.55,9/14,.75)]
    result=dict(controls=effects,threshold=weights,erasure_boundary=missing,
                audit={k:inspect(k) for k in SETS})
    print(encode(result))
    save(HERE/'diagnostics.json',result)


if __name__=='__main__':
    do()
