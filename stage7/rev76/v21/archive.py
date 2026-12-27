from launch import *
from summarize import save,sha as filehash
from zipfile import ZipFile,ZIP_DEFLATED
import time
dest=Path('../outputs')
dest.mkdir(exist_ok=True)
def export(phase,name,groups):
 paths=[];sums=[]
 for folder in groups:
  for path in sorted(Path(folder).rglob('*')):
   if path.is_file() and (not phase or path.relative_to(folder).parts[0].startswith(phase)):
    paths.append(path)
 target=dest/name
 if target.exists():raise FileExistsError(target)
 with ZipFile(target,'x',ZIP_DEFLATED,compresslevel=4) as z:
  for p in paths:
   if p.name!='states.bin':z.write(p)
   sums.append(dict(path=p.as_posix(),bytes=p.stat().st_size,sha256=filehash(p),in_archive=int(p.name!='states.bin')))
  csvpath=Path('manifest_'+name.split('.')[0]+'.csv')
  save(csvpath,sums);z.write(csvpath)
 with ZipFile(target) as z:assert z.testzip()==None
 print(name,len(sums),sum(x['bytes'] for x in sums),target.stat().st_size,filehash(target),flush=True)
if __name__=='__main__':
 for p in sys.argv[1:]:
  if p=='replay':export('','补充复跑与回归.zip',['replay','regression','regression2']);continue
  cnt={'ORG-3000':10,'ORG-4000':10,'ORG-5400':10,'L3':10,'CTRL':10}[p]
  while len(list(Path('raw').glob(p+'-*.csv')))<cnt:time.sleep(3)
  export(p,p+'_原始日志.zip',['raw'])
