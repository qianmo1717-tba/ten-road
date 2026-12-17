from scan import *
from collections import Counter
allF=[];ans=[];low=read(P('低速入网清单.csv'));speeds=[];pairs=[];manual=[];ex=[]
for path in sorted(P('runs').glob('*_N_*')):
 name=path.name;d=src/'V5_20seeds'/name
 cross={(i['section'],i['id']):i for i in read(path/'cross.csv')}
 life={i['id']:i for i in read(path/'life.csv')}
 prior={};demand=read(d/'demand.csv')
 for origin in ['M','R']:
  a=[r for r in demand if r['source']==origin]
  for p,q in zip(a,a[1:]):prior[q['id']]=p
 for row in low:
  if row['case']!=name:continue
  v=row['id'];p=prior[v]
  tag='R' if v.startswith('R') else 'U';z=cross[tag,v]
  speeds.append(dict(**row,previousDueID=p['id'],previousType=p['type'],dueDiff_s=round(float(row['due'])-float(p['due']),2),section=tag,passedAt=z['t'],atSectionMS=z['speedMS']))
 ff=read(path/'first_contact.csv')
 ir={(r['ego'],round(float(r['t'])*5)):r for r in read(path/'interaction.csv')}
 for q in ff:
  v=q['ego'];t=round(float(q['t'])*5);before=ir.get((v,t-10));lead=q['head'];obj=q['rear']
  isPair=q['egoType'][1]=='A' and obj.startswith('M') and q['rearType'][1]=='H'
  rec=dict(**q,isHead=int(lead==v),prevHeadClear_s=life[lead]['clear'] if lead!=v else '',rear2sEarlier=before['rear'] if before else '',rearChanged=int(before['rear']!=obj) if before else '',clear=life[v]['clear'],remainingM=round(1070-float(q['s']),3),selectedPair=int(isPair))
  allF.append(rec)
  if isPair:pairs.append(rec)
  if v!=lead and not any(x['case']==name for x in ex):ex.append(rec)
 if (path/'examples.csv').exists():
  for j in read(path/'examples.csv'):
   if j['kind'] in ('cut_in','reverse') and float(j['s'])>=800:manual.append(j)
save('首次占用L1',allF);save('自动车与人驾后车候选',pairs);save('低速入网追踪',speeds);save('非队首示例',ex)
for label in ['normal','high','stress','']:
 a=[i for i in allF if i['case'].startswith(label)]
 b=[i for i in a if i['selectedPair']]
 print(label, len(a),'not head',sum(1-i['isHead'] for i in a),'last1',sum(i['remainingM']<=1 for i in a),'pair',len(b),'pair head',sum(i['isHead'] for i in b),'changed',sum(i['rearChanged'] for i in b),'th',sum(i['rearType']=='TH' for i in b),'uniqueAv',len({(i['case'][-5:],i['ego']) for i in b}))
print('ramp slow',[(i['previousType'],i['dueDiff_s'],i['atSectionMS']) for i in speeds if i['source']=='R' and i['case'].startswith('normal')])
print('main speeds',min(float(i['atSectionMS']) for i in speeds if i['source']=='M'))
print('examples',ex[:1])
print('sample',Counter(i['kind'] for i in manual))
print('max time delay',max(float(i['prevHeadClear_s'])-float(i['t']) for i in allF if not i['isHead']))
print('TH low group',sum(i['rearType']=='TH' for i in pairs))
print('minimum D differences',max(abs(float(i['meanDiff'])) for i in read(P('区间重算.csv'))))
