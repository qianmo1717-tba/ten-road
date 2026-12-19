"""Make E3–E5 tables from exported simulations, preserving every seed."""
import csv,sys,zipfile,hashlib
from pathlib import Path
from collections import defaultdict
from statistics import mean
from local7 import table

def run(out,src=None):
    if src:
        (out/'curves.csv').write_bytes((src/'curves.csv').read_bytes())
        with zipfile.ZipFile(out/'local.zip','x') as z:
            z.writestr(zipfile.ZipInfo('local.csv'),(src/'local.csv').read_bytes(),compress_type=8,compresslevel=9)
            z.writestr(zipfile.ZipInfo('path.sha256'),hashlib.sha256((src/'paths.jsonl').read_bytes()).hexdigest())
    with zipfile.ZipFile(out/'local.zip') as z:
        rows=list(csv.DictReader(z.read('local.csv').decode().splitlines()))
    by=defaultdict(list)
    assert len(rows)==1280
    for a in rows:
        by[a['stratum'],a['arm']].append(a)
        assert float(a['observed_s'])==2
    details=[]
    results=[]
    for (layer,arm),x in by.items():
        assert [int(y['seed']) for y in x]==list(range(710000,710256 if layer=='base' else 710032))
        def total(k):return sum(int(y[k]) for y in x)
        def avg(k):return mean(float(y[k]) for y in x)
        results.append(dict(layer=layer,arm=arm,n=len(x),starts=avg('starts'),merged=total('merged'),
            stopped=sum(y['status']=='stopped' for y in x),unresolved=sum(y['status']=='unresolved' for y in x),
            brake=avg('brake'),outer=avg('outer'),inner=avg('inner'),switch=total('changed'),
            mismatch=total('mismatch'),rejected_ticks=total('rejected'),overlap=total('overlap'),
            ego_overlap=total('ego_hit'),updated=total('updates')))
    for arm in ('B4','fixed'):
        for a,b in zip(by['base','B5'],by['base',arm]):
            assert a['seed']==b['seed'] and a['snapshot']==b['snapshot']
            first=next((i for i,(u,v) in enumerate(zip(a['actions'].split('/'),b['actions'].split('/'))) if u!=v),None)
            if first is None: assert a['status']==b['status'] and a['launch']==b['launch']
            details.append(dict(seed=a['seed'],control=arm,first_s=first,active=a['actions'],ref=b['actions'],
                initial_rear=a['rear0'],no_Y=int('Y' not in a['realized']+b['realized']),
                **{'d_'+k:float(a[k])-float(b[k]) for k in ('starts','merged','brake','changed')}))
    table(out/'groups.csv',results)
    table(out/'local_pairs.csv',details)
    summary=[]
    for arm in ('B4','fixed'):
        for name,test in [('all',lambda a:True),('rear',lambda a:int(a['initial_rear'])),
                          ('discordant',lambda a:a['first_s']!=None),('no_Y_both',lambda a:a['no_Y'])]:
            g=[a for a in details if a['control']==arm and test(a)]
            summary.append(dict(control=arm,subset=name,n=len(g),wins=sum(a['d_merged']>0 for a in g),
                losses=sum(a['d_merged']<0 for a in g),more_brake=sum(a['d_brake']>1e-8 for a in g),
                **{k:mean(a[k] for a in g) if g else None for k in ['d_starts','d_merged','d_brake']}))
    table(out/'effects.csv',summary)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
