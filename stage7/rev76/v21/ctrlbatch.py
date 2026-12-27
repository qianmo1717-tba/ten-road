from batch2 import *
from review import details,load
if __name__=='__main__':
 while len(list(Path('raw').glob('L3-*.csv')))<10:time.sleep(4)
 rows=load()
 assert not any(int(x['n_safety']) for x in rows.values())
 with cf.ProcessPoolExecutor(max_workers=2) as pool:
  for key in blocks:
   if not key.startswith('CTRL') or Path('raw',key+'.csv').exists():continue
   block(pool,key,'raw')
   rows={u:x for u,x in load().items() if u.startswith(key)}
   assert len(rows)==4
   if key.endswith('001'):details(rows)
   assert all(not int(x['n_safety']) for x in rows.values())
