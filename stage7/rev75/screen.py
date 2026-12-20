"""Offline paired audit. This program cannot register or run a confirmation experiment."""
import sys,hashlib,json,zipfile,io,csv
from pathlib import Path
from statistics import mean
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'rev74'))
from windows import channel,HERE74,QA,QB,OLD,NEW,setup,validate_queue
def digest(data):return hashlib.sha256(data).hexdigest()
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
def save(p,rows):
    b=io.StringIO()
    w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    if p.suffix=='.zip':
        with zipfile.ZipFile(p,'x') as z:z.writestr(zipfile.ZipInfo(p.stem+'.csv'),b.getvalue(),compress_type=8,compresslevel=9)
    else:
        with p.open('x',encoding='utf8',newline='') as f:f.write(b.getvalue())

def collect(work):
    setup()
    buf=json.loads((work/'buffers74/index.json').read_text())
    old=[]; grid=[]; events=[]; screen=[]
    for s in OLD+NEW:
        prev=None
        for q in (QA if s in OLD else QB):
            data={}
            common=set(); matched=set(); demands=set()
            for a in (('native','SPEED','LANE','POST71') if s in OLD else ('CV71','NORAMP','POST71')):
                folder,st,v,e,req=channel(work,q,s,a)
                assert not st['issues'] and all(r['status']=='complete' for r in v)
                assert all(not r['balance'] and not r['bad_ids'] for r in st['stock'].values())
                cohort=lambda src:digest(encode(sorted((r['id'],r['type'],float(r['due'])) for r in v if r['source'] in src)))
                common.add(cohort('MB'))
                if a!='NORAMP': matched.add(cohort('MBR'));demands.add(digest(encode(st['inputs'])))
                if a not in ('native','NORAMP'):
                    validate_queue(folder)
                    assert json.loads((folder/'manifest.json').read_text())['status']=='completed'
                    assert all(x['role'] in ('head','release') and x['vehicle_id'].startswith('R') for x in req)
                speed=sum(float(x['speed_request'])>=0 for x in req)
                lane=sum(int(x['lane_request']) for x in req)
                assert a!='SPEED' or not lane
                assert a!='LANE' or not speed
                assert all(x['sumo_accepted']=='True' for x in req)
                def key(x):return tuple(x[k] for k in ('rear','front','code','start','end'))
                if a=='native':original={key(x) for x in e}
                links=Counter()
                for x in e:
                    if s in NEW:continue
                    n=int(x['start'])
                    window=[u for u in req if n-15<=int(u['n'])<n and u['vehicle_id'] in (x['rear'],x['front']) and (int(u['lane_request']) or float(u['speed_request'])>=0)]
                    links[x['code']]+=bool(window)
                    events.append(dict(tag=folder.name,**x,from_tick=n-15,to_tick=int(x['end'])+15,
                        exact=int(key(x) in original),prior_3s=len(window),last=window[-1]['requested_control'] if window else ''))
                m=[r for r in v if r['source']=='M']
                counts=Counter(x['code'] for x in e)
                M=sum(int(r['counted']) for r in m)
                R=sum(int(r['counted']) for r in v if r['source']=='R')
                collisions=st.get('collisions',None)
                if isinstance(collisions,list): collisions=len(collisions)
                row=dict(q=q,seed=s,arm=a,n=len(m),M=M,R=R,flow=6*(M+R),delay=round(mean(float(r['timeLoss']) for r in m),7),
                     wait=round(sum(float(r['departDelay']) for r in m),4),pending=sum(float(r['due'])<720<=float(r['depart']) for r in m),
                     speed=speed,lane=lane,onset=sum(x['lateral_onset']=='True' for x in req),match=sum(x['speed_match']=='True' for x in req),
                     min_risk=sum(x['requested_control']=='minimum_risk' for x in req),timeouts=st.get('timeouts'),collisions=collisions,
                     dynamic=counts['dynamic'],main=sum(x['code']=='dynamic' and x['scope']=='main' for x in e),
                     static=counts['static'],sweep=counts['sweep'],gap2=counts['gap2'],overlap=counts['overlap'],updated=st.get('updates',{}).get('updated',0),
                     mb=cohort('MB'),inputs=digest(encode(st['inputs'])),fcd=st['fcd'],requests=digest(encode(req)))
                if s in OLD:
                    row.update(buffer=buf[folder.name],prior_dynamic=links['dynamic'],prior_static=links['static'],
                        exact_dynamic=sum(key(x) in original and x['code']=='dynamic' for x in e))
                    old.append(row)
                else:
                    diag=json.loads((folder.parent/'diag'/(folder.name+'.json')).read_text())
                    assert diag['fcd']==st['fcd']
                    row.update(share=diag['share'],longest=diag['longest_s'],peak=diag['peak'],brakes=diag['brakes'],linked=diag['linked'])
                    grid.append(row)
                data[a]=row
            assert len(common)==len(matched)==len(demands)==1
            if s in NEW:
                a,b=data['CV71'],data['NORAMP']
                if prev!=None:
                    slope=(a['flow']-prev)/250
                    screen.append(dict(q=q,seed=s,slope=slope,share=a['share'],background=b['share'],
                        entry=a['pending']/a['n'],entry0=b['pending']/b['n'],
                        passed=int(slope<.5 and a['share']>=.1 and b['share']<.1 and b['pending']<=.01*b['n'] and a['pending']<=.05*a['n'])))
                prev=a['flow']
    assert len(old)==24 and len(grid)==36 and len(screen)==9
    save(HERE74/'channels.csv',old);save(HERE74/'windows.zip',events)
    save(D/'grid.csv',grid);save(D/'screen.csv',screen)

if __name__=='__main__': collect(Path(sys.argv[1]))
