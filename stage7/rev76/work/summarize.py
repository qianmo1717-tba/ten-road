from batch import *
from road import write,header
import statistics,math,collections
def save(name,a):write(name,list(a[0]),[list(x.values()) for x in a])
def sha(p):
 with open(p,'rb') as f:
  h=hashlib.sha256()
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
  return h.hexdigest()
def quant(x):return round(sorted(x)[math.ceil(.95*len(x))-1],3) if x else ''
def short(x):return round(x,4)
def treehash(p):
 h=hashlib.sha256()
 for r in read(p):
  del r['ms'];h.update(repr(list(r.values())).encode())
 return h.hexdigest()
def summarize(folder,ref,code):
 out=Path('summary')/Path(folder).name;out.mkdir(exist_ok=True,parents=True)
 refs={(r['type'],r['dest'],r['lane']):float(r['seconds']) for r in read(ref+'/reference.csv')}
 records=[];stats=[];month=[];replay=[];masks=[];detailed=[];failed=[];trace=[]
 for i,r in enumerate(runs):
  uid=r['run_id'];d=Path(folder)/uid/'attempt_01';st=read(d/'stat.csv')[0];sw=read(d/'sweep.csv')[0]
  cross={x['id']:float(x['t']) for x in read(d/'nose.csv')}
  meta=json.loads((d/'timing.json').read_text());assert meta['exit']==0 and meta['source_sha']==sha(code)
  req=Path('requests')/(meta['demand']+'.csv');rows=read(req)
  cars=read(d/'cars.csv');assert len(rows)==len(cars) and len(set(x['id'] for x in cars))==len(cars)
  queue=read(d/'queue.csv');assert len(queue)==3000
  cohort=[];ap=[];delay=[];waitM=[];waitR=[];ramp=[];passed=0;exit=miss=unres=trunc=0;ma=ra=0;inR=inM=both=0
  for x in cars:
   u=rows[int(x['index'])];assert u['vehicle_id']==x['id'] and u['type']==x['type'] and float(x['request'])==float(u['t_request'])
   m=x['src']=='M';planned=x['dest']=='X';a=float(x['request']);e=float(x['enter']);end=float(x['arrival']);p=float(x['pass']);g=float(x['merge'])
   if e>=0:
    if m:ma+=1
    else:ra+=1
   if 600<=e<2400:
    if m:inM+=1
    else:inR+=1
   if 600<=p<2400:
    both+=1;passed+=int(m and not planned)
   if not 600<=a<2400:continue
   wait=min(600,e-a) if e>=0 else 600
   if planned:
    exit+=1;z=cross[x['id']]
    if z<0 or z>a+600:unres+=1;why='unknown'
    elif int(x['exited'])==0:miss+=1;why='miss'
    else:why='exit'
    if why!='exit':failed.append([uid,x['id'],a,e,z,why,x['lane']])
   if m:
    t=end if planned and x['exited']=='1' else -1 if planned else p
    dur=min(600,t-a) if t>=0 else 600
    trunc+=int(dur==600);delay.append(max(0,dur-refs[x['type'],x['dest'],x['source_lane']]))
    waitM.append(wait)
   else:
    waitR.append(wait);dur=g-a if g>=0 and g<=a+600 else 600
    ramp.append(dur)
    if x['type']=='AP':ap.append(dur)
    detailed.append([i+1,x['id'],x['type'],x['dest'],a,e,g,short(dur),x['stop'],x['wait'],x['min_margin']])
  assert ma+ra+int(queue[-1]['main_pending'])+int(queue[-1]['ramp_pending'])==len(cars)
  l3=read(d/'l3.csv');act=collections.Counter(x['reason'] for x in read(d/'commands.csv'))
  assert len(l3)==50
  risk=int(st['events'])+int(st['collide'])+int(st['teleport'])
  sweep=sum(int(sw[k]) for k in ['stationary','brake','accel','gap','overlap','order','strip','taper'])
  if not risk:risk=sweep
  records.append([uid,1,'COMPLETE',sha(req),meta['source_sha'],st['time'],len(ap),short(sum(ap)),sum(v<600 for v in ap),len(delay),short(sum(delay)),passed,exit,miss,unres,risk,st['timeout'],st['orphan'],d.as_posix()])
  v=[int(x['main_pending']) for x in queue[599:2399]]
  slope=statistics.linear_regression(range(1800),v).slope*60
  stats.append(dict(no=i+1,q=r['q_main'],seed=r['seed'],arm='N' if r['q_ramp']=='0' else r['strategy'][1:],AP=len(ap),merged=sum(v<600 for v in ap),L=short(statistics.mean(ap)) if ap else '',Q=2*passed,Q_all=2*both,W=short(statistics.mean(delay)),E_lo=short(100*miss/exit),E_hi=short(100*(miss+unres)/exit),X=exit,miss=miss,unknown=unres,main_capped=trunc,M=len(delay),R=len(ramp),R_success=sum(x<600 for x in ramp),M_in_h=2*inM,R_in_h=2*inR,M_wait95=quant(waitM),R_wait95=quant(waitR),M_pending=queue[-1]['main_pending'],R_pending=queue[-1]['ramp_pending'],M_slope_min=short(slope),R_active=queue[-1]['ramp_on'],R_peak=max(int(x['ramp_on']) for x in queue),R_wait_s=short(sum(float(x['wait']) for x in cars if x['src']=='R')),S1=act['S1'],S3_lane=act['S3'],L3_nonmix=sum(x['after']!='0' for x in l3),wall=short(meta['wall']),**st,**{'sw_'+k:j for k,j in sw.items()}))
  for j in range(0,3000,300):
   a=queue[j:j+300]
   month.append([uid,j+300,a[-1]['main_pending'],a[-1]['ramp_pending'],a[-1]['ramp_on'],max(int(x['ramp_on']) for x in a),max(int(x['terminal_stopped']) for x in a)])
  for name in ['states.bin','cars.csv','commands.csv','l3.csv','tree.csv','events.csv','queue.csv','requests_log.csv','inference.csv','candidates.csv','speeds.csv','warnings.csv']:
   h=sha(d/name) if name!='tree.csv' else treehash(d/name)
   trace.append([uid,name,h])
   if i<3 and Path(folder+'_replay').exists():
    p=Path(folder+'_replay')/uid/'attempt_01'/name
    b=sha(p) if name!='tree.csv' else treehash(p)
    replay.append([uid,name,h,b,int(h==b)])
 write(out/'results.csv',header('results'),records);save(out/'data.csv',stats)
 write(out/'replay.csv',['run','file','original','replay','same'],replay)
 write(out/'hash.csv',['run','file','sha256'],trace)
 write(out/'windows.csv',['run','end','main_pending','ramp_pending','on_ramp','peak_ramp','terminal_peak'],month)
 write(out/'exit_failed.csv',['run','id','request','enter','nose','status','lane'],failed)
 write(out/'ramp.csv',['no','id','type','dest','request','enter','merge','L','stop','wait','margin'],detailed)
 print(folder,len(stats),'replay',sum(x[-1] for x in replay),len(replay),flush=True)
 for v in stats:print(*(v[j] for j in 'q seed arm AP merged L Q W E_lo unknown M_pending R_pending events terminal_s sw_gap sw_stress_frames'.split()))
if __name__=='__main__':
 summarize(*sys.argv[1:])
