"""Supplement after 5400 did not show a plateau. No resampling or re-tuning."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys
from network7 import cfg,verify,run62,measure62,prepare62
from network import v53
from handoff62 import validate_queue
DEMANDS=(6500,7500,8500)
ARMS=('DET0','NO_PRE62')

def prepare(folder,label,seed):
    q=int(label[4:])
    assert q in DEMANDS and seed in cfg.SEEDS
    # Only borrow the template. Both directions are regenerated at q.
    v53.CONFIG['cases']['stress5400']=[q,480]
    d=prepare62(folder,'stress5400',seed)
    assert len(run62.read_types(d))==2*(q//5)+96
    return d

def trial(t):
    root,label,seed,arm=t
    run62.prepare=prepare
    tag,*_=run62.run((*t,root/'Bridge62.exe'))
    validate_queue(root/tag)
    return measure62.measure(root/tag,root/'audit')

if __name__=='__main__':
    verify()
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    run62.compile62(root)
    with ProcessPoolExecutor(3) as pool:
        for res in pool.map(trial,[(root,'scan'+str(q),seed,arm) for q in DEMANDS
                                   for seed in cfg.SEEDS for arm in ARMS]):
            print(res,flush=True)
