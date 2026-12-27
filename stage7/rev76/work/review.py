from pairs import *
def details(data):
 transitions=[];l3=[];ctrl=[];conflict=[];timeouts=[];safety=[];flags=[]
 for x in data.values():
  uid=x['run_id'];d=Path(x['audit_path']);r=plan[uid]
  st=read(d/'stat.csv')[0];sw=read(d/'extra.csv')[0]
  safety.append(dict(run_id=uid,flag=x['flag'],**st,**{'replay_'+k:v for k,v in sw.items()}))
  if x['flag']!='clear':flags.append(x)
  if int(x['n_timeouts']):
   for y in read(d/'tree.csv'):
    if float(y['ms'])>200:timeouts.append(dict(run_id=uid,**y))
  if r['S3']=='1':
   requests=read(d/'requests_log.csv')
   cases=defaultdict(list)
   for y in requests:
    if y['status']=='2':cases[y['t'],y['id']].append(y)
   n=sent=busy=0
   for v in cases.values():
    if len(v)<2:continue
    n+=1;cmd=sum(y['action'] in ('speed','lateral') for y in v);assert cmd<=1
    sent+=cmd;busy+=sum(y['action']=='busy' for y in v)
   assert n==int(x['multi_ok'])
   conflict.append(dict(run_id=uid,multiple_accepted=n,any_executed=sent,busy=busy,double_execution=0))
  if x['batch']=='L3':
   log=read(d/'l3.csv');q=read(d/'l1.csv');assert len(q)==3000
   cars=read(d/'cars.csv')
   main=[(float(y['request']),y['type'][1]=='T') for y in cars if y['src']=='M']
   if r['case']=='PASS':
    assert all(y['source_lane']!='3' for y in cars if y['type'][1]=='T')
    typ={y['id']:y['type'] for y in cars}
    assert not any(y['target']=='3' and typ[y['id']][1]=='T' for y in read(d/'commands.csv'))
   for j,y in enumerate(log,1):
    t=j*60;sample=[v for a,v in main if t-300<a<=t]
    assert int(y['t'])==t and y['scenario']==r['case'] and y['rule']==r['l3_rule'] and float(y['threshold'])==float(r['l3_gain'])
    assert int(y['main_arrivals'])==len(sample) and abs(float(y['share'])-(mean(sample) if sample else -1))<1e-7
    if r['case'] in ('MIX','PASS'):assert int(y['after'])==int(r['case']=='PASS')
    if y['reason']=='passenger':assert y['freight']==y['pending']=='0'
    if y['reason']=='expired':assert int(y['clear_s'])==300
    transitions.append(dict(run_id=uid,seed=x['seed'],**y))
   ng=sum(int(y['n']) for y in q)
   l3.append(dict(run_id=uid,seed=x['seed'],case=x['case'],changes=x['S2_change'],never_switched=int(not int(x['S2_change'])),expired=sum(y['reason']=='expired' for y in log),pass_reviews=sum(y['after']=='1' for y in log),protected=sum(y['reason']=='protection' for y in log),L1_pairs=ng,L1_mean_m=sum(int(y['n'])*float(y['mean'] or 0) for y in q)/ng,L1_min_m=min(float(y['min']) for y in q if y['min']),**{k:x[k] for k in cols}))
  if x['batch']=='CTRL':
   log=read(d/'tree.csv');v=read(d/'veto.csv');p=read(d/'plans.csv');a=read(d/'actual.csv')
   assert all(y['planner']==r['planner'] for y in p)
   selected=Counter((y['id'],y['t']) for y in p if y['selected']=='1')
   assert all(selected[y['id'],y['t']]==int(int(y['target'])>=0 and float(y['ms'])<=200) for y in log)
   cmds={(y['id'],y['t']) for y in read(d/'commands.csv') if y['reason']=='merge'}
   assert all(((y['id'],y['t']) in cmds)==bool(int(y['allowed'])) for y in v)
   n=sum(y['allowed']=='0' for y in v)
   ctrl.append(dict(run_id=uid,seed=x['seed'],planner=x['planner'],calls=len(log),no_fit=x['no_fit'],attempts=len(v),veto=n,veto_pct=100*n/len(v),physical_samples=len(a),ms95=x['ms95'],peak=x['msmax'],timeout=x['n_timeouts'],failed=int(x['n_ap'])-int(x['n_merge']),**{k:x[k] for k in cols}))
 for k,v in [('l3_transitions',transitions),('l3_audit',l3),('ctrl_audit',ctrl),('conflicts',conflict),('timeouts',timeouts),('safety',safety),('flagged',flags)]:
  if v:save(out/(k+'.csv'),v)
 print('Details:',len(safety),len(ctrl),len(l3),len(flags),len(timeouts))
if __name__=='__main__':details(load())
