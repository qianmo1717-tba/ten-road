"""V5.3. Paired scenario generation. Frozen V5.2 space is the comparator."""
from run import *
from candidate import modify
import random, copy

DEV = ['stress5400_N_'+str(i) for i in [51109,51101,51102,51103]] + ['normal3000_N_51101','high4000_N_51101']
NEW = [f'{label}_N_{n}' for n in range(53101,53121) for label in CONFIG['cases']]
PARAMS = {
 'reference':{},
 'help':{'M_':{'lcCooperativeHelpTime':'2'}},
 'step':{'R_TH':{'actionStepLength':'0.2'}},
 'mid':{'R_TH':{'actionStepLength':'0.4'}},
 'original_right':{'M_':{'lcKeepRight':'0.6'},'R_TH':{'actionStepLength':'0.2'}},
 'both':{'M_':{'lcCooperativeHelpTime':'2'},'R_TH':{'actionStepLength':'0.2'}},
 'guard':{'R_':{'lcMaxSpeedLatStanding':'0','lcMaxSpeedLatFactor':'0.25'},
          'R_TH':{'actionStepLength':'0.2'}},
 'probe':{},
}
def sequence(key):
    label,s=key.split('_N_')
    rows=[]
    for origin,q in zip('MR',CONFIG['cases'][label]):
        rand=random.Random(int(s)+(origin=='R')*100000)
        for i in range(round(q/5)):
            due=round(int((i+rand.random())*3600/q/0.2)*0.2,1)
            truck=rand.random() < (.5 if origin=='M' else .15)
            typ=('T' if truck else 'C')+('A' if rand.random()<.2 else 'H')
            lane=int(rand.random()*(1 if origin=='R' else (3 if truck else 5)))
            rows.append((due,f'{origin}{i:04}',origin,typ,lane))
    return [dict(zip(['due','id','source','type','lane'],map(str,r))) for r in sorted(rows)]

def setup(arm,key):
    label,seed=key.split('_N_')
    d=WORK/('v53_'+arm)/key
    d.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(BASE/'baseline.zip') as z:
        template=key if key in CASES else label+'_N_51101'
        for name in INPUTS:
            (d/name).write_bytes(z.read('04_运行配置与摘要/'+template+'/'+name))
    req=sequence(key)
    if key in CASES:
        assert req==read(d/'demand.csv')
    else:
        write(d/'demand.csv',req)
        cfg=d/'run.sumocfg'
        cfg.write_bytes(cfg.read_bytes().replace(b'seed value="51101"',f'seed value="{seed}"'.encode()))
        flow=ET.parse(d/'flow.rou.xml')
        root=flow.getroot()
        for v in flow.findall('vehicle'):root.remove(v)
        for v in req:
            node=ET.SubElement(root,'vehicle',id=v['id'],type=v['type'],route=v['source'],depart=v['due'],
                               departLane='free' if v['source']=='M' else '0',departSpeed='max')
            node.tail='\n'
        flow.write(d/'flow.rou.xml',encoding='utf8')
    assert ET.parse(d/'run.sumocfg').find('.//seed').get('value')==seed
    modify(d,'space')
    file=d/'flow.rou.xml'
    tree=ET.parse(file)
    if arm=='probe':
        assert key=='stress5400_N_51109'
        node=copy.deepcopy(tree.find("vType[@id='R_TH']"))
        node.set('id','probe_TH')
        node.set('actionStepLength','0.2')
        tree.getroot().insert(0,node)
        target=tree.find("vehicle[@id='R0035']")
        assert target.get('type')=='R_TH'
        target.set('type','probe_TH')
    for typ in tree.findall('vType'):
        for prefix,changes in PARAMS[arm].items():
            if typ.get('id').startswith(prefix):typ.attrib.update(changes)
    tree.write(file,encoding='utf8')
    return d

def simulate53(task):
    arm,key=task
    d=setup(arm,key)
    with (d/'run.log').open('w') as f:
        subprocess.run(['sumo','-c','run.sumocfg'],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True)
    return arm,key

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('batch',choices=['pilot','old','new','single'])
    ap.add_argument('arms',nargs='+',choices=list(PARAMS))
    ap.add_argument('--jobs',type=int,default=4)
    args=ap.parse_args()
    keys={'pilot':DEV,'old':CASES,'new':NEW,'single':[DEV[0]]}[args.batch]
    assert len(set(args.arms))==len(args.arms)
    for arm in args.arms:(WORK/('v53_'+arm)).mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        for i,r in enumerate(pool.map(simulate53,[(a,k) for k in keys for a in args.arms]),1):
            print(i,*r,flush=True)
