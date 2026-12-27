from start import *
import csv,concurrent.futures as cf
def read(p):
 with open(p,encoding='utf-8-sig') as f:return list(csv.DictReader(f))
runs=[r for r in read('plan76b/runs.csv') if r['batch']=='PILOT']
runs.sort(key=lambda r:(r['seed'],r['q_main'],r['q_ramp'],r['strategy']))
def run(r,folder):
 d=go(r['run_id']+'/attempt_01',folder,r['q_main'],r['seed'],r['q_ramp'],r['strategy'][1:],r['step_s'],3000)
 stat=read(d/'stat.csv')[0]
 print(stat,flush=True)
 return float(stat['time'])==3000 and all(float(stat[k])==0 for k in ('events','orphan','collide','teleport','timeout'))
if __name__=='__main__':
 folder=sys.argv[1]
 with cf.ThreadPoolExecutor(max_workers=5) as ex:
  def block(rows,folder):return all(list(ex.map(lambda r:run(r,folder),rows)))
  if not block(runs[:3],folder):sys.exit('HOLD first')
  if not block(runs[3:]+[],folder):sys.exit('HOLD later')
  block(runs[:3],folder+'_replay')
