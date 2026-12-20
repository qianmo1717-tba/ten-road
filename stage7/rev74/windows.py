"""Local 3 s buffers. Publish event indexes and hashes, keep all frames on site."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from network74 import *
from network import read_types
from measure62 import ORIGIN
from collections import defaultdict
import gzip,hashlib,csv,zipfile

def channel(work,q,s,a):
    tag=f'scan{q}_{s}'+('' if a=='native' else '_'+a)
    if a in ('native','POST71') and s in OLD:
        rev='rev72' if a=='native' else 'rev71'
        folder=work/('s72native' if a=='native' else 's71net')/tag
        with zipfile.ZipFile(HERE74.parent/rev/'results'/(tag+'.zip')) as z:
            data={k:z.read(k) for k in z.namelist() if k in ('events.csv','requests.csv','summary.json','vehicles.csv')}
    else:
        root=next(p for p in (work/'s74net',work/'s74retry') if (p/'audit'/tag/'summary.json').exists())
        folder=root/tag
        data={f.name:f.read_bytes() for f in (root/'audit'/tag).glob('*') if f.is_file()}
    def read(k):return list(csv.DictReader(data.get(k+'.csv',b'').decode().splitlines()))
    return folder,json.loads(data['summary.json']),read('vehicles'),read('events'),read('requests')

def trace(t):
    work,q,s,a=t
    folder,st,vehicles,ev,req=channel(*t)
    d=next(folder.glob('v53_step/*'))
    types=read_types(d)
    dest=work/'buffers74'/(folder.name+'.gz')
    need=set()
    for e in ev:need.update(range(int(e['start'])-15,int(e['end'])+16))
    assert min(need)>=0 and max(need)<7500
    commands=defaultdict(list)
    for row in req:commands[int(row['n'])].append(row)
    h=hashlib.sha256(); digest=hashlib.sha256()
    starts=defaultdict(list)
    for e in ev:starts[int(e['start'])].append(e)
    with gzip.open(d/'track.xml.gz','rb') as f,gzip.open(dest,'wb',compresslevel=2) as out:
        for line in f:
            if b'<timestep ' in line:
                tick=round(float(line.split(b'"')[1])*5)
                frame={}
            elif b'<vehicle ' in line:
                h.update(line)
                if tick not in need: continue
                p=line.split(b'"')
                i=p[1].decode()
                if i.startswith('B') or i not in types: continue
                _,l,w,_=types[i]
                lane=p[11].decode()
                frame[i]=[ORIGIN.get(lane[0],1060.)+float(p[9])-l/2,float(p[5]),float(p[7]),l,w,lane]
            elif b'</timestep>' in line and tick in need:
                for e in starts[tick]:
                    x,y,v,l,w,_=frame[e['rear']]
                    if e['code']=='dynamic':
                        xx,yy,vv,ll,ww,_=frame[e['front']]
                        assert abs(xx-x-(l+ll)/2-float(e['gap']))<.0001 and abs(y-yy)<=(w+ww)/2
                        assert abs(float(e['limit'])-(2+.36*v+1.2*max(0.,v-vv)))<.0001
                    if e['code']=='static':assert v==0
                buf=(json.dumps([tick,frame,commands[tick]],separators=(',',':'))+'\n').encode()
                digest.update(buf);out.write(buf)
                need.remove(tick)
    assert not need and h.hexdigest()==st['fcd']
    return folder.name,digest.hexdigest()

if __name__=='__main__':
    work=Path(sys.argv[1])
    (work/'buffers74').mkdir(exist_ok=True)
    jobs=[(work,q,s,a) for q in QA for s in OLD for a in ('native','SPEED','LANE','POST71')]
    with ProcessPoolExecutor(3) as pool:
        results=dict(pool.map(trace,jobs))
    (work/'buffers74/index.json').write_text(json.dumps(results,indent=2))
