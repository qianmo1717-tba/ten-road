from batch import *
from collections import Counter
def check(path):
 for d in sorted(Path(path).glob('*')):
  if not (d/'cars.csv').exists():continue
  crossings={v['id']:float(v['t']) for v in read(d/'warnings.csv') if v['marker']=='4200'}
  samples=[x for x in read(d/'cars.csv') if x['dest']=='X' and 600<=float(x['request'])<2400]
  u=[x for x in samples if crossings.get(x['id'],1e5)>float(x['request'])+600]
  print(d.name, 'unres',len(u),'miss',sum(v['exited']=='0' for v in samples if v not in u),len(samples),'max',round(max(crossings.get(v['id'],1e5)-float(v['request']) for v in samples)),Counter(x['source_lane'] for x in u))
check('probe/'+sys.argv[1])
