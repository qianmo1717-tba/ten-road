from pathlib import Path
import subprocess,os,sys,hashlib,json,time
def go(ident,phase,q,seed,rate,arm,dt,seconds):
 root=Path.cwd();d=root/phase/ident;d.mkdir(parents=True,exist_ok=False)
 name=f'{q}_{seed}_{rate}'
 env=os.environ.copy();env['PATH']=str(Path(env.get('SUMO_HOME','.'))/'bin')+os.pathsep+env['PATH']
 cmd=[str(root/'model/step.exe'),str(root/'model/road.net.xml'),str(root/'model'/f'{name}.xml'),str((root/'requests'/f'{name}.csv').resolve()),str(dt),str(seconds),str(arm),str(seed)]
 start=time.time()
 with (d/'output.log').open('w') as out:
  proc=subprocess.run(cmd,cwd=d,env=env,stdout=out,stderr=out)
 version=hashlib.sha256(Path('step.cs').read_bytes()).hexdigest()
 (d/'timing.json').write_text(json.dumps(dict(exit=proc.returncode,wall=time.time()-start,source_sha=version,dt=dt,seconds=seconds,arm=arm,demand=name)))
 print(ident,proc.returncode,round(time.time()-start,1),(d/'output.log').read_text(errors='replace')[-450:],flush=True)
 return d
if __name__=='__main__':go(*sys.argv[1:])

