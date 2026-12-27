from common import *
from zipfile import ZipFile,ZIP_DEFLATED
import io,shutil
o=Path('../outputs')
def pack():
 runs=read(out/'runs.csv');a=read(out/'causal.csv')
 files={}
 for f in ['*.cs','*.py','*.log','*.md','*.txt','*.csv','version21.json','weights/*','plan76b/*','tables/*']:
  for p in Path().glob(f):
   if p.name in ('polish.py','road.png') or not p.is_file():continue
   files['v22/'+p.as_posix()]=p
 for folder in ['raw','extra','buffer']:
  for f in ['removed.csv','rollback.csv']:
   for p in Path(folder).rglob(f):
    if len(read(p))>0:files['v22/'+p.as_posix()]=p
 for k in ['v21_results','v21_contrasts','link2_rates','old_time_parts','new_time_parts','fault21','faults']:
  files[f'v21/results/{k}.csv']=V/f'results/{k}.csv'
 files['work/tables/means.csv']=Path('../work/tables/means.csv')
 files['work/tables/results.csv']=Path('../work/tables/results.csv')
 files['work/tables/contrasts.csv']=Path('../work/tables/contrasts.csv')
 for q,s,w in groups:
  if w=='HOMO':files['v21/requests/'+request(q,s).name]=request(q,s)
 meta=dict(study='十车道 2.2',version='P3.Link2 single-request 2.2',phase='DEV',baseline='111',independent_test=False,INFO_executed=0,LAYER_executed=0,primary_runs=len(runs),pairs=len(a),extra_runs=len(read(out/'extended.csv')),protocol=sha('protocol.md'),policy=sha('Probe.cs'),frozen=sha('VORG.cs'),python=sys.version,timestamp='2026-12-27')
 Path('release.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2));files['v22/release.json']=Path('release.json')
 target=o/'第二阶段2.2_源码数据与交接证据.zip'
 with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=6) as z:
  buf=io.StringIO();writer=csv.writer(buf);writer.writerow(['path','bytes','sha256'])
  for k,p in sorted(files.items()):
   writer.writerow([k,p.stat().st_size,sha(p)]);z.write(p,k)
  z.writestr('hashes.csv',buf.getvalue().encode('utf-8-sig'))
 with ZipFile(target) as z:
  for x in csv.DictReader(io.StringIO(z.read('hashes.csv').decode('utf-8-sig'))):
   assert hashlib.sha256(z.read(x['path'])).hexdigest()==x['sha256']
  print('archive',len(z.namelist()),sha(target),target.stat().st_size)
 shutil.copyfile(out/'causal_display.csv',o/'第二阶段2.2_单请求配对结果.csv')
if __name__=='__main__':pack()

