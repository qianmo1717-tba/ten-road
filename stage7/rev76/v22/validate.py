from common import *
import zipfile
def original():
 z=Path('../outputs/第二阶段2.1_源码与复核证据.zip')
 with zipfile.ZipFile(z) as archive:
  checks=list(csv.DictReader(archive.read('hashes.csv').decode('utf-8-sig').splitlines()))
  for r in checks:
   assert hashlib.sha256(archive.read(r['path'])).hexdigest()==r['sha256']
   if r['path'].startswith(('v21/results/v21_results.csv','v21/VORG.cs','v21/plan76b/runs.csv','v21/engine.py','v21/audit21.py','v21/weights/')):
    assert r['sha256']==sha(Path('..')/r['path'])
 a=list(orig.values());assert sum(r['flag']!='clear' for r in a)==52 and sum(int(x['n_unresolved']) for x in a)==1014
 assert sum(int(x['n_ap']) for x in a)==sum(int(x['n_merge']) for x in a)==11620
 assert all(not int(x[k]) for k in ['n_timeouts','n_unverified','n_safety'] for x in a)
 plan=read('stage2_340.csv');assert len(plan)==340
 for g in groups:
  u=uid(*g[:2]);assert sha(request(*g[:2]))==orig[u]['input_hash']
  assert [x['run_id'] for x in plan if x['run_id']==u]==[u]
 print('Link2 checked',len(checks),len(a),sha(z),flush=True)
def inventory(final=True):
 cache=out/'inventory.csv';a=[];old={x['path']:x for x in read(cache)} if cache.exists() else {}
 for folder,marker in [('raw','record.json'),('extra','proof.json')]:
  for p in sorted(Path(folder).rglob(marker)):
   for f in sorted(p.parent.iterdir()):
    if not f.is_file():continue
    stat=f.stat();k=f.as_posix();prev=old.get(k)
    if prev and int(prev['mtime'])==stat.st_mtime_ns and int(prev['bytes'])==stat.st_size:h=prev['sha256']
    else:h=sha(f)
    a.append(dict(path=k,bytes=stat.st_size,mtime=stat.st_mtime_ns,sha256=h))
 save(cache,a);print(len(a),sum(x['bytes'] for x in a),flush=True)
 if final:
  index={x['path']:x['sha256'] for x in a}
  for r in read(out/'runs.csv'):
   assert index[(Path(r['audit_path'])/'states.bin').as_posix()]==r['states']
def validate():
 runs=read(out/'runs.csv');aux=read(out/'extended.csv');events=read(out/'causal.csv')
 assert len(runs)==60+len(events) and len({x['study_id'] for x in runs})==len(runs)
 assert len(read(out/'prefix.csv'))==len(events)
 assert all(x['hash_keep']==x['hash_drop'] for x in read(out/'prefix.csv'))
 assert all(int(x['reserved'])==int(x['active'])+int(x['departed'])+int(x['pending']) for x in runs)
 assert all(sha('Probe.cs')==x['policy_hash'] for x in runs)
 assert sum(int(x['n_unresolved']) for x in runs)==len(read(out/'followup.csv'))
 indep=read(out/'exit_rates.csv')
 assert all(int(x['n'])==sum(int(x[k]) for k in ['success','miss','unresolved']) for x in indep)
 assert all(x['states']==next(y['hash3000'] for y in aux if y['study_id']==x['study_id']) for x in runs if x['study_id'] in {y['study_id'] for y in aux})
 safety=[]
 for x in runs:
  d=Path(x['audit_path'])
  safety.append(dict(study_id=x['study_id'],flag=x['flag'],**read(d/'stat.csv')[0],**{'scan_'+k:v for k,v in read(d/'extra.csv')[0].items()}))
 save(out/'safety.csv',safety)
 replay=[]
 for x in runs:
  if x['arm22']=='keep' and x['world22']=='HOMO':
   o=orig[x['run_id']]
   assert all(float(x[k])==float(o[k]) for k in 'L Q W E E_hi S3_effective'.split())
   replay.append(dict(study_id=x['study_id'],link2_id=o['run_id'],match=1,sha256=x['states']))
 assert len(replay)==20
 save(out/'reproduced.csv',replay)
 print('checked all',len(runs),len(events),len(aux),sum(float(x['fail']) for x in aux),flush=True)
if __name__=='__main__':
 original()
 if 'start' in sys.argv:inventory(False)
 else:validate();inventory()

