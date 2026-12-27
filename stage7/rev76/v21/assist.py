from extend21 import *
def task(u):
 x=loadnew()[u];d=Path(x['audit_path']);rows,z=judge(u,x)
 end=4500 if any(z[i['id']]<0 for i in rows) else 3000
 tmp=extra_run(u,d,end,'buffer');dest=Path('extended')/u
 if not dest.exists():
  try:tmp.rename(dest)
  except FileExistsError:pass
if __name__=='__main__':
 with cf.ProcessPoolExecutor(2) as pool:
  checked={};done=set()
  while True:
   data=loadnew()
   for u,x in data.items():
    if u not in checked and x['flag']!='clear':
     rows,z=judge(u,x)
     checked[u]=any(z[i['id']]<0 for i in rows) or int(x['n_timeouts'])
   work=[u for u in data if checked.get(u) and u not in done and not (Path('extended')/u).exists()]
   if len(work)>3:
    keys=work[3:][-2:]
    list(pool.map(task,keys));done.update(keys)
   elif len(data)==280:break
   else:time.sleep(5)
 print(len(done),'assisted')

