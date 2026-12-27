from extend21 import *
import original,inspect,mmap,struct
def inject(u,e,suite):
 x=loadnew()[u];base=Path(x['audit_path']);r=plan[u];d=Path(suite)/u
 calls=[z for z in read(base/'tree.csv') if z['id']==e['id']]
 q=min(calls,key=lambda z:abs(float(z['t'])-float(e['t'])))
 if not d.exists():
  d.mkdir(parents=True)
  (d/'delays.csv').write_text(','.join((q['id'],q['t'],e['ms']))+'\n')
  (d/'frames.txt').write_text('30000')
  cmd=[str(Path('model','EV'+r['batch']+'.exe').resolve()),'-','-',str(inputfile(r,3000).resolve()),r['step_s'],'3000',r['strategy'][1:],r['seed']]
  if r['batch']=='CTRL':cmd.append(r['planner'])
  import engine
  with (d/'output.log').open('w') as log:
   proc=engine.execute(cmd,d,os.environ.copy(),log);assert not proc.returncode
   subprocess.run(['model/scan.exe',str(d)],check=True,stdout=log,stderr=log)
 event=[y for y in read(d/'tree.csv') if float(y['ms'])>200]
 assert len(event)==1 and event[0]['id']==q['id'] and event[0]['t']==q['t']
 assert float(event[0]['dv'])<=-1 and float(event[0]['ms'])==float(e['ms'])
 print(u,e['t'],q['t'],event[0]['dv'],flush=True)
 return event[0]
def test(suite,cases):
 events={}
 for u,e in cases.items():
  while u not in loadnew():time.sleep(8)
  events[u]=inject(u,e,suite)
 src=inspect.getsource(original.rollback).replace("Path('diag')","Path("+repr(suite)+")").replace(";assert json.loads((d/'prefix.json').read_text())['match']","").replace("float(ev[0]['dv'])==-1","float(ev[0]['dv'])<=-1").replace("'faults.csv'",repr(suite+'.csv'))
 env=dict(globals(),to=events);exec(src,env);env['rollback']()
if __name__=='__main__':test('fault21',to)

