"""Paired 720 s demand + 300 s clearance. Only automated ramp heads receive requests."""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from network import prepare,read_types,inputs,HERE,v53
from guard import solve,stop_room,integrate,RESERVE,JMAX,AMAX,BRAKE,W,PERIOD
from plant import Car,adjacent,on
from control import State

ORIGIN={'U':-800.,'R':-300.,'A':0.,'T':270.,'D':360.}
STEPS=5100
SEEDS=(61101,61102)


def compile_bridge(out):
    home=Path(os.environ['SUMO_HOME'])
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    exe=out.resolve()/'Bridge.exe'
    subprocess.run([compiler,'/nologo','/target:exe','/platform:x64','/out:'+str(exe),
                    HERE/'Bridge.cs',home/'include/Eclipse.Sumo.Libsumo/*.cs'],check=True)
    return exe


def parse_frame(line,types):
    fields=line.strip().split('|')
    f,lanes={},{}
    for record in fields[1:]:
        i,lane,pos,speed,a,y=record.split(',')
        _,length,width,_=types[i]
        f[i]=Car(i,ORIGIN[lane[0]]+float(pos)-length/2,float(speed),
                 float(y)+16.875,length,width,float(a))
        lanes[i]=lane
    return int(fields[0][1:]),f,lanes


def feedback_room(c,delay=1):
    """Replay ballistic speed commands with interval-average acceleration feedback."""
    for j in range(90):
        d=c
        for _ in range(PERIOD):
            d=integrate(d,0. if j<delay else -JMAX)[0]
        c=c._replace(x=c.x+.1*(c.v+d.v),v=d.v,a=(d.v-c.v)/.2)
        if c.v==0:
            return 267.5-c.x-c.length/2
    raise ValueError("unresolved speed feedback")


def request(n,f,lanes,types,issued,legacy=False):
    queue=[c for i,c in f.items() if i[0]=='R' and lanes[i] in ('R_0','A_0')
           and c.x>=-100 and on(c,-W)]
    if not queue:
        return None
    e=max(queue,key=lambda c:c.x)
    i=e.id
    if not types[i][0].endswith('A') or i in issued or abs(e.y+W)>.02:
        return None
    r=dict(n=n,id=i,lane=lanes[i],x=e.x,v=e.v,a=e.a,action='native',target=None,launch=0)
    if not -BRAKE<=e.a<=AMAX:
        return dict(r,reason='outside_accel')
    r['room']=stop_room(e)
    r['feedback']=feedback_room(e)
    if (r['room'] if legacy else min(r['room'],r['feedback']))<RESERVE and e.v>.1:
        jerk=-JMAX
        r.update(action='brake',reason='reserve',insufficient=stop_room(e,0)<0,feedback_short=feedback_room(e,0)<0)
    elif lanes[i]=='A_0' and e.v>=5:
        # Use the closest observed front/rear and inner neighbours for the local MPC.
        pair=adjacent(f,i)
        if None in pair:
            return dict(r,reason='one_sided')
        near={k:c for k,c in f.items() if k in pair or k==i or
              (on(c,W) and abs(c.x-e.x)<65) or (on(c,-W) and abs(c.x-e.x)<50)}
        state=State(near,n*2,{},(i,),[i],{i:e.v})
        p,seq,log=solve(state)
        r.update(pair=pair,proposal=p.name,reason=log['reason'],alerts=log['risk'],
                 veto=log['veto'],failed=log['failed'],ms=log['ms'])
        if p.name.startswith('launch'):
            r.update(action='request',launch=1)
            jerk=seq[0][i]
        elif p.name.startswith('defer') or p.name=='stop':
            r.update(action='pace')
            jerk=seq[0][i]
        else:
            return r
    else:
        return dict(r,reason='monitor')
    d=e
    for _ in range(PERIOD):
        d=integrate(d,jerk)[0]
    r.update(target=d.v,jerk=jerk)
    return r


def simulate(task):
    root,label,seed,arm,exe=task
    folder=root/f'{label}_{seed}_{arm}'
    d=prepare(folder,label,seed)
    env=os.environ.copy()
    env['PATH']=str(Path(env['SUMO_HOME'])/'bin')+os.pathsep+env['PATH']
    types=read_types(d)
    pending=None
    issued=set()
    logs=[]
    with (folder/'run.log').open('wb') as log, subprocess.Popen(
            [exe,str(STEPS)],cwd=d,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=log,text=True,encoding='ascii',errors='replace') as proc:
        count=0
        try:
            for line in proc.stdout:
                if not line.startswith('@'):
                    log.write(line.encode())
                    continue
                start=time.perf_counter()
                n,f,lanes=parse_frame(line,types)
                count+=1
                assert count==n
                commands=[]
                if pending:
                    i=pending['id']
                    assert i in f
                    pending.update(actual=f[i].v,next_lane=lanes[i],next_y=f[i].y)
                r=request(n,f,lanes,types,issued,arm=='legacy') if arm!='native' and n<STEPS else None
                if pending and (not r or r['id']!=pending['id'] or r['target'] is None):
                    commands.append(f"{pending['id']},-1,0")
                pending=None
                if r:
                    logs.append(r)
                    if r['target'] is not None:
                        commands.append(f"{r['id']},{r['target']},{r['launch']}")
                        pending=r
                        if r['launch']:
                            issued.add(r['id'])
                proc.stdin.write('|'.join(commands)+'\n')
                proc.stdin.flush()
                if r:
                    r['controller_ms']=(time.perf_counter()-start)*1000
        finally:
            proc.stdin.close()
        assert proc.wait()==0 and count==STEPS and not pending,(folder,count)
    (folder/'actions.json').write_text(json.dumps(logs,allow_nan=False))
    (folder/'inputs.json').write_text(json.dumps(inputs(d)))
    return folder.name,len(logs),len(issued)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    ap.add_argument('--jobs',type=int,default=3)
    ap.add_argument('--legacy',action='store_true')
    ap.add_argument('--pilot',action='store_true')
    args=ap.parse_args()
    root=args.out.resolve()
    root.mkdir(parents=True,exist_ok=False)
    exe=compile_bridge(root)
    tasks=[(root,label,seed,arm,exe) for seed in SEEDS for label in v53.CONFIG['cases']
           for arm in (('native','legacy','guard') if args.legacy else ('native','guard'))]
    with ProcessPoolExecutor(args.jobs) as pool:
        for result in pool.map(simulate,tasks[:2] if args.pilot else tasks):
            print(result,flush=True)
