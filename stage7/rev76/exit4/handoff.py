from diagnose import *
from statistics import mean
old=Path('../closing')
S=old/'summary/P3'
D=Path('summary/Link')
def audit():
 f=json.loads((old/'freeze.json').read_text(encoding='utf8'))
 frozen=[dict(file=k,sha256=v,match=int(sha(old/k)==v)) for k,v in f['checksums'].items()]
 assert all(x['match'] for x in frozen)
 save('p3_frozen_check.csv',frozen)
 h={(x['run'],x['file']):x['sha256'] for x in read(S/'hash.csv')}
 row=[dict(**x,p3=h[x['run'],x['file']],match=int(x['sha256']==h[x['run'],x['file']])) for x in read(D/'hash.csv')]
 save('link_vs_p3.csv',row)
 print('Match',sum(x['match'] for x in row),len(row),Counter(x['file'] for x in row if not x['match']))
 assert len(row)==216 and all(x['match'] for x in row)
 re=read(D/'replay.csv');assert len(re)==36 and all(x['same']=='1' for x in re)
 checks=read(D/'data.csv');assert len(checks)==18
 for a,b in zip(read(S/'data.csv'),checks):
  assert all(a[k]==b[k] for k in b if k not in ['wall','peak_ms'])
  assert not any(float(b[k]) for k in 'events stationary terminal_s gap body illegal brake jerk solid taper timeout collide teleport orphan sw_stationary sw_brake sw_accel sw_gap sw_overlap sw_order sw_strip sw_taper sw_stress_frames unknown'.split())
  d=Path('Link')/runs[int(b['no'])-1]['run_id']/'attempt_01'
  sw=read(d/'extra.csv')[0];assert sw['overspeed']==sw['ramp_outside_230']=='0'
 eight=[];pool=None
 for i in range(8):
  bits=f'{i:03b}';d=Path('Link')/runs[4 if not i else 5]['run_id']/'attempt_01' if i in (0,7) else Path('smoke')/bits
  meta=json.loads((d/'timing.json').read_text());assert meta['source_sha']==sha('step.cs') and meta['demand']=='4000_760101_480' and meta['arm']==bits
  a=Counter(x['scheme'] for x in read(d/'requests_log.csv'));l=read(d/'l3.csv');on=sum(x['reason']!='off' for x in l)
  assert len(l)==50 and [int(x>0) for x in [a['S1'],on,a['S3']]]==list(map(int,bits))
  c=read(d/'cars.csv');assign=[(x['id'],x['request'],x['type'],x['source_lane'],x['dest']) for x in c]
  if pool is None:pool=assign
  assert pool==assign
  q=read(d/'queue.csv')[-1];assert sum(float(x['enter'])<0 for x in c)==int(q['main_pending'])+int(q['ramp_pending'])
  z={x['id']:float(x['t']) for x in read(d/'extra_nose.csv')}
  ex=[x for x in c if x['dest']=='X' and 600<=float(x['request'])<2400]
  unknown=sum(not 0<=z[x['id']]<=600+float(x['request']) for x in ex)
  st=read(d/'stat.csv')[0];sw=read(d/'extra.csv')[0]
  risks=sum(int(sw[k]) for k in 'overspeed ramp_outside_230 stationary brake accel gap overlap order strip taper stress_frames'.split())
  assert not unknown and not risks and all(float(st[k])==0 for k in 'events timeout collide orphan teleport'.split())
  eight.append(dict(arm='S'+bits,S1_requests=a['S1'],S2_reviews=on,S2_nonmix=sum(x['after']!='0' for x in l),S3_requests=a['S3'],reserved=len(c),unknown=unknown,events=st['events'],errors=risks,states=sha(d/'states.bin'),code=meta['source_sha']))
 save('switch_test.csv',eight);print('arms',[(x['arm'],x['S1_requests'],x['S2_reviews'],x['S3_requests'],x['states'][:6]) for x in eight])
def plan():
 r=read('plan76b/runs.csv');b=[i for i in r if i['batch'] in ('ORG','L3','CTRL')]
 assert len(b)==len(set(x['run_id'] for x in b))==340
 assert sorted([x for x in b if x['batch']=='ORG'],key=lambda x:x['run_id'])==sorted(read('plan76b/organization_240.csv'),key=lambda x:x['run_id'])
 blocks=defaultdict(list)
 for x in b:blocks[x['batch'],x['q_main'],x['seed']].append(x)
 out=[]
 for (phase,q,seed),rows in sorted(blocks.items()):
  key={'ORG':'strategy','L3':'case','CTRL':'planner'}[phase]
  assert len(rows)==len(set(x[key] for x in rows))=={'ORG':8,'L3':6,'CTRL':4}[phase]
  if phase=='ORG':assert all(x['strategy']=='S'+x['S1']+x['S2']+x['S3'] for x in rows)
  for x in sorted(rows,key=lambda x:x[key]):out.append(dict(block=phase+'-'+q+'-'+seed,role='stress' if q=='5400' else 'regular',run_id=x['run_id'],batch=phase,q=q,seed=seed,arm=x['strategy'],case=x['case'],gain=x['l3_gain'],rule=x['l3_rule'],planner=x['planner'],state='NOT_RUN'))
 assert len(blocks)==50;save('stage2_340.csv',out)
 print('blocks',len(blocks))
if __name__=='__main__':plan();audit()

