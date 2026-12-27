from paired21 import *
def check():
 cache=read(out/'files.csv')
 hashes={x['path']:x['sha256'] for x in cache}
 paths={k for k in hashes if k.endswith('states.bin')}
 data=loadnew()
 print(len(data),len(cache),sum(int(x['bytes']) for x in cache))
 snap=[];events=[]
 for u,x in data.items():
  d=Path(x['audit_path']);r=orig[u]
  assert int(x['reserved'])==int(x['departed'])+int(x['active'])+int(x['pending'])
  assert x['input_hash']==r['input_hash']==digest(Path('requests')/(x['q_main']+'_'+x['seed']+'_480.csv'))
  assert x['source_sha']==digest(Path('V'+x['batch']+'.cs'))
  assert x['n_ap']==r['n_ap'] and x['n_main']==r['n_main'] and x['n_exit']==r['n_exit']
  if (d/'states.bin').as_posix() not in hashes:continue
  s=hashes[(d/'states.bin').as_posix()];p=manifest[u]['sha256']
  a=dict(run_id=u,batch=x['batch'],q=x['q_main'],label=x['label'],old_sha=p,new_sha=s,identical=int(p==s),old_flag=r['flag'],new_flag=x['flag'])
  for k in ['L','Q','W','E','E_hi','W_car','W_truck','pending','main_in','n_unresolved','S3_effective','S3_lateral','S1_lateral','S2_change']:a[k]=float(x[k])-float(r[k])
  snap.append(a)
  if x['batch']!='ORG' or x['arm'][-1]!='1':continue
  def act(folder):
   return {(y['t'],y['id']):y['ramp'] for y in read(folder/'requests_log.csv') if y['scheme']=='S3' and y['action']=='speed'}
  m,n=act(W/r['audit_path']),act(d)
  common=set(m)&set(n)
  events.append(dict(run_id=u,q=x['q_main'],identical=a['identical'],old_speed=len(m),new_speed=len(n),common_target=len(common),changed_owner=sum(m[t]!=n[t] for t in common)))
 if len(data)==280 and len(snap)==280:
  save(out/'matched_versions.csv',snap);save(out/'same_target.csv',events)
 for k,a in by(snap,lambda x:(x['batch'],x['q'])):print(k,len(a),sum(x['identical'] for x in a))
 for k,a in by(events,lambda x:(x['q'],x['identical'])):print(k,len(a),sum(x['common_target'] for x in a),sum(x['changed_owner'] for x in a))
if __name__=='__main__':check()

