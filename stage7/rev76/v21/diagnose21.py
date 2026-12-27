from launch import *
from summarize import save,sha as digest
W=Path('../work');T=W/'tables'
out=Path('results');out.mkdir(exist_ok=True)
orig={r['run_id']:r for r in read(T/'results.csv')}
to={r['run_id']:r for r in read(T/'timeouts.csv')}
un=read(T/'unresolved.csv')
extra=set(x['run_id'] for x in un if x['classification']!='late_nose')
manifest={x['path'].split('/')[1]:x for p in W.glob('manifest_*.csv') for x in read(p) if x['path'].startswith('raw/') and x['path'].endswith('states.bin')}
assert len(orig)==len(manifest)==340 and len(to)==4 and len(un)==1736
def build(name,s):
 Path('model').mkdir(exist_ok=True)
 Path(name+'.cs').write_text(s,encoding='utf8')
 subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/warn:0','/o+','/platform:x64','/out:model/'+name+'.exe',name+'.cs'],check=True)
def inputfile(r,end):
 name='_'.join(r[k] for k in ['q_main','seed','q_ramp'])+'.csv';p=Path('requests')/name
 if end==3000:return p
 dest=Path('longreq')/name;dest.parent.mkdir(exist_ok=True)
 if not dest.exists():
  import inspect,road
  scope=vars(road).copy();exec(inspect.getsource(flow).replace('v>=3000','v>='+str(end)),scope)
  a=sorted([x for src,k in [('M','q_main'),('R','q_ramp')] for x in scope['flow'](int(r['seed']),int(r[k]),src,r)],key=lambda x:x[9])
  write(dest,header('reservations')+['initial_lane','private_theta','event_seed'],a)
  assert dest.read_bytes().startswith(p.read_bytes())
 return dest
probe="""
 static StreamWriter tr;
 static string faultId;static double faultTime,delay;
 static double Inject(Car a,double ms){
  if(now==faultTime&&a.id==faultId){System.Threading.Thread.Sleep((int)Math.Ceiling(delay));return delay;}
  return ms;
 }
 static void Snap(Car a,Car b,Car f,Car lead){
  if(!s3||now>3000||a.x< -280)return;
  double lo=b==null?999:Gap(b,a)-Need(b.v,a.v);
  double hi=f==null?999:Gap(a,f)-Need(a.v,f.v);
  bool baseok=a.x>=a.len&&a.x+3.2*a.v+10<=230&&a.v>=1.6;
  bool wait=lead!=null&&!(lead.to==1&&Gap(a,lead)>Math.Max(21,Need(a.v,lead.v)+6+Math.Max(0,a.v-lead.v)*3));
  var ready=baseok&&Follow(b,a)&&Follow(a,f);
  double dt=Clip((65-a.x)/Math.Max(3,a.v),0,10);
  double pred=Math.Min(b==null?999:lo+(a.v-b.v)*dt,f==null?999:hi+(f.v-a.v)*dt);
  tr.WriteLine("{0},{1},{2},{3},{4:F3},{5:F3},{6:F3},{7:F3},{8},{9},{10},{11},{12:F3},{13:F3}",now,a.id,b==null?"":b.id,f==null?"":f.id,a.x,a.v,lo,hi,baseok?1:0,ready?1:0,wait?1:0,lead==null?"":lead.id,pred,dt);
 }
"""
def compile_diag():
 for phase,src in [('ORG','step'),('L3','L3'),('CTRL','CTRL')]:
  s=Path(src+'.cs').read_text()
  s=s.replace(' static void Ramp(',probe+' static void Ramp(').replace('Car tail,lead,b,f;Pair(a,0,out tail,out lead);Pair(a,1,out b,out f);','Car tail,lead,b,f;Pair(a,0,out tail,out lead);Pair(a,1,out b,out f);Snap(a,b,f,lead);')
  s=s.replace('double ms=sw.Elapsed.TotalMilliseconds','double ms=Inject(a,sw.Elapsed.TotalMilliseconds)')
  s=s.replace('actions=new StreamWriter','''string[] ev=File.ReadAllText("fault.txt").Split(',');
  faultId=ev[0];faultTime=double.Parse(ev[1]);delay=double.Parse(ev[2]);
  tr=new StreamWriter("gap.csv");tr.WriteLine("t,R,F,P,x,v,lo,hi,geometry,ready,wait,lead,pred,dt");
  actions=new StreamWriter''').replace('if(raw!=null)raw.Close();','tr.Close();if(raw!=null)raw.Close();')
  build('D'+phase,s)
 build('scan',Path('deep.cs').read_text().replace('k<=30000','k<=int.Parse(File.ReadAllText(path+"/frames.txt"))'))
def execute(name,d,r,end,inj=None):
 import engine
 uid=r['run_id'];req=inputfile(r,end);d.mkdir(parents=True,exist_ok=False)
 fault=inj or dict(id='none',t='-1',ms='0')
 (d/'fault.txt').write_text(','.join(fault[k] for k in ['id','t','ms']))
 (d/'frames.txt').write_text(str(end*10))
 cmd=[str(Path('model',name+'.exe').resolve()),'-','-',str(req.resolve()),r['step_s'],str(end),r['strategy'][1:],r['seed']]
 if r['batch']=='L3':cmd+=[r['case'],r['l3_rule'],r['l3_gain']]
 if r['batch']=='CTRL':cmd+=[r['planner']]
 t=time.time()
 with (d/'output.log').open('w') as log:
  proc=engine.execute(cmd,d,os.environ.copy(),log)
  if proc.returncode:raise Exception((uid,proc.returncode))
  if name[0]!='D' or inj or end>3000:subprocess.run(['model/scan.exe',str(d)],check=True,stdout=log,stderr=log)
 meta=dict(exit=0,wall=time.time()-t,source_sha=sha(Path(name+'.cs')),arm=r['strategy'][1:],demand=req.stem,dt=.1,seconds=end)
 (d/'timing.json').write_text(json.dumps(meta))
 (d/'config.json').write_text(json.dumps(dict(run=r,input_hash=sha(req))))
 return d
def diag(uid):
 r=plan[uid];end=4500 if uid in extra else 3000
 d=execute('D'+r['batch'],Path('diag')/uid,r,end,to.get(uid))
 h=hashlib.sha256();n=int(manifest[uid]['bytes'])
 with (d/'states.bin').open('rb') as f:
  while n>0:
   b=f.read(min(n,2**20));assert b;h.update(b);n-=len(b)
 match=h.hexdigest()==manifest[uid]['sha256']
 st=read(d/'stat.csv')[0]
 result=dict(run_id=uid,seconds=end,hash3000=h.hexdigest(),match=int(match),timeouts=st['timeout'],events=st['events'])
 (d/'prefix.json').write_text(json.dumps(result))
 print(uid,match,end,st['events'],st['timeout'],flush=True)
 return result
if __name__=='__main__':
 compile_diag()
 targets=sorted(set(to)|extra|{u for u,r in plan.items() if r['batch']=='ORG' and r['S3']=='1'},key=lambda u:(u not in to,u not in extra,u))
 for u in targets:inputfile(plan[u],4500 if u in extra else 3000)
 print('targets',len(targets),len(extra))
 with cf.ProcessPoolExecutor(5) as pool:rows=list(pool.map(diag,targets))
 save(out/'prefix.csv',rows)
