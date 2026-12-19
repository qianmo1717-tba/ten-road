"""Generate local replay evidence, including unchanged actions and failed approaches."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import sys
from revision import HERE, simulate, terminal, ERRORS
from experiment import compare, play
from run import encode, save, WEIGHTS

OUT = HERE.parents[1]/'work'/'s51'
SETS = dict(dev=range(256), new=range(551000,553048), edge=range(441))


def trial(item):
    split, i = item
    edge = split=='edge'
    seed = 11252 if edge else i
    offset = ((i//21-10)*.02,(i%21-10)*.01) if edge else (0.,0.)
    runs = {}
    for arm in ('M0','M1','M2'):
        now = simulate(seed,arm,offset=offset)
        runs[arm] = now
        if arm=='M0':
            continue
        # Preserve the old prefix only when no veto changed the executed action.
        veto = (now['history'][-1].get('guard') or {}).get('veto')
        if veto:
            old = simulate(seed,arm,offset=offset,eps=-1.,rescue=False)
        else:
            old = now | terminal(now['decision_state'],now['path'][:10],False)
        if not edge:
            orig = play(seed,arm)
            for key in ('initial','decision_state','path','status','mainline_delta_m','selected'):
                assert orig[key]==old[key], (seed,arm,key)
        runs['old'+arm] = old
    a,b = runs['M1'],runs['M2']
    assert a['path'][:5]==b['path'][:5]
    assert a['history'][0].get('observed')==b['history'][0].get('observed')
    assert a['initial']==b['initial']
    assert all(r['status'] in ('stopped','merged') for r in runs.values())
    return dict(i=i, offset=offset, seed=seed, runs=runs)


def main(split):
    OUT.mkdir(exist_ok=True,parents=True)
    h = sha256()
    with (OUT/(split+'.jsonl')).open('wb') as fp, ProcessPoolExecutor(5) as pool:
        for j,row in enumerate(pool.map(trial,((split,i) for i in SETS[split]),chunksize=4)):
            line = (encode(row)+'\n').encode()
            fp.write(line)
            h.update(line)
            if j%256==255:
                print(split,j+1,flush=True)
    save(OUT/(split+'.json'),dict(log_sha256=h.hexdigest(),weights=WEIGHTS,
        scripts={p:sha256((HERE/p).read_bytes()).hexdigest()
                 for p in ('revision.py','trials.py','protocol.md')}))


if __name__=='__main__':
    for name in sys.argv[1:] or SETS:
        main(name)
