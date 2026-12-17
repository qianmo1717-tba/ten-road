from scan import *
a=read(P('首次占用L1.csv'))
motions={(x['case'],x['id']):x for x in read(P('跨线运动核查.csv'))}
tails={(x['case'],x['id']):x for x in read(P('匝道末端逐车筛查.csv'))}
assert len(a)==len(motions)==len(tails)==5760
z=[];summary=[]
for x in a:
 k=(x['case'],x['ego']);t=tails[k];b=motions[k]
 z.append(dict(**x,static=b['static'],peakSlow_s=t['peakSlow_s'],slow10=int(float(t['peakSlow_s'])>=10),clearAheadOfHead=int(x['isHead']=='0' and float(x['prevHeadClear_s'])>float(x['clear'])),vMax=b['vMax'],lateral_m=b['lateral_m'],dx_m=b['dx_m']))
save('全量交互风险标志',z);save('候选车对含风险标志',[x for x in z if x['selectedPair']=='1'])
for g in ['normal','high','stress','']:
 r=[i for i in z if i['case'].startswith(g)]
 p=[i for i in r if int(i['selectedPair'])]
 cnt=lambda a,k:sum(int(i[k]) for i in a)
 summary.append(dict(group=g or 'all',N=len(r),stationary=cnt(r,'static'),slow=cnt(r,'slow10'),overlap_slow_static=sum(int(i['static']) and i['slow10'] for i in r),firstNonHead=len(r)-cnt(r,'isHead'),clearedAhead=cnt(r,'clearAheadOfHead'),pairs=len(p),rearTH=sum(i['rearType']=='TH' for i in p),rearChanged=cnt(p,'rearChanged'),pairNonHead=len(p)-cnt(p,'isHead'),pairStatic=cnt(p,'static'),pairSlow=cnt(p,'slow10')))
 print(summary[-1])
save('交互分组计数',summary)
print([(i['case'],i['ego'],i['rear'],i['t']) for i in z if int(i['selectedPair']) and int(i['static'])])
print('ci',[(i['label'],i['metric'],i['mean']) for i in read(P('区间重算.csv')) if i['metric']=='ramp_loss'])
print('mean loss',sum(float(i['loss_s']) for i in tails.values())/5760)
