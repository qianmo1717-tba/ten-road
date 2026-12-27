from diagnose21 import *
import csv,gzip,statistics,math
def chain(uid,d,source):
 z=defaultdict(list);paired={};target=defaultdict(list);speeds=defaultdict(float);users=defaultdict(list)
 for x in read(source/'commands.csv'):
  if x['target']=='1':
   users[x['back'],x['front']].append((float(x['t']),x['id']))
   if x['reason']=='merge':paired[x['id']]=x
 for x in read(source/'speeds.csv'):
  speeds[int(float(x['t'])),x['id']]+=float(x['free'])-float(x['actual'])
 for x in read(d/'gap.csv'):
  a=z[x['R']];t=float(x['t'])
  if t.is_integer():target[x['R'],int(t)]=len(a)
  a.append((t,x['F'],x['P'],float(x['lo']),float(x['hi']),int(x['geometry']),int(x['ready']),int(x['wait']),float(x['pred']),float(x['dt']),float(x['x'])))
 records=[];counts=Counter();space=defaultdict(set);vehicle=defaultdict(set)
 for x in read(source/'requests_log.csv'):
  if x['scheme']!='S3':continue
  t=int(x['t']);r=x['ramp'];f=x['id'];a=z[r];j=target[r,t];now=a[j];p=now[2]
  assert now[1]==f,(uid,t,r,f,now)
  if x['status']=='2':space[t,f,p].add(r);vehicle[t,f].add(r)
  eff=x['action']=='speed' and speeds[t,f]>1e-8
  m=paired.get(r,{});tm=float(m.get('t',-1));actual=(m.get('back',''),m.get('front',''))
  who=next(((s,k) for s,k in users[f,p] if t<=s<=t+10),(-1,''))
  # Window includes checks until merger, or 10s; first gap is defined by the adjacent L1 vehicle IDs.
  streak=longest=avail=usable=0;first=-1;changed='';best=-1e6;leadwait=0;hasgeom=False;cnt=0
  for h in range(j,min(j+51,len(a))):
   y=a[h]
   if y[0]>t+10:break
   if y[1:3]!=(f,p):
    changed='rear' if y[1]!=f else 'front';break
   cnt+=1;hasgeom|=bool(y[5]);best=max(best,min(y[3],y[4]));leadwait+=y[7]
   good=min(y[3],y[4])>=0
   streak=(streak+1) if good else 0;longest=max(streak,longest)
   if good:avail+=1
   if y[6] and not y[7]:
    usable+=1
    if first<0:first=y[0]
  use=tm>=t and (f,p)==actual and tm<=t+10
  continuous=use and tm<=a[j+cnt-1][0]+1e-6
  same_rear=tm>=t and actual[0]==f
  cause='used' if use else 'other_vehicle' if who[1] and who[1]!=r else 'changed_'+changed if changed else 'geometry' if not hasgeom else 'insufficient' if not avail else 'lead_or_safety' if not usable else 'unused'
  records.append([uid,t,r,f,p,x['status'],x['action'],int(eff),now[10],now[8],now[9],int(now[8]>=0),int(avail>0),round(max(0,longest-1)*.2,1),int(usable>0),first,round((cnt-1)*.2,1),best,leadwait,tm,*actual,who[1],who[0],int(use),int(continuous),int(same_rear),cause])
  counts['requests']+=1;counts['delivered']+=int(x['status']!='0');counts['accepted']+=int(x['status']=='2');counts['speed']+=int(x['action']=='speed');counts['lateral']+=int(x['action']=='lateral')
  if eff:
   counts['effective']+=1;counts['forecast']+=int(now[8]>=0);counts['formed']+=int(avail>0);counts['held1']+=int(longest>=6);counts['ready']+=int(usable>0);counts['used10']+=int(use);counts['continuous']+=int(continuous);counts['rear_only']+=int(same_rear);counts['used_ever']+=int(actual==(f,p) and tm>=t);counts['other']+=int(bool(who[1]) and who[1]!=r)
   counts[cause]+=1
 c=dict(run_id=uid,**{k:counts[k] for k in 'requests delivered accepted speed lateral effective forecast formed held1 ready used10 continuous rear_only used_ever other changed_rear changed_front geometry insufficient lead_or_safety unused'.split()})
 c.update(multi=sum(len(v)>1 for v in vehicle.values()),true_space=sum(len(v)>1 for v in space.values()),r_with_effect=len({v[2] for v in records if v[7]}),r_with_use=len({v[2] for v in records if v[7] and v[-4]}))
 return records,c,[[uid,*k,len(v),'|'.join(sorted(v))] for k,v in space.items() if len(v)>1]
def summarize_chain(new=False):
 prefix='new_' if new else 'old_';stats=[]
 with gzip.open(out/(prefix+'S3.csv.gz'),'wt',encoding='utf-8-sig',newline='') as f, gzip.open(out/(prefix+'space.csv.gz'),'wt',encoding='utf-8-sig',newline='') as g:
  w=csv.writer(f);w.writerow('run_id t R F P status action effective x predicted_margin projection_s predicted_open formed longest_s ready first_ready tracked_s best_margin lead_wait_ticks merge_t actual_F actual_P first_user user_t used10 continuous same_rear_any reason'.split())
  q=csv.writer(g);q.writerow('run_id t F P count rivals'.split())
  for uid,r in plan.items():
   if r['batch']!='ORG' or r['S3']!='1':continue
   d=Path('main')/uid/'attempt_01' if new else Path('diag')/uid
   if not new:assert json.loads((d/'prefix.json').read_text())['match']
   records,c,m=chain(uid,d,d if new else W/orig[uid]['audit_path'])
   w.writerows(records);q.writerows(m);stats.append(c)
   if not new:assert c['effective']==int(orig[uid]['S3_effective'])
   if len(stats)%10==0:print(len(stats),flush=True)
 save(out/(prefix+'conversion.csv'),stats)
 for b in ['3000','4000','5400','']:
  a=[x for x in stats if b=='' or x['run_id'].split('-')[1]==b]
  print(prefix,b,{k:sum(x[k] for x in a) for k in a[0] if k!='run_id'})
if __name__=='__main__':summarize_chain('new' in sys.argv)
