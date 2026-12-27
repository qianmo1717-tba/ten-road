from handoff import *
from zipfile import ZipFile,ZIP_DEFLATED
out=Path('../../../outputs/rev76')
def derived():
 arr=read('l4_audit.csv')
 for x in arr:
  for e in ('last_','best_'):
   x[e+'to_gate_m']=round(3280-float(x[e+'x']),4)
   x[e+'to_gate_s_const_v']=round(x[e+'to_gate_m']/float(x[e+'v']),5) if float(x[e+'v'])>0 else ''
   x[e+'to_solid_s_const_v']=round((3400-float(x[e+'x']))/float(x[e+'v']),5) if float(x[e+'v'])>0 else ''
  x['delivered']=int(x['sent'])-int(x['lost'])
 save('diagnosis310.csv',arr)
 B=read('exits_all.csv');changes=[]
 for tag in ('A','B'):
  for x,y in zip([i for i in B if i['tag']=='audit'],[i for i in B if i['tag']==tag]):
   assert all(x[k]==y[k] for k in ('no','id','source_lane','request'))
   changes.append(dict(candidate=tag,no=x['no'],id=x['id'],before=x['status'],after=y['status'],P3_lane=x['final_lane'],after_lane=y['final_lane']))
  print(tag,Counter((r['before'],r['after']) for r in changes if r['candidate']==tag),Counter((r['after'],r['after_lane']) for r in changes if r['candidate']==tag and r['before']=='miss' and r['P3_lane']=='L4'))
 save('changes.csv',changes)
 data=read(S/'data.csv')
 for x in data:
  x['demand']=x.pop('q');x['Q_through']=x.pop('Q')
 save('pilot18.csv',data)
derived()
if len(sys.argv)<2:quit()
plan();audit()
files={}
def add(k,data):
 if k in files:assert files[k]==data,k
 files[k]=data
for p in out.glob('P3_*.zip'):
 with ZipFile(p) as z:
  for n in z.namelist():add('closing/'+n,z.read(n))
for p in ['previous/SUMO.csv','summary/P3/exit_failed.csv','summary/P3/hash.csv','summary/P3/data.csv','summary/P3/results.csv']:
 add('closing/'+p,(old/p).read_bytes())
for p in 'step.cs variant_A.cs variant_B.cs instrument.py variant.py switch.py probe.py diagnose.py compare.py smoke.py handoff.py compile.py start.py check.cs deep.py batch.py summarize.py road.py sweep.py fit.py engine.py prepare.py criteria.md stage2_340.csv expected.csv scale.csv comparison.csv proof.csv diagnosis310.csv exits_all.csv changes.csv pilot18.csv l4_audit.csv switch_test.csv link_vs_p3.csv p3_frozen_check.csv replay_plan.log replay_sum.log compare.log link.log smoke.log trialA.log trialB.log audit.log'.split():
 add('exit4/'+p,(Path(p) if Path(p).exists() else old/p).read_bytes())
for p in ['0_T04SVO_Transformer_11.pt','0_scale.npz']:add('exit4/weights/'+p,Path('weights',p).read_bytes())
for p in Path('plan76b').glob('*'):
 if p.suffix in ['.csv','.json','.py']:add('exit4/'+p.as_posix(),p.read_bytes())
for p in Path('summary/Link').glob('*.csv'):add('exit4/'+p.as_posix(),p.read_bytes())
for root in ['probe/A','probe/B','probe/audit','smoke','Link']:
 for p in Path(root).rglob('*'):
  if p.name in ('stat.csv','extra.csv','timing.json','events.csv','l3.csv'):add('exit4/'+p.as_posix(),p.read_bytes())
add('README.md',Path('index.md').read_bytes())
info=dict(version='7.6-P3.Link1',base='7.6-P3',purpose='PILOT replay and B01 switch test only',status='development',ORG_executed=0,formal_enabled=False,experimental_excluded=['P4A','P4B'],checksums={k[6:]:hashlib.sha256(v).hexdigest() for k,v in files.items() if k.startswith('exit4/') and (k.endswith(('.py','.pt','.npz','.cs')) or k in ['exit4/plan76b/runs.csv','exit4/stage2_340.csv','exit4/scale.csv','exit4/expected.csv'])})
add('exit4/link_freeze.json',json.dumps(info,indent=2).encode())
for n,v in json.loads(files['closing/freeze.json'])['checksums'].items():assert hashlib.sha256(files['closing/'+n]).hexdigest()==v
add('SHA256SUMS.txt',''.join(hashlib.sha256(v).hexdigest()+'  '+k+'\n' for k,v in sorted(files.items())).encode())
dest=out/'第一阶段_收尾证据与第二阶段交接包.zip'
with ZipFile(dest,'w',ZIP_DEFLATED,compresslevel=8) as z:
 for k,v in sorted(files.items()):z.writestr(k,v)
with ZipFile(dest) as z:
 assert z.testzip() is None
 print(len(z.namelist()),dest.stat().st_size)
