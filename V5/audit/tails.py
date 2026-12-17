from scan import *
def tail(d):
 name=d.name
 life={r['id']:r for r in read(P('runs')/name/'life.csv') if r['id'][0]=='R'}
 low=c.Counter();zero=c.Counter();duration=c.Counter();peak=c.Counter();t0={};last={};first={};speedAt={}
 with gzip.open(d/'track.xml.gz') as h:
  for line in h:
   if b'<timestep time=' in line:t=round(float(line.split(b'"')[1])*5)
   if b'<vehicle id="R' not in line:continue
   a=line.split(b'"');i=a[1].decode();p=float(a[9]);v=float(a[7])
   if t==round(float(life[i]['overlap'])*5):speedAt[i]=v
   if not a[11]==b'A_0' or p<240 or t>=round(float(life[i]['overlap'])*5):continue
   if v<1:
    low[i]+=1
    if v==0:zero[i]+=1
    if last.get(i,-2)+1!=t:t0[i]=t;duration[i]=0
    last[i]=t;duration[i]+=1
    if duration[i]>peak[i]:peak[i]=duration[i];first[i]=t0[i]
 return [dict(case=name,id=i,type=r['type'],loss_s=r['loss'],entry=r['entry'],overlap=r['overlap'],clear=r['clear'],speedMS=speedAt[i],slow_s=low[i]/5,zero_s=zero[i]/5,peakSlow_s=peak[i]/5,peakStart_s=first[i]/5 if i in first else '',peakEndExcl_s=(first[i]+peak[i])/5 if i in first else '') for i,r in life.items()]
if __name__=='__main__':
 if len(sys.argv)>1:save('tail'+sys.argv[1],sum([tail(P(d)) for d in sys.argv[2:]],[]))
 else:
  ds=sorted((src/'V5_20seeds').glob('*_N_*'))
  def worker(j):
   subprocess.run([sys.executable,'-B','tails.py',str(j),*map(str,ds[j::5])],check=True)
   return read(P('tail'+str(j)+'.csv'))
  with cf.ThreadPoolExecutor(5) as pool:allr=sum(pool.map(worker,range(5)),[])
  save('匝道末端逐车筛查',sorted(allr,key=lambda i:(i['case'],i['id'])))
  for label in ['normal','high','stress']:
   t=[x for x in allr if x['case'].startswith(label)]
   p=[x for x in t if float(x['peakSlow_s'])>=10]
   print(label,'slow>=10',len(p),'types',c.Counter(x['type'] for x in p),'runs',len(set(x['case'] for x in p)), '>=30',sum(float(x['peakSlow_s'])>=30 for x in t),'zero',sum(float(x['zero_s'])>0 for x in t),'entry zero',sum(float(x['speedMS'])==0 for x in t))
   print('top',max(t,key=lambda x:float(x['peakSlow_s'])))
   for typ in ['CH','CA','TH','TA']:
    a=[float(x['loss_s']) for x in t if x['type']==typ];print(typ,len(a),round(st.mean(a),2),round(st.quantiles(a,n=100,method='inclusive')[94],2),max(a))
  bg=[single(d) for d in sorted((src/'four_seed').glob('*_BG_*'))]
  save('旧参数无匝道复核',bg)
  for name in ['fixed','free']:
   z=[i for i in bg if i['case'].startswith(name)]
   print(name,st.mean(x['low'] for x in z),st.mean(x['D_flow'] for x in z),sum(x['warn'] for x in z))
