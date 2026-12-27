from batch import *
from collections import Counter
def runone(j):
 r=runs[j];d=go(str(j),'probe/'+sys.argv[1],r['q_main'],r['seed'],r['q_ramp'],r['strategy'][1:],.1,int(sys.argv[2]))
def info(j):
 d=Path('probe')/sys.argv[1]/str(j)
 if not (d/'stat.csv').exists():return
 st=read(d/'stat.csv')[0];c=read(d/'cars.csv');q=read(d/'queue.csv')[-1];b=[x for x in c if x['dest']=='X' and 0<=float(x['request'])<float(q['t'])-600];miss=Counter(x['lane'] for x in b if float(x['final_x'])>4200 and x['exited']=='0');m=[x for x in c if x['src']=='R' and float(x['merge'])>=0]
 print(j,'risks',st['events'],st['terminal_s'],'pending',q['main_pending'],q['ramp_pending'],'unknown>=',sum(float(x['final_x'])<=4200 for x in b),'miss',sum(miss.values()),len(b),dict(miss),'r',len(m),round(sum(float(x['merge'])-float(x['request']) for x in m)/max(1,len(m)),1),read(d/'events.csv')[:1],flush=True)
jobs=list(map(int,sys.argv[3:]))
if sys.argv[2]!='info':
 with cf.ThreadPoolExecutor(max_workers=5) as ex:list(ex.map(runone,jobs))
for j in jobs:info(j)
