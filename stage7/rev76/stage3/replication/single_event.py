"""Single selected event, one intervention. A mechanism diagnostic only; not a C3 policy."""
from pathlib import Path
import subprocess,os,sys,csv,json,math,hashlib,struct,mmap,shutil
if not __debug__:raise RuntimeError("assertions required")
here=Path(__file__).resolve().parent
root=here.parents[1]
out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=False)
os.chdir(root/'v22');sys.path.insert(0,str(Path.cwd()))
from common import request,response,read,sha
import engine
csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
def compile_cs(src,exe):
    subprocess.run([str(csc),'/nologo','/optimize+','/out:'+str(exe),str(src)],check=True)
def prefix(p,t):
    with p.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
        pos=0
        for i in range(t):pos+=4+17*struct.unpack_from('<i',m,pos)[0]
        return hashlib.sha256(memoryview(m)[:pos]).hexdigest()
record=next(x for x in read('tables/runs.csv') if x['study_id']=='4000_1761003_BIMODAL_keep')
req=request(4000,1761003)
assert sha(req)==record['input_hash'] and sha('Probe.cs')==record['policy_hash']
changes=[x for x in json.loads((here/'pre_changes.json').read_text())['choice'] if abs(x['cmd'][-1]-x['cmd2'][-1])>1e-7]
assert len(changes)==2 and all((x['seed'],x['group'],x['R'],x['F'],x['tick'],x['alt'][2])==(1761003,'BIMODAL','R00400','M03126',28780,1) for x in changes)
compile_cs('scan.cs',out/'scan.exe')
rs=[]
for arm in ('control','pulse'):
    d=out/arm;d.mkdir()
    program=Path('Probe.cs').read_text(encoding='utf8')
    def mod(a,b):
        global program
        assert program.count(a)==1,a
        program=program.replace(a,b)
    if arm=='pulse':
        mod('choose=Backup(a,cap,ms,choose);','''if(n==28780&&a.id=="R00400"&&b!=null&&b.id=="M03126"){
     if(choose!=0||bslot!=0||ms>200)throw new Exception("different control");choose=1;
    }
    choose=Backup(a,cap,ms,choose);''')
    mod('a.acc=acc;','''a.acc=acc;
    if(n==28780&&a.id=="R00400")File.WriteAllText("decision.txt",acc.ToString("R"));''')
    mod('a.v=Math.Max(0,a.v+h*desired);','''a.v=Math.Max(0,a.v+h*desired);
   if(n>=28780&&n<28790&&a.id=="R00400")File.AppendAllText("steps.csv",n+","+desired.ToString("R")+","+a.v.ToString("R")+Environment.NewLine);''')
    (d/'Probe.cs').write_text(program,encoding='utf8')
    compile_cs(d/'Probe.cs',d/'Probe.exe')
    (d/'response.txt').write_text(''.join(i['id']+','+str(i['cut'])+'\n' for i in response(4000,1761003,'BIMODAL')))
    assert sha(d/'response.txt')==record['response']
    (d/'remove.txt').write_text('-1,none,none')
    (d/'frames.txt').write_text('30000')
    cmd=[str(d/'Probe.exe'),'-','-',str(req.resolve()),'0.1','3000','111','1761003']
    with (d/'log.txt').open('wb') as f:
        assert engine.execute(cmd,d,os.environ.copy(),f).returncode==0
        subprocess.run([str(out/'scan.exe'),str(d)],stdout=f,stderr=f,check=True)
    digest=sha(d/'states.bin')
    if arm=='control':assert digest==record['states']
    summary=read(d/'stat.csv')[0];independent=read(d/'extra.csv')[0]
    car=next(x for x in read(d/'cars.csv') if x['id']=='R00400')
    merged=next(x for x in read(d/'commands.csv') if x['id']=='R00400' and x['reason']=='merge')
    trace=dict(arm=arm,input=sha(req),response=record['response'],source=sha(d/'Probe.cs'),states=digest,
        prefix=prefix(d/'states.bin',28780),next_frame=prefix(d/'states.bin',28781),decision=float((d/'decision.txt').read_text()),
        steps=(d/'steps.csv').read_text().splitlines(),car=car,merge=merged,stat=summary,scan=independent)
    rs.append(trace)
    print(arm,trace['decision'],trace['steps'][0],car['merge'],summary['events'],flush=True)
assert rs[0]['prefix']==rs[1]['prefix']
(out/'single_event.json').write_text(json.dumps(rs,indent=2))
