"""Read saved runs separately from planning. Verify every terminal command and stop."""
from collections import Counter
import csv
import json
import hashlib
from run import HERE, OUT, SETS, save
from geometry import Car, advance, adjacency, margin, on, W, END, BRAKE, LATERAL, lanes, step


def verify(split):
    raw=OUT/(split+'.jsonl')
    with raw.open('rb') as fp:
        assert hashlib.file_digest(fp,'sha256').hexdigest()==json.loads((HERE/(split+'.json')).read_bytes())['log_sha256']
    counts=Counter()
    events=[]
    with raw.open() as fp:
        for seed,line in zip(SETS[split],fp,strict=True):
            log=json.loads(line)
            row=[split,seed]
            for run in log['runs']:
                assert run['seed']==seed and not run['background_overlap']
                initial={int(k):Car(*c) for k,c in run['initial'].items()}
                state={int(k):Car(*c) for k,c in run['decision_state'].items()}
                e=initial[1]
                selected=run['selected']
                tick=run['scan']['audit'][0][0] if run['scan']['audit'] else 5*sum(h['pre'] is not None for h in run['history'])
                path=run['path']
                assert run['status'] in ('merged','stopped')
                end=advance(state,len(path)-tick)
                t=round(selected['launch_s']*5) if selected else None
                for i,(j,a,x,v,y,lane,*_) in enumerate(path,1):
                    counts['motion_steps']+=1
                    e=step(e,a)._replace(y=y)
                    assert j==i and abs(x-e.x)<1e-7 and abs(v-e.v)<1e-7
                    assert lanes(e)==lane and e.x+e.length/2<=END-2.5+1e-7
                    if i<=tick:
                        assert y==-W and e.x+e.v**2/(2*BRAKE)+e.length/2<=END-2.5+1e-7
                    if selected and i>=t:
                        f=end[i-tick]
                        assert adjacency(f)==(selected['front_id'],selected['rear_id'])
                        assert all(margin(e,c)>=0 for k,c in f.items() if k!=1 and on(c))
                        counts['reservation_steps']+=1
                if selected:
                    assert len(path)==t+LATERAL and e.y==0 and selected['abort_from_launch'][-1][2]==0
                else:
                    assert e.y==-W and e.v<1e-7
                counts['runs']+=1
                row.extend([run['status'],run['completion_s']])
            d=log['M2_M1']
            row.extend([int(d['prediction']),int(d['ranking']),d['first_diff_s'],d['gain_s'],log['M1_M0']['gain_s']])
            events.append(row)
    return counts,events


if __name__=='__main__':
    report={}
    with (HERE/'pairs.csv').open('w',encoding='utf8',newline='') as fp:
        w=csv.writer(fp,lineterminator='\n')
        w.writerow('split seed M0 time0 M1 time1 M2 time2 prediction21 ranking21 first_diff_s21 gain_s21 gain_s10'.split())
        for name in SETS:
            report[name],rows=verify(name)
            w.writerows(rows)
    print(report)
    save(HERE/'verification.json',report)
