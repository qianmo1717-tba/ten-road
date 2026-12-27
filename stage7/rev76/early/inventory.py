from pathlib import Path
import hashlib,json,sys,re,csv,subprocess,os,platform,shutil
root=Path(sys.argv[1])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):
 z=subprocess.run(['git','--git-dir='+str(root/'.git'),'--work-tree='+str(root),*args],capture_output=True)
 return z.stdout.decode().strip() if not z.returncode else 'unverified'
planned={int(row['seed']) for row in csv.DictReader(open('plan/runs.csv',encoding='utf-8-sig'))}
hits=[];n=0;ledger={}
for wd in ['stage3','stage4','stage5','stage6','stage7','V5']:
 for f in (root/wd).rglob('*'):
  if f.suffix not in ('.py','.md','.json','.csv','.txt','.cs') or f.stat().st_size>15000000 or 'rev76' in f.parts:continue
  data=f.read_bytes();n+=1
  if f.suffix in ['.cs','.py']:ledger[f.relative_to(root).as_posix()]=hashlib.sha256(data).hexdigest()
  for i,line in enumerate(data.splitlines()):
   if b'76' not in line:continue
   if re.search(rb'(?<![.\d])76[0-5]\d{3}(?![.\d])',line):
    for seed in set(map(int,re.findall(rb'(?<![.\d])76[0-5]\d{3}(?![.\d])',line)))&planned:
     hits.append((f.relative_to(root).as_posix(),i+1,seed))
Path('seed_check.json').write_text(json.dumps(dict(seeds=sorted(planned),files=n,matches=hits,scope='plain source, protocol and table files <=15 MB, excluding archives'),indent=2))
Path('inventory.json').write_text(json.dumps(dict(base_head=git('rev-parse','HEAD'),tracked_status=git('status','--short','-uno')[:120],base_files=ledger,python=sys.version,os=platform.platform(),processor=platform.processor(),nproc=os.cpu_count(),torch_threads=2,blas_threads=1,sumo=subprocess.check_output(['sumo','--version'],text=True).splitlines()[0],plan={f.name:sha(f) for f in Path('plan').glob('*') if f.is_file()}),indent=2))
print(n,len(hits),hits[:4],flush=True)
sys.path.insert(0,str(root/'stage4/rev41'))
import replay
dst=Path('private/e3');dst.mkdir(exist_ok=True)
for file in ['E3.jsonl','E3.inputs']:shutil.copyfile(root/'work/s41'/file,dst/file)
replay.OUT=dst
def check(_,result):
 ref=json.loads((root/'stage4/rev41/E3.json').read_text())
 for i in ['input_sha256','source_sha256','queries','targets','labels']:assert result[i]==ref[i]
 for k,v in result['models'].items():assert v['matrix']==ref['models'][k]['matrix']
 Path('exid_check.json').write_text(json.dumps({k:result[k] for k in ['input_sha256','queries','targets','labels']}|{'Y':{k:v['matrix'][1] for k,v in result['models'].items()}},indent=2))
replay.save=check;replay.replay('E3')
