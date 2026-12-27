from audit import *
def block(pool,key,folder):
 print('BEGIN',key,prepare(key),flush=True)
 futures=[pool.submit(run,r,folder) for r in blocks[key]]
 for f in futures:f.result()
 try:check(key,folder)
 except Exception:
  traceback.print_exc()
  with open(folder+'/holds.txt','a') as f:print(key,file=f)
if __name__=='__main__':
 phase=sys.argv[1];folder=sys.argv[2]
 keys=[k for k in blocks if k.startswith(phase) and (k!=first or folder!='raw') and not (Path(folder)/(k+'.csv')).exists()]
 if phase=='ORG':check(first)
 with cf.ProcessPoolExecutor(max_workers=int(sys.argv[3])) as pool:
  for key in keys:block(pool,key,folder)

