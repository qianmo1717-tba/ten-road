import time,os,hashlib,csv
from pathlib import Path
folders='pilot verify diag diag_attempts longreq requests main fault21 reject extended buffer side'.split()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def scan():
 dest=Path('results/files.csv')
 cache={}
 if dest.exists():
  with dest.open(encoding='utf-8-sig') as f:
   for x in csv.DictReader(f):cache[x['path']]=x
 with Path('files.tmp').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['path','bytes','mtime_ns','sha256'])
  for folder in folders:
   n=0;s=0
   for p in sorted(Path(folder).rglob('*')):
    if not p.is_file():continue
    name=p.as_posix();st=p.stat();c=cache.get(name)
    if c and int(c['bytes'])==st.st_size and int(c['mtime_ns'])==st.st_mtime_ns:h=c['sha256']
    else:
     try:h=sha(p)
     except (FileNotFoundError,PermissionError):continue
     if st.st_mtime_ns!=p.stat().st_mtime_ns:continue
    w.writerow([name,st.st_size,st.st_mtime_ns,h]);n+=1;s+=st.st_size
   print(folder,n,s,flush=True)
 Path('files.tmp').replace(dest)
if __name__=='__main__':scan()


