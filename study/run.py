"""Generate arms from the archived V5 inputs. Python 3.12+, SUMO 1.24."""
import argparse, csv, hashlib, json, subprocess, zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT/'work'
BASE = ROOT/'V5'
CONFIG = json.loads((BASE/'baseline/protocol.json').read_text(encoding='utf8'))
CASES = [f'{label}_N_{seed}' for seed in CONFIG['seeds'] for label in CONFIG['cases']]
INPUTS = ['run.sumocfg','road.net.xml','det.add.xml','flow.rou.xml','demand.csv']
ARMS = ['base','no_ramp','limit']

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def prepare(arm,key):
    d=WORK/arm/key
    d.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(BASE/'baseline.zip') as z:
        for name in INPUTS:
            (d/name).write_bytes(z.read('04_运行配置与摘要/'+key+'/'+name))
    if arm=='no_ramp':
        file=d/'flow.rou.xml'
        tree=ET.parse(file)
        for v in tree.findall("vehicle[@route='R']"):
            tree.getroot().remove(v)
        tree.write(file,encoding='utf8')
        write(d/'demand.csv',[v for v in read(d/'demand.csv') if v['source']=='M'])
    elif arm=='limit':
        file=d/'road.net.xml'
        tree=ET.parse(file)
        lanes=tree.findall("edge[@id='K']/lane")
        assert len(lanes)==5
        for lane in lanes:
            lane.set('speed','3.00')
        tree.write(file,encoding='utf8')
    elif arm!='base':
        from candidate import modify
        modify(d,arm)
    return d

def simulate(task):
    arm,key=task
    d=prepare(arm,key)
    with (d/'run.log').open('w') as log:
        subprocess.run(['sumo','-c','run.sumocfg'],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True)
    return arm,key

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('arms',nargs='+',choices=ARMS+(['joint','space','early','bound'] if (ROOT/'study/candidate.py').exists() else []))
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--cases',nargs='+',choices=CASES,default=CASES)
    args=ap.parse_args()
    if len(set(args.arms))!=len(args.arms) or len(set(args.cases))!=len(args.cases):
        ap.error("Duplicate simulation paths")
    for arm in args.arms:
        (WORK/arm).mkdir(parents=True,exist_ok=True)
    tasks=[(a,k) for k in args.cases for a in args.arms]
    with ThreadPoolExecutor(args.jobs) as pool:
        for n,result in enumerate(pool.map(simulate,tasks),1):
            print(n,len(tasks),*result,flush=True)
