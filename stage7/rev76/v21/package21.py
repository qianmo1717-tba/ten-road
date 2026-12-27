from pathlib import Path
import csv,sys,io,hashlib,zipfile,platform,json,shutil
from road import read,write,sha
r=Path('results');w=Path('../work');o=Path('../outputs')
def bundle():
 a=read(r/'v21_results.csv');b=read(w/'tables/results.csv')
 assert len(a)==280 and len(b)==340
 assert len(read(r/'matched_versions.csv'))==280 and len(read(r/'same_target.csv'))==120
 assert len(read(r/'v21_org_pairs.csv'))==390
 assert len(read(r/'v21_ctrl_pairs.csv'))==30
 assert len(read(r/'new_conversion.csv'))==len(read(r/'old_conversion.csv'))==120
 assert len(read(r/'fault21.csv'))==4 and len(read(r/'empty_reasons.csv'))==1623
 assert all(x['match']=='1' for x in read(r/'prefix.csv'))
 assert sum(int(x['n_unresolved']) for x in a)==len(read(r/'link2_followup.csv'))
 assert sum(int(x['remaining']) for x in read(r/'link2_rates.csv'))==0
 assert len(read(r/'link2_prefix.csv'))==len(list(Path('extended').glob('*/match.txt')))
 refs=[p for pattern in ['*.py','*.cs','*.part','weights/*','plan76b/*','stage2_340.csv','reference.csv','link_freeze.json','pilot_hash.csv'] for p in Path().glob(pattern) if p.is_file()]
 refs+=list(r.glob('*_S3.csv.gz'))
 meta=dict(version='7.6-P3.Link2',base='7.6-P3.Link1',status='development HOLD',date='2026-12-27',condition='3000/4000 regular, 5400 stress',python=platform.python_version(),source={x.as_posix():sha(x) for x in refs},primary_runs={'Link1':340,'Link2':280},seeds='1761001-1761010,1762001-1762010,1763001-1763010',limit_ms=200,followup_s=600)
 Path('version21.json').write_text(json.dumps(meta,indent=2))
 target=o/'第二阶段2.1_源码与复核证据.zip'
 paths={}
 for k in ['*.py','*.cs','*.part','*.csv','*.json','*.log','*.md','weights/*','plan76b/*','results/*','diag_attempts/*/stat.csv','diag_attempts/*/tree.csv','diag_attempts/*/timing.json']:
  for p in Path().glob(k):
   if p.is_file() and not p.name.endswith('_S3.csv.gz') and p.name!='road.png':paths['v21/'+p.as_posix()]=p
 for k in ['tables/*.csv','tables/*_check.log','manifest_*.csv','step.cs','CTRL.cs','L3.cs','link_freeze.json']:
  for p in w.glob(k):
   if p.name.startswith(('mid_',)):continue
   paths['work/'+p.relative_to(w).as_posix()]=p
 buf=io.StringIO();writer=csv.writer(buf);writer.writerow(['path','bytes','sha256'])
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for k,p in sorted(paths.items()):
   writer.writerow([k,p.stat().st_size,sha(p)]);z.write(p,k)
  z.writestr('hashes.csv',buf.getvalue().encode('utf-8-sig'))
 with zipfile.ZipFile(target) as z:
  for row in csv.DictReader(io.StringIO(z.read('hashes.csv').decode('utf-8-sig'))):
   assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
  print('verified',len(z.namelist()),target.stat().st_size,sha(target))
 report=o/'十车道_第二阶段2.1实验报告.html'
 assert report.exists()
 shutil.copyfile(r/'v21_results.csv',o/'第二阶段2.1_280次整组复跑.csv')
if __name__=='__main__':bundle()

