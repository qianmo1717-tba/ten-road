from extend21 import *
def side(u):
 x=loadnew()[u];d=Path(x['audit_path']);tmp=extra_run(u,d,4500,'side');dest=Path('extended')/u
 if not dest.exists():
  try:tmp.rename(dest)
  except FileExistsError:pass
def final():
 while len(loadnew())<280:time.sleep(8)
 data=loadnew();todo=[]
 for u,x in data.items():
  if x['flag']=='clear' or (Path('extended')/u).exists():continue
  a,z=judge(u,x)
  if any(z[i['id']]<0 for i in a):todo.append(u)
 print('Still needed',len(todo))
 with cf.ProcessPoolExecutor(2) as pool:
  while True:
   work=[u for u in todo if not (Path('extended')/u).exists() and not (Path('buffer')/u).exists()]
   if len(work)<9:break
   j=len(work)//2
   list(pool.map(side,work[j-1:j+1]))
if __name__=='__main__':final()

