from batch2 import *
from pairs import load
if __name__=='__main__':
 while len(list(Path('raw').glob('ORG-*.csv')))<30:time.sleep(3)
 with cf.ProcessPoolExecutor(max_workers=2) as pool:
  while True:
   results=load()
   for key in blocks:
    rows=[v for u,v in results.items() if u.startswith(key)]
    if any(int(x['n_timeouts'])>0 for x in rows) and not Path('replay',key+'.csv').exists():
     block(pool,key,'replay')
   if len(results)==340:break
   time.sleep(5)
