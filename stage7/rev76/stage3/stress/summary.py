"""Independent aggregate, only primary attempts. Supply work root for additional stop-time sensitivity."""
from pathlib import Path
import sys,csv,gzip,io,json,statistics as st,collections,math
assert __debug__
base=Path(__file__).resolve().parent
d=base/'results'
def load(k):
    with k.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(k,rs):
    with k.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
def zipped(p):
    if p.is_file():b=p.read_bytes()
    else:b=b''.join(k.read_bytes() for k in sorted(p.parent.glob(p.name+'.00?')))
    return list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())))
runs=load(d/'runs.csv');pairs=load(d/'pairs.csv')
source={x['run_id']:x['audit_path'] for x in load(d/'results.csv')}
assert len(source)==len(runs)==156 and len(pairs)==78
idx={(x['case'],x['seed'],x['strategy']):x for x in runs}
assert len(idx)==156
cens=collections.Counter(x['run_id'] for x in zipped(d/'unresolved.csv.gz'))
ap=collections.defaultdict(list)
for x in zipped(d/'ap.csv.gz'):ap[x['run_id']].append(float(x['capped']))
tt=collections.Counter(x['run_id'] for x in load(d/'timeouts.csv'))
for x in runs:
    u=x['run_id']
    assert tt[u]==int(x['timeout']) and cens[u]==int(x['unresolved'])
    assert len(ap[u])==int(x['n_ap']) and (not ap[u] or abs(st.mean(ap[u])-float(x['L']))<1e-8)
    assert not any(int(x[k]) for k in ('sweep','events','fail','stress_frames'))
    assert int(x['frames'])==(60000 if x['case']=='DT005' else 30000)
    if x['case'].startswith('MSG0_'):assert x['states']==idx['MSG0_0',x['seed'],x['strategy']]['states']
for r in pairs:
    a,b=(idx[r['case'],r['seed'],j] for j in ('S000','S111'))
    assert a['input_hash']==b['input_hash']
    for k in ('L','Q','W','E','E_hi'):
        if not r[k]:assert k=='L' and r['case']=='AV0'
        else:assert abs(float(b[k])-float(a[k])-float(r[k]))<1e-8
out=[]
for case in sorted({x['case'] for x in runs}):
    rr=[x for x in pairs if x['case']==case]
    assert len({x['seed'] for x in rr})==3
    out.append(dict(case=case,**{k:st.mean(float(x[k]) for x in rr) if rr[0][k] else '' for k in ('L','Q','W','E','E_low_bound','E_high_bound')},positive_L_seeds=sum(float(x['L'])>1e-8 for x in rr) if rr[0]['L'] else '',unresolved=sum(int(x['unresolved']) for x in rr),timeouts=sum(int(x['timeouts']) for x in rr)))
write(d/'scenarios.csv',out)
m=zipped(d/'latency.csv.gz')
assert all(abs(float(z['receive'])-float(z['send'])-.4)<1e-7 if z['receive'] else z['outcome']=='terminal' for z in m)
print('primary OK',len(runs),sum(cens.values()),len(cens),sum(tt.values()),len(tt),sum(map(len,ap.values())),min(float(x['margin']) for x in runs))
print('delay',collections.Counter(z['outcome'] for z in m))
print('higher L',[(r['case'],r['positive_L_seeds']) for r in out if r['case'] in ('BASE','R720','TRUCK30','MSG10_10')])
p=base.parent/'replication'
z=zipped(p/'pre_scores.csv.gz')
for original in (True,False):
    records=[a for a in z if (a['seed']=='1761001')==original]
    print('brier',len(records),[round(st.mean((float(a[k])-int(a['Y']))**2 for a in records),6) for k in ('C2','C3','ALL','REQUEST')])
ctrl,pulse=json.loads((p/'single_event.json').read_text())
assert ctrl['decision']!=pulse['decision'] and all(ctrl[k]==pulse[k] for k in ['states','response','prefix','steps','input','car'])
if len(sys.argv)>1:
    work=Path(sys.argv[1])
    late=[]
    for x in runs:
        u=x['run_id'];path=work/source[u];cars=load(path/'cars.csv')
        nose={z['id']:float(z['t']) for z in load(path/'extra_nose.csv')}
        miss=un=0
        for row in cars:
            if row['dest']!='X' or not 600<=float(row['request'])<2400:continue
            t=nose[row['id']]
            if t<0:un+=1
            elif row['exited']=='0':miss+=1
        n=int(x['n_exit'])
        late.append(dict(run_id=u,planned=n,unresolved600=cens[u],observed_late=cens[u]-un,late_miss=miss-int(x['miss']),still_unresolved=un,miss_by_stop=miss,E_stop=100*miss/n,E_hi_stop=100*(miss+un)/n))
    write(d/'stop_sensitivity.csv',late)
    print('by stop',sum(x['still_unresolved'] for x in late),sum(x['late_miss'] for x in late))
    for case in ('BASE','R720'):
        a=[x for x in late if idx[case,x['run_id'].split('-')[2],'S000']['run_id']==x['run_id']]
        b=[x for x in late if idx[case,x['run_id'].split('-')[2],'S111']['run_id']==x['run_id']]
        print(case,[(k,st.mean(x[k] for x in b)-st.mean(x[k] for x in a)) for k in ('E_stop','E_hi_stop')])
