"""Compare complete runs and retain command-level discrepancies and two static cases."""
import argparse
import csv
import json
import gzip
import hashlib
from pathlib import Path
from audit_net import table

def records(f):
    with f.open(encoding='utf8') as stream:
        return list(csv.DictReader(stream))


def commands(d):
    return [{k:v for k,v in a.items() if k not in ('ms','controller_ms')}
            for a in json.loads((d/'actions.json').read_text())]


def verify(main,again):
    out=main/'audit'
    rep=again/'audit'
    for k in ('network.csv','ramp.csv'):
        assert [r for r in records(out/k) if not r['run'].endswith('legacy')]==records(rep/k)
    a,b=[json.loads((d/'network.json').read_text()) for d in (out,rep)]
    exceptions=[]
    hashes={}
    for name,details in b.items():
        for k in ('config','fcd_rows_sha256','first'):
            assert details[k]==a[name][k]
        log=commands(main/name)
        assert log==commands(again/name)
        hashes[name]=hashlib.sha256(json.dumps(log,sort_keys=True).encode()).hexdigest()
        for r in log:
            if r.get('failed') or r.get('insufficient') or r['launch'] or (
                    r['target'] is not None and abs(r['target']-r['actual'])>1e-5):
                exceptions.append(dict(run=name,**r))
    assert len(hashes)==12
    (out/'replay.json').write_text(json.dumps(dict(identical=len(hashes),actions=hashes,
         requests_and_exceptions=exceptions),indent=2)+'\n',newline='\n')
    traces=[]
    for row in records(out/'ramp.csv'):
        if not row['run'].endswith('_guard') or not int(row['static_steps'] or 0):
            continue
        tag,i=row['run'],row['id']
        folder=main/tag
        acts={r['n']:r for r in commands(folder) if r['id']==i}
        d=next((folder/'v53_step').iterdir())
        # The FCD label starts at zero. Bridge frame 1 is the output of step 0.
        with gzip.open(d/'track.xml.gz','rt',encoding='utf8') as f:
            for line in f:
                if '<timestep ' in line:
                    tick=round(float(line.split('"')[1])*5)
                elif f'<vehicle id="{i}"' in line:
                    p=line.split('"')
                    if p[11].startswith('A_') and tick<=int(row['clear_tick'])+2:
                        r=acts.get(tick+1,{})
                        if r:
                            assert abs(r['v']-float(p[7]))<.001
                        traces.append(dict(run=tag,id=i,tick=tick,lane=p[11],pos=p[9],
                           y=p[5],v=p[7],a=p[13],action=r.get('action'),reason=r.get('reason'),
                           requested=r.get('target'),actual_next=r.get('actual'),room=r.get('feedback')))
    if traces:
        table(out/'static.csv',traces)
    print('matched',len(hashes),'exceptions and launch requests',len(exceptions))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('main',type=Path)
    p.add_argument('again',type=Path)
    args=p.parse_args()
    verify(args.main,args.again)
