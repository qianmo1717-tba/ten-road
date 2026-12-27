from diagnose import *
from statistics import mean
old=Path('../closing')
ref={(x['type'],x['dest'],x['lane']):float(x['seconds']) for x in read(old/'ref3/reference.csv')}
def one(job):
 tag,j=job;uid=runs[j]['run_id'];d=Path('probe')/tag/str(j);base=old/'P3'/uid/'attempt_01'
 if not (d/'extra.csv').exists():subprocess.run(['model/deep.exe',str(d)],check=True)
 raw=read(d/'cars.csv');o=read(base/'cars.csv');fields='id request type src dest source_lane'.split()
 assert len(raw)==len(o) and all(x[k]==y[k] for x,y in zip(raw,o) for k in fields)
 meta=json.loads((d/'timing.json').read_text());f=Path('requests')/(meta['demand']+'.csv')
 assert sha(f)==sha(old/f) and meta['exit']==0
 if tag!='audit':assert sha('variant_'+tag+'.cs')==meta['source_sha']
 nose={x['id']:float(x['t']) for x in read(d/'extra_nose.csv')}
 st=read(d/'stat.csv')[0];sw=read(d/'extra.csv')[0];q=read(d/'queue.csv')[-1]
 l=[];w=[];x=0;m=Counter();un=0;R=[];detail=[]
 for a in raw:
  t=float(a['request']);p=float(a['pass']);g=float(a['merge']);exit=a['dest']=='X'
  if not 600<=t<2400:continue
  if exit:
   x+=1;z=nose[a['id']];status='exit'
   if z<0 or z>t+600:un+=1;status='unresolved'
   elif not int(a['exited']):m[a['lane']]+=1;status='miss'
   detail.append(dict(tag=tag,no=j+1,id=a['id'],source_lane=a['source_lane'],request=t,nose=z,final_lane=a['lane'],status=status))
  if a['src']=='M':
   e=(float(a['arrival']) if int(a['exited']) else -1) if exit else p
   w.append(max(0,(min(600,e-t) if e>=0 else 600)-ref[a['type'],a['dest'],a['source_lane']]))
  else:
   R.append(int(0<=g<=t+600))
   if a['type']=='AP':l.append((g-t) if R[-1] else 600)
 miss=sum(m.values())
 v=dict(tag='P3' if tag=='audit' else 'P4'+tag,no=j+1,seed=runs[j]['seed'],arm=runs[j]['strategy'],X=x,miss=miss,unknown=un,lo=100*miss/x,hi=100*(miss+un)/x,L=mean(l),Q=2*sum(a['src']=='M' and a['dest']=='D' and 600<=float(a['pass'])<2400 for a in raw),W=mean(w),M_pending=int(q['main_pending']),M_in_h=2*sum(a['src']=='M' and 600<=float(a['enter'])<2400 for a in raw),R_ok=sum(R),R_n=len(R),R_pending=int(q['ramp_pending']),R_wait_s=sum(float(a['wait']) for a in raw if a['src']=='R'),**{'L'+str(h):m['L'+str(h)] for h in range(1,6)},events=int(st['events']),jerk=int(st['jerk']),sweep_errors=sum(int(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames'.split()),timeout=int(st['timeout']),min_margin=float(st['min_margin']),input_sha=sha(f),code_sha=meta['source_sha'])
 if tag=='audit':
  r=read(old/'summary/P3/data.csv')[j]
  for k in 'X miss unknown L Q W M_pending M_in_h'.split():assert abs(float(r[k])-v[k])<.0001
 return v,detail
jobs=[(tag,j) for tag in ['audit','A','B'] for j in (7,8,16,17)]
with cf.ThreadPoolExecutor(max_workers=3) as pool:data=list(pool.map(one,jobs))
v=[x[0] for x in data];save('comparison.csv',v);save('exits_all.csv',[r for _,rows in data for r in rows])
for tag in ['P3','P4A','P4B']:
 for arm in ['S000','S111']:
  a=[r for r in v if r['tag']==tag and r['arm']==arm]
  print(tag,arm,*(round(mean(i[k] for i in a),3) for k in 'lo hi L Q W M_pending M_in_h R_wait_s'.split()),[sum(i[k] for i in a) for k in 'miss unknown R_ok R_n L2 L3 L4 L5 events jerk sweep_errors timeout'.split()],min(i['min_margin'] for i in a))
