"""Repeatable regression + fresh local verification. Timings live separately."""
import csv
import json
import hashlib
import platform
import os
from time import perf_counter
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from bridge import HERE, measured
from motion import reference, inspect, retreat, project, W, BRAKE
from revision import simulate
from experiment import play
from run import save, encode

HISTORY = (551058,551455,551769,551987,552377,552455)
NEW = range(562000,562512)
ARMS = ('M0','M1','M2')
OUT = HERE.parents[1]/'work'/'s52'


def assess(r,detail=False):
    frames,launch = reference(r)
    sel = r['selected']
    pair = (sel['front_id'],sel['rear_id']) if sel else None
    check = inspect(frames,0,launch,pair)
    exits = [retreat(frames,launch,k,detail) for k in range(16)] if sel else []
    fail = [x['k'] for x in exits if x['failure']]
    early = [k for k in fail if k<15]
    reasons = list(check['violations'])
    if not sel:
        reasons.append('no_window')
    if early:
        reasons.append('withdrawal_unavailable')
    if sel and 15 in fail:
        reasons.append('post_completion_return_unavailable')
    backup = None
    if reasons:
        # Counterfactual at the decision instant, never a command issued retroactively.
        f = frames[20]
        alt = project(f,20,max(100,20+int(f[1].v/.35)+2),lambda _: (-BRAKE,-W))
        backup = inspect(alt,20)
        backup['stopped'] = alt[-1][1].v<1e-7
        backup['usable_sampled'] = backup['stopped'] and not backup['violations']
    return dict(check=check,abort_from_progress=exits,failed=fail,reasons=reasons,
                backup=backup,allow_execution=False), frames


def run(item):
    split,seed,arm = item
    t0 = perf_counter()
    r = play(seed,arm[-2:]) if arm.startswith('old') else simulate(seed,arm)
    t1 = perf_counter()
    review,frames = assess(r)
    t2 = perf_counter()
    coast = inspect(reference(r,False)[0])
    check = review['check']
    first = min(check['first'].values(),key=lambda z:z['step'],default=None)
    candidate = r['selected']
    row = dict(split=split,seed=seed,arm=arm,steps=check['steps'],pairs=check['comparisons'],
        proposed=int(bool(candidate)),coast_hit=int('overlap' in coast['violations']),
        loss3_m=round(frames[20][3].x+frames[20][3].v*8-frames[100][3].x,6),
        loss0_m=round(frames[20][0].x+frames[20][0].v*8-frames[100][0].x,6),
        bad_progress='|'.join(map(str,review['failed'])),blocked='|'.join(review['reasons']),
        backup_ok=int(review['backup']['usable_sampled']) if review['backup'] else '',
        first_step=first['step'] if first else '',min_gap=round(check['minimum_gap_m'],6))
    for code in ('overlap','gap_under_2m','dynamic_gap','sweep_warning','changed_pair','reservation','road_end'):
        for key in ('samples','events','coarse'):
            row[code+'_'+key] = check['violations'].get(code,{}).get(key,0)
    if split=='regression':
        assert row['coast_hit']
    evidence = dict(row=row,review=review,first_state=measured(frames[first['step']],seed,first['step']) if first else None,
                    previous=measured(frames[first['step']-1],seed,first['step']-1) if first and first['step'] else None)
    return evidence,[(t1-t0)*1000,(t2-t1)*1000,(t2-t0)*1000]


def summarize(rows):
    c = Counter()
    for r in rows:
        c['runs']+=1
        for k,v in r.items():
            if k.endswith(('_samples','_events','_coarse')) or k in ('coast_hit','steps','proposed','pairs'):
                c[k]+=v
        c['blocked_return']+=int(bool(r['bad_progress']))
        c['return_before_end_failed']+=int(any(k and k!='15' for k in r['bad_progress'].split('|')))
        c['clean_reference']+=int(not r['blocked'])
        c['backup_rejected']+=int(r['backup_ok']==0)
        c['cases_with_violation']+=int(r['first_step']!='')
        c['loss0_m']+=r['loss0_m']
        c['loss3_m']+=r['loss3_m']
    return c


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    work = [('regression',n,a) for n in HISTORY for a in ARMS+('oldM1','oldM2')]
    work += [('mechanism',n,a) for n in (11252,553010) for a in ARMS]
    work += [('fresh',n,a) for n in NEW for a in ARMS]
    rows,times = [],[]
    issues = {}
    h = hashlib.sha256()
    with ProcessPoolExecutor(5) as pool,(OUT/'checks.jsonl').open('wb') as fp:
        for result,ms in pool.map(run,work,chunksize=4):
            row = result['row']
            rows.append(row)
            times.append([row['seed'],row['arm'],*ms])
            if row['first_step']!='':
                issues.setdefault(str(row['seed']),result)
            line = (encode(result)+'\n').encode()
            h.update(line)
            fp.write(line)
            if len(rows)%300==0:
                print(len(rows),flush=True)
    with (HERE/'events.csv').open('w',encoding='utf8',newline='') as fp:
        w = csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    with (OUT/'offline_ms.csv').open('w',newline='') as fp:
        csv.writer(fp).writerows(times)
    report = {split:{arm:summarize([r for r in rows if r['split']==split and r['arm']==arm])
                     for arm in (ARMS+('oldM1','oldM2') if split=='regression' else ARMS)}
              for split in ('regression','mechanism','fresh')}
    report['log_sha256'] = h.hexdigest()
    report['freeze'] = {p:hashlib.sha256((HERE/p).read_bytes()).hexdigest()
                        for p in ('check52.py','motion.py','bridge.py','protocol.md')}
    report['first_failure_by_seed'] = issues
    save(HERE/'summary.json',report)
    print(report['regression']['M2'],report['fresh']['M2'],list(issues))


if __name__=='__main__':
    main()
