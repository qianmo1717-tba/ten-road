"""Second untouched block after freezing the two offline alternatives. M2 only."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from alternate import coast_then_stop
from check52 import simulate, assess, HERE, save

SEEDS = range(563000,563256)


def confirm(seed):
    r = simulate(seed,'M2')
    z,frames = assess(r)
    sel = r['selected']
    remaining = []
    for x in z['abort_from_progress']:
        if x['failure'] and coast_then_stop(frames,x['step'],x['k'])['failure']:
            remaining.append(x['k'])
    return dict(seed=seed,proposed=bool(sel),first=z['failed'],remaining=remaining,
                violations=z['check']['first'],backup=z['backup'] and z['backup']['usable_sampled'])


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(confirm,SEEDS))
    counts = dict(n=len(rows),proposals=sum(r['proposed'] for r in rows),
                  first_failed=sum(bool(r['first']) for r in rows),
                  both_failed=sum(bool(r['remaining']) for r in rows),
                  before_end=sum(any(k<15 for k in r['remaining']) for r in rows),
                  violation=sum(bool(r['violations']) for r in rows),
                  backup_rejected=sum(r['backup'] is False for r in rows))
    save(HERE/'confirm.json',dict(counts=counts,events=rows,
         freeze={p:sha256((HERE/p).read_bytes()).hexdigest() for p in ('alternate.py','confirm.py')}))
    print(counts)
