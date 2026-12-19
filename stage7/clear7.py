"""Supplemental clearance. Compare all 5100 original FCD frames before using any delay."""
import sys,gzip,hashlib,zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from capacity7 import cfg,run62,measure62,prepare,ARMS,verify
from handoff62 import pack
from measure62 import read

def extended(folder,label,seed):
    d=prepare(folder,label,seed)
    file=d/'run.sumocfg'
    b=file.read_bytes()
    assert b.count(b'end value="1020"')==1
    file.write_bytes(b.replace(b'end value="1020"',b'end value="1500"'))
    return d

def trial(t):
    root,old,label,seed,arm=t
    run62.prepare=extended
    run62.STEPS=measure62.STEPS=7500
    tag,*_=run62.run((root,label,seed,arm,root/'Bridge62.exe'))
    res=measure62.measure(root/tag,root/'audit')
    base=read(old/'audit'/tag/'summary.json')
    check=read(root/'audit'/tag/'summary.json')
    assert all(v==check['inputs'][k] for k,v in base['inputs'].items() if k!='run.sumocfg')
    h=hashlib.sha256()
    tick=-1
    with gzip.open(next((root/tag).glob('v53_step/*/track.xml.gz')),'rb') as f:
        for line in f:
            if b'<timestep ' in line: tick+=1
            if tick==5100: break
            if b'<vehicle ' in line: h.update(line)
    assert tick==5100 and h.hexdigest()==base['fcd']
    assert all(check[k]['passed']==base[k]['passed'] for k in 'MR')
    cfg.save(root/tag/'prefix.json',dict(frames=tick,sha256=h.hexdigest(),original_issues=len(base['issues'])))
    return res

def tasks():
    return [(label,seed,a) for label,seed in [('scan7500',61102),('scan8500',61101),('scan8500',61102)]
            for a in ARMS]

if __name__=='__main__':
    verify()
    root,old=map(lambda x:Path(x).resolve(),sys.argv[1:3])
    root.mkdir(parents=True,exist_ok=False)
    run62.compile62(root)
    with ProcessPoolExecutor(3) as pool:
        for res in pool.map(trial,[(root,old,*x) for x in tasks()]):
            print(res,flush=True)
