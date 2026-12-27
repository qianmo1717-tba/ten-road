from pathlib import Path
import sys,zipfile,hashlib,json,shutil,subprocess
b=Path(sys.argv[1]);e=b/'exit4'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
zpath=next((b.parent.parent/'outputs/rev76').glob('*交接*.zip'))
with zipfile.ZipFile(zpath) as z:
 assert zpath.stat().st_size==3510001 and not z.testzip()
 sums=z.read('SHA256SUMS.txt').decode().splitlines()
 for line in sums:
  h,name=line.split('  ',1)
  assert hashlib.sha256(z.read(name)).hexdigest()==h,name
 print('ZIP',sha(zpath),len(sums))
 for name in ['closing/freeze.json','exit4/link_freeze.json']:
  values=json.loads(z.read(name))['checksums']
  for k,v in values.items():
   p=(b/Path(name).parent/k)
   if not p.exists():print("archive only",k);assert hashlib.sha256(z.read("exit4/"+k)).hexdigest()==v;continue
   assert sha(p)==v,(p,v)
  Path(Path(name).name).write_bytes(z.read(name))
  print(name,len(values))
 for k in ['step.cs','deep.cs','check.cs','road.py','engine.py','start.py','fit.py','compile.py','stage2_340.csv','summarize.py','batch.py','weights/0_scale.npz','weights/0_T04SVO_Transformer_11.pt']+['plan76b/'+f.name for f in (e/'plan76b').glob('*') if f.is_file()]:
  p=e/k
  if 'exit4/'+k in z.namelist():assert p.read_bytes()==z.read('exit4/'+k),k
  if k.startswith('plan76b/'):assert sha(p)==sha(b/k),k
  Path(k).parent.mkdir(exist_ok=True);shutil.copyfile(p,k)
 for k in ['closing/ref3/reference.csv','closing/gate.csv','closing/previous/SUMO.csv','exit4/pilot18.csv','exit4/switch_test.csv']:
  Path(k).name
  Path(Path(k).name).write_bytes(z.read(k))
 assert sha(b/'closing/ref3/reference.csv')==sha(Path('reference.csv'))
subprocess.run([sys.executable,'plan76b/check_plan.py'],check=True)
subprocess.run([sys.executable,'compile.py'],check=True)
import engine,torch,numpy
print(sys.version,torch.__version__,numpy.__version__)

