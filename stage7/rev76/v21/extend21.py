from paired21 import *
from statistics import mean
def compile_extension():
 for src in ('VORG','VCTRL'):
  s=Path(src+'.cs').read_text()
  s=s.replace(' static double Backup(',''' static double Observed(Car a,double ms){
    double d;if(delays.TryGetValue(a.id+"/"+now,out d)){System.Threading.Thread.Sleep((int)Math.Ceiling(d));return d;}
    return ms;
  }
  static Dictionary<string,double> delays=new Dictionary<string,double>();
  static double Backup(''').replace('double ms=sw.Elapsed.TotalMilliseconds','double ms=Observed(a,sw.Elapsed.TotalMilliseconds)')
  s=s.replace('fusion=args.Length>=8;', '''foreach(string ev in File.ReadAllLines("delays.csv")){
   var x=ev.Split(',');delays[x[0]+"/"+x[1]]=double.Parse(x[2]);}
   fusion=args.Length>=8;''')
  build('E'+src,s)
def extra_run(uid,base,end,name):
 import engine
 r=plan[uid];d=Path(name)/uid;req=inputfile(r,end)
 timeout=read(base/'rollback.csv')
 prog='EV'+r['batch']
 if not d.exists():
  d.mkdir(parents=True)
  (d/'delays.csv').write_text(''.join(','.join(x[k] for k in ('id','t','ms'))+'\n' for x in timeout))
  (d/'frames.txt').write_text(str(end*10))
  cmd=[str(Path('model',prog+'.exe').resolve()),'-','-',str(req.resolve()),r['step_s'],str(end),r['strategy'][1:],r['seed']]
  if r['batch']=='CTRL':cmd.append(r['planner'])
  with (d/'output.log').open('w') as log:
   proc=engine.execute(cmd,d,os.environ.copy(),log)
   assert not proc.returncode
   subprocess.run(['model/scan.exe',str(d)],check=True,stdout=log,stderr=log)
 n=(base/'states.bin').stat().st_size
 with (d/'states.bin').open('rb') as f:
  h=hashlib.sha256()
  while n>0:
   b=f.read(min(n,1048576));assert b;n-=len(b);h.update(b)
 assert h.hexdigest()==digest(base/'states.bin'),uid
 (d/'match.txt').write_text(h.hexdigest())
 print('Matched',uid,end,flush=True)
 return d
def judge(u,x):
 d=Path(x['audit_path']);z={i['id']:float(i['t']) for i in read(d/'extra_nose.csv')}
 rows=[i for i in read(d/'cars.csv') if i['dest']=='X' and 600<=float(i['request'])<2400 and not 0<=z[i['id']]<=float(i['request'])+600]
 assert len(rows)==int(x['n_unresolved'])
 return rows,z
def process(u):
 x=loadnew()[u];d=Path(x['audit_path']);rows,z=judge(u,x)
 end=4500 if any(z[i['id']]<0 for i in rows) else 3000
 if end>3000 or int(x['n_timeouts']):extra_run(u,d,end,'extended')
def followall():
 data=loadnew();a=[];sums=[];evidence=[]
 for u,x in data.items():
  if x['flag']=='clear':rows=[]
  else:rows,z=judge(u,x)
  c=Counter();e=Path('extended')/u
  if e.exists():
   assert (e/'match.txt').exists()
   z={i['id']:float(i['t']) for i in read(e/'extra_nose.csv')};cars={i['id']:i for i in read(e/'cars.csv')}
   evidence.append(dict(run_id=u,hash3000=(e/'match.txt').read_text(),**read(e/'stat.csv')[0],**{'sw_'+k:y for k,y in read(e/'extra.csv')[0].items()}))
  for i in rows:
   v=i['id'];b=cars[v] if e.exists() else i
   k='unknown' if z[v]<0 else 'miss' if b['exited']=='0' else 'success'
   c[k]+=1
   a.append(dict(run_id=u,id=v,request=i['request'],entry=b['enter'],nose=z[v],end=b['arrival'],outcome=k))
  sums.append(dict(run_id=u,seed=x['seed'],q=x['q_main'],arm=x['arm'],original=x['n_unresolved'],success=c['success'],miss=c['miss'],remaining=c['unknown'],E_final=100*(int(x['n_miss'])+c['miss'])/int(x['n_exit'])))
 save(out/'link2_followup.csv',a);save(out/'link2_rates.csv',sums);save(out/'link2_prefix.csv',evidence)
 print(len(data),len(evidence),Counter(y['outcome'] for y in a))
if __name__=='__main__':
 compile_extension()
 seen=set()
 while True:
  data=loadnew()
  for u,x in data.items():
   if u in seen or x['flag']=='clear':continue
   process(u);seen.add(u)
  if len(data)==280:break
  time.sleep(8)
 followall()
