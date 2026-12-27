from pairs import *
from summarize import treehash
import struct
def windows(d,points):
 targets=defaultdict(list)
 for vid,t in points:targets[round(t*10)].append(vid)
 cars={int(x['index']):x['id'] for x in read(d/'cars.csv')}
 hits=[]
 with (d/'states.bin').open('rb') as f:
  for k in range(1,30001):
   n=struct.unpack('<I',f.read(4))[0]
   if k not in targets:f.seek(17*n,1);continue
   rows={cars[i]:(x,y,v,l) for i,x,y,v,l in struct.iter_unpack('<ifffB',f.read(17*n))}
   for u in targets[k]:
    if u in rows:
     x,y,v,l=rows[u];hits.append(dict(run_id=d.parent.name,id=u,t=k/10,x=x,y=y,v=v,lane=l))
    else:hits.append(dict(run_id=d.parent.name,id=u,t=k/10,x='',y='',v='',lane='outside'))
 return hits
def trace(data):
 unknown=[];late=[];snap=[];timing=[];comparison=[]
 for u,x in data.items():
  d=Path(x['audit_path']);points=[]
  if int(x['n_unresolved']):
   nose={z['id']:float(z['t']) for z in read(d/'extra_nose.csv')}
   for car in read(d/'cars.csv'):
    a=float(car['request']);e=float(car['enter']);vid=car['id']
    if not (600<=a<2400 and car['dest']=='X'):continue
    t=nose[vid]
    if a<=t<=a+600:continue
    status='late_nose' if t>0 else 'active_at_stop' if e>=0 else 'not_entered'
    points.append((vid,math.floor((a+600)*10)/10))
    unknown.append(dict(run_id=u,**car,nose=t,deadline=a+600,classification=status))
  if int(x['n_timeouts']):
   for row in read(d/'tree.csv'):
    if float(row['ms'])<=200:continue
    points.extend((row['id'],float(row['t'])+i/10) for i in range(-5,11))
    timing.append(dict(run_id=u,**row))
  if points:snap.extend(windows(d,points))
 assert len(unknown)==sum(int(x['n_unresolved']) for x in data.values())
 for uid,r in load('replay').items():
  x=data[uid];a=Path(x['audit_path']);b=Path(r['audit_path'])
  compare={f: int(sha(a/f)==sha(b/f)) for f in ('states.bin','cars.csv','commands.csv','requests_log.csv','l3.csv','queue.csv','events.csv')}
  compare['tree_excl_ms']=int(treehash(a/'tree.csv')==treehash(b/'tree.csv'))
  deltas={'diff_'+k:float(r[k])-float(x[k]) for k in cols}
  comparison.append(dict(run_id=uid,timeout=x['n_timeouts'],repeat_timeout=r['n_timeouts'],repeat_flag=r['flag'],**compare,**deltas))
  if int(x['n_timeouts']):
   for y in timing:
    if y['run_id']!=uid:continue
    z=next((z for z in read(b/'tree.csv') if y['t']==z['t'] and y['id']==z['id']),None)
    if z:late.append(dict(**y,repeat_ms=z['ms'],repeat_dv=z['dv'],repeat_advice=z['advice'],**deltas))
 for name,rows in [('unresolved',unknown),('snapshots',snap),('timeout_trace',timing),('replay_comparison',comparison),('timeout_replay',late)]:
  if rows:save(out/(name+'.csv'),rows)
 print('Unknown',Counter((x['run_id'].split('-')[0],x['classification']) for x in unknown),'timeout',len(timing),'replayed',len(late),'snapshots',len(snap))
if __name__=='__main__':trace(load())
