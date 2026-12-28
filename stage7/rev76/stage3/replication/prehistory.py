"""Prehistory ablation registered at 95c4087. See prehistory_protocol.md."""
import sys, csv, gzip, struct
from collections import Counter,defaultdict
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import inputs as m
assert __debug__
raw=Path(sys.argv[1])
def dump(name,data):
    with (here/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(data[0]));w.writeheader();w.writerows(data)
import ast,math
from model import command,prior,posterior,likelihood,dot
from replay_terminal import response
summary=[];detail=[];scores=[];switch=[];markets=[]
methods=['C2','C3','ALL','REQUEST']
def packed(name,rows):
    import io
    tmp=io.StringIO(newline='')
    w=csv.DictWriter(tmp,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    (here/name).write_bytes(gzip.compress(tmp.getvalue().encode(),mtime=0))

for seed in (1761001,1761003,1761004,1761005):
    for group in ('HOMO','BIMODAL','UNIF'):
        name=f'4000_{seed}_{group}'
        folder=raw/'v22/raw'/name/'keep'
        d=m.load(raw,name)
        gaps=d['gaps']
        # End at first TREE observation, before its first prospective interval.
        first={}
        for z in d['calls']:
            t,r=m.key(z)
            if r not in first:first[r]=(t,z['F'])
        segments=[];wanted=defaultdict(set)
        for r,(t,f) in first.items():
            if not f or d['kind'][f][0]!='H':continue
            u=t
            while gaps.get((u-2,r),{}).get('F')==f:u-=2
            segments.append((r,f,u,t))
            for j in range(u,t+1,2):
                for v in (j-1,j):wanted[v].update([r,f,gaps[j,r]['P']])
        ids=list(d['kind'])
        ix={i:k for k,i in enumerate(ids)}
        fmt=struct.Struct('<ifffB')
        with (folder/'states.bin').open('rb') as stream:
            for j in range(1,30001):
                n=struct.unpack('<i',stream.read(4))[0]
                if j not in wanted:stream.seek(n*fmt.size,1);continue
                select={ix[i] for i in wanted[j] if i}
                for k,x,y,v,l in fmt.iter_unpack(stream.read(n*fmt.size)):
                    if k in select:d['states'][j,ids[k]]=(x,v,16.5 if d['kind'][ids[k]][1]=='T' else 4.8,l)
        req=m.read(folder/'requests_log.csv')
        initial={};C=Counter()
        # Only use request timestamps and identities. Never inspect acceptance or action.
        for r,f,u,t in segments:
            ts=sorted(m.tick(z) for z in req if z['scheme']=='S3' and z['ramp']==r and z['id']==f and u<=m.tick(z)<t)
            w=[prior,prior,prior,prior]
            for j in range(t-((t-u)//10-1)*10,t+1,10):
                label,dv=m.evidence(d,r,f,j)
                if label not in ('K','Y'):continue
                a=d['states'][j-10,r];b=d['states'][j-10,f]
                # The frozen fallback is the only model with no pre-TREE logits required.
                like=tuple(likelihood(a[0]-b[0],b[1]-a[1],dv,None))
                for k in (2,3):
                    if k==3 and (not ts or ts[0]>=j-10):continue
                    w[k]=posterior(w[k],like,label=='Y')
                    C[methods[k]+'_warm']+=1
            initial[t,r,f]=w
        folder=here.parent/'results' if seed==1761001 else here/'run02'/str(seed)
        def ledger(kind):
            with gzip.open(folder/(group+'_'+kind+'.csv.gz'),'rt',encoding='utf8') as fp:return list(csv.DictReader(fp))
        rawstate=d['states']
        live={};pred={};event={}
        for row in ledger('calls'):
            t,r,f=int(row['tick']),row['R'],row['F']
            key=(t,r,f)
            C['calls']+=1
            if not f or d['kind'][f][0]!='H':continue
            C['human']+=1
            if r not in live or live[r][:2]!=(t-2,f):
                w=initial.get(key,[prior]*4).copy()
            else:w=live[r][2]
            live[r]=(t,f,w)
            if row['reason'] in ('K','Y'):
                u=int(row['begin']); y=int(row['reason']=='Y')
                assert u==t-10 and (u,r,f) in pred
                p=pred[u,r,f]
                scores.append(dict(seed=seed,group=group,R=r,F=f,begin=u,Y=y,**dict(zip(methods,p))))
                like=response(d,u,r,f,float(row['actual_dv']))
                for i in range(1,4):w[i]=posterior(w[i],like,y)
            probs={j:[dot(response(d,t,r,f,j),wi) for wi in w] for j in (-1,0,1)}
            pred[key]=probs[0]
            assert max(abs(float(row['p'+str(k+2)])-probs[0][k]) for k in (0,1))<1e-8
            slots=ast.literal_eval(row['slot0'])
            delta={j:z for j,z,*_ in slots}
            opts=[[] for i in w]
            for x in d['opts'][t,r]:
                if x['feasible']!='1':continue
                slot,j=int(x['slot']),int(x['step'])
                for k in range(4):
                    diff=(probs[j][k]-probs[j][0])*delta[j] if slot==0 else 0
                    opts[k].append((float(x['cost'])+diff,slot,j))
            win=[min(o,key=lambda x:x[0]) if o else (1e8,-1,0) for o in opts]
            a=rawstate[t,r];lead=rawstate.get((t,d['gaps'][t,r]['lead']))
            cmd=[command(a,lead,(a[1]-rawstate[t-1,r][1])*10,x[2],float(row['logged_ms'])) for x in win]
            for k in (0,1):
                orig=ast.literal_eval(row[methods[k]])
                assert orig[0]==win[k][1:] and abs(orig[1][-1]-cmd[k][-1])<1e-7
            for k in (1,2,3):
                tag=methods[k]+'_'
                C[tag+'prob']+=any(abs(v[k]-v[0])>1e-9 for v in probs.values())
                C[tag+'cost']+=any(abs(a0[0]-ak[0])>1e-9 for a0,ak in zip(opts[0],opts[k]))
                C[tag+'choice']+=win[k][1:]!=win[0][1:]
                C[tag+'first']+=win[k][2]!=win[0][2]
                C[tag+'command']+=abs(cmd[k][-1]-cmd[0][-1])>1e-7
                if win[k][1:]!=win[0][1:]:
                    switch.append(dict(seed=seed,group=group,R=r,F=f,tick=t,method=methods[k],c2=win[0],alt=win[k],cmd2=cmd[0],cmd=cmd[k]))
            if abs(probs[0][2]-probs[0][1])>1e-9 or abs(probs[0][3]-probs[0][1])>1e-9:
                detail.append(dict(seed=seed,group=group,R=r,F=f,tick=t,**{k:round(p,9) for k,p in zip(methods,probs[0])},slot=win[0][1],j=win[0][2]))
        for row in ledger('bids'):
            t,f=int(row['tick']),row['F']
            offers=ast.literal_eval(row['rows'])
            sets=[[] for _ in methods]
            for who,vals,left,prob,benefit in offers:
                for k in range(4):
                    diff=0
                    if prob and (t,who,f) in pred:
                        p=pred[t,who,f]
                        diff=.30*(p[k]-p[0])*benefit/30.10445
                    if k<2:assert abs(vals[k]-vals[0]-diff)<1e-10
                    sets[k].append((-(vals[0]+diff),left,who))
                    C[methods[k]+'_value']+=abs(diff)>1e-12
            winners=[min(q)[2] for q in sets]
            assert winners[0]==row['C2']
            for k in range(1,4):C[methods[k]+'_owner']+=winners[k]!=winners[0]
            if len(set(winners))>1:markets.append(dict(seed=seed,group=group,tick=t,F=f,owners=winners))
        ys=[x for x in scores if x['seed']==seed and x['group']==group]
        C['windows']=len(ys)
        for k in methods:C[k+'_brier']=sum((x[k]-x['Y'])**2 for x in ys)/len(ys)
        print(name,len(ys),len(switch),len(markets),flush=True)
        summary.append(dict(seed=seed,group=group,**C))
dump('prehistory.csv',summary)
packed('pre_scores.csv.gz',scores)
packed('pre_calls.csv.gz',detail)
import json
(here/'pre_changes.json').write_text(json.dumps(dict(choice=switch,owner=markets),indent=2))
