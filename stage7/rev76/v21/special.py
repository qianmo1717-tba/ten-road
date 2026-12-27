from launch import *
def compile_one(name,s):
 Path(name+'.cs').write_text(s,encoding='utf8')
 subprocess.run([os.environ['WINDIR']+'/Microsoft.NET/Framework64/v4.0.30319/csc.exe','/nologo','/warn:0','/o+','/platform:x64','/out:model/'+name+'.exe',name+'.cs'],check=True)
 subprocess.run(['model/'+name+'.exe','test'],check=True)
def build(name):
 s=Path('step.cs').read_text()
 def sub(a,b):
  nonlocal s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 sub('fusion=args.Length>=8;', 'if(args.Length==1&&args[0]=="test"){Test();return;}fusion=args.Length>=8;')
 if name=='L3':
  s=s[:s.index(' static void Review()')]+Path('l3.part').read_text()+s[s.index(' static double Cost('):]
  sub('s1=bits[0]', '''scenario=args[7];rule=args[8];threshold=double.Parse(args[9]);
  if((scenario=="GAIN2"||scenario=="GAIN10"||scenario=="OPT"?"OPT":scenario)!=rule || threshold!=(scenario=="GAIN2"?.02:scenario=="GAIN10"?.1:.05))throw new Exception("configuration");
  mode=rule=="PASS"?1:0;
  gaplog=new StreamWriter("l1.csv");gaplog.WriteLine("t,n,mean,min");
  s1=bits[0]''')
  sub('sync,after,reason','sync,after,reason,scenario,rule,threshold,protect,hits,clear_s,main_arrivals')
  sub('if(n%N==0)Road();','if(n%N==0){GapLog();Road();}')
  sub('forecast,options,loads,actions,signs','forecast,options,loads,actions,signs,gaplog')
  sub('k<=(a.truck?3:5)','k<=(a.truck?(mode==0?3:2):5)')
  sub('if(j==3&&a.truck&&mode!=0)continue;', '''if(j==3&&a.truck&&mode!=0){
    pending[j].Dequeue();a.sourceLane=ready[1]<ready[2]?1:2;pending[a.sourceLane].Enqueue(a);ready[a.sourceLane]=Math.Max(ready[a.sourceLane],now)+3.05;continue;
   }''')
  sub('a.truck&&a.l>=4&&a.l<=5','a.truck&&(a.l>=4&&a.l<=5||mode==1&&(a.l==3||a.to==3))')
 elif name=='CTRL':
  from planner import extend
  s=extend(s)
 else:raise ValueError(name)
 compile_one(name,s)
def execute(r,folder):
 import engine
 name=r['batch'];uid=r['run_id'];arm=r['strategy'][1:];seed=r['seed']
 d=Path(folder)/uid/'attempt_01';d.mkdir(parents=True,exist_ok=False)
 demand=r['q_main']+'_'+seed+'_'+r['q_ramp']
 cmd=[str(Path('model',name+'.exe').resolve()),'-','-',str(Path('requests',demand+'.csv').resolve()),r['step_s'],'3000',arm,seed]
 cmd+= [r['case'],r['l3_rule'],r['l3_gain']] if name=='L3' else [r['planner']]
 start=time.time()
 with (d/'output.log').open('w') as f:proc=engine.execute(cmd,d,os.environ.copy(),f)
 (d/'timing.json').write_text(json.dumps(dict(exit=proc.returncode,wall=time.time()-start,source_sha=sha(Path(name+'.cs')),dt=r['step_s'],seconds=3000,arm=arm,demand=demand)))
 if proc.returncode:raise subprocess.CalledProcessError(proc.returncode,cmd)
 return d
if __name__=='__main__':build(sys.argv[1])

