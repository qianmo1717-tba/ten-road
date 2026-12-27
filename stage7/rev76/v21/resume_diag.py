from diagnose21 import *
def resume():
 targets=sorted(set(to)|extra|{u for u,r in plan.items() if r['batch']=='ORG' and r['S3']=='1'})
 missing=[]
 for u in targets:
  d=Path('diag')/u
  if (d/'prefix.json').exists() and json.loads((d/'prefix.json').read_text())['match']:continue
  if d.exists():
   s=Path('diag_attempts');s.mkdir(exist_ok=True)
   d.rename(s/(u+'_'+str(len(list(s.iterdir())))))
  missing.append(u)
 if missing:
  with cf.ProcessPoolExecutor(2) as pool:list(pool.map(diag,missing))
 rows=[json.loads((Path('diag')/u/'prefix.json').read_text()) for u in targets]
 assert all(x['match'] for x in rows)
 save(out/'prefix.csv',rows)
if __name__=='__main__':resume()
