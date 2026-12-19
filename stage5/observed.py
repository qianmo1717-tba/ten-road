"""Observed E1 check only. No lane endpoint or exiD control outcomes are imputed."""
import csv
import hashlib
import json
import math
from collections import Counter
from run import HERE, ROOT, save
from extract import LANES, DIR, SPLIT


def project(s,lanes):
    ref=s['ref']
    fleet={c['trackId']:c for c in s['roster']}
    b=fleet[ref['target_id']]
    ramp=fleet[ref['ramp_id']]
    vx,vy=b['velocity_mps']
    def longitudinal(c):
        x,y=c['position_m']
        return ((x-ramp['position_m'][0])*vx+(y-ramp['position_m'][1])*vy)/math.hypot(vx,vy)
    cars=[(longitudinal(c),k) for k,c in fleet.items() if k!=ref['ramp_id']
          and lanes & set(c['laneletIds'])]
    order=sorted(cars)
    front=next((i for x,i in order if x>=0),None)
    rear=next((i for x,i in reversed(order) if x<0),None)
    return front,rear


def run():
    p=ROOT/'work/s42/snapshots.jsonl'
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    assert sha==json.loads((ROOT/'stage4/handoff42/audit.json').read_bytes())['private_sha256']
    sites={}
    for r in SPLIT['E1']:
        with (DIR/f'{r:02}_recordingMeta.csv').open() as file:
            sites[r]=int(next(csv.DictReader(file))['locationId'])
    counts=Counter()
    derived={}
    for x in map(json.loads,p.open()):
        s=x['snapshot']
        ref=s['ref']
        rid,t,e=ref['recordingId'],ref['frame'],ref['ramp_id']
        pair=project(s,LANES[sites[rid]][1])
        counts['snapshots']+=1
        counts['both_visible']+=None not in pair
        counts['target_not_rear']+=pair[1]!=ref['target_id']
        counts['target_not_adjacent']+=ref['target_id'] not in pair
        counts['id_zero_in_pair']+=0 in pair
        key=(rid,t,e)
        assert key not in derived
        derived[key]=pair
    for (rid,t,e),pair in derived.items():
        nxt=derived.get((rid,t+25,e))
        if nxt is not None and None not in pair:
            counts['bounded_with_next']+=1
            counts['lost_boundary' if None in nxt else 'same_at_endpoints' if pair==nxt else 'different_pair']+=1
    save(HERE/'E1.json',dict(source_sha256=sha,counts=counts,allow_execution=False))


if __name__=='__main__':
    run()
