from batch import *
def audit(d):
 if not (d/'sweep.csv').exists():subprocess.run(['model/check.exe',str(d)],check=True)
with cf.ThreadPoolExecutor(max_workers=4) as ex:
 jobs=[]
 for z in sys.argv[1:]:
  for r in runs:
   d=Path(z)/r['run_id']/'attempt_01'
   while not (d/'timing.json').exists():time.sleep(.5)
   jobs.append(ex.submit(audit,d))
 for j in jobs:j.result()
