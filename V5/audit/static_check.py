from scan import *
def one(d):
 recs={i['id']:i for i in read(P('runs')/d.name/'life.csv') if i['id'][0]=='R'}
 track=c.defaultdict(list)
 with gzip.open(d/'track.xml.gz') as f:
  for line in f:
   if b'<timestep time=' in line:t=float(line.split(b'"')[1])
   if b'<vehicle id="R' not in line:continue
   a=line.split(b'"');i=a[1].decode();x=recs[i]
   if float(x['overlap'])<=t<=float(x['clear']):track[i].append((t,float(a[3]),float(a[5]),float(a[7]),a[11].decode()))
 rows=[]
 for i,L in track.items():
  t,x,y,v,e=L[0];t1,x1,y1,v1,e1=L[-1];peak=max(z[3] for z in L)
  assert t==float(recs[i]['overlap']) and t1==float(recs[i]['clear'])
  rows.append(dict(case=d.name,id=i,type=recs[i]['type'],first=t,clear=t1,lateral_m=round(y1-y,3),dx_m=round(x1-x,3),vStart=v,vMax=peak,vEnd=v1,samples=len(L),static=int(peak==0 and x1==x and y1-y>1)))
 assert len(rows)==96
 return rows
if __name__=='__main__':
 if len(sys.argv)>1:save('static'+sys.argv[1],sum([one(P(d)) for d in sys.argv[2:]],[]))
 else:
  ds=sorted((src/'V5_20seeds').glob('*_N_*'))
  def worker(j):
   subprocess.run([sys.executable,'-B','static_check.py',str(j),*map(str,ds[j::5])],check=True)
   return read(P('static'+str(j)+'.csv'))
  with cf.ThreadPoolExecutor(5) as pool:allr=sum(pool.map(worker,range(5)),[])
  save('跨线运动核查',sorted(allr,key=lambda i:(i['case'],i['id'])))
  a=[i for i in allr if int(i['static'])]
  print(len(a),c.Counter((i['case'].split('_')[0],i['type']) for i in a))
  print('runs',len(set(i['case'] for i in a)),min(float(i['lateral_m']) for i in a),max(float(i['lateral_m']) for i in a))
  p={(i['case'],i['ego']) for i in read(P('自动车与人驾后车候选.csv'))}
  print('candidate',sum((i['case'],i['id']) in p for i in a))
  print(next(i for i in a if i['case'].endswith('51109') and i['id']=='R0035'))
