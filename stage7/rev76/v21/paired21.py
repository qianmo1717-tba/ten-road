from diagnose21 import *
import gzip,csv,statistics as st
from itertools import groupby
def by(rows,fn):return [(k,list(v)) for k,v in groupby(sorted(rows,key=fn),fn)]
def loadnew():
 return {r['run_id']:r for p in Path('main').glob('*.csv') for r in read(p)}
def pairs(new=False):
 data=loadnew() if new else orig;tag='new_' if new else 'old_'
 root=Path('.') if new else W
 stats=[];cars=[];groups=[]
 for key,rs in blocks.items():
  if not key.startswith('ORG'):continue
  rows={r['strategy'][1:]:r['run_id'] for r in rs};q=key.split('-')[1]
  for on,off in [('111','110'),('001','000'),('111','000')]:
   if rows[on] not in data:continue
   dicts=[]
   for arm in [on,off]:
    uid=rows[arm];d=root/data[uid]['audit_path']
    first={};c={}
    for y in read(d/'tree.csv'):first.setdefault(y['id'],float(y['t']))
    for x in read(d/'cars.csv'):
     t=float(x['request']);i=x['id']
     if x['type']!='AP' or x['src']!='R' or not 600<=t<2400:continue
     e=float(x['enter']);g=float(x['merge']);v=first.get(i)
     assert g>=e>=t and g<t+600 and v and g>=v>=e
     c[i]=[e-t,v-e,g-v,g-t]
    dicts.append(c)
   assert dicts[0].keys()==dicts[1].keys()
   diff={i:[a-b for a,b in zip(x,dicts[1][i])] for i,x in dicts[0].items()}
   means=[st.mean(x) for x in zip(*diff.values())]
   assert abs(means[-1]-(float(data[rows[on]]['L'])-float(data[rows[off]]['L'])))<1e-7
   stats.append(dict(pair=on+'-'+off,q=q,block=key,n=len(diff),wait=means[0],to_first=means[1],post_first=means[2],L=means[3]))
   for i,x in diff.items():cars.append(dict(run_id=rows[on],pair=on+'-'+off,q=q,id=i,wait=x[0],to_first=x[1],post_first=x[2],L=x[3]))
 save(out/(tag+'vehicle_pairs.csv'),cars);save(out/(tag+'time_parts.csv'),stats)
 for (q,k),a in by(stats,lambda x:(x['q'],x['pair'])):
  print(tag,k,q,len(a),[round(st.mean(x[i] for x in a),4) for i in ['wait','to_first','post_first','L']])
def fairness(data):
 stats=[];conf=[]
 for u,row in data.items():
  d=Path(row['audit_path']);bids=read(d/'rank.csv')
  if not bids:continue
  future=defaultdict(list);count=Counter()
  for b in bids:
   if b['result'] in ['speed','lateral']:future[b['owner']].append(float(b['t']))
  for t,items in groupby(bids,key=lambda b:b['t']):
   xs=[b for b in items if b['rank']!='-1']
   if not xs:continue
   assert xs==sorted(xs,key=lambda b:(-float(b['value']),float(b['remaining']),b['owner']))
   assert [int(x['rank']) for x in xs]==list(range(len(xs)))
   vehicles=set();spaces=set()
   for b in xs:
    k=b['result'];count[k]+=1
    if k in ('speed','lateral'):
     assert b['target'] not in vehicles and b['resource'] not in spaces
     vehicles.add(b['target']);spaces.add(b['resource'])
    if k in ('space','busy'):
     assert b['target'] in vehicles or b['resource'] in spaces
     ts=next((a for a in future[b['owner']] if a>float(t)),None)
     count['later']+=int(ts!=None)
     conf.append(dict(run_id=u,**b,delay_s=round(ts-float(t),2) if ts else ''))
  stats.append(dict(run_id=u,proposals=len(bids),pre_reject=sum(b['rank']=='-1' for b in bids),**{k:count[k] for k in ['speed','lateral','busy','space','recheck','later']}))
 save(out/'rank_audit.csv',stats);save(out/'losers.csv',conf)
 for b in ['ORG','CTRL']:
  print(b,{k:sum(x[k] for x in stats if x['run_id'].startswith(b)) for k in stats[0] if k!='run_id'})
if __name__=='__main__':
 pairs('new' in sys.argv)
 if 'new' in sys.argv:fairness(loadnew())
