from paired21 import *
import numpy as np
def windows(tag):
 pool=defaultdict(Counter);cars=defaultdict(lambda:defaultdict(Counter));conflicts=[]
 with gzip.open(out/(tag+'S3.csv.gz'),'rt',encoding='utf-8-sig') as f:
  for x in csv.DictReader(f):
   if x['effective']!='1':continue
   u=x['run_id'];r=x['R'];q=u.split('-')[1];t=float(x['t'])
   dt=float(x['merge_t'])-t;exact=dt>=0 and x['actual_F']==x['F'] and x['actual_P']==x['P']
   k='upstream' if float(x['x'])< -90 else 'near'
   for scope in (k,'all'):
    a=pool[q,scope];a['N']+=1
    for h in (5,10,20,30,60,9999):a['use'+str(h)]+=int(exact and dt<=h)
    a['forecast']+=int(x['predicted_open']);a['forecast_hit']+=int(x['predicted_open']=='1' and x['used10']=='1')
    a['geometry']+=int(x['reason']=='geometry');a['end']+=int(t>2990)
    a['held_hit']+=int(float(x['longest_s'])>=1 and x['used10']=='1')
   c=cars[q][u,r];c['actions']+=1;c['any']+=exact;c['use']+=int(x['used10'])
 rows=[]
 for (q,k),a in sorted(pool.items()):
  if k=='all':
   c=cars[q];a.update(dict(cases=len(c),within10=sum(x['use']>0 for x in c.values()),ever=sum(x['any']>0 for x in c.values())))
  else:a.update(dict(cases=0,within10=0,ever=0))
  rows.append(dict(q=q,zone=k,**a))
 save(out/(tag+'windows.csv'),rows);print(tag,rows[-3])
 with gzip.open(out/(tag+'space.csv.gz'),'rt',encoding='utf-8-sig') as f:
  groups=list(csv.DictReader(f))
 for q in ['3000','4000','5400','all']:
  a=[x for x in groups if q=='all' or x['run_id'].split('-')[1]==q]
  conflicts.append(dict(q=q,events=len(a),claims=sum(int(x['count']) for x in a),targets=len({(x['run_id'],x['F']) for x in a}),owners=len({(x['run_id'],i) for x in a for i in x['rivals'].split('|')})))
 save(out/(tag+'conflicts.csv'),conflicts);print(conflicts[-1])
def queue(tag):
 info=read(out/('followup.csv' if tag=='old_' else 'link2_followup.csv'))
 agg=[];timing=[]
 for x in info:
  key=x['run_id'].split('-')[0]
  w=float(x['enter' if tag=='old_' else 'entry'])-float(x['request']);g=float(x['nose'])-float(x['request'])-w
  k='unknown' if float(x['nose'])<0 else 'queue_over' if w>600 else 'road_over' if g>600 else 'joint'
  assert k=='unknown' or w+g>600
  timing.append(dict(run_id=x['run_id'],id=x['id'],batch=key,part=k,wait=w,travel=g,outcome=x['outcome']))
 for (b,k),a in by(timing,lambda x:(x['batch'],x['part'])):
  agg.append(dict(batch=b,part=k,n=len(a),wait50=st.median(x['wait'] for x in a),travel50=st.median(x['travel'] for x in a),miss=sum(x['outcome']=='miss' for x in a)))
 save(out/(tag+'queue.csv'),timing);save(out/(tag+'queue_groups.csv'),agg);print(agg)
def losers():
 rows=read(out/'losers.csv');s=[]
 for k,a in by(rows,lambda x:'-'.join(x['run_id'].split('-')[:2])):
  obs=[float(x['delay_s']) for x in a if x['delay_s']]
  c=Counter((x['run_id'],x['owner']) for x in a)
  merged=set()
  for u,g in by(a,lambda x:x['run_id']):
   car={x['id']:x for x in read(Path('main')/u/'attempt_01/cars.csv')}
   for x in g:
    if x['scheme']=='S3' and float(car[x['owner']]['merge'])>=float(x['t']):merged.add((u,x['owner']))
  s.append(dict(group=k,n=len(a),s3=sum(x['scheme']=='S3' for x in a),owners=len(c),merged_owners=len(merged),rejections_max=max(c.values()),observed=len(obs),p50=np.median(obs),p95=np.quantile(obs,.95),max_s=max(obs)))
 print(s);save(out/'loser_summary.csv',s)
def audit():
 rows=[]
 for folder in ('diag','diag_attempts','extended','fault21','main','pilot','verify'):
  for path in sorted(Path(folder).glob('*/attempt_01/extra.csv' if folder in ['main','pilot','verify'] else '*/extra.csv')):
   d=path.parent;u=d.parent.name if d.name=='attempt_01' else d.name
   st=read(d/'stat.csv')[0];sw=read(path)[0]
   fails=sum(float(st[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper collide teleport orphan'.split())+sum(float(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames max_stop_s'.split())
   rows.append(dict(folder=folder,run_id=u,fail=fails,**st,**{'scan_'+k:v for k,v in sw.items()}))
 save(out/'checked.csv',rows)
 print(Counter(x['folder'] for x in rows),sum(x['fail'] for x in rows))
if __name__=='__main__':
 tag=sys.argv[1]+'_';windows(tag);queue(tag)
 if tag=='new_':losers();audit()



