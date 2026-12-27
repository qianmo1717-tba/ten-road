from follow22 import *
def helper(d):
 scope=globals().copy();src=inspect.getsource(extend).replace("Path('extra')","Path('buffer2')")
 exec(src,scope);scope['extend'](d)
 u=json.loads((d/'record.json').read_text())['study_id']
 f=Path('buffer2')/u
 if (f/'proof.json').exists() and not (Path('extra')/u).exists():
  try:f.rename(Path('extra')/u)
  except FileExistsError:pass
if __name__=='__main__':
 while not (out/'runs.csv').exists():time.sleep(8)
 time.sleep(1)
 candidates=[]
 for x in read(out/'runs.csv'):
  d=Path(x['audit_path']);f=Path('extra')/x['study_id']
  if f.exists() or not int(x['n_unresolved']):continue
  if any(r['nose']<0 for r in unresolved(d)):candidates.append((d,f))
 print('potential',len(candidates),flush=True)
 with cf.ProcessPoolExecutor(2) as pool:
  while True:
   tasks=[d for d,f in sorted(candidates) if not f.exists()]
   if len(tasks)<=4:break
   list(pool.map(helper,tasks[4:][-2:]))


