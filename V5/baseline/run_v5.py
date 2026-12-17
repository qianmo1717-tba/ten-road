"""Build and run the V5 public-data scenario. Run from this directory."""
import sys, json, subprocess, xml.etree.ElementTree as ET, concurrent.futures as cf
from pathlib import Path
from model import build

P = json.loads(Path('protocol.json').read_text(encoding='utf8'))
BASE = Path('V5_runs')


def patch_case(d):
    tree = ET.parse(d / 'flow.rou.xml')
    for row in tree.findall('vType'):
        typ = row.get('id')
        if typ == 'TA':
            row.set('length', '8')
            row.set('width', '2.55')
            row.set('accel', '1.0')
        if typ in ('CH', 'CA'):
            row.set('length', '4.7')
            row.set('accel', '5')
        if typ == 'CH':
            row.set('width', '2.0')
            row.set('carFollowModel', 'IDM')
            row.attrib.pop('sigma', None)
            row.set('actionStepLength', '0.2')
    for veh in tree.findall('vehicle'):
        if veh.get('route') == 'M':
            veh.set('departLane', 'free')
    tree.write(d / 'flow.rou.xml', encoding='utf8')


def one(task):
    label, main, ramp, seed = task
    d = BASE / f'{label}_N_{seed}'
    build(d, seed, (main, ramp, 0), P['default'])
    patch_case(d)
    with open(d / 'run.log', 'w') as log:
        subprocess.run(['sumo', '-c', 'run.sumocfg'], cwd=d,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    return label, seed


if __name__ == '__main__':
    tasks = []
    for label, vals in P['cases'].items():
        main, ramp, _ = vals
        for seed in P['seeds']:
            tasks.append((label, main, ramp, seed))
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for i, res in enumerate(pool.map(one, tasks), 1):
            print(i, '/', len(tasks), res, flush=True)
