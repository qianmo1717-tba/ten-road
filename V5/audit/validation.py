from scan import *
sha=lambda b:hashlib.sha256(b).hexdigest()
v5=src/'V5_20seeds'
F=next(src.glob('V5*.zip'))
assert sha(F.read_bytes())=='ec9af95202fca121f13cb399f5a85efbb2d2774e234838b074e7045b327d485a'
with zipfile.ZipFile(F) as z:
 entries={i.split('/',1)[1]:i for i in z.namelist()}
 chk={l[66:]:l[:64] for l in z.read(entries['SHA256.txt']).decode('utf-8-sig').splitlines()}
 print('package',len(entries),len(chk),set(entries)-set(chk))
 h=[]
 for name,val in chk.items():
  data=z.read(entries[name]);assert sha(data)==val
  f=src/'V5_package_work'/name
  assert f.read_bytes()==data
  if name.startswith('04_'):assert data==(v5/name.split('/',1)[1]).read_bytes()
  if name.startswith('02_') and (v5/P(name).name).exists():assert data==(v5/P(name).name).read_bytes()
 print('package verified')
control={}
for s in [23101,23102,29101,29102]:
 d=src/'four_seed'/('free_N_'+str(s))
 for arm in ['fixed','step_0.4','step_0.6']:
  f=src/('four_seed' if arm=='fixed' else 'step_four')/(arm+'_N_'+str(s))
  assert (d/'demand.csv').read_bytes()==(f/'demand.csv').read_bytes()
  x,y=[E.parse(td/'flow.rou.xml').getroot() for td in (d,f)]
  if arm=='fixed':
   for a in y.findall('vehicle'):
    if a.get('route')=='M':a.set('departLane','free')
  else:y.find("vType[@id='CH']").set('actionStepLength','0.2')
  assert [i.attrib for i in x]==[i.attrib for i in y]
  for nm in ['road.net.xml','run.sumocfg']:
   assert E.tostring(E.parse(d/nm).getroot())==E.tostring(E.parse(f/nm).getroot()),nm
print('controls OK')
A=read(P('逐次独立复算.csv'))
A=[i for i in A if i['batch']=='V5_20seeds']
old=read(v5/'V5_per_run.csv')
cmp=[];lg=[];mapped=[];summ=[];hours=[];lc=[];win=[];nm=[];traces=[]
for z in A:
 name=z['case'];d=v5/name;a=P('runs')/name
 rc=next(i for i in old if i['label']+'_N_'+i['seed']==name)
 assert float(rc['main'])==int(z['main_n'])*5
 for k in sorted(set(rc)&set(z)):
  diff=abs(float(z[k])-float(rc[k]))
  cmp.append(dict(case=name,item=k,published=rc[k],calculated=z[k],absdiff=round(diff,8),consistent=int(diff<=.000501)))
 assert z['endOK']=='1' and z['free']==z['main_n'] and z['unf']==z['coll']==z['warn']=='0'
 traces.append(dict(case=name,FCD_SHA256=sha((d/'track.xml.gz').read_bytes())))
 net=E.parse(d/'road.net.xml')
 assert len(net.findall('connection'))==21
 for edge in net.findall('edge'):
  k=edge.get('id')
  assert len(edge.findall('lane'))=={'R':1,'A':6}.get(k,5)
  for lane in edge.findall('lane'):
   j=int(lane.get('index'))+int(k not in 'AR')
   assert float(lane.get('width'))==3.75 and float(lane.get('length'))==dict(R=300,U=800,A=270,T=90,D=700,K=250)[k] and float(lane.get('speed'))==(16.67 if k=='R' else 33.33 if j>=4 else 27.78)
   assert ('truck' in lane.get('allow',''))==(j<=3)
 types=E.parse(d/'flow.rou.xml').getroot()
 expected={'CH':('IDM',.2,4.7,2,5),'CA':('Krauss',.2,4.7,1.85,5),'TH':('Krauss',.6,12,2.5,1.3),'TA':('Krauss',.2,8,2.55,1)}
 assert all((v.get('carFollowModel'),*[float(v.get(x)) for x in ['actionStepLength','length','width','accel']])==expected[v.get('id')] for v in types.findall('vType'))
 assert all(v.get('departLane')==('free' if v.get('route')=='M' else '0') for v in types.findall('vehicle'))
 trip={r.get('id'):r.attrib for r in E.parse(d/'trips.xml').getroot()}
 typ={i:r['vType'] for i,r in trip.items()};lives=read(a/'life.csv')
 assert all(r['state']=='out' and r['D'] and (r['id'][0]=='M' or r['clear']) for r in lives)
 for r in read(d/'demand.csv'):
  v=trip[r['id']];l=int(v['departLane'][-1])
  assert v['vType']==r['type'] and not v['vaporized']
  mapped.append(dict(case=name,id=r['id'],vType=v['vType'],source=r['source'],due=r['due'],depart=v['depart'],nominalIndex=r['lane'],policy='free' if r['source']=='M' else '0',departLane=v['departLane'],actualLogical=l+int(r['source']=='M'),diff=int(l!=int(r['lane'])),departSpeed=v['departSpeed']))
 m=read(a/'network.csv');ls=read(a/'lane.csv')
 for row in m:nm.append(dict(case=name,**row))
 for row in ls:lc.append(dict(case=name,**row))
 assert len(ls)==24 and len(m)==8 and not any(int(r['res']) for r in ls+m) and not any(int(r['resQ']) for r in m)
 cross=[i for i in read(a/'cross.csv') if i['section']=='D']
 assert len(cross)==len(trip)==len(set(i['id'] for i in cross))
 cc=[i for i in cross if 120<=float(i['t'])<720]
 assert len(cc)*6==int(z['D_flow']) and abs(st.mean(float(i['speedMS'])*3.6 for i in cc)-float(z['D_speed']))<1e-6
 # number of scheduled vehicles still short of D, including pending
 dueN=sum(120<=float(r['due'])<720 for r in lives)
 q0,q1=[sum(float(i['due'])<t<=float(i['D']) for i in lives) for t in [120,720]]
 assert dueN+q0-q1==len(cc)
 win.append(dict(case=name,dueN=dueN,prior=q0,end=q1,passed=len(cc),netDelta=q1-q0,residue=dueN+q0-q1-len(cc),delayFlow=6*(q1-q0),timeWindowFlow=z['D_flow'],D1=z['D1'],D2=z['D2'],drift_pct=z['drift_pct']))
 for j in range(1,6):
  rr=sorted((r for r in cc if int(r['lane'])==j),key=lambda r:float(r['t']))
  ss=[x for x in ls if int(x['lane'])==j and 120<=float(x['a'])<720]
  lg.append(dict(case=name,lane=j,flow=len(rr)*6,kmh=st.mean(float(i['speedMS'])*3.6 for i in rr),headway_s=(float(rr[-1]['t'])-float(rr[0]['t']))/(len(rr)-1),truckPct=100*st.mean(int(typ[i['id']][0]=='T') for i in rr),turnOutPer1000km=1000*sum(float(x['latOut']) for x in ss)/sum(float(x['km']) for x in ss),peakUnder1mps=max(int(x['maxSlow']) for x in ss),maxEnvelope_m=max(float(x['spanM']) for x in ss)))
 assert not read(a/'conflict.csv')
 ids={(r['rear'],r['t']) for r in read(a/'braking.csv')}
 assert len(ids)==sum(int(x['hardSteps']) for x in ls)
 hours.append(dict(case=name,hardSteps=len(ids),hardUnique=len({v for v,t in ids}),CHsteps=sum(typ[v]=='CH' for v,t in ids),hardRampSteps=sum(v.startswith('R') for v,t in ids),lastExit=z['lastExit'],lateral=len(read(a/'lateral.csv')),minGap=min(float(i['gap']) for i in read(a/'minimum.csv'))))
for r in read(v5/'V5_summary.csv'):
 k=r['metric'];v=[float(i[k]) for i in A if i['case'].startswith(r['label'])]
 avg=st.mean(v);sd=st.stdev(v);h=2.093024054*sd/20**.5
 summ.append(dict(label=r['label'],metric=k,mean=avg,sd=sd,ci_low=avg-h,ci_high=avg+h,meanDiff=avg-float(r['mean']),maxCIDiff=max(abs(avg-h-float(r['ci_low'])),abs(avg+h-float(r['ci_high'])))))
for f,R in [('文件散列',traces),('逐项比对',cmp),('发车车道映射',mapped),('区间重算',summ),('断面跨窗平衡',win),('网络与入口账',nm),('分车道账',lc),('分车道诊断',lg),('急减速与净距',hours)]:save(f,R)
print('matched',sum(r['consistent'] for r in cmp),len(cmp),'CI maxdiff',max(i['maxCIDiff'] for i in summ))
print('total',len(mapped),len([x for x in mapped if x['source']=='M']),sum(x['diff'] for x in mapped),min(x['minGap'] for x in hours),max(float(x['lastExit']) for x in hours))
for label in ('normal','high','stress'):
 for rows,fields in [(win,['dueN','prior','end','passed','netDelta']),(hours,['hardSteps','hardUnique','CHsteps','hardRampSteps','lateral'])]:
  print(label,[round(st.mean(float(i[k]) for i in rows if i['case'].startswith(label)),4) for k in fields])
print('slowR',sum(int(z['slowR']) for z in A))
