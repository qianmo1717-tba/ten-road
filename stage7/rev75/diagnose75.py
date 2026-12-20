from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'rev71'))
from extract71 import extract,ProcessPoolExecutor
if __name__=='__main__':
    root=Path(sys.argv[1])
    dest=root/'diag'
    dest.mkdir(exist_ok=True)
    jobs=[(root,dest,d.name) for d in sorted((root/'audit').glob('scan*_754*')) if (d/'summary.json').exists() and not (dest/(d.name+'.json')).exists()]
    with ProcessPoolExecutor(3) as pool:
        for name in pool.map(extract,jobs): print(name,flush=True)
