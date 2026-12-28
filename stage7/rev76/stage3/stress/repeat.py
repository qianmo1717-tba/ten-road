"""Paired clock sensitivity only, no substitution for primary results. Use a fresh output root."""
import sys
from pathlib import Path
assert __debug__
import continue_batch as b
from collections import OrderedDict
rows=b.read(b.HERE/'results/runs.csv')
blocks=sorted({(x['case'],int(x['seed'])) for x in rows if int(x['timeout'])})
assert len(blocks)==4
comparison=[]
for case,seed in blocks:
    b.pair((case,seed))
    d=b.globalroot/f'{case}_{seed}'
    for x in b.read(d/'pair.csv'):
        y=next(r for r in rows if r['run_id']==x['run_id'])
        assert x['input_hash']==y['input_hash'] and x['policy_hash']==y['policy_hash']
        assert int(x['sweep'])==int(x['events'])==0 and float(x['margin'])>0
        z=dict(run_id=x['run_id'],same_state=int(x['states']==y['states']),recheck_state=x['states'])
        for k in ['peak_ms','timeout','L','Q','W','E','E_hi','unresolved','margin']:
            z[k+'_original']=y[k]
            z[k+'_repeat']=x[k]
        comparison.append(z)
    b.write(b.globalroot/'repeat.csv',list(comparison[0]),[list(z.values()) for z in comparison])
    if b.stop.is_set():raise RuntimeError("repeat flagged")
