from common import *
import mmap,struct
def prefix(d,k):
 with (d/'states.bin').open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
  pos=0
  for _ in range(k):pos+=4+17*struct.unpack_from('<i',m,pos)[0]
  return hashlib.sha256(memoryview(m)[:pos]).hexdigest()
def verify(g,k,e):
 keep=dest(*g,'keep');off=dest(*g,k)
 a,b=[json.loads((d/'record.json').read_text()) for d in [keep,off]]
 for f in ('input_hash','response','n_main','n_ap','n_exit','reserved','policy_hash'):assert a[f]==b[f],f
 assert not (a['n_safety'] or b['n_safety'] or a['n_unverified'] or b['n_unverified'])
 t=int(e['t']);ha=prefix(keep,t*10);hb=prefix(off,t*10)
 assert ha==hb,(g,k)
 removed=read(off/'removed.csv');assert len(removed)==1 and all(removed[0][j]==e[j] for j in ('t','R','F'))
 assert next(x for x in read(off/'gap.csv') if (x['R'],x['t'])==(e['R'],e['t']))==e
 def req(d):
  return [x for x in read(d/'requests_log.csv') if x['scheme']=='S3' and x['t']==e['t'] and x['ramp']==e['R'] and x['id']==e['F']]
 assert len(req(keep))==1 and req(keep)[0]['action']=='speed' and not req(off)
 rec=dict(group=ident(*g),window=k,t=t,R=e['R'],F=e['F'],P=e['P'],hash_keep=ha,hash_drop=hb,identical=int(a['states']==b['states']))
 (off/'prefix.json').write_text(json.dumps(rec))
 return rec
def group(g):
 run(*g,'keep');events=select(*g)
 for k,e in events.items():
  run(*g,k,e);verify(g,k,e)
 print('PASS',ident(*g),list(events),flush=True)
def collect():
 a=[];b=[]
 for g in groups:
  d=dest(*g,'keep');ev=json.loads((d/'targets.json').read_text())
  for k in ['keep']+list(ev):
   f=dest(*g,k);a.append(json.loads((f/'record.json').read_text()))
   if k!='keep':b.append(json.loads((f/'prefix.json').read_text()))
 save(out/'runs.csv',a);save(out/'prefix.csv',b)
 print(len(a),len(b),Counter(r['flag'] for r in a),sum(r['identical'] for r in b),flush=True)
if __name__=='__main__':
 group(groups[0])
 print('First check passed',flush=True)
 with cf.ProcessPoolExecutor(5) as pool:list(pool.map(group,groups[1:]))
 collect()


