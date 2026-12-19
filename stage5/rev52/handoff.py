"""Export decision references, test cases and offline interface timings only."""
from math import isfinite
import platform
import os
from time import perf_counter
import numpy as np
from bridge import HERE, measured, frame42, observe, restore
from check52 import assess, simulate, save, OUT
from alternate import coast_then_stop
from motion import STOP, BRAKE, curve, W, project, inspect
from queue52 import fixture, queue
from geometry import exit_path, lanes
from policy import WEIGHTS


def integrate(state, jerk, h=.1):
    if jerk is None or not all(map(isfinite,(*state,jerk,h))) or h<=0:
        raise ValueError('missing command or invalid interval')
    x,v,a = state
    candidates = [0.,h]
    if jerk and 0<-a/jerk<h:
        candidates.append(-a/jerk)
    if min(v+a*t+jerk*t*t/2 for t in candidates)<0:
        raise ValueError('stop event requires a separate plant model')
    return x+v*h+a*h*h/2+jerk*h**3/6,v+a*h+jerk*h*h/2,a+jerk*h


def timeout(f, step):
    stop = exit_path(f)
    check = None
    if stop:
        path = project(f,step,step+2*len(stop),lambda n:(-BRAKE,-W))
        check = inspect(path,step)
    ok = bool(check and not check['violations'] and path[-1][1].v<1e-7)
    return dict(code='timeout',first_step=step,old_plan='unchecked_discard',
                fallback='brake_reference' if ok else 'minimum_risk_required',
                check=check,issued_command=None,allow_execution=False)


def export(seed,arm='M2',*,detail=True,injected_timeout=False):
    t = perf_counter()
    r = simulate(seed,arm)
    t1 = perf_counter()
    audit,frames = assess(r,detail)
    f = frames[20]
    measured_state = measured(f,seed,20)
    assert restore(measured_state)==f
    proposal = r['selected']
    remaining = []
    for x in audit['abort_from_progress']:
        if x['failure']:
            alt = coast_then_stop(frames,x['step'],x['k'],detail)
            x['alternative'] = alt
            if alt['failure']:
                remaining.append(x['k'])
    controls = [dict(start_s=(row[0]-1)/5,duration_s=.2,desired_accel_mps2=row[1],
                     desired_speed_mps=row[3]) for row in r['path'][10:]]
    request = dict(time_s=2.,measured_sva=[f[1].x,f[1].v,f[1].a],desired=controls[0],
                   first_command=None,command_unit='m/s^3',issued=None,
                   measured_jerk=None,reference_only=True,action_semantics='acceleration_hold')
    branch = []
    for h in r['history']:
        branch.append(dict(tick=h['tick'],common_action=h['pre'],received_at_tick=h['tick']+5,
                           observed=h.get('observed'),posterior=h.get('post'),
                           alternatives=h.get('rows',[]),reason=h['reason']))
    constraints = dict(end_nose_m=STOP,remaining_m=STOP-f[1].x-f[1].length/2,min_gap_m=2.,
        dynamic_gap='2+0.36*v_rear+1.2*max(v_rear-v_front,0)',stop_decel_mps2=BRAKE,
        speed_floor_mps=0.,launch_min_mps=5.,control_period_s=.2,physics_step_s=.1,
        downstream='unchecked',jerk_limits=None,mpc_weights=None,model_sha256=WEIGHTS)
    failures = []
    for code,info in audit['check']['first'].items():
        n = info['step']
        failures.append(dict(code=code,first_step=n,ids=info['ids'],
            previous=measured(frames[n-1],seed,n-1) if n else None,state=measured(frames[n],seed,n)))
    if not proposal:
        failures.append(dict(code='no_window',first_step=20,state=measured_state))
    if remaining:
        failures.append(dict(code='withdrawal_unavailable',first_step=audit['abort_from_progress'][remaining[0]]['step'],
                             failed_k=remaining))
    uid = f'local5/{seed}/{arm}/20'
    condition = dict(schema_version='5.2',source_version='5.1',snapshot_id=uid,ramp_id=1,
            arm=arm,snapshot=measured_state,initial_observation=frame42(observe(r['initial'],0,seed)),
            queue=queue(f,[1],1,20,seed),selected_plan_id=uid+'/reference' if proposal else None,
            candidate=proposal,branch=branch,first_control=request,acceleration_profile=controls,
            constraints=constraints,lateral_boundary=[[-W,0.,0.],[0.,0.,0.]] if proposal else None,
            path_role='merge_reference' if proposal else 'stop_reference',
            target_response_scope_s=1.,reference_duration_s=.2*len(controls),
            observed_prefix_s=2.,follow_until_s=(len(frames)-1)/10,
            requested_horizon_s=10.,horizon_limited=True,review=audit,
            fallback_at_decision=exit_path(f),failures=failures,
            allow_execution=False,continuous_envelope='unverified',solver_ms=None)
    ms = (perf_counter()-t)*1000
    reason = 'injected' if injected_timeout else 'elapsed' if ms>200 else None
    condition['timeout_action'] = timeout(f,20) if reason else None
    if reason:
        failures.append(dict(code='timeout',first_step=20,reason=reason,state=measured_state))
    condition['offline_ms'] = dict(proposal=(t1-t)*1000,safety_and_export=ms-(t1-t)*1000,total=ms)
    return condition


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    demo = [100.,20.,0.]
    result = dict(jerk_fixture=dict(initial=demo,j=-1.,after=integrate(integrate(demo,-1.),-1.)),
                  queue=dict(on=fixture(),off=fixture(0.),failure=fixture(fail=True)))
    save(HERE/'fixtures.json',result)
    for seed in (0,3,170,551058,553010,11252):
        package = export(seed)
        save(OUT/f'case{seed}.json',package)
        if seed==3:
            save(HERE/'sample.json',package)
    a = export(0,injected_timeout=True)
    timings = []
    for seed in range(64):
        p = export(seed,detail=False)
        timings.append(dict(seed=seed,**p['offline_ms'],timeout=p['timeout_action']))
    x = np.array([r['total'] for r in timings])
    meta = dict(scope='offline proposal + safety review + interface; no MPC, no disk I/O',
                python=platform.python_version(),numpy=np.__version__,os=platform.system(),
                arch=platform.machine(),logical_cpus=os.cpu_count(),count=len(x),mean=float(x.mean()),
                p95=float(np.quantile(x,.95)),maximum=float(x.max()),over200=int((x>200).sum()),
                injected=a['timeout_action'])
    print({k:v for k,v in meta.items() if k!='injected'})
    save(HERE/'timing.json',dict(meta=meta,records=timings))


if __name__=='__main__':
    main()
