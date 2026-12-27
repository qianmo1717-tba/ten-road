from pathlib import Path as P
import hashlib,subprocess,os,json
def digest(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
def compile_cs(n):
 subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/warn:0','/o+','/platform:x64','/out:'+n+'.exe',n+'.cs'],check=True)
if __name__=='__main__':
 meta=json.loads(P('version21.json').read_text())
 for k in ['VORG.cs','scan.cs','engine.py','fit.py','stage2_340.csv','plan76b/runs.csv','audit21.py','reference.csv','weights/0_T04SVO_Transformer_11.pt','weights/0_scale.npz']:
  assert digest(k)==meta['source'][k],k
 s=P('VORG.cs').read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 sub('theta=double.Parse(z[12]);','theta=-1;')
 sub('class Live{','''class ResponseEnv {
 static Dictionary<string,long> cut=new Dictionary<string,long>();
 static string r,f;static int t;static int removed;
 public static void Init(){
  foreach(var line in File.ReadAllLines("response.txt")){
   var z=line.Split(',');cut.Add(z[0],long.Parse(z[1]));
  }
  var v=File.ReadAllText("remove.txt").Split(',');t=int.Parse(v[0]);r=v[1];f=v[2];
 }
 public static int Answer(Car a,int sec){
  if(!a.Delivered(sec))return 0;
  if(!a.human)return a.Coop(sec)?2:1;
  long z=(a.rand+sec/10*104729L)%2147483647L*48271L%2147483647L;
  return z*48271L%2147483647L<cut[a.id]?2:1;
 }
 public static bool Drop(int sec,Car a,Car b,int reply){
  if(t!=sec||a.id!=r||b.id!=f)return false;
  if(reply!=2||++removed!=1)throw new Exception("not a unique eligible request");
  File.WriteAllText("removed.csv","t,R,F,x,v\\n"+sec+","+a.id+","+b.id+","+a.x+","+a.v);return true;
 }
 public static void Check(){if(removed!=(t<0?0:1))throw new Exception("not located");}
}
class Live{''')
 sub('int status=b.Coop((int)now)?2:b.Delivered((int)now)?1:0;','int status=ResponseEnv.Answer(b,(int)now);')
 sub('if(status==2)QueueBid(a,b,2,"S3");','if(ResponseEnv.Drop((int)now,a,b,status)){} else if(status==2)QueueBid(a,b,2,"S3");')
 sub('fusion=args.Length>=8;', 'ResponseEnv.Init();fusion=args.Length>=8;')
 sub('using(var w=new StreamWriter("cars.csv"))','ResponseEnv.Check();using(var w=new StreamWriter("cars.csv"))')
 P('Probe.cs').write_text(s)
 for n in ['Probe','scan']:compile_cs(n)
 subprocess.run(['./Probe.exe','test'],check=True)
 a=P('audit21.py').read_text().split('def check(')[0]
 a='''from common import *
import statistics,math
def quant(x):return round(sorted(x)[math.ceil(.95*len(x))-1],3) if x else ''
'''+a[a.index('refs='):]
 a=a.replace("d=Path(folder)/uid/'attempt_01'","d=Path(folder);cut={i:int(j) for i,j in (l.split(',') for l in (d/'response.txt').read_text().splitlines())}")
 a=a.replace("Path('requests')","Path('../v21/requests')").replace("Path('VCTRL.cs' if r['batch']=='CTRL' else 'VORG.cs')","Path('Probe.cs')").replace("z*48271%2147483647<1073741824","z*48271%2147483647<(cut[x['id']] if s=='S3' else 1073741824)")
 P('audit22.py').write_text(a)

