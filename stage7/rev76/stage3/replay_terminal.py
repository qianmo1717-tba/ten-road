"""Offline shadow controls. Never call the simulator or change the historical trajectory."""
import json,sys,time,io,gzip
from inputs import *
from model import tests

def save(p,rows):
    w=io.StringIO(newline='')
    f=csv.DictWriter(w,fieldnames=list(rows[0]),lineterminator='\n')
    f.writeheader()
    f.writerows(rows)
    p.write_bytes(gzip.compress(w.getvalue().encode(),mtime=0))

def response(d,t,r,f,u):
    a=d['states'][t,r]
    b=d['states'][t,f]
    z=d['logits'].get((t,r,f,d['gaps'][t,r]['P']))
    return tuple(likelihood(a[0]-b[0],b[1]-a[1],u,z))

def replay(d,sd):
    live={}
    hist=[]
    count=Counter()
    ledger=[]
    scores={}
    s=d['states']
    elapsed=[]
    errs=Counter()
    for z in d['calls']:
        start=time.perf_counter()
        t,r=key(z)
        f=z['F']
        g=d['gaps'][t,r]
        a=s[t,r]
        b=s.get((t,f))
        human=bool(f and d['kind'][f][0]=='H')
        if r not in live or live[r].f!=f or live[r].last!=t-2:
            live[r]=Track(f,t)
            count['segments']+=1
        tr=live[r]
        tr.last=t
        reason='automatic' if f and not human else 'absent' if not f else 'short'
        begin=tr.start
        actual=None
        if t-begin>=10 and human:
            count['opportunity']+=1
            reason,actual=evidence(d,r,f,t)
            if reason in ('K','Y'):
                assert tr.check(f,t,human,begin,t,False,actual)=='ok'
                like=response(d,begin,r,f,actual)
                q=Hist(f,begin,t,d['kind'][f],False,context(d,begin,r)[0],prior)
                h=tr.update(like,reason=='Y',q,hist,sd)
                hist.append(h)
                count['update']+=1
                count['match' if '@' in tr.donor else 'fallback']+=1
            else:tr.start=t
            count['window_'+reason]+=1
        if not human:tr.start=t
        count['calls']+=1
        count['human']+=human
        count['has_history']+=tr.n>0
        ws=[prior,tr.w,tr.other]
        options=[[],[],[]]
        probs={}
        residual=0.
        bounds=[]
        details=[]
        for c in d['opts'][t,r]:
            j=int(c['step'])
            slot=int(c['slot'])
            if slot==0 and human:
                l=response(d,t,r,f,j)
                p=[dot(l,w) for w in ws]
                probs[j]=p
                err=abs(p[0]-float(c['p']))
                errs['max_abs_p']=max(err,errs['max_abs_p'])
                if err>1e-5:count['p_mismatch']+=1
            else:p=[float(c['p'])]*3
            if c['feasible']!='1':continue
            base=float(c['cost'])
            delta=0.
            if slot==0:
                k,y=branch(a,b,s.get((t,z['P'])),j)
                delta=y-k
                residual=max(residual,abs(k+p[0]*delta-base))
            ends=[base+(h-p[0])*delta for h in (0,1)] if slot==0 and human else [base]
            bounds.append((min(ends),max(ends),slot,j))
            if slot==0:details.append((j,delta,*p))
            for i in range(3):options[i].append((base+(p[i]-p[0])*delta,slot,j))
        errs['max_abs_cost']=max(errs['max_abs_cost'],residual)
        if residual>.001:count['cost_mismatch']+=1
        assert len(options[0])==int(z['candidates'])
        winners=[min(o,key=lambda x:x[0]) if o else (1e8,-1,0) for o in options]
        tol=2e-4
        called=any(abs(v[1]-v[0])>1e-9 for v in probs.values())
        mincost=min((u for _,u,_,_ in bounds),default=1e8)
        possible=any(l<=mincost+tol and (slot,j)!=winners[0][1:] for l,_,slot,j in bounds)
        count['possible_full_range']+=possible
        count['possible_if_changed']+=possible and called
        effect=max((abs(a0[0]-a3[0]) for a0,a3 in zip(*options[:2])),default=0.)
        count['C3_cost']+=effect>1e-9
        count['C3_cost_measurable']+=effect>tol
        count['C3_winner_cost']+=abs(winners[0][0]-winners[1][0])>1e-9
        count['empty']+=not options[0]
        errs['max_cost_move']=max(errs['max_cost_move'],effect)
        orig=(int(z['target']),int(z['dv']))
        count['c2_choice_mismatch']+=int(orig!=winners[0][1:])
        lead=s.get((t,g['lead']))
        acc=(a[1]-s[t-1,r][1])*10
        cmds=[command(a,lead,acc,j,float(z['ms'])) for _,slot,j in winners]
        diff=abs(cmds[0][0]-float(z['advice']))
        errs['max_abs_cap']=max(errs['max_abs_cap'],diff)
        if diff>.0001:count['cap_mismatch']+=1
        p=probs.get(0,[0.,0.,0.])
        scores[t,r,f]=p
        opt=sorted(options[0])
        if len(opt)>1 and opt[1][0]-opt[0][0]<2e-6:count['rounded_tie']+=1
        for i,j in ((1,0),(2,0),(1,2)):
            tag=['C2','C3','C4'][i]+'_'+['C2','C3','C4'][j]+'_'
            count[tag+'prob']+=any(abs(v[i]-v[j])>1e-9 for v in probs.values())
            count[tag+'choice']+=winners[i][1:]!=winners[j][1:]
            count[tag+'first']+=winners[i][2]!=winners[j][2]
            for a1,label in enumerate(('cap','bias','command')):
                count[tag+label]+=abs(cmds[i][a1]-cmds[j][a1])>1e-7
        ms=1000*(time.perf_counter()-start)
        elapsed.append(ms)
        m=d['merge'].get(r,{})
        ledger.append(dict(tick=t,R=r,F=f,P=z['P'],begin=begin,reason=reason,actual_dv=actual,updates=tr.n,
            slot0=details,possible=int(possible),max_delta=effect,donor=tr.donor,p2=p[0],p3=p[1],p4=p[2],cost_residual=residual,
            logged=str(orig),logged_cap=z['advice'],logged_ms=z['ms'],actual_next_a=(s[t+1,r][1]-a[1])*10 if (t+1,r) in s else '',
            lateral=m.get('t',''),back_at_merge=m.get('back',''),complete=d['results'][r],
            **{'C'+str(i+2):str((winners[i][1:],cmds[i])) for i in range(3)}))
    bids=defaultdict(list)
    for x in d['ranks']:bids[tick(x),x['target']].append(x)
    market=[]
    for (t,f),group in bids.items():
        count['markets']+=1
        count['contested']+=len(group)>1
        assert sum(x['result']=='speed' for x in group)==1 and ((t,f) in d['speed'] or t==30000)
        rows=[]
        for x in group:
            r=x['owner']
            score=float(x['value'])
            p=scores.get((t,r,f))
            benefit=None
            values=[score]*3
            if p is not None:
                count['scored_bids']+=1
                a,b=s[t,r],s[t,f]
                eta=clip((65-a[0])/max(3,a[1]),.2,10)
                slack=a[0]-a[2]-b[0]+(a[1]-b[1])*eta-need(b[1],a[1])
                benefit=min(max(0,-slack),.1*(eta-.1))/max(1,a[1])
                count['M4_delta_p']+=abs(p[1]-p[0])>1e-9
                count['M4_nonzero_benefit']+=benefit>0
                count['M4_joint']+=benefit>0 and abs(p[1]-p[0])>1e-9
                values=[score+.30*(v-p[0])*benefit/30.10445 for v in p]
            rows.append((r,values,float(x['remaining']),p,benefit))
            count['bids']+=1
            for j in (1,2):count['C'+str(j+2)+'_M4_value']+=abs(values[j]-values[0])>1e-12
        winners=[min(rows,key=lambda v:(-v[1][j],v[2],v[0]))[0] for j in range(3)]
        assert winners[0]==next(x['owner'] for x in group if x['result']=='speed')
        for j in (1,2):count['C'+str(j+2)+'_M4_owner']+=winners[j]!=winners[0]
        terminal=(t,f) not in d['speed']
        if terminal:
            assert t==30000
            count['terminal_censored']+=1
        else:assert float(d['speed'][t,f]['advice'])==-.5
        market.append(dict(tick=t,F=f,rows=rows,C2=winners[0],C3=winners[1],C4=winners[2],
                           recorded='' if terminal else d['speed'][t,f]['actual'],advice=-.5,terminal_censored=int(terminal)))
    assert not any(count[k] for k in ('p_mismatch','cost_mismatch','cap_mismatch','c2_choice_mismatch'))
    report=dict(counts=dict(count),errors=dict(errs),input_hash=d['rec']['input_hash'],states=d['rec']['states'],
                historical_peak_ms=float(d['stats']['peak_ms']),historical_margin=float(d['stats']['min_margin']),
                shadow_loop_peak_ms=max(elapsed),conservation_seconds=3000)
    return report,ledger,market

def main(root,out):
    assert not out.exists()
    out.mkdir(parents=True)
    n,sd=training(root)
    report=dict(T05=tests(),training_n=n,sd=sd)
    for group in ('HOMO','BIMODAL','UNIF'):
        d=load(root,'4000_1761001_'+group)
        res,ledger,market=replay(d,sd)
        report[group]=res
        save(out/(group+'_calls.csv.gz'),ledger)
        save(out/(group+'_bids.csv.gz'),market)
        print(group,json.dumps(res),flush=True)
    assert len({report[k]['input_hash'] for k in ('HOMO','BIMODAL','UNIF')})==1
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
