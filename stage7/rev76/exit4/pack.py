from pathlib import Path
import zipfile,csv,json,hashlib
out=Path('../../../outputs/rev76')
s=Path('summary/P3')
def put(z,files):
 for p in files:
  p=Path(p)
  if p.is_file() and str(p).replace('\\','/') not in z.namelist():z.write(p,p.as_posix())
def pack(label):return zipfile.ZipFile(out/('P3_'+label+'.zip'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9)
with pack('仿真源码与模型') as z:
 put(z,json.loads(Path('freeze.json').read_text())['checksums'])
 put(z,'freeze.json readme.md verify.cs compile.py prepare.py free.py sweep.py cases.py test.py aux3.py matched.csv.bak blind_model.py posterior.py offline_fix.py work/s6/release/raw/R0009.json.gz previous/data.csv'.split())
 put(z,Path('plan76b').glob('*.csv'))
with pack('验收与失败回放') as z:
 put(z,'gate.csv checkP3.log freeze.json scale.csv regressions.csv T02.csv T05.json T07.csv enumeration.csv local_test.csv offline.csv quarantine.csv posterior.csv blind_posterior.csv matched.csv old_pending.csv old_misses.csv old_queue.csv expected.csv ref3/reference.csv'.split())
 put(z,[p for p in s.glob('*') if p.name not in ['actions.csv','cars_all.csv']])
 put(z,Path('previous').glob('*.csv'))
 put(z,[Path('previous')/n for n in ['before.json','seed_check.json','exid_check.json','data_manifest.json']])
 for v in ['P1','P2']:
  put(z,[Path('summary')/v/n for n in ['data.csv','results.csv','exit_failed.csv','replay.csv']]);put(z,['check'+v+'.log','source/'+v+'.cs'])
 for d in ['extras3','diag']:
  for p in Path(d).glob('*/**/*.csv'):
   if d=='diag' and not p.parent.name.startswith('mix_'):continue
   if p.name in ['stat.csv','blind.csv','l3.csv','events.csv']:z.write(p,'evidence/'+p.as_posix())
 for p in Path('P3').glob('*/*/stat.csv'):
  put(z,[p,p.parent/'events.csv',p.parent/'sweep.csv',p.parent/'timing.json'])
 for n in ['P3.log','tests3.log','aux3.log','blind_model.log','train.log']:put(z,[n])
 for i in range(2):
  p=Path('diag/mix_'+str(i))/'watch.csv'
  rows=[r for r in p.read_text().splitlines() if r.startswith('t,') or any(x in r for x in [',R00023,',',R00031,',',R00032,'])]
  z.writestr('evidence/tracks'+str(i)+'.csv','\n'.join(rows))
with pack('逐车与指令记录') as z:put(z,[s/'actions.csv',s/'cars_all.csv'])
for p in out.glob('P3_*.zip'):
 with zipfile.ZipFile(p) as z:assert z.testzip()==None
 print(p.name,p.stat().st_size)
