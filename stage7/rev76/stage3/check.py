"""Check distributed ledgers and invariants, without any raw files. Run with assertions enabled."""
import ast,csv,gzip,json
from pathlib import Path
from model import tests
from collections import Counter
if not __debug__:raise RuntimeError('Use python without -O')
folder=Path(__file__).resolve().parent/'results'
summary=json.loads((folder/'summary.json').read_bytes())
assert summary['T05']==tests()
groups=('HOMO','BIMODAL','UNIF')
assert len({summary[g]['input_hash'] for g in groups})==1
def read(g,name):
    with gzip.open(folder/(g+'_'+name+'.csv.gz'),'rt',encoding='utf-8') as f:return list(csv.DictReader(f))
counts=Counter()
for g in groups:
    rows=read(g,'calls')
    bids=read(g,'bids')
    c=summary[g]['counts']
    assert len(rows)==c['calls'] and len(bids)==c['markets']
    seen=set()
    history=set()
    last={}
    for row in rows:
        t,r,f=int(row['tick']),row['R'],row['F']
        assert (t,r) not in seen and t%2==0
        seen.add((t,r))
        if last.get(r)!=(t-2,f):
            assert int(row['updates'])==0 and row['p2']==row['p3']==row['p4']
        last[r]=(t,f)
        if row['reason'] in ('K','Y'):
            assert int(row['begin'])==t-10 and row['actual_dv']!=''
            if '@' in row['donor']:
                source,end=row['donor'].split('@')
                assert source!=f and int(end)<=t-10 and (source,int(end)) in history
            else:assert row['donor'].startswith('fallback:') and row['p2']==row['p4']
            history.add((f,t))
        assert ast.literal_eval(row['C2'])[0]==ast.literal_eval(row['logged'])
        assert row['C2']==row['C3']==row['C4']
    assert c['update']==sum(x['reason'] in ('K','Y') for x in rows)==c['match']+c['fallback']
    assert c['C3_cost']==sum(float(x['max_delta'])>1e-9 for x in rows)
    assert c['C3_C2_prob']==sum(abs(float(x['p3'])-float(x['p2']))>1e-9 for x in rows)
    for bid in bids:
        assert bid['C2']==bid['C3']==bid['C4'] and float(bid['advice'])==-.5
    counts.update(c)
with (folder/'boundary.csv').open(encoding='utf8') as fp:bounds=list(csv.DictReader(fp))
assert len(bounds)==counts['possible_full_range']
assert sum(int(b['updates'])>0 for b in bounds)==counts['possible_if_changed']
assert all(int(b['updates'])==0 for b in bounds if int(b['pure_type_command_change']))
print('OK',dict(counts))
