"""Offline reanalysis. No raw road or survey files required."""
from mechanism import *
import json,math
from statistics import mean
from collections import Counter,defaultdict
OUT=HERE/'results'
OLD=HERE.parent/'rev71/results'
def read(path):
    with path.open(encoding='utf8') as f: return list(csv.DictReader(f))

def packed(p):
    with zipfile.ZipFile(p) as z:
        return list(csv.DictReader(z.read(p.stem+'.csv').decode().splitlines()))

def boot(numerators,denominators=None):
    x=np.array(numerators,float)
    n=len(x)
    y=np.ones(n) if denominators is None else np.array(denominators,float)
    rng=np.random.default_rng(720)
    v=[]
    for _ in range(100):
        k=rng.integers(0,n,(100,n))
        v.extend(x[k].sum(1)/y[k].sum(1))
    return tuple(round(float(a),10) for a in np.quantile(v,[.025,.975]))

def exact(w,l):
    n=w+l
    return min(1.,2*sum(math.comb(n,k) for k in range(min(w,l)+1))/2**n)

def local(dst):
    data=packed(OUT/'mechanism.zip')+packed(OUT/'law.zip')
    old={(int(x['seed']),x['arm']):x for x in packed(HERE.parent/'results/local.zip') if x['stratum']=='base'}
    d={(int(x['seed']),x['arm']):x for x in data}
    assert len(d)==len(data)==1280*7+1024
    effects=[]
    groups=[]
    diagnostic=[]
    cases=[]
    for name,seeds in [('old',range(710000,710256)),('new',range(720000,721024))]:
        for i in seeds:
            for arm,code in [('passive','B4'),('post','B5'),('fixed','fixed'),('truth','B7')]:
                if name=='old':
                    assert all(d[i,arm][k]==old[i,code][k] for k in ('merged','actions','status','launch','overlap'))
            for a in ['post_replay','geo_replay']:
                assert d[i,a]['target']==d[i,'passive']['target']
        for a in sorted({key[1] for key in d if key[0]==seeds[0]}):
            b=[d[i,a] for i in seeds]
            groups.append(dict(group=name,arm=a,n=len(b),mean_brake=mean(float(x['brake']) for x in b),
                **{k:sum(int(x[k]) for x in b) for k in ('merged','overlap','ego_hit')},
                unresolved=sum(x['status']=='unresolved' for x in b)))
        b=[d[i,'post'] for i in seeds]
        diagnostic.append(dict(group=name,n=len(b),**{k:sum(float(x[k] or 0)>1e-9 for x in b)
                for k in ('replan','updated','score_shift','any_gain','one_gain','actual_gain')}))
        tests=[('post','fixed'),('post','passive'),('post_replay','passive'),('post','post_replay'),
               ('geo','geo_replay'),('geo','passive'),('post','geo'),('truth','fixed')]
        if name=='new': tests.extend([('law','fixed'),('truth','law')])
        for a,b in tests:
            pairs=[(d[i,a],d[i,b]) for i in seeds]
            delta=[int(x['merged'])-int(y['merged']) for x,y in pairs]
            w,l=delta.count(1),delta.count(-1)
            lo,hi=boot(delta)
            effects.append(dict(group=name,left=a,right=b,n=len(delta),wins=w,losses=l,difference=w-l,
                delta=mean(delta),lo=lo,hi=hi,exact_p=exact(w,l),
                actions=sum(x['actions']!=y['actions'] for x,y in pairs),
                motion=sum(x['target']!=y['target'] for x,y in pairs),
                extra_brake=sum(float(x['brake'])>float(y['brake'])+1e-8 for x,y in pairs)))
            for x,y in pairs:
                if x['merged']!=y['merged'] and (a,b) in [('post','post_replay'),('truth','law')]:
                    cases.append(dict(seed=x['seed'],left=a,right=b,act_left=x['actions'],act_right=y['actions'],
                        ok_left=x['merged'],ok_right=y['merged'],brake_left=x['brake'],brake_right=y['brake']))
    for file,rows in [('arms',groups),('effects',effects),('bounds',diagnostic),('discordant',cases)]:
        table(dst/(file+'.csv'),rows)

def road(dst):
    out=[]
    for path in sorted(OLD.glob('*_POST71.zip')):
        with zipfile.ZipFile(path) as z,zipfile.ZipFile(OLD/path.name.replace('POST71','FIX71')) as frozen:
            j=lambda file,k:json.loads(file.read(k+'.json'))
            csvfile=lambda k:list(csv.DictReader(z.read(k+'.csv').decode().splitlines()))
            a,b=[j(file,'approach') for file in (z,frozen)]
            assert len(a)==len(b)
            assert j(z,'summary')['fcd']==j(frozen,'summary')['fcd']
            upd=[x for x in j(z,'handoff')['updates'] if x['reason']=='updated']
            reuse=set()
            changes=Counter()
            for x,y in zip(a,b):
                assert all(x[k]==y[k] for k in ('n','id','pair','rear','actual','target'))
                used=[i for i,e in enumerate(upd) if e['j']==x['rear'] and e['n']<=x['n']]
                if used:
                    reuse.add(used[-1])
                    assert np.allclose(x['prior'],upd[used[-1]]['posterior'])
                for k in ('prior','scores','prob'):
                    changes[k]+=int(np.max(abs(np.array(x[k])-y[k]))>1e-9)
                changes['chosen']+=int(x['chosen']!=y['chosen'])
            s=j(z,'summary')
            events=csvfile('events')
            types={x['id']:x['type'] for x in csvfile('vehicles')}
            requests={x['vehicle_id'] for x in csvfile('requests') if x['role']=='head'}
            def kind(e):
                ids=[v for v in (e['rear'],e['front']) if v.startswith('R')]
                return 'requested' if any(i in requests for i in ids) else 'no_request_auto' if any(types[i].endswith('A') for i in ids) else 'human_only'
            ev=Counter((e['code'],kind(e)) for e in events if any(v.startswith('R') for v in [e['rear'],e['front']]))
            out.append(dict(run=path.stem,updates=len(upd),reused=len(reuse),calls=len(a),
                    **{k:changes[k] for k in ('prior','prob','scores','chosen')},
                    **{c+'_'+t:ev[c,t] for c in ('dynamic','static') for t in ('requested','no_request_auto','human_only')},
                    mrm=s['mrm'],mrm_vehicles=len({x['id'] for x in s['failures'] if x['action']=='minimum_risk'})))
    table(dst/'network.csv',out)

def recordings(dst):
    out=[]
    for split in ['E2','E3']:
        a=[r for r in read(OUT/'blocks.csv') if r['split']==split]
        ref={x['arm']:x for x in read(HERE.parent/'results/predict.csv') if x['split']==split and x['horizon']=='all'}
        for metric,refkey in [('nll_sum','driver_nll'),('brier_sum','driver_Brier_Y')]:
            n=[int(x['n']) for x in a]
            y=[float(x[metric]) for x in a]
            estimate=sum(y)/sum(n)
            assert abs(estimate-(float(ref['online'][refkey])-float(ref['fixed'][refkey])))<1e-9
            lo,hi=boot(y,n)
            out.append(dict(split=split,measure=metric,blocks=len(n),tracks=sum(n),lower_blocks=sum(i<0 for i in y),delta=estimate,lo=lo,hi=hi))
    table(dst/'recordings.csv',out)

def compete(dst):
    out=[]
    contrasts=[]
    old={(r['seed'],r['cell']):r for r in packed(OLD/'local.zip') if r['arm']=='coast'}
    for group in ['old','new','extra']:
        data=packed(OUT/('adaptive.zip' if group=='extra' else 'competition.zip'))
        b=[x for x in data if group=='extra' or (group=='old')==x['seed'].startswith('71')]
        assert len(b)==len({(x['seed'],x['truck'],x['close']) for x in b})==dict(old=128,new=256,extra=512)[group]
        if group=='old':
            for x in b:
                for k,u in [('cut','1'),('stay','2')]:
                    ref=old[x['seed'],x['truck']+x['close']+u]
                    assert ref['merged']==x['post71_'+k] and ref['actions']==x['post71_code']
        for m in ['ignore','mean','retain','post71']+(['upper'] if group!='extra' else []):
            vals={k:sum(int(x[m+'_'+k]) for x in b) for k in ['stay','cut','both']}
            out.append(dict(group=group,arm=m,n=len(b),**vals,
                 mean_brake=mean(float(x[m+'_brake']) for x in b) if m!='upper' else '',
                 hits=sum(int(x[m+'_'+k+'_hit']) for x in b for k in ['stay','cut']) if m!='upper' else '',
                 unresolved=sum(int(x[m+'_'+k+'_unresolved']) for x in b for k in ['stay','cut']) if m!='upper' else ''))
        for m in ['ignore','mean','post71']:
            for k in ('both','cut','stay'):
                clusters=defaultdict(list)
                for x in b: clusters[x['seed']].append(int(x['retain_'+k])-int(x[m+'_'+k]))
                assert all(len(y)==4 for y in clusters.values())
                diff=[mean(y) for y in clusters.values()]
                lo,hi=boot(diff)
                contrasts.append(dict(group=group,versus=m,metric=k,clusters=len(diff),delta=mean(diff),lo=lo,hi=hi))
    table(dst/'competition.csv',out)
    table(dst/'contrasts.csv',contrasts)

def stress(dst):
    data=packed(OUT/'stress.zip')
    out=[]
    for react in ('0','1'):
        b={(int(x['seed']),x['arm']):x for x in data if x['react']==react}
        assert len(b)==5120
        for arm,ref in [('post','passive'),('post','post_replay'),('post','fixed'),('post','geo')]:
            pairs=[(b[i,arm],b[i,ref]) for i in range(720000,721024)]
            delta=[int(x['merged'])-int(y['merged']) for x,y in pairs]
            lo,hi=boot(delta)
            out.append(dict(react=react,left=arm,right=ref,n=len(pairs),
                left_n=sum(int(x['merged']) for x,y in pairs),right_n=sum(int(y['merged']) for x,y in pairs),
                wins=delta.count(1),loss=delta.count(-1),delta=mean(delta),lo=lo,hi=hi,
                switches=sum(x['actions']!=y['actions'] for x,y in pairs),
                overlap=sum(int(x['overlap']) for x,y in pairs),other_overlap=sum(int(y['overlap']) for x,y in pairs),
                unresolved=sum(x['status']=='unresolved' or y['status']=='unresolved' for x,y in pairs)))
    table(dst/'stress.csv',out)

def make(dst):
    local(dst)
    road(dst)
    recordings(dst)
    compete(dst)
    stress(dst)

if __name__=='__main__': make(Path(sys.argv[1]))
