"""Independent ledger for extended clearance. Never replace the original failures."""
import sys,zipfile,json
from pathlib import Path
from statistics import mean
from clear7 import tasks,pack
from audit7 import csvrows,table,contrast,load,setup,verify,cfg

def run(out,src=None):
    setup()
    records=[]
    bank={}
    for label,seed,arm in tasks():
        key=f'{label}_{seed}'
        tag=key+'_'+arm
        path=out/('long_'+tag+'.zip')
        if src:
            with zipfile.ZipFile(path,'x') as z:
                for k in ['vehicles.csv','summary.json','events.csv','requests.csv']:
                    pack(z,k,(src/'audit'/tag/k).read_bytes())
                for k in ['prefix.json','manifest.json','times.json']:
                    pack(z,k,(src/tag/k).read_bytes())
        orig,_=load(out,key,arm)
        with zipfile.ZipFile(path) as z:
            new=json.loads(z.read('summary.json'))
            prefix=json.loads(z.read('prefix.json'))
            v=csvrows(z.read('vehicles.csv'))
            meta=json.loads(z.read('manifest.json'))
        assert prefix['frames']==5100 and prefix['sha256']==orig['fcd']
        assert meta['cycles']==7500 and new['config_hash']==orig['config_hash']
        assert all(k=='run.sumocfg' or val==orig['inputs'][k] for k,val in new['inputs'].items())
        new['cohort']=cfg.sha(cfg.encode(sorted((r['id'],r['type'],r['due']) for r in v)).encode())
        assert new['cohort']==orig['cohort'] and new['stock']==orig['stock']
        assert all(new[k]['passed']==orig[k]['passed'] for k in 'MR')
        if not new['issues']:
            assert all(r['status']=='complete' for r in v)
            assert mean(float(r['timeLoss']) for r in v if r['source']=='M')==new['M']['delay']
        new['safe']=False
        new['commands']=orig['commands']
        records.append(dict(run=tag,old_missing=len(orig['issues']),missing=len(new['issues']),
            cleared=int(not new['issues']),M=new['M']['passed'],R=new['R']['passed'],
            main_delay=new['M']['delay'],waitM=new['M']['outside_s'],
            collisions=len(new['collisions']),mrm=new['mrm'],timeouts=new['timeouts'],
            prefix_sha256=prefix['sha256']))
        bank.setdefault(key,{})[arm]=new
    table(out/'clearance.csv',records)
    table(out/'clear_pairs.csv',[contrast(key,'followup',b['NO_PRE62'],b['DET0']) for key,b in bank.items()])

if __name__=='__main__':
    verify()
    run(*map(Path,sys.argv[1:]))
