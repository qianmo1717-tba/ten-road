from paired21 import *
def describe(new):
 tag='new_' if new else 'old_'
 paired=read(out/(tag+'vehicle_pairs.csv'))
 track={(x['run_id'],x['id']):x for x in paired if x['pair']!='111-000'}
 sessions=defaultdict(dict);stats=defaultdict(Counter)
 with gzip.open(out/(tag+'S3.csv.gz'),'rt',encoding='utf-8-sig') as f:
  for x in csv.DictReader(f):
   if x['effective']!='1':continue
   uid=x['run_id'];r=x['R'];m=stats[uid,r];m['N']+=1
   t=float(x['t']);mt=float(x['merge_t']);gap=mt-t
   use=int(x['used10']);exact=mt>=t and (x['F'],x['P'])==(x['actual_F'],x['actual_P'])
   m['hit']+=use;m['late_hit']+=int(exact and not use);m['ever']+=int(exact)
   m['upstream']+=int(float(x['x'])< -90);m['before_nose']+=int(float(x['x'])<0)
   m['changed']+=int(x['reason'].startswith('changed'));m['rival']+=int(x['first_user'] not in ('',r))
   m['more_than10']+=int(gap>10);m['no_merge']+=int(mt<0);m['missed10']+=int(0<=gap<=10 and not use)
   m['held1']+=int(float(x['longest_s'])>=1);m['avail']+=int(x['formed']);m['allowed']+=int(x['ready'])
   m['pred_to_gap']+=int(x['predicted_open']=='1' and x['formed']=='1')
   m['pred_to_use']+=int(x['predicted_open']=='1' and use)
   m['pred']+=int(x['predicted_open'])
 def metrics(m):
  return {j:m[j] for j in 'N hit late_hit ever upstream before_nose changed rival more_than10 no_merge missed10 held1 avail allowed pred pred_to_gap pred_to_use'.split()}
 rows=[]
 for (u,i),x in track.items():
  m=stats[u,i]
  rows.append(dict(**x,**metrics(m),group='none' if not m['N'] else 'within10' if m['hit'] else 'later_only' if m['ever'] else 'other_pair'))
 save(out/(tag+'ap_path.csv'),rows)
 agg=[]
 for (q,p,g),a in by(rows,lambda x:(x['q'],x['pair'],x['group'])):
  agg.append(dict(q=q,pair=p,group=g,n=len(a),**{k:st.mean(float(y[k]) for y in a) for k in ['L','wait','to_first','post_first']}))
 save(out/(tag+'ap_groups.csv'),agg)
 pooled=[]
 for q in ['3000','4000','5400']:
  z=Counter()
  for (u,r),m in stats.items():
   if u.split('-')[1]==q:z.update(m)
  pooled.append(dict(q=q,**metrics(z)))
 print(pooled);save(out/(tag+'pooled.csv'),pooled)
 for x in agg:
  if x['q']=='5400' and x['pair']=='111-110':print(x)
if __name__=='__main__':describe('new' in sys.argv)
