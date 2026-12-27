"""Run with Python 3.12+ from a clean checkout. Only --restore creates missing files."""
import csv,hashlib,io,json,tarfile,lzma,sys
from collections import Counter
from pathlib import Path
root=Path(__file__).resolve().parent
def need(value,msg):
    if not value:raise ValueError(msg)
def read(n):return list(csv.DictReader((root/n).open(encoding='utf-8-sig',newline='')))
def sha(b):return hashlib.sha256(b).hexdigest()
def check(n,b,m):need(len(b)==m['bytes'] and sha(b)==m['sha256'],n)
def path(n):
    p=root/n
    need(p.resolve().is_relative_to(root) and not p.is_symlink(),n)
    return p
def verify(restore):
    index=json.loads((root/'archive/manifest.json').read_bytes())
    files=index['files']
    seen=set()
    for n,m in files.items():
        if m.get('direct'):
            check(n,path(n).read_bytes(),m)
            seen.add(n)
    def accept(n,b):
        check(n,b,files[n])
        p=path(n)
        if p.exists():check(n,p.read_bytes(),files[n])
        elif restore:
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(b)
        seen.add(n)
    for group in ['stage1','stage2','figures']:
        data=bytearray()
        for n,m in sorted(index['parts'].items()):
            if not n.startswith(group+'.'):continue
            b=path('archive/'+n).read_bytes()
            check(n,b,m)
            data.extend(b)
        with tarfile.open(fileobj=io.BytesIO(lzma.decompress(data)),mode='r:') as t:
            for item in t:
                need(item.isfile() and item.name not in seen,item.name)
                accept(item.name,t.extractfile(item).read())
    for n,m in files.items():
        if 'copy' not in m:continue
        src=m['copy']
        need(src in seen and files[src]['sha256']==m['sha256'],n)
        if restore or path(n).exists():accept(n,path(src).read_bytes() if restore else path(n).read_bytes())
        else:seen.add(n)
    need(seen==set(files),'incomplete archive')
    print('Verified public evidence files:',len(seen))
def stats():
    plan=read('work/plan76b/runs.csv')
    a,b,c=map(read,('work/tables/results.csv','v21/results/v21_results.csv','v22/tables/runs.csv'))
    need(len(read('exit4/pilot18.csv'))==18,'PILOT')
    def ids(rs):return {r['run_id'] for r in rs}
    need(len(plan)==len(ids(plan))==724,'plan')
    need(ids(a)==ids(read('work/stage2_340.csv'))==ids([r for r in plan if r['batch'] in ('ORG','L3','CTRL')]),'Link1')
    need(ids(b)==ids([r for r in a if r['batch']!='L3']),'Link2')
    for k,base in [('ORG',1761000),('L3',1762000),('CTRL',1763000)]:
        need({int(r['seed']) for r in a if r['batch']==k}==set(range(base+1,base+11)),k)
    for rows,count,flag,timeout,open_n,key in [(a,340,65,4,1736,'run_id'),(b,280,52,0,1014,'run_id'),(c,180,63,0,1215,'study_id')]:
        need(len(rows)==len({r[key] for r in rows})==count,key)
        need(all(r['status']=='COMPLETE' and r['n_safety']==r['n_unverified']=='0' for r in rows),key)
        need(sum(r['flag']!='clear' for r in rows)==flag and sum(int(r['n_timeouts']) for r in rows)==timeout and sum(int(r['n_unresolved']) for r in rows)==open_n,key)
    need(Counter(r['arm22'] for r in c)=={'keep':60,'near':60,'far':60},'branches')
    pairs=read('v22/tables/causal_display.csv')
    prefix=read('v22/tables/prefix.csv')
    key=lambda rows:{(x['group'],x['window']) for x in rows}
    need(len(pairs)==len(prefix)==len(key(prefix))==120 and key(prefix)==key(pairs) and all(r['hash_drop']==r['hash_keep'] for r in prefix),'prefix')
    need([sum(abs(float(r[k])) for r in pairs) for k in ('physical','affected_R','affected_others','use10','use30')]==[54,0,23,0,0],'effects')
    runs={r['run_id']:r for r in plan if r['batch'] in ['INFO','LAYER']}
    grid=read('v22/tables/stage3_grid.csv')
    need(len(grid)==30 and {(int(x['seed']),x['world']) for x in grid}=={(s,w) for s in range(764001,764011) for w in ('HOMO','BIMODAL','UNIF')},'grid')
    used=[]
    for x in grid:
        need(x['A']==x['C2'] and x['D']==x['C3'] and x['status']=='PLANNED_ONLY','reuse')
        for k in ['C0','C1','C2','C3','C4','B','C']:
            used.append(x[k])
            r=runs[x[k]]
            need((r['M4_info'],r['M5_info'])=={'B':('C2','C3'),'C':('C3','C2')}.get(k,(k,k)),k)
            need(r['seed']==x['seed'] and r['world']==x['world'] and r['q_main']=='4000' and r['strategy']=='S111' and r['planner']=='TREE',k)
    need(len(set(used))==210 and set(used)==set(runs),'INFO/LAYER')
    print('PILOT 18 | DEV 340 + 280 + 180 | pairs 120 | INFO 150 + LAYER 60 planned only')
if __name__=='__main__':
    stats()
    if '--tables-only' not in sys.argv:verify('--restore' in sys.argv)

