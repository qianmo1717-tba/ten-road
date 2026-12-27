from paired21 import *
import pairs as pc,chain,effect,more,extend21
def analysis():
 data=loadnew()
 assert len(data)==280
 assert set(data)=={u for u,r in orig.items() if r['batch']!='L3'}
 for u,row in data.items():
  for k in ['input_hash','n_ap','n_exit','n_main','reserved']:assert row[k]==orig[u][k],(u,k)
 pc.out=out;pc.calc(data,'v21_')
 for b in ('CTRL','ORG'):
  check=out/f'v21_results_{b}_metrics.csv'
  if check.exists():continue
  z=subprocess.run([sys.executable,'-B','plan76b/check_plan.py','results/v21_results.csv',b],capture_output=True,text=True)
  log=z.stdout+z.stderr;print(log);(out/(b+'_check.log')).write_text(log,encoding='utf8')
  assert 'Missing 0' in log and 'Input mismatches 0' in log
 pairs(True);fairness(data)
 if not (out/'new_conversion.csv').exists():chain.summarize_chain(True)
 for x in read(out/'new_conversion.csv'):assert x['effective']==data[x['run_id']]['S3_effective']
 effect.describe(True)
def follow():
 extend21.followall();more.extstats('link2_rates.csv','new_')
if __name__=='__main__':
 while len(loadnew())<280:time.sleep(6)
 analysis()
 while not (out/'link2_prefix.csv').exists():time.sleep(6)
 time.sleep(1);more.extstats('link2_rates.csv','new_')

