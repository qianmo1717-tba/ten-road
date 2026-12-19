"""Evaluate an externally locked batch. No simulation, no substitute for source audits."""
import json,sys
from pathlib import Path
from network7 import cfg,verify
from paired62 import evaluate

def decide(protocol,rows):
    locked=protocol.get('registered',[])
    used=set(protocol.get('consumed',[]))|set(cfg.SEEDS)|set(range(710000,710256))
    reasons=[]
    if not protocol.get('consumed') or not protocol.get('history_reviewed'):
        reasons.append('seed_history')
    if len(locked)!=len(set(locked)) or len(locked)<30 or any(type(n)!=int for n in locked):
        reasons.append('registration')
    if not protocol.get('frozen_before_run') or not protocol.get('near_saturation_review'):
        reasons.append('unverified_protocol')
    for role in ('FULL_AP','P3_AP'):
        if not protocol.get('implementations',{}).get(role):
            reasons.append(role)
    for row in rows:
        if row.get('demand_group')!=protocol.get('demand_group') or not protocol.get('demand_group'):
            reasons.append('wrong_setting')
        if any(row.get(k) is not True for k in ('same_bookings','stock_checked','same_delay_cohort',
                'trajectory_checked','step_safety_checked','permissions_checked')):
            reasons.append('evidence')
        if not row.get('evidence_hash') or row.get('implementations')!=protocol.get('implementations'):
            reasons.append('unverified_implementation')
    if reasons:
        return dict(status='blocked',reasons=sorted(set(reasons)),intervals='data_insufficient')
    return evaluate(sorted(rows,key=lambda x:str(x.get('seed'))),locked,used)

if __name__=='__main__':
    verify()
    data=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
    print(json.dumps(decide(data['protocol'],data['rows']),indent=2))
