from pathlib import Path
import csv,sys,ast,re,json,shutil,zipfile,io,hashlib,subprocess
root=Path(sys.argv[1]);p=Path('plan');q=Path('plan76b');q.mkdir(exist_ok=True)
def load(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
rows=load(p/'runs.csv');seeds={int(x['seed']) for x in rows};history={}
candidates=seeds|{i+1000000 for i in seeds}
def add(n,source):
 if n in candidates:history.setdefault(n,set()).add(source)
for folder in ['stage3','stage4','stage5','stage6','stage7','V5']:
 for f in (root/folder).rglob('*'):
  if 'rev76' in f.parts or not f.is_file():continue
  name=f.relative_to(root).as_posix()
  if f.suffix in ['.py','.md','.json','.csv','.txt','.cs'] and f.stat().st_size<15e6:
   text=f.read_text(encoding='utf-8-sig',errors='replace')
   for v in re.findall(r'(?<![.\d])1?7[68]\d{4}(?![.\d])',text):add(int(v),name)
   if f.suffix=='.py':
    for c in ast.walk(ast.parse(text)):
     if isinstance(c,ast.Call) and getattr(c.func,'id',None)=='range' and len(c.args)>1 and all(isinstance(a,ast.Constant) and type(a.value)==int for a in c.args):
      r=range(*(a.value for a in c.args))
      if r.start>=100000:
       for i in candidates:
        if i in r:add(i,name+' range '+str(r))
  if f.suffix=='.zip' and folder=='stage7':
   with zipfile.ZipFile(f) as z:
    for info in z.infolist():
     if info.filename.endswith('.csv') and info.file_size<30000000:
      with z.open(info) as raw:
       field=raw.readline().decode('utf-8-sig').strip().split(',')
       if 'seed' in field:
        j=field.index('seed')
        for l in raw:
         a=l.split(b',',j+1)
         if len(a)>j and a[j].strip().isdigit():add(int(a[j]),name)
move={str(i):str(i+1000000) for i in seeds if i in history}
print([(n,history[n]) for n in history if n>=780000][:2]);assert all(int(k) not in history for k in move.values())
for f in p.iterdir():
 if f.suffix in ['.py','.csv','.md','.json']:
  s=f.read_text(encoding='utf8')
  for i,j in move.items():s=re.sub(r'(?<!\d)'+i+r'(?!\d)',j,s)
  (q/f.name).write_text(s.replace('7.6-design-01','7.6-design-01b'),encoding='utf8',newline='')
 else:shutil.copyfile(f,q/f.name)
ids={x['run_id'] for x in load(q/'runs.csv')}
assert len(ids)==724 and all(x['run_id'] in ids for x in load(q/'contrasts.csv'))
(q/'seed_changes.json').write_text(json.dumps(dict(old_to_new=move,sources={i:sorted(history[int(i)]) for i in move},checked='Stage 3-7 and V5 source & tables up to 15 MB, explicit Python ranges, stage7 zipped CSV seed columns up to 30 MB'),indent=2))
subprocess.run([sys.executable,str(q/'check_plan.py')],check=True)

