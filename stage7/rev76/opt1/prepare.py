from road import *
# Generate only the archived development inputs, with no network access.
folder=Path('requests');folder.mkdir(exist_ok=True)
for c in runs:
 seed=int(c['seed']);q=int(c['q_main']);r=int(c['q_ramp']);ident=f'{q}_{seed}_{r}'
 a=flow(seed,q,'M',c);b=flow(seed,r,'R',c);req=sorted(a+b,key=lambda x:x[9]);file=folder/(ident+'.csv')
 if not file.exists():write(file,header('reservations')+['initial_lane','private_theta','event_seed'],req)
 expected=next(x['input_hash'] for x in read(Path('expected.csv')) if x['run_id']==c['run_id'])
 assert sha(file)==expected,(file,expected)
print('12 distinct reservation inputs verified for 18 runs')
