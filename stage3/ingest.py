"""Validate locally collected, consented pilot JSON. Never write personal rows to the repository."""
from collections import Counter
from pathlib import Path
import json, csv, math, uuid
from response import design,evaluate,label

PRIVATE=Path(__file__).resolve().parents[1]/'private_stage3'
BANK={k:(b,evaluate(s)) for k,b,s in design()}
REASONS=['自身时间','匝道车等待','操作舒适','前后车或邻道限制','只有一个动作','信息难懂','其他或不愿说明']

def require(ok):
    if not ok:raise ValueError('Unexpected response format or inconsistent action')

def validate(obj):
    require(set(obj)=={'version','session','group','miss','log'} and obj['version']=='3B-1.0')
    sid=str(uuid.UUID(obj['session']))
    require(sid==obj['session'] and uuid.UUID(sid).version==4)
    b=obj['group']; rows=obj['log']
    require(type(b)==int and 0<=b<16 and type(obj['miss'])==int and obj['miss']>=0)
    expect=[k for k,(j,r) in BANK.items() if j in (-1,b)]+['C2']
    require(Counter(r['id'] for r in rows)==Counter(expect))
    out=[];reps=[]
    for i,r in enumerate(rows,1):
        k=r['id']; m=BANK[k][1]
        require(set(r)=={'index','id','display','choice','seconds','reason'})
        require(i==r['index'] and Counter(r['display'])==Counter(m['modes']) and r['choice'] in list(m['modes']))
        require(r['reason'] in REASONS and type(r['seconds']) in (int,float) and math.isfinite(r['seconds']) and r['seconds']>=0)
        repeat=k=='C2' and bool(reps)
        if k=='C2':reps.append((i,r['choice']))
        out.append(dict(session=sid,group=b,miss=obj['miss'],**r,mode_label=label(m,r['choice']),
                        informative=m['informative'] and not repeat,repeat=repeat,usage='pilot_only'))
    require(reps[0][0]<=4 and reps[1][0]>=12)
    for r in out:r['repeat_agreement']=reps[0][1]==reps[1][1]
    return out

if __name__=='__main__':
    inbox=PRIVATE/'pilot_inbox'
    inbox.mkdir(exist_ok=True,parents=True)
    rows=[]; seen=set()
    for p in sorted(inbox.glob('*.json')):
        record=json.loads(p.read_text(encoding='utf8'))
        valid=validate(record)
        require(record['session'] not in seen)
        seen.add(record['session']);rows.extend(valid)
    if rows:
        with (PRIVATE/'pilot_checked.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(len(seen),'valid pilot sessions')
