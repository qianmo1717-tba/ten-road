"""Fresh directories only. No formal comparison can be launched from this runner."""
import argparse
import gzip
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from config62 import HERE,OLD,DEMAND,SEEDS,ARMS,POLICIES,protocol,check_release,encode,sha,save
from driver62 import Driver
from traffic61 import prepare,inputs,read_types,parse_frame,STEPS
from audit_net import timing


def compile62(root):
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    exe=root/'Bridge62.exe'
    subprocess.run([compiler,'/nologo','/target:exe','/platform:x64','/out:'+str(exe),
         HERE/'Bridge62.cs',Path(os.environ['SUMO_HOME'])/'include/Eclipse.Sumo.Libsumo/*.cs'],check=True)
    return exe


def run(task):
    root,label,seed,arm,exe=task
    name=f'{label}_{seed}_{arm}'
    folder=root/name
    d=prepare(folder,label,seed)
    cfg=POLICIES[arm]
    types=read_types(d)
    meta=dict(policy_id=arm,seed_pair_id=f'{label}_{seed}',seed=seed,demand=label,
              inputs=inputs(d),initial_vehicles=[],config_hash=sha(encode(cfg).encode()),status='started')
    save(folder/'manifest.json',meta)
    env=os.environ.copy()
    env['PATH']=str(Path(env['SUMO_HOME'])/'bin')+os.pathsep+env['PATH']
    driver=Driver(arm,seed)
    pending={}
    times={k:[] for k in ('step','decision','solve_and_rollout','outside_solver','reserve','wall')}
    logs=[]
    start=time.perf_counter()
    with (folder/'cycles.gz').open('wb') as output, gzip.GzipFile(fileobj=output,mode='wb',mtime=0) as z, \
         (folder/'run.log').open('wb') as log, subprocess.Popen([exe,str(STEPS)],cwd=d,env=env,
         stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,
         encoding='ascii',errors='replace') as proc:
        count=0
        try:
            for line in proc.stdout:
                if line.startswith('~'):
                    times['step'].append(float(line[1:]))
                    continue
                if line.startswith('!'):
                    i,s,l,sm,lm=line.strip()[1:].split(',')
                    pending[i].update(speed_api=s,lane_api=l,speed_mode=int(sm),lane_mode=int(lm))
                    continue
                if not line.startswith('@'):
                    log.write(line.encode())
                    continue
                t=time.perf_counter()
                n,f,lanes=parse_frame(line,types)
                count+=1
                assert count==n
                for i,r in pending.items():
                    assert 'speed_api' in r
                    r['sumo_accepted']=r['speed_api']=='ok' and r['lane_api'] in ('none','ok')
                    if i in f:
                        r.update(actual=f[i].v,next_y=f[i].y,next_lane=lanes[i])
                        if r['target']>=0:
                            r['speed_match']=abs(r['actual']-r['target'])<=1e-5
                            if i in driver.windows and not r['speed_match']:
                                driver.windows[i]['override']=True
                    if not r['sumo_accepted'] or i not in f:
                        r['rejected_reason']='no_observation' if i not in f else 'API_error'
                    elif r.get('speed_match') is False:
                        r['rejected_reason']='speed_difference_unattributed'
                q,acts=driver.cycle(n,f,lanes,types) if n<STEPS else (None,[])
                for i,w in driver.windows.items():
                    if not any(r['id']==i and r['target'] is not None for r in acts):
                        w['override']=True
                commands=[]
                new={}
                elapsed=(time.perf_counter()-t)*1000
                for r in acts:
                    if elapsed>cfg['compute_budget_ms']:
                        r.update(reason='deadline',action='native_fallback',launch=0,target=None)
                    if r['target'] is not None:
                        new[r['id']]=r
                for i,old in pending.items():
                    if i not in new and old['target']>=0 and i in f and n<STEPS:
                        release=dict(n=n,id=i,role='release',action='release',target=-1.,launch=0,
                                     reason='end_request',version=driver.rev,lane=lanes[i],v=f[i].v)
                        acts.append(release)
                        new[i]=release
                for i,r in new.items():
                    commands.append(f"{i},{r['target']},{r['launch']}")
                pending=new
                proc.stdin.write('|'.join(commands)+'\n')
                proc.stdin.flush()
                sent=time.perf_counter()
                ms=(sent-t)*1000
                times['decision'].append(ms)
                times['wall'].append((sent-start)*1000 if count>1 else ms+times['step'][-1])
                start=sent
                reserve=sum(r.pop('reserve_ms',0.) for r in acts)
                if reserve:
                    times['reserve'].append(reserve)
                solver=sum(r.pop('ms',0.) for r in acts)
                if solver:
                    times['solve_and_rollout'].append(solver)
                times['outside_solver'].append(max(0,ms-solver))
                logs.extend(acts)
                z.write((encode(dict(n=n,queue=q,state=sha(line.encode()),
                                     commands=commands))+'\n').encode())
        finally:
            proc.stdin.close()
        assert proc.wait()==0 and count==STEPS and not pending
    save(folder/'actions.json',logs)
    save(folder/'times.json',{k:timing(v) for k,v in times.items() if v})
    save(folder/'handoff.json',dict(releases=driver.releases,updates=driver.updates))
    meta.update(status='completed',cycles=count)
    save(folder/'manifest.json',meta)
    return name,len(logs),sum(r.get('reason')=='updated' for r in driver.updates)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--pilot',action='store_true')
    p.add_argument('--no-ablation',action='store_true')
    p.add_argument('--extra',action='store_true')
    args=p.parse_args()
    root=args.out.resolve()
    root.mkdir(parents=True,exist_ok=False)
    save(root/'protocol.json',dict(protocol=protocol(),files=check_release()))
    exe=compile62(root)
    tasks=[(root,label,seed,arm,exe) for seed in reversed(SEEDS) for label in reversed(DEMAND)
           for arm in (('DET0',) if args.extra else ARMS[:2] if args.no_ablation else ARMS)
           if not args.pilot or (label!='normal3000' and seed==61102 and arm=='MIX62')]
    with ProcessPoolExecutor(args.jobs) as pool:
        for result in pool.map(run,tasks):
            print(result,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main()
