"""Additional diagnostics from local FCD. Frame counts, not independent observations."""
from scan71 import *
import hashlib,csv
from collections import Counter
from config62 import save
from handoff62 import rows

def extract(item):
    root,dest,tag=item
    folder=root/tag
    st=read(root/'audit'/tag/'summary.json')
    ev=rows(root/'audit'/tag/'events.csv')
    # M following R during a sampled dynamic gap violation.
    risk=set()
    for a in ev:
        if a['code']=='dynamic' and a['rear'][0]=='M' and a['front'][0]=='R':
            risk.update((t,a['rear'].encode()) for t in range(int(a['start']),int(a['end'])+1))
    h=hashlib.sha256()
    peak=share=seq=maxseq=brakes=linked=0
    slowzone=Counter()
    seen={}
    linked_cars=set()
    with gzip.open(next(folder.glob('v53_step/*/track.xml.gz')),'rb') as f:
        for line in f:
            if b'<timestep ' in line:
                tick=round(float(line.split(b'"')[1])*5)
                count=0
            elif b'<vehicle ' in line:
                h.update(line)
                if tick>=3600: continue
                p=line.split(b'"')
                i=p[1]
                if i[:1]!=b'M' or p[11][:1] not in (b'U',b'A',b'T'): continue
                v=float(p[7])
                last,u=seen.get(i,(-2,0))
                seen[i]=tick,v
                if tick<600: continue
                if v<5:
                    count+=1
                    slowzone[p[11][:1].decode()]+=1
                if last==tick-1 and u-v>=.6:
                    brakes+=1
                    if (tick,i) in risk:
                        linked+=1
                        linked_cars.add(i)
            elif b'</timestep>' in line and 600<=tick<3600:
                peak=max(count,peak)
                seq=seq+1 if count>=5 else 0
                share+=int(count>=5)
                maxseq=max(seq,maxseq)
    assert h.hexdigest()==st['fcd']
    data=dict(share=share/3000,longest_s=maxseq/5,peak=peak,slowU=slowzone['U'],slowAT=slowzone['A']+slowzone['T'],
              brakes=brakes,linked=linked,brakers=len(linked_cars),fcd=h.hexdigest())
    save(dest/(tag+'.json'),data)
    return tag

if __name__=='__main__':
    work=Path(sys.argv[1])
    dest=work/'s71diag'
    dest.mkdir(exist_ok=True)
    jobs=[(p,dest,d.name) for p in (work/'s71grid',work/'s71supply',work/'s71net')
          for d in sorted((p/'audit').glob('scan*')) if (d/'summary.json').exists() and not (dest/(d.name+'.json')).exists()]
    with ProcessPoolExecutor(3) as pool:
        for name in pool.map(extract,jobs): print(name,flush=True)
