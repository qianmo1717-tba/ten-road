"""Rebuild the V5.3 release from checked measurements. No trajectory exclusions."""
from v53 import *
from statistics import mean,stdev
import collections, gzip, math
OUT=ROOT/'results'/'v53'
BATCHES={'old':(CASES,['reference','step','mid','original_right']),
         'new':(NEW,['reference','step'])}
COUNTS='slow10 static slide rejected slope th thSlow thStatic thTail brakeM brakeR warnings collisions teleport unfinished undeparted uncleared'.split()
MEANS='D_main D_flow D_speed M_observedLoss R_observedLoss M_delay R_delay thSpeed thPos'.split()

def folder(a,k):return WORK/'metrics'/('v53_'+a)/k
def collect(a,k):
    data=read(folder(a,k)/'summary.csv')[0]
    assert data['arm']==a and data['case']==k
    data['demandSHA256']=data.pop('mainHash')
    return data

def check_probe():
    def before(d):
        h=hashlib.sha256()
        with gzip.open(d/'track.xml.gz','rb') as f:
            for line in f:
                if b'<timestep time="267.000"' in line:return h.digest()
                if b'<vehicle ' in line or b'<timestep ' in line:h.update(line)
        raise ValueError('missing probe frame')
    k=DEV[0]
    assert before(WORK/'space'/k)==before(WORK/'v53_probe'/k)

def transitions():
    for batch,(keys,_) in BATCHES.items():
        for label in CONFIG['cases']:
            tally=collections.defaultdict(collections.Counter)
            for k in keys:
                if not k.startswith(label):continue
                def events(a):return {r['id']:r for r in read(folder(a,k)/'cross.csv')}
                x,y=events('reference'),events('step')
                assert x.keys()==y.keys() and len(x)==96
                for i,v in x.items():
                    assert v['type']==y[i]['type']
                    for field in ('slow10','static','slideSteps','slopeSteps'):
                        tally[field][int(v[field])>0,int(y[i][field])>0]+=1
            for field,c in tally.items():
                yield dict(batch=batch,label=label,metric=field,n=sum(c.values()),
                           neither=c[False,False],resolved=c[True,False],
                           new=c[False,True],persistent=c[True,True])

def build():
    check_probe()
    OUT.mkdir(exist_ok=True,parents=True)
    runs=[];intervals=[];pairs=[];summary=[];alerts=[];focus=[];logs=[]
    compressed={}
    for batch,(keys,arms) in BATCHES.items():
        for k in keys:
            ref=collect('reference',k)
            label,seed=k.split('_N_')
            for a in arms:
                s=collect(a,k)
                assert ref['demandSHA256']==s['demandSHA256']
                assert s['ramps']=='96' and s['vehicles']==ref['vehicles']
                runs.append(dict(batch=batch,**s))
                if int(s['warnings']):
                    log=(WORK/('v53_'+a)/k/'run.log').read_text(errors='ignore')
                    logs.extend(dict(arm=a,case=k,text=l) for l in log.splitlines() if 'Warning:' in l)
                f=folder(a,k)/'cross.csv'
                events=read(f)
                assert len({x['id'] for x in events})==len(events)==96
                assert sum(x['static']=='1' for x in events)==int(s['static'])
                assert sum(x['slow10']=='1' for x in events)==int(s['slow10'])
                compressed[f'{batch}/{a}/{k}.csv']=f.read_bytes()
                if a=='step':
                    alerts.extend(dict(batch=batch,case=k,**x) for x in events if x['status']!='screened')
                if a!='reference':
                    pairs.append(dict(batch=batch,label=label,seed=seed,arm=a,
                                      **{j:round(float(s[j])-float(ref[j]),6) for j in COUNTS+MEANS}))
        for label in CONFIG['cases']:
            for a in arms:
                group=[s for s in runs if s['batch']==batch and s['arm']==a and s['case'].startswith(label)]
                assert len(group)==20
                summary.append(dict(batch=batch,label=label,arm=a,n=len(group),
                    **{f:sum(int(r[f]) for r in group) for f in COUNTS},
                    **{f:round(mean(float(r[f]) for r in group),4) for f in MEANS},
                    peak_s=max(float(r['peak']) for r in group)))
                if a=='reference':continue
                z=[p for p in pairs if p['batch']==batch and p['label']==label and p['arm']==a]
                assert len({p['seed'] for p in z})==len(z)==20
                for f in COUNTS+MEANS:
                    x=[p[f] for p in z]
                    m=mean(x); w=2.093024054*stdev(x)/math.sqrt(len(x))
                    intervals.append(dict(batch=batch,label=label,arm=a,metric=f,n=len(x),
                        delta=round(m,5),lo95=round(m-w,5),hi95=round(m+w,5),
                        negative=sum(v<0 for v in x),equal=x.count(0),positive=sum(v>0 for v in x)))
    pilot=[]
    for a in ['reference','help','step','both','guard','probe']:
        for k in (DEV[:1] if a=='probe' else DEV):
            pilot.append(collect(a,k))
            if a in ['probe','help','both','guard']:
                compressed[f'pilot/{a}/{k}.csv']=(folder(a,k)/'cross.csv').read_bytes()
            if k==DEV[0]:
                compressed[f'traces/{a}_R0035.csv']=(folder(a,k)/'trace.csv').read_bytes()
                focus.append(dict(arm=a,**next(x for x in read(folder(a,k)/'cross.csv') if x['id']=='R0035')))
    for name,rows in [('runs',runs),('paired',pairs),('summary',summary),('intervals',intervals),
                      ('pilot',pilot),('R0035',focus),('review',alerts)]:
        write(OUT/(name+'.csv'),rows)
    write(OUT/'transitions.csv',list(transitions()))
    write(OUT/'warnings.csv',logs or [dict(arm='',case='',text='No warnings')])
    path=OUT/'events.zip'
    with zipfile.ZipFile(path,'w') as z:
        for k,b in sorted(compressed.items()):
            z.writestr(zipfile.ZipInfo(k),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    from figure53 import build as draw
    draw()
    files=sorted([path,OUT/'R0035.svg',*OUT.glob('*.csv')])
    (OUT/'SHA256.txt').write_text(''.join(digest(f.read_bytes())+'  '+f.name+'\n' for f in files),encoding='ascii')
    print(len(runs),'runs',len(pairs),'pairs',len(alerts),'to review',len(logs),'warnings')

if __name__=='__main__':build()
