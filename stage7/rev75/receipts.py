"""Replay ledger up to actual API commands and measured receipts, without regenerating the hidden simulator state."""
from screen import *
import gzip
from collections import defaultdict
def account(work):
    rows=[]
    cfg=json.loads((work/'s74net/config.json').read_text())
    keys=('authority','admission','activation_m','pre_bounds','supply','safety','compute_budget_ms','gap_selection','candidate_offsets','period_s','information_set','pre','execution_entry')
    assert all(cfg['POST71'][k]==cfg['CV71'][k] for k in keys)
    for s in NEW:
        for q in QB:
            for a in ('CV71','POST71'):
                folder,st,_,_,req=channel(work,q,s,a)
                actions=json.loads((folder/'actions.json').read_text())
                updates=json.loads((folder/'handoff.json').read_text())['updates']
                lookup=defaultdict(list)
                for e in updates:lookup[e['n']].append(e)
                ticks=defaultdict(list)
                for r in actions:ticks[r['n']].append(r)
                last={}; priors={}; metrics=Counter()
                with gzip.open(folder/'cycles.gz','rt') as f:
                    for n,line in enumerate(f,1):
                        rec=json.loads(line)
                        assert rec['n']==n
                        for e in lookup[n]:
                            if 'prior' in e:
                                assert e['prior']==priors.get(e['j'],[1/3]*3)
                                priors[e['j']]=e['posterior']
                        expected=[]
                        for r in ticks[n]:
                            i=r['id']
                            if r['target']!=None:
                                expected.append(f"{i},{r['target']},{r['launch']}")
                                metrics['commands']+=1
                            if 'chosen' not in r:continue
                            j=r['rear']
                            assert j==r['pair'][1] and j.startswith('M')
                            metrics['approach']+=1
                            metrics['swaps']+=i in last and last[i]!=j
                            last[i]=j
                            choice=min(range(3),key=r['scores'].__getitem__)
                            assert float(r['chosen'])==cfg[a]['candidate_offsets'][choice]
                            if a=='POST71':
                                assert r['prior']==priors.get(j,[1/3]*3)
                                metrics['personalized']+=int(r['prior']!=[1/3]*3)
                            metrics['kept']+=r['action']=='approach'
                            metrics['realized']+=r['action']=='approach' and r.get('speed_match')==True
                        assert expected==rec['commands']
                assert n==7500 and metrics['commands']==len(req)
                timing=json.loads((folder/'times.json').read_text())
                rows.append(dict(q=q,seed=s,arm=a,cycles=n,**{k:metrics[k] for k in ['commands','approach','swaps','personalized','kept','realized']},
                    invalidated=sum(e['reason']=='changed_identity_or_lane' for e in updates),over200=timing['wall']['over200'],
                    action_hash=digest((folder/'actions.json').read_bytes()),cycle_hash=digest((folder/'cycles.gz').read_bytes())))
    save(D/'receipts.csv',rows)
if __name__=='__main__':account(Path(sys.argv[1]))
