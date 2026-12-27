"""Locate data by content in restored 7.6 manifests, a surviving workspace or downloaded ZIPs.
Examples (after verify_handoff.py --restore):
 python recover_raw.py --match ORG-3000-1761001- --suffix states.bin --zip-dir ./downloads
 python recover_raw.py --match ORG-3000-1761001- --suffix states.bin --zip-dir ./downloads --out ./recovered
 python recover_raw.py --source ./existing --match v21/requests/ --out ./recovered
No deletions. Only writes requested files below --out. Uses Python 3.12+.
"""
import argparse, csv, hashlib, os, re, shutil, tempfile, zipfile
from pathlib import Path
from collections import defaultdict

def check(x,msg):
    if not x:raise ValueError(msg)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(root,n):
    p=root/n
    check(n and not Path(n).is_absolute() and '..' not in Path(n).parts and ':' not in n and p.resolve().is_relative_to(root) and not p.is_symlink(),n)
    return p
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,help='optional surviving experiment directory')
    ap.add_argument('--zip-dir',type=Path,help='directory of downloaded release assets')
    ap.add_argument('--out',type=Path,help='copy selected verified files, never overwrite')
    ap.add_argument('--match',default='')
    ap.add_argument('--suffix',default='')
    args=ap.parse_args()
    base=Path(__file__).resolve().parent
    manifests=[*sorted((base/'work').glob('manifest_*.csv')),base/'v21/results/files.csv',base/'v22/tables/inventory.csv']
    check(len(manifests)==8 and all(p.is_file() for p in manifests),'Run verify_handoff.py --restore first.')
    byhash=defaultdict(list)
    sizes={}
    selected={}
    for table in manifests:
        with table.open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                h=row['sha256']
                n=table.relative_to(base).parts[0]+'/'+row['path']
                check(re.fullmatch('[0-9a-f]{64}',h) is not None,n)
                size=int(row['bytes'])
                check(sizes.setdefault(h,size)==size,h)
                byhash[h].append(n)
                if args.match in n and n.endswith(args.suffix):selected[n]=h
    check(selected,'No matching run files')
    wanted=set(selected.values())
    src=args.source.resolve() if args.source else None
    available={}
    if src:
        for h in wanted:
            for n in byhash[h]:
                p=safe(src,n)
                if p.is_file() and p.stat().st_size==sizes[h] and digest(p)==h:
                    available[h]=(p,None)
                    break
        for p in (src/'work/requests').glob('*.csv'):
            if p.is_file() and p.resolve().is_relative_to(src) and not p.is_symlink():
                h=digest(p)
                if h in wanted:available.setdefault(h,(p,None))
    if args.zip_dir:
        for z in sorted(args.zip_dir.glob('*.zip')):
            if z.is_symlink() or not zipfile.is_zipfile(z):continue
            with zipfile.ZipFile(z) as archive:
                for member in archive.infolist():
                    h=Path(member.filename).stem
                    if h not in wanted or h in available or member.file_size!=sizes[h]:continue
                    with archive.open(member) as f:check(hashlib.file_digest(f,'sha256').hexdigest()==h,h)
                    available[h]=(z,member)
    usable=[n for n,h in selected.items() if h in available]
    print('Matched paths:',len(selected),'distinct:',len(wanted),'verified paths:',len(usable),'logical bytes:',sum(sizes[selected[n]] for n in usable))
    if args.out:
        root=args.out.resolve()
        check(root!=base and root!=src,'Use a separate output directory')
        for n in usable:
            target=safe(root,n)
            h=selected[n]
            if target.exists():
                check(digest(target)==h,'Existing different file: '+n)
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            p,member=available[h]
            with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
                temp=Path(tmp.name)
                try:
                    if member is not None:
                        with zipfile.ZipFile(p) as arc,arc.open(member) as f:shutil.copyfileobj(f,tmp)
                    else:
                        with p.open('rb') as f:shutil.copyfileobj(f,tmp)
                    tmp.close()
                    check(digest(temp)==h,n)
                    if os.name=='nt':temp.rename(target)
                    else:os.link(temp,target)
                finally:
                    tmp.close()
                    temp.unlink(missing_ok=True)
    if len(usable)!=len(selected):
        print('Unavailable:',len(selected)-len(usable),'paths. Obtain additional verified sources.')
        raise SystemExit(2)
if __name__=='__main__':main()
