"""Replay the registered seed blocks only with the hash-verified first-batch code.
Run with Python 3.12 -B, without optimization. No simulator or network access.
"""
import argparse, csv, hashlib, json, os, sys, zipfile
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
EXPECTED=json.loads((ROOT/'replication'/'first_files.json').read_bytes())
def require(condition,why):
    if not condition:raise ValueError(why)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checkfile(name,data):
    git=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    require(git==EXPECTED[name],name+' differs from frozen bundle')
def restore(src):
    require(digest(src)=='6836fd1e60b52438f08a42a010201babd0aaf3b95735cda42d6bfcf0826faab4','archive SHA256')
    with zipfile.ZipFile(src) as z:
        allfiles={k:z.read('stage7/rev76/stage3/'+k) for k in EXPECTED}
    for name,data in allfiles.items():
        checkfile(name,data)
        target=ROOT/name
        require(target.resolve().is_relative_to(ROOT) and not target.is_symlink(),name)
        if target.exists():checkfile(name,target.read_bytes())
    for name,data in allfiles.items():
        target=ROOT/name
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f:f.write(data)
def validate():
    for k in EXPECTED:checkfile(k,(ROOT/k).read_bytes())
def inputs(folder):
    with (ROOT.parent/'v22/tables/inventory.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    wanted=['4000_1761002_HOMO']+['4000_'+str(s)+'_'+g for s in range(1761003,1761006) for g in GROUPS]
    for case in wanted:
        items=[x for x in rows if x['path'].startswith('raw/'+case+'/keep/')]
        require(len(items)==29,case)
        for z in items:
            p=folder/'v22'/z['path']
            require(p.resolve().is_relative_to(folder) and p.is_file() and p.stat().st_size==int(z['bytes']) and digest(p)==z['sha256'],z['path'])
GROUPS=('HOMO','BIMODAL','UNIF')
def run(folder,out):
    validate()
    inputs(folder)
    sys.path.insert(0,str(ROOT))
    import replay_terminal as r, boundary as b
    n,sd=r.training(folder)
    old=json.loads((ROOT/'results/summary.json').read_bytes())
    require(n==old['training_n'] and list(sd)==old['sd'],'scaler changed')
    out.mkdir(parents=True,exist_ok=False)
    for seed in [1761003,1761004,1761005]:
        dst=out/str(seed)
        dst.mkdir()
        report={'T05':r.tests(),'training_n':n,'sd':sd}
        def block(root,name):
            require(name.startswith('4000_1761001_'),'unexpected group')
            return r.load(root,name.replace('1761001',str(seed),1))
        for group in GROUPS:
            data=block(folder,'4000_1761001_'+group)
            stats,ledger,markets=r.replay(data,sd)
            report[group]=stats
            r.save(dst/(group+'_calls.csv.gz'),ledger)
            r.save(dst/(group+'_bids.csv.gz'),markets)
        require(len({report[g]['input_hash'] for g in GROUPS})==1,'unpaired')
        (dst/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        if sum(report[g]['counts']['possible_full_range'] for g in GROUPS):
            # Change the historical data lookup only. Never adjust costs or decisions.
            prior=b.load
            try:
                b.load=block
                b.compute(folder,dst)
            finally:b.load=prior
        else:
            (dst/'boundary.csv').write_text('group,tick,R,F,updates,pure_type_command_change\n',encoding='utf-8')
        chronology=[]
        for g in GROUPS:
            with r.gzip.open(dst/(g+'_calls.csv.gz'),'rt',encoding='utf8') as f:rows=list(csv.DictReader(f))
            episodes=defaultdict(list)
            last={}
            for x in rows:
                t=int(x['tick'])
                who=x['R']
                u,j,start=last.get(who,(None,None,None))
                if x['F']!=j or u!=t-2:start=t
                last[who]=(t,x['F'],start)
                episodes[who,x['F'],start].append(x)
            bounds=r.read(dst/'boundary.csv')
            sensitive={(x['R'],x['F'],int(x['tick'])) for x in bounds if x['group']==g and int(x['pure_type_command_change'])}
            for (who,j,start),xs in episodes.items():
                times=[int(x['tick']) for x in xs if (who,j,int(x['tick'])) in sensitive]
                first=next((int(x['tick']) for x in xs if x['reason'] in ('K','Y')),None)
                if times:chronology.append([g,who,j,start,len(times),max(times),first,None if first is None else (first-max(times))/10])
        with (dst/'timing.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f)
            w.writerow('group R F start_tick sensitive_calls last_sensitive_tick first_update_tick lag_seconds'.split())
            w.writerows(chronology)
        print(seed,'offline only',len(chronology),'sensitive episodes',flush=True)
if __name__=='__main__':
    require(__debug__,'Assertions must stay enabled')
    p=argparse.ArgumentParser()
    p.add_argument('--bundle',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    if args.bundle:restore(args.bundle)
    validate()
    if args.raw and args.out:run(args.raw.resolve(),args.out.resolve())
    elif args.raw or args.out:p.error('use both --raw and --out')
