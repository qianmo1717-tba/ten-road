from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def files(root):
    return sorted(root.rglob('trajectories-*.txt'))
def manifest(root):
    data=files(root)
    assert len(data)==3
    paths=data+[ROOT/'stage4'/s for s in ('model.py','weights.json','rev41/response.py','rev41/fit.json')]
    return dict(rule='US101 10 Hz, feet to metres, front to centre. Each second, lane 7 or 6 after 7 to lane 5 never yet on 7. Speeds >1 m/s. Closest signed ramp minus target in [-8,100] m, one per target. Left 4. No lane offset available, centred, no lateral velocity. Flag other 4 to 5 entries within 60 m. Preserve 4.1 label and speed proxy. Compare pre-update no-SVO/fixed/online and shuffled history. Report all coverage, KYLA NLL floor 1e-9 and Y Brier per track then mean. No fitting.',
                sha256={p.name:hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in paths})
if __name__=='__main__':
    with (HERE/'inputs.json').open('x') as f:json.dump(manifest(Path(sys.argv[1])),f,indent=2)
