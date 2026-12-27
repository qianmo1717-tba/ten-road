"""Find or restore experimental data from the verified per-volume manifest."""
import argparse,csv,lzma,hashlib,zipfile,shutil,tempfile,os
from collections import defaultdict
from pathlib import Path
INDEX='7f98d1ed416b027302b31f9ef4dbb86b52fdd7509eb577996c7919cd96cf9b59'
def need(x,reason):
    if not x:raise ValueError(reason)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--index',type=Path,default=Path(__file__).parent/'archive/volume_index.csv.xz')
    ap.add_argument('--match',required=True,help='substring in area/relative')
    ap.add_argument('--zip-dir',type=Path,help='locally downloaded ZIP files')
    ap.add_argument('--out',type=Path,help='separate recovery directory')
    args=ap.parse_args()
    need(sha(args.index)==INDEX,'Index digest mismatch')
    groups=defaultdict(list)
    with lzma.open(args.index,'rt',encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            n=r['area']+'/'+r['relative']
            if args.match in n:groups[r['expected_asset']].append((n,r['sha256'],int(r['bytes'])))
    need(groups,'No matching file')
    missing=0
    for name,records in groups.items():
        print(name,len(records),sum(r[2] for r in records),'bytes')
        if not args.zip_dir:continue
        z=args.zip_dir/name
        if not z.is_file():
            print('Missing',name)
            missing+=1
            continue
        with zipfile.ZipFile(z) as arc:
            for n,h,s in records:
                key=('data/' if name.startswith('rev76-B01-') else '')+h+'.bin'
                need(arc.getinfo(key).file_size==s,key)
                with arc.open(key) as f:need(hashlib.file_digest(f,'sha256').hexdigest()==h,n)
                if not args.out:continue
                root=args.out.resolve()
                target=root/n
                need(target.resolve()==target and target.is_relative_to(root) and not target.is_symlink(),n)
                if target.exists():
                    need(sha(target)==h,'Conflicting file: '+n)
                    continue
                target.parent.mkdir(exist_ok=True,parents=True)
                with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
                    p=Path(tmp.name)
                    try:
                        with arc.open(key) as f:shutil.copyfileobj(f,tmp)
                        tmp.close()
                        need(sha(p)==h,n)
                        if os.name=='nt':p.rename(target)
                        else:os.link(p,target)
                    finally:
                        tmp.close()
                        p.unlink(missing_ok=True)
        print('Verified',name)
    if missing:raise SystemExit(2)
if __name__=='__main__':main()
