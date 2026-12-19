"""Replay logged commands up to the last MRM and check every libsumo frame digest."""
import argparse
import gzip
import json
import os
import subprocess
from pathlib import Path
from config62 import sha,save
from traffic61 import prepare,read_types,parse_frame,adjacent,on,W,State,solve
from run62 import compile62
from control import Plan,rollout


def replay(root,out,name,exe):
    src=root/name
    meta=json.loads((src/'manifest.json').read_text())
    faults={r['n']:r for r in json.loads((src/'actions.json').read_text()) if r.get('failed')}
    if not faults:
        return []
    d=prepare(out/name,meta['demand'],meta['seed'])
    types=read_types(d)
    env=os.environ.copy()
    env['PATH']=str(Path(env['SUMO_HOME'])/'bin')+os.pathsep+env['PATH']
    records=[]
    with gzip.open(src/'cycles.gz','rt') as cycles,subprocess.Popen(
            [exe,str(max(faults))],cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            text=True,encoding='ascii',errors='replace') as proc:
        try:
            for line in proc.stdout:
                if not line.startswith('@'):
                    continue
                log=json.loads(next(cycles))
                assert sha(line.encode())==log['state']
                n=log['n']
                if n in faults:
                    _,f,lanes=parse_frame(line,types)
                    i=faults[n]['id']
                    e=f[i]
                    pair=adjacent(f,i)
                    near={k:c for k,c in f.items() if k in pair or k==i or
                          (on(c,W) and abs(c.x-e.x)<65) or (on(c,-W) and abs(c.x-e.x)<50)}
                    _,_,decision=solve(State(near,n*2,{},(i,),[i],{i:e.v}))
                    assert decision['failed'] and decision['reason']==faults[n]['reason']
                    alternatives=[]
                    for wait in (2,6,10):
                        alt=rollout(State(near,n*2,{},(i,),[i],{i:e.v}),
                                    Plan('delay',speed=e.v,brake_after=wait))
                        alternatives.append(dict(delay_steps=wait,reject=alt.get('reject'),
                                ids=alt.get('ids'),at=alt.get('at'),verified='cost' in alt))
                    records.append(dict(alternatives=alternatives,run=name,n=n,head=i,actors={k:[*c,lanes[k]] for k,c in near.items()},
                           dropped=decision['trials'],first_action=faults[n],state_digest=log['state']))
                proc.stdin.write('|'.join(log['commands'])+'\n')
                proc.stdin.flush()
        finally:
            proc.stdin.close()
        assert proc.wait()==0 and len(records)==len(faults)
    return records


if __name__=='__main__':
    if not __debug__: raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    exe=compile62(out)
    records=[]
    for f in sorted(args.root.glob('*_NO_PRE62/manifest.json')):
        records.extend(replay(args.root,out,f.parent.name,exe))
    save(out/'minimum_risk.json',records)
    print([(r['head'],r['n'],r['dropped'][0]) for r in records])
