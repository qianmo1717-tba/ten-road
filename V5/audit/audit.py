"""Replay FCD at every simulation tick; all accounting windows are left-closed."""
from model import *
from identify import *
import gzip,xml.etree.ElementTree as ET
from collections import Counter,defaultdict
from statistics import mean
from bisect import bisect_right
def avg(x):return round(mean(x),4) if x else ''
W=P['windows']
def frames(d,L,types):
    pos={'U':0,'R':500,'A':800,'T':800+L,'D':890+L,'K':1590+L}
    sz={v.get('id'):(float(v.get('length')),float(v.get('width'))) for v in ET.parse(d/'flow.rou.xml').getroot().findall('vType')}
    dims={i:sz[k] for i,k in types.items()}
    with gzip.open(d/'track.xml.gz','rt',encoding='utf8') as f:
        for line in f:
            if line.startswith('    <timestep '):
                t=float(line.split('"')[1]); cars=[]
                if '/>' in line:yield t,cars
            elif line.startswith('        <vehicle '):
                a=line.split('"')
                v=a[1];y=float(a[5]);m=a[11][0];l=int(a[11][-1])+(m not in 'RA')
                length,w=dims[v]
                cars.append(Car(v,pos[m]+float(a[9]),y,l,length,w,float(a[7]),float(a[13]),occupancy(y,w,l)))
            elif line.startswith('    </timestep'):yield t,cars
def analyse(case):
    key,seed,group,flow,opt=case;d=Path('runs')/key;L=opt['length']
    demand=rows(d/'demand.csv');types={r['id']:r['type'] for r in demand};due={r['id']:float(r['due']) for r in demand}
    trips={r.get('id'):r.attrib for r in ET.parse(d/'trips.xml').getroot()}
    assert types.keys()==trips.keys()
    first={};exitT={};last={};cross={};start={};clear={};before={};obs=Observer()
    inter=[];ex=[];lc=[];bad=[];signals=[];balance=[];lanes=[];samples=[];stopped=[];local=[]
    old=set();begin=Counter();C=Counter();qmax=Counter();qsum=Counter();k=0;tick=0;mn={};nocc=0;lastq=-1
    for t,cars in frames(d,L,types):
        assert abs(t-tick*DT)<1e-5,(key,t,tick)
        tick+=1
        now={v.id:v for v in cars}; assert len(now)==len(cars)
        for vid in before.keys()-now.keys():
            assert vid not in exitT
            exitT[vid]=t;C[before[vid].lane,'out']+=1
        occ=[[] for _ in range(6)];queue=Counter();mins={};maxs={}
        for v in cars:
            vid=v.id;l=v.lane;p=before.get(vid)
            if p is None:
                assert vid not in first
                first[vid]=t;C[l,'in']+=1
            else:
                C[l,'km']+=max(0,v.s-p.s)/1000
                if l!=p.lane:
                    C[l,'to']+=1;C[p.lane,'from']+=1
                    lc.append([t,vid,p.lane,l,round(v.s,3)])
                if vid.startswith('R'):
                    if 1 in v.occ and 1 not in p.occ:start.setdefault(vid,t)
                    if 0 in p.occ and 0 not in v.occ:clear.setdefault(vid,t)
                for tag,x in (('U' if vid[0]=='M' else 'R',600 if vid[0]=='M' else 700),('D',1390+L),('K',1820+L)):
                    if p.s<x<=v.s:
                        assert (tag,vid) not in cross
                        cross[tag,vid]=(t,l,v.speed)
            if v.speed<1:
                queue[l]+=1;mins[l]=min(mins.get(l,1e6),v.s-v.length);maxs[l]=max(maxs.get(l,0),v.s)
                if v.s<=(500 if vid[0]=='R' else 0)+30:stopped.append([t,vid,l,v.s])
            if v.a<=-3:
                C[l,'brake']+=1
            if len(v.occ)>1:nocc+=1
            for j in v.occ:occ[j].append(v)
        for j,vs in enumerate(occ):
            vs.sort(key=lambda x:x.s)
            prev=None
            for v in vs:
                if prev:
                    gap=round(v.s-v.length-prev.s,3)
                    if not (j and j-1 in prev.occ and j-1 in v.occ):
                        src='MR/RR' if 'R' in (prev.id[0],v.id[0]) else 'MM'
                        if gap<mn.get(src,[1e6])[0]:mn[src]=[gap,t,prev.id,v.id,j]
                        if gap<0:bad.append([t,src,j,prev.id,v.id,gap,prev.s,v.s,prev.y,v.y,round(abs(v.y-prev.y)-(v.width+prev.width)/2,3)])
                    if prev.a<=-3 or (key=='old_N_23101' and j==1 and prev.a<=-.5 and v.id.startswith('R')):
                        badtype='hard' if prev.a<=-3 else 'response'
                        signals.append([t,prev.id,v.id,j,prev.a,prev.speed,v.speed,gap,prev.s,v.s,badtype])
                prev=v
            if vs and vs[-1].a<=-3:
                u=vs[-1];signals.append([t,u.id,'',j,u.a,u.speed,'','',u.s,'','hard'])
            qmax[j]=max(qmax[j],queue[j]);qsum[j]+=queue[j]
            if queue[j]:qmax[j,'m']=max(qmax[j,'m'],maxs[j]-mins[j])
        if occ[0] or obs.head:
            res,h=obs.step(t,cars);inter.extend(res)
            if h:ex.append(h)
        else:obs.old=now;obs.cutting.clear()
        before=now
        if round(t+DT,1)==W[k+1]:
            a,b=W[k:k+2];end=Counter(v.lane for v in cars)
            for j in range(6):
                z=[begin[j],C[j,'in'],C[j,'to'],C[j,'out'],C[j,'from'],end[j]]
                lanes.append([a,b,j,*z,sum(z[:3])-sum(z[3:]),qmax[j],round(qmax[j,'m'],3),round(qsum[j]*DT/(b-a),4),round(C[j,'km'],4),C[j,'brake']])
            begin=end;C.clear();qmax.clear();qsum.clear();k+=1
    assert tick==round(W[-1]/DT)
    def past(dic,x,o):return {v for v,t in dic.items() if t<x and v.startswith(o)}
    for a,b in zip(W,W[1:]):
        for origin in 'MR':
            d0,f0,e0=[past(z,a,origin) for z in (due,first,exitT)]
            d1,f1,e1=[past(z,b,origin) for z in (due,first,exitT)]
            assert e1<=f1<=d1
            x=[len(f0-e0),len(f1-f0),len(e1-e0),len(f1-e1)]
            y=[len(d0-f0),len(d1-d0),len(f1-f0),0,len(d1-f1)]
            balance.append([a,b,origin,*x,sum(x[:2])-sum(x[2:]),*y,sum(y[:2])-sum(y[2:]),len((f1-f0)&d0),len((e1-e0)&d0),len((e1-e0)-d0),len((d1-d0)&exitT.keys()),sum(a<=t<b and v.startswith(origin) for v,t in clear.items())])
        for tag in 'URDK':
            for j in ([0] if tag=='R' else range(1,6)):
                items=sorted((t,v,s) for (m,v),(t,l,s) in cross.items() if m==tag and a<=t<b and j==l)
                n=len(items);hw=[r[0]-p[0] for p,r in zip(items,items[1:])]
                samples.append([a,b,tag,j,n,round(n*3600/(b-a),3),avg([s*3.6 for t,v,s in items]),avg(hw),avg([100*int(types[v][0]=='T') for t,v,s in items]),avg([100*int(types[v][1]=='A') for t,v,s in items]),sum(due[v]<a for t,v,s in items)])
    life=[]
    for v,q in due.items():
        r=trips[v];assert first.get(v,-1)==float(r['depart']) and exitT.get(v,-1)==float(r['arrival']),(key,v,first.get(v),exitT.get(v),r)
        life.append([v,types[v],q,first.get(v,''),start.get(v,''),clear.get(v,''),cross.get(('D',v),[''])[0],exitT.get(v,''),'out' if v in exitT else 'inside' if v in first else 'pending',round(first.get(v,W[-1])-q,2),r['timeLoss'] if v in first else '',before[v].s if v in before else '',before[v].lane if v in before else ''])
    for name,head,data in [('life','id type due entry overlap clear D exit state wait loss lastS lastLane',life),('network','a b origin initial entered left end res waiting due admitted cancel pending resQ oldIn oldOut newOut newExitBy1020 merges',balance),('lane','a b lane initial entered latIn left latOut end res maxSlow spanM meanSlow km hardSteps',lanes),('counts','a b section lane N flow speed headway truckPct avPct old',samples),('cross','section id t lane speedMS',[[m,v,*u] for (m,v),u in cross.items()]),('lateral','t id from to s',lc),('interaction',HEAD,inter),('handover','t old new',ex),('conflict','t source lane rear front gap sRear sFront yRear yFront lateralGap',bad),('minimum','source gap t rear front lane',[[m,*r] for m,r in mn.items()]),('braking','t rear front lane a vRear vFront gap sRear sFront label',signals),('spill','t id lane s',stopped)]:table(d/(name+'.csv'),head,data)
    assert not any(r[9] for r in lanes) and not any(r[7] or r[13] for r in balance)
    print(key,tick,len(bad),len(inter),len(lc),len(stopped),nocc,flush=True)
if __name__=='__main__':
    for k in sys.argv[1:]:analyse((k,None,None,None,{'length':270}))
