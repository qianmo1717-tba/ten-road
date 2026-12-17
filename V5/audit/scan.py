from recheck import src,P,sys,cf,subprocess
import gzip,csv,statistics as st,xml.etree.ElementTree as E,hashlib,zipfile,json,collections as c,re
def read(f):
 with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def save(f,r):
 with open(f+'.csv','w',encoding='utf-8-sig',newline='') as h:
  w=csv.DictWriter(h,fieldnames=r[0].keys());w.writeheader();w.writerows(r)
def single(d):
 # independent crossing parser, including four-seed controls
 data=read(d/'demand.csv')
 types={i['id']:i['type'] for i in data}
 tr={i.get('id'):i.attrib for i in E.parse(d/'trips.xml').getroot()}
 assert len(tr)==len(data)==len(types) and set(types)==set(tr)
 v=E.parse(d/'flow.rou.xml').getroot()
 inputs={x.get('id'):x.attrib for x in v.findall('vehicle')}
 assert all(inputs[i['id']]['type']==i['type'] and float(inputs[i['id']]['depart'])==float(i['due']) for i in data)
 cfg=E.parse(d/'run.sumocfg')
 log=(d/'run.log').read_text(errors='ignore')
 main=[x for x in tr.values() if x['id'][0]=='M'];ramp=[x for x in tr.values() if x['id'][0]=='R']
 low=[i['id'] for i in main if 0<=float(i['departSpeed'])<1]
 hz={};linepat=re.compile(rb'<vehicle id="([^"]+)".*? speed="([^"]+)" pos="([^"]+)" lane="D_(\d)"')
 with gzip.open(d/'track.xml.gz') as f:
  for line in f:
   if b'<timestep ' in line:t=float(line.split(b'"')[1])
   if b'lane="D_' not in line:continue
   i,s,p,j=linepat.search(line).groups()
   if float(p)>=500 and i not in hz:hz[i]=(t,float(s)*3.6,int(j)+1)
 assert len(hz)==len(tr)
 a=[(i,*z) for i,z in hz.items() if 120<=z[0]<720]
 ct=c.Counter(j for i,t,s,j in a)
 n=sum(t<420 for i,t,s,j in a)
 z=dict(batch=d.parent.name,case=d.name,seed=int(cfg.find('.//seed').get('value')),main_n=len(main),ramp_n=len(ramp),truck_pct=100*sum(i['vType'][0]=='T' for i in main)/len(main),auto_pct=100*sum(i['vType'][1]=='A' for i in main)/len(main),low=len(low),lowIDs=' '.join(low),lowTypes=' '.join(types[i] for i in low),unf=sum(float(i['arrival'])<0 for i in tr.values()),warn=log.count('Warning:'),coll=len(E.parse(d/'collisions.xml').getroot()),D_flow=6*len(a),D_main=6*sum(i.startswith(b'M') for i,*_ in a),D_ramp=6*sum(i.startswith(b'R') for i,*_ in a),D_speed=st.mean(s for i,t,s,j in a),**{f'L{j}_flow':ct[j]*6 for j in range(1,6)},main_loss=st.mean(float(i['timeLoss']) for i in main),ramp_loss=st.mean(float(i['timeLoss']) for i in ramp) if ramp else None,D1=n*12,D2=12*(len(a)-n),drift_pct=100*(len(a)-2*n)/n,departDelay=st.mean(float(i['departDelay']) for i in main),lastExit=max(float(i['arrival']) for i in tr.values()),endOK=int('1020.000' in log and not any(x in log.lower() for x in ['teleport','error:'])),free=sum(i['departLane']=='free' for i in inputs.values()),mismatch_nominalLane=sum(i['source']=='M' and int(i['lane'])!=int(tr[i['id']]['departLane'][-1]) for i in data),before120=sum(t<120 for t,s,j in hz.values()),after720=sum(t>=720 for t,s,j in hz.values()),slowR=sum(float(i['departSpeed'])<1 for i in ramp))
 return z
if __name__=='__main__':
 if len(sys.argv)>1:
  sub=sys.argv[1]
  save('part'+sub,[single(P(d)) for d in sys.argv[2:]])
 else:
  dirs=[d for group in ['V5_20seeds','four_seed','step_four','truck_sens','public_v5'] for d in sorted((src/group).glob('*_N_*')) if d.is_dir()]
  def worker(j):
   subprocess.run([sys.executable,'-B','scan.py',str(j),*map(str,dirs[j::5])],check=True)
   return read(P('part'+str(j)+'.csv'))
  with cf.ThreadPoolExecutor(5) as pool:allr=sum(pool.map(worker,range(5)),[])
  save('逐次独立复算',sorted(allr,key=lambda x:(x['batch'],x['case'])))
  print(len(allr))

