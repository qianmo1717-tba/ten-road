"""Check the distributed run02 ledgers directly. Optional: compare external scan output and originals."""
import ast,csv,gzip,json,hashlib,sys
from pathlib import Path
from collections import Counter
if not __debug__:raise RuntimeError("enable assertions")
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent))
from model import tests
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def out(name,data):
    with (root/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(data[0]));w.writeheader();w.writerows(data)
groups=('HOMO','BIMODAL','UNIF')
total=Counter();flags=[];checks=[];table=[]
for seed in (1761003,1761004,1761005):
    folder=root/'run02'/str(seed)
    report=json.loads((folder/'summary.json').read_bytes())
    assert report['T05']==tests() and len({report[g]['input_hash'] for g in groups})==1
    with (folder/'boundary.csv').open() as f:bounds=list(csv.DictReader(f))
    for g in groups:
        name=f'4000_{seed}_{g}'
        if len(sys.argv)==3:
            base=Path(sys.argv[1])/'v22/raw'/name/'keep'
            scan=Path(sys.argv[2])/name
            hashes={k:digest(scan/k) for k in ['extra.csv','extra_nose.csv','stress.csv']}
            for k,v in hashes.items():assert v==digest(base/k)
            with (scan/'extra.csv').open() as f:res=next(csv.DictReader(f))
            assert int(res['frames'])==30000 and float(res['min_margin'])>0
            assert not any(int(res[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper'.split())
            checks.append(dict(run=name,**res,**hashes))
        def read(n):
            with gzip.open(folder/(g+'_'+n+'.csv.gz'),'rt',encoding='utf8') as f:return list(csv.DictReader(f))
        rows=read('calls');bids=read('bids')
        c=report[g]['counts']
        assert len(rows)==c['calls'] and len(bids)==c['markets']
        seen=set();hist=set();last={};d=Counter()
        def flag(kind,row):
            flags.append(dict(seed=seed,group=g,kind=kind,tick=row['tick'],R=row.get('R',row['C2']),F=row['F'],C2=row['C2'],C3=row['C3'],C4=row['C4'],bids=row.get('rows','')))
        for x in rows:
            t,r,f=int(x['tick']),x['R'],x['F']
            assert (t,r) not in seen and t%2==0
            seen.add((t,r))
            if last.get(r)!=(t-2,f):assert int(x['updates'])==0 and x['p2']==x['p3']==x['p4']
            last[r]=(t,f)
            if x['reason'] in ('K','Y'):
                d['update']+=1
                assert int(x['begin'])==t-10 and x['actual_dv']!=''
                if '@' in x['donor']:
                    who,end=x['donor'].split('@')
                    assert who!=f and int(end)<=t-10 and (who,int(end)) in hist
                else:assert x['donor'].startswith('fallback:') and x['p2']==x['p4']
                hist.add((f,t))
            a,b,h=[ast.literal_eval(x[k]) for k in ['C2','C3','C4']]
            assert a[0]==ast.literal_eval(x['logged']) and a==b and abs(a[1][2]-h[1][2])<=1e-7
            if a[0]!=h[0]:flag('C4_choice',x);d['C4_C2_choice']+=1
            d['C3_cost']+=float(x['max_delta'])>1e-9
            d['C3_C2_prob']+=abs(float(x['p3'])-float(x['p2']))>1e-9
        for x in bids:
            assert x['C2']==x['C3']==x['C4'] and float(x['advice'])==-.5
            if int(x['terminal_censored']):
                assert int(x['tick'])==30000 and x['recorded']==''
                d['terminal_censored']+=1;flag('terminal',x)
            else:assert x['recorded']!=''
            offers=ast.literal_eval(x['rows'])
            for j in range(3):
                assert min(offers,key=lambda z:(-z[1][j],z[2],z[0]))[0]==x['C'+str(j+2)]
            for who,values,left,p,benefit in offers:
                if p and benefit>0 and abs(p[1]-p[0])>1e-9:
                    flag('M4_joint',x);d['M4_joint']+=1
        for k in ['C3_cost','C3_C2_prob','update','C4_C2_choice','terminal_censored','M4_joint']:assert d[k]==c.get(k,0),(name,k,d[k],c.get(k))
        bs=[x for x in bounds if x['group']==g]
        assert len(bs)==c['possible_full_range'] and sum(int(x['updates'])>0 for x in bs)==c['possible_if_changed']
        table.append(dict(run=name,**c,terminal_count=d['terminal_censored']))
        total.update(c)
for row in table:row.pop('terminal_censored',None)
out('blocks.csv',table);out('exceptions.csv',flags)
if checks:out('rescans.csv',checks)
print(dict(total))
