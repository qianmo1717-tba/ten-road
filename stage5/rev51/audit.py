"""Read saved trajectories. Check physical records and counterfactual score bounds."""
from collections import Counter
import csv
import hashlib
import json
import random
import numpy as np
from trials import HERE, OUT, SETS, save, WEIGHTS
from revision import ERRORS, ACTIONS, simulate, observe, actions, PairedSession, world, terminal
from geometry import (Car, advance, adjacency, lanes, smooth, step, stopped, margin,
                      on, W, END, LATERAL, exit_path)
from experiment import compare
from run import ci
from response import Online

model = Online()
PAIRS = dict(info=('M1','M2'),version=('oldM2','M2'),fixed=('oldM1','M1'),
             prior=('M0','M1'),old_info=('oldM1','oldM2'))


def fleet(f):
    return {int(k):Car(*c) for k,c in f.items()}


def check(r, cnt):
    f = fleet(r['decision_state'])
    start = fleet(r['initial'])
    path, pick = r['path'], r['selected']
    assert r['scan']['audit'][0][0]==10 and r['status'] in ('stopped','merged')
    assert (pick is not None)==(r['status']=='merged')
    if pick:
        t = round(pick['launch_s']*5)
        assert not pick['allow_execution'] and 10<=t<=18 and len(path)==t+LATERAL
        assert pick['start_window_s'][0]<=t/5<=pick['start_window_s'][1]
        assert pick['abort_from_launch'][-1][2]==0 and pick['rear_holds_speed_checked']
        assert r['completion_s']==len(path)/5
    else:
        t = 999
    for h in r['history']:
        for row in h.get('rows',[]):
            if row['branches']:
                assert abs(sum(x['p'] for x in row['branches'])-1)<1e-9
                assert all(x['pre']==row['action'] for x in row['branches'])
    e = start[1]
    bg = start
    for j,(k,a,x,v,y,lane,bx,bv,by) in enumerate(path,1):
        e = step(e,a)._replace(y=W*(smooth(j-t)-1) if j>=t else -W)
        assert k==j and abs(x-e.x)+abs(v-e.v)+abs(y-e.y)<1e-7 and lane==lanes(e)
        assert e.x+e.length/2<=END-2.5+1e-7
        if j<=t:
            assert stopped(e)
        bg = {i:step(c) for i,c in bg.items() if i!=1}
        if j<=10:
            bg[0] = bg[0]._replace(x=bx,v=bv,y=by)
            if j==10:
                assert abs(e.x-f[1].x)+abs(e.v-f[1].v)<1e-7
                assert all(abs(c.x-f[i].x)+abs(c.y-f[i].y)+abs(c.v-f[i].v)<1e-7 for i,c in bg.items())
                bg = {i:c for i,c in f.items() if i!=1}
        else:
            assert abs(bg[0].x-bx)+abs(bg[0].y-by)+abs(bg[0].v-bv)<1e-7
        g = bg | {1:e}
        cars = list(g.values())
        for n,c in enumerate(cars):
            for d in cars[:n]:
                if abs(c.y-d.y)<(c.width+d.width)/2 and abs(c.x-d.x)<(c.length+d.length)/2:
                    cnt['overlap_steps']+=1
        if j>=t:
            assert adjacency(g)==(pick['front_id'],pick['rear_id'])
            assert all(margin(e,c)>=0 for c in bg.values() if on(c))
            if j==t:
                assert exit_path(g)==pick['abort_from_launch']
            cnt['reserved']+=1
        cnt['steps']+=1
    assert e.y==0 if pick else e.y==-W and e.v<1e-7
    cnt['verified']+=1


def bounds(runs,c):
    """Affine scores on the 3-point preference simplex, conditional on identical observations."""
    a,b = runs['M1'],runs['M2']
    h = b['history'][1]
    if not h.get('guard'):
        return {}
    c['evaluated']+=1
    f = fleet(b['initial'])
    rng = random.Random(b['seed']+1000000)
    draw = rng.random(),rng.random(),rng.uniform(-.07,.07)
    batch = PairedSession().forecast(observe(f,0,b['seed']),actions(f))
    u = next(x for x in batch['candidates'] if x['pre_action']['code']==h0(b)['pre'])
    z = world(f,u['pre_action'],u,draw)[-1]
    assert b['path'][:5]==a['path'][:5] and z[0].x==b['path'][4][6]
    s = observe(z,5,b['seed'])['state']
    pred = model.forecast(('audit',),s,actions(z))
    scores, ranks, prob, changed = {}, False, False, False
    for m,x,y in zip(pred,a['history'][1]['rows'],h['rows'],strict=True):
        if x['score'] is None:
            continue
        code = m['code']
        assert code==x['action']==y['action']
        value = {q['obs']:q['value'] for q in x['branches'] if q['obs']!='?'}
        v = np.array(m['likelihood']) @ [value.get(k,0) for k in m['mode_order']] - .022*ACTIONS[code]**2
        assert abs(v.mean()-x['score'])<1e-9
        assert abs(v @ h['prior']['posterior']-y['score'])<1e-9
        scores[code] = v
        ranks |= [p[0] for p in x['ranking']]!=[p[0] for p in y['ranking']]
        prob |= any(abs(p-y['probabilities'].get(k,0))>1e-10 for k,p in x['probabilities'].items())
        changed |= abs(x['score']-y['score'])>1e-10
    g = h['guard']
    ceiling = max(float((v-scores[g['frozen']]).max()) for v in scores.values())
    c['possible']+=int(ceiling>1e-10)
    c['possible_guarded']+=int(ceiling>.001)
    c['rank']+=int(ranks)
    c['prediction_any']+=int(prob)
    c['score']+=int(changed)
    for eps in (0.,.0001,.001,.01):
        c['switch_gt_'+str(eps)]+=int(g['advantage']>eps)
    return dict(any_prob=int(prob),any_score=int(changed),rank=int(ranks),
                best_possible=round(ceiling,9),switch_adv=round(g['advantage'],9),
                veto=int(g['veto']),raw=g['raw'],fixed=g['frozen'])


def h0(r):
    return r['history'][0]


def analyze(split, writer, examples):
    meta = json.loads((OUT/(split+'.json')).read_bytes())
    assert meta['weights']==WEIGHTS
    for p,digest in meta['scripts'].items():
        assert hashlib.sha256((HERE/p).read_bytes()).hexdigest()==digest
    counts, phys, mechanism, stress = Counter(), Counter(overlap_steps=0), Counter(), Counter()
    data = {k:[] for k in PAIRS}
    digest = hashlib.sha256()
    with (OUT/(split+'.jsonl')).open('rb') as fp:
        for i,line in zip(SETS[split],fp,strict=True):
            digest.update(line)
            event = json.loads(line)
            assert event['i']==i
            runs = event['runs']
            r = runs['M2']
            row = dict(split=split,i=i,seed=r['seed'],obs=h0(r)['observed'],pre=h0(r)['pre'],
                       actual=r['history'][1]['pre'],updated=int(h0(r)['reason']=='updated'))
            counts['updated']+=row['updated']
            counts['truck']+=r['initial']['0'][4]>8
            row.update(bounds(runs,mechanism))
            for arm,z in runs.items():
                check(z,phys)
                counts[arm]+=int(bool(z['selected']))
                row[arm]=z['completion_s'] or '-'
            for name,(a,b) in PAIRS.items():
                d = compare(runs[a],runs[b])
                data[name].append(d)
                if name in ('info','version','old_info'):
                    row[name+'_diff']=d['first_diff_s']
                    row[name+'_gain']=d['gain_s']
            if r['recovery_audit']:
                counts['tried']+=1
                counts['nominal']+=int(any(a['nominal'] for a in r['recovery_audit']))
            if r['plan']:
                counts['recovered']+=int(bool(r['selected']))
                row['trim']=r['plan']['code']
                row['reserve']=round(r['plan']['reserve'],6)
                for err in (-.2,-.1,.1,.2):
                    fresh = terminal(fleet(r['decision_state']),r['path'][:10],True,err)
                    stress[str(err)+'_'+fresh['status']]+=1
                    check(r | fresh,stress)
            if split=='dev' and i in (0,1,3,170,180):
                examples[str(i)]={k:r[k] for k in ('initial','decision_state','path','selected',
                    'status','plan','recovery_audit','reason','completion_s')}
                examples[str(i)]['exit_at_2s']=exit_path(fleet(r['decision_state']))
            if split=='edge' and i==220:
                examples['11252']={k:dict(history=z['history'],completion_s=z['completion_s'],
                                        path=z['path']) for k,z in runs.items() if k in ('oldM2','M2','M1')}
            if split=='new' and (row.get('best_possible',0)>1e-10 or row.get('veto')):
                examples.setdefault('possible',dict(row=row,history=r['history']))
            writer.writerow(row)
    assert digest.hexdigest()==meta['log_sha256']
    def results(ds):
        if split!='edge':
            return ci(ds)
        return dict(changed=sum(x['first_diff_s'] is not None for x in ds),
                    gains=Counter(str(x['gain_s']) for x in ds))
    return dict(**meta,merged=counts,physical=phys,sensitivity=mechanism,stress=stress,
                contrasts={k:results(d) for k,d in data.items()})


if __name__=='__main__':
    fields = ('split i seed obs updated pre fixed raw actual any_prob any_score rank best_possible '
              'switch_adv veto oldM1 oldM2 M0 M1 M2 info_diff info_gain version_diff version_gain '
              'old_info_diff old_info_gain trim reserve').split()
    examples = {}
    with (HERE/'pairs.csv').open('w',newline='',encoding='utf8') as fp:
        w = csv.DictWriter(fp,fieldnames=fields,lineterminator='\n')
        w.writeheader()
        for split in ('dev','edge','new'):
            report = analyze(split,w,examples)
            print(split,report['merged'],report['physical'],report['sensitivity'],flush=True)
            save(HERE/(split+'.json'),report)
    save(HERE/'examples.json',examples)
