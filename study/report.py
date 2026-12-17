"""Reconcile the reference and produce deterministic evidence and paired intervals."""
from measure import *
import io

def audit_table(z,key):
    return list(csv.DictReader(io.StringIO(z.read(next(n for n in z.namelist() if n.endswith('/'+key+'.csv'))).decode('utf-8-sig'))))

def package(arms,out):
    path=out/'evidence.zip'
    with zipfile.ZipFile(path,'w') as z:
        for arm in arms:
            for case in CASES:
                for file in sorted((WORK/'metrics'/arm/case).glob('*.csv')):
                    item=zipfile.ZipInfo('/'.join([arm,case,file.name]))
                    z.writestr(item,file.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    (out/'SHA256.txt').write_text(digest(path.read_bytes())+'  evidence.zip\n',encoding='ascii')
    print(path,path.stat().st_size)

def build(mode):
    arms={'pairs':['base','no_ramp','limit'],'trials':['joint','space']}[mode]
    out=ROOT/'results'/mode
    metrics=WORK/'metrics'
    source=read(BASE/'baseline/V5_per_run.csv')
    with zipfile.ZipFile(BASE/'audit.zip') as z:
        lane={(r['case'],r['id']):r for r in audit_table(z,'发车车道映射')}
        flags={(r['case'],r['ego']):r for r in audit_table(z,'全量交互风险标志')}
    assert len(lane)==55360 and len(flags)==5760
    runs=[]; pairs=[]; summary=[]; intervals=[]; marked=[]; warnings=[]
    for key in CASES:
        ref=read(metrics/'base'/key/'run.csv')[0]
        label,seed=key.split('_N_')
        old=next(s for s in source if s['label']==label and s['seed']==seed)
        for f in ('D_flow','D_main','D_speed'):
            assert abs(float(ref[f])-float(old[f]))<.001,(key,f)
        for row in read(metrics/'base'/key/'lanes.csv'):
            orig=lane.pop((key,row['id']))
            for f in ('departLane','actualLogical','nominalIndex'):assert row[f]==orig[f]
        for r in read(metrics/'base'/key/'events.csv'):
            old=flags.pop((key,r['id']))
            for f in ('peakSlow_s','static','slow10'):assert float(r[f])==float(old[f]),(key,r,f)
            assert float(r['first_s'])==float(old['t'])
            if old['selectedPair']=='1':
                marked.append(dict(case=key,ego=r['id'],rear=old['rear'],**{f:r[f] for f in ['first_s','firstLane','firstLogical','peakSlow_s','static','slideSteps','slopeSteps','status']}))
        for arm in arms:
            current=read(metrics/arm/key/'run.csv')[0]
            assert ref['mainHash']==current['mainHash'] and current['case']==key and arm==current['arm']
            runs.append(current)
            if int(current['warnings']):
                for line in (WORK/arm/key/'run.log').read_text(errors='replace').splitlines():
                    if 'Warning:' in line:warnings.append(dict(arm=arm,case=key,message=line))
            if arm=='base':continue
            pair=dict(arm=arm,case=key,seed=seed,label=label)
            for f in ['D_flow','D_main','D_speed','unfinished','M_delay','M_observedLoss','R_observedLoss','slow10','static','slide']:
                if arm=='no_ramp' and f in ('R_observedLoss','slow10','static','slide'):continue
                if arm=='limit' and f in ('M_observedLoss','R_observedLoss'):continue
                pair[f]=round(float(current[f])-float(ref[f]),6)
            pairs.append(pair)
    assert not lane and not flags and len(marked)==968
    for arm in arms:
        for label in CONFIG['cases']:
            sample=[r for r in runs if r['arm']==arm and r['case'].startswith(label)]
            assert len(sample)==20
            row=dict(arm=arm,label=label)
            for f in ('D_flow','D_main','D_speed','unfinished','M_delay','M_observedLoss','R_observedLoss'):
                row[f]=round(st.mean(float(x[f]) for x in sample),4) if sample[0][f] else ''
            for f in 'vehicles laneDiff undeparted warnings collisions teleport ramps slow10 static slide slope uncleared'.split():
                row[f]=sum(int(x[f]) for x in sample)
            summary.append(row)
            if arm=='base':continue
            group=[p for p in pairs if p['arm']==arm and p['label']==label]
            for f in list(group[0])[4:]:
                values=[p[f] for p in group]
                m=st.mean(values); w=2.093024054*st.stdev(values)/20**.5
                intervals.append(dict(arm=arm,label=label,metric=f,n=20,delta=round(m,5),lo95=round(m-w,5),hi95=round(m+w,5)))
    write(out/'runs.csv',runs)
    fields=dict.fromkeys(dict.fromkeys(k for p in pairs for k in p),'')
    write(out/'paired.csv',[fields|p for p in pairs])
    write(out/'summary.csv',summary)
    write(out/'intervals.csv',intervals)
    if warnings:write(out/'warnings.csv',warnings)
    if mode=='pairs':
        write(out/'candidates.csv',marked)
        print(collections.Counter(r['status'] for r in marked))
    package(arms,out)

if __name__=='__main__':
    build(sys.argv[1])
