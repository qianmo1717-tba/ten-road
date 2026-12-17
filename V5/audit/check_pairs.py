from scan import *
from collections import Counter
from bisect import bisect_left
def run(d):
 k=d.name
 dims={r.get('id'):(float(r.get('length')),float(r.get('width'))) for r in E.parse(d/'flow.rou.xml').findall('vType')}
 ty={x['id']:x['type'] for x in read(d/'demand.csv')}
 out=P('runs')/k
 expect={(round(float(v['t'])*5),v['ego']):v for v in read(out/'interaction.csv')}
 sw={(round(float(v['t'])*5),v['old'],v['new']) for v in read(out/'handover.csv')}
 start='';ctr=Counter();seen=set();last={};events=[];samples=[];errors=[]
 u={'U':0,'R':500,'A':800,'T':1070,'D':1160,'K':1860}
 with gzip.open(d/'track.xml.gz','rb') as f:
  for row in f:
   if b'<timestep ' in row:
    t=round(float(row.split(b'"')[1])*5);a=[];b=[];r=[];now={}
   elif b'<vehicle id=' in row:
    v=row.split(b'"');i=v[1].decode();y=float(v[5]);s=u[chr(v[11][0])]+float(v[9]);le,w=dims[ty[i]]
    now[i]=(s,le,y,w)
    if y+w/2>-18.75 and y-w/2< -15:a.append((s,i))
    if y+w/2>-15 and y-w/2< -11.25:b.append((s,i))
    if i[0]=='R' and y-w/2< -18.75:r.append((s,i))
   elif b'</timestep>' in row or b'<timestep ' in row and b'/>' in row:pass
   if b'</timestep>' not in row and not (b'<timestep ' in row and b'/>' in row):continue
   head=max(r)[1] if r else ''
   if head!=start:
    if (t,start,head) not in sw:errors.append((t,start,head))
    else:sw.remove((t,start,head))
    ctr['handover']+=1;start=head
   if not r:last=now;continue
   a.sort();b.sort()
   for s,i in r:
    rec=expect.pop((t,i));ctr['snapshots']+=1
    def neighbours(z):
     j=bisect_left(z,(s,''))
     front=next((oid for _,oid in z[j:] if oid!=i),'');back=z[j-1][1] if j else ''
     return [front,back]
    ids=neighbours(a)+neighbours(b)
    if [head]+ids!=[rec[x] for x in ('head','front','rear','adjF','adjR')]:errors.append((t,i,'ids'))
    for j,col in enumerate(['gapF','gapR','adjGapF','adjGapR']):
     if not ids[j]:continue
     x,l,*_=now[ids[j]]
     gap=x-s-l if j%2==0 else s-x-now[i][1]
     if abs(float(rec[col])-gap)>.0011:errors.append((t,i,col))
    if 'reversed' in rec['event']:ctr['reverseFrames']+=1
    if i==head and 'reversed' in rec['event'] and not ctr['exR']:
     ctr['exR']=1;samples.append(dict(case=k,kind='reverse',**rec))
    if 'cut_in' in rec['event']:
     ctr['cutInFrames']+=1
     if i==head and not ctr['exC']:ctr['exC']=1;samples.append(dict(case=k,kind='cut_in',**rec))
    # independent strictly defined L2->L1 entrants newly becoming the direct target
    for p in ids[:2]:
     if p and p in last and p not in (rec['oldF'],rec['oldR']) and last[p][2]-last[p][3]/2>=-15 and now[p][2]-now[p][3]/2< -15 and rec['event']!='init':
      ctr['direct']+=1
      if p not in rec['competitors'].split(',') or 'cut_in' not in rec['event']:
       ctr['missed']+=1
       if ctr['missed']<3:samples.append(dict(case=k,kind='missed',**rec))
    if now[i][2]+now[i][3]/2>-18.75 and i not in seen:
     seen.add(i);q=ids[1]
     events.append(dict(case=k,egoType=ty[i],rearType=ty.get(q,''),**rec))
   last=now
 assert len(seen)==96
 save(str(out/'first_contact'),events)
 if samples:save(str(out/'examples'),samples)
 return dict(case=k,**{x:ctr[x] for x in 'snapshots handover reverseFrames cutInFrames direct missed'.split()},unmatched=len(errors)+len(sw)+len(expect),first_error=str(errors[:1]))
if __name__=='__main__':
 if len(sys.argv)>1:save('pair'+sys.argv[1],[run(P(d)) for d in sys.argv[2:]])
 else:
  ds=sorted((src/'V5_20seeds').glob('*_N_*'))
  def worker(j):
   subprocess.run([sys.executable,'-B','check_pairs.py',str(j),*map(str,ds[j::5])],check=True)
   return read(P('pair'+str(j)+'.csv'))
  with cf.ThreadPoolExecutor(5) as pool:allr=sum(pool.map(worker,range(5)),[])
  save('识别复核',sorted(allr,key=lambda i:i['case']))
  print({k:sum(int(i[k]) for i in allr) for k in list(allr[0])[1:-1]})
