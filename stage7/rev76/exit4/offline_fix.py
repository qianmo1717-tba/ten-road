from pathlib import Path
import csv,numpy as np
base=Path('..')
Path('private').mkdir(exist_ok=True)
audit=[]
for i in range(3):
 d=np.load(base/'private'/('fold%d.npz'%i)); keep=d['mask'][np.arange(len(d['y'])),d['y']]
 for j in np.where(~keep)[0]:
  audit.append([i,j,d['t'][j],d['F'][j],d['R'][j],'KYLA'[d['y'][j]],''.join(c for c,b in zip('KYLA',d['mask'][j]) if b),'quarantine'])
 np.savez('private/fold%d.npz'%i,**{n:d[n][keep] for n in d.files})
with open('quarantine.csv','w',newline='') as w:
 s=csv.writer(w);s.writerow('period row time F R action feasible disposition'.split());s.writerows(audit)
assert len(audit)==14
# Train on periods disjoint from evaluation, embargo 30 frames, exclude conflicting labels from every split.
s=(base/'fit.py').read_text(encoding='utf8').replace("Path('plan/offline_empty.csv')","Path('plan76b/offline_empty.csv')").replace("Path('extract.log')","Path('../extract.log')")
s=s.replace('train.extend(u);va.extend(v)','assert not (set(F[u])|set(R[u])) & forbidden and max(T[u])+30<min(T[v]);train.extend(u);va.extend(v)')
Path('fit.py').write_text(s,encoding='utf8')
exec(compile(s,'fit.py','exec'))
exec(compile((base/'posterior.py').read_text(encoding='utf8'),'posterior.py','exec'))
