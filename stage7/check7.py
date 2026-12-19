"""Verify release contents and reproducibility. Local analysis only."""
import re,sys,zipfile,hashlib,csv,json,unittest,tempfile,shutil
from pathlib import Path
from audit7 import HERE,verify,cfg,setup,make,load,contrast
from confirm7 import decide
from followup7 import run
from summary7 import run as summarize

OUT=HERE/'results'
BLOCK=re.compile(rb'(?i)(?:(?<![A-Z])[A-Z]:[\\/]|/Users/|/home/|/mnt/|gh[pousr]_[a-zA-Z0-9]{20}|github_pat_|-----BEGIN PRIVATE KEY|@gmail\.com)')
def scan(folder):
    for p in folder.rglob('*'):
        if not p.is_file() or '__pycache__' in p.parts: continue
        if p.suffix=='.zip':
            with zipfile.ZipFile(p) as z:
                assert not z.testzip()
                for k in z.namelist():
                    assert '/' not in k and k not in ['track.xml.gz','paths.jsonl']
                    assert not BLOCK.search(z.read(k)),(p.name,k)
        else:
            assert p.suffix in ('.md','.py','.csv','.txt','.json','.svg')
            for line in p.read_bytes().splitlines():
                if p.name=='check7.py' and line.startswith(b'BLOCK='): continue
                assert not BLOCK.search(line),p.name

def rows(k):
    with (OUT/k).open(encoding='utf8') as f:return list(csv.DictReader(f))

def mock():
    # Artificial triples only. Not simulator seeds or project evidence.
    ids=list(range(-30,0))
    p=dict(registered=ids,consumed=[1],history_reviewed=True,frozen_before_run=True,
        near_saturation_review=True,demand_group='unit',implementations={'FULL_AP':'a','P3_AP':'b'})
    r=dict(policy_id='FULL_AP',paired_policy_id='P3_AP',paired_status='complete',
        demand_group='unit',formal=True,fresh=True,authority_verified=True,near_saturation=True,
        safety='passed',D_flow=6,D_M=0,D_delay=0,same_bookings=True,stock_checked=True,
        same_delay_cohort=True,trajectory_checked=True,step_safety_checked=True,
        permissions_checked=True,evidence_hash='mock',implementations=p['implementations'])
    return p,[dict(r,seed=i) for i in ids]

class Acceptance(unittest.TestCase):
    def test_bounds(self):
        p,x=mock()
        self.assertEqual(decide(p,x)['bounds'],[6,0,0])
        self.assertEqual(decide(p,x)['status'],'pass')
        for k,v in [('D_flow',0),('D_M',-1),('D_delay',.01)]:
            self.assertEqual(decide(p,[dict(r,**{k:v}) for r in x])['status'],'fail')
    def test_refuse_invalid(self):
        p,x=mock()
        for k,v in [('safety','failed'),('seed',-1),('D_delay',None),('fresh',False),
                ('policy_id','NO_PRE62'),('demand_group','other'),('step_safety_checked',False),
                ('same_delay_cohort',False),('authority_verified',False),('paired_status','missing')]:
            self.assertEqual(decide(p,[dict(x[0],**{k:v}),*x[1:]])['status'],'blocked')
        self.assertEqual(decide(p,x[:-1])['status'],'blocked')
        self.assertEqual(decide(dict(p,consumed=[-30]),x)['status'],'blocked')
    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            dst=Path(d)
            for p in [*OUT.glob('*.zip'),OUT/'slow.csv']: shutil.copy(p,dst)
            make(dst)
            run(dst)
            summarize(dst)
            for f in [*dst.glob('*.csv'),dst/'gate.json']:
                self.assertEqual(f.read_bytes(),(OUT/f.name).read_bytes(),f.name)
    def test_network(self):
        self.assertEqual(len(rows('stock.csv')),150)
        self.assertTrue(all(x['balance']=='0' and x['bad_ids']=='[]' for x in rows('stock.csv')))
        self.assertEqual(sum(x['reason']=='incomplete' for x in rows('pairs.csv')),3)
        self.assertEqual(len(rows('clear_pairs.csv')),3)
        self.assertTrue(all(not x['reason'] for x in rows('clear_pairs.csv')))
        x,_=load(OUT,'stress5400_61101','NO_PRE62')
        for key,val in [('cohort','different'),('issues',['missing']),('modes',[])]:
            self.assertIsNone(contrast('stress5400_61101','test',x,dict(x,**{key:val}))['D_delay'])
    def test_behavior(self):
        self.assertEqual(len(rows('curves.csv')),468)
        for x in rows('curves.csv'):
            self.assertAlmostEqual(sum(float(x[k]) for k in 'KYLA'),1)
            self.assertTrue(all(not float(x[k]) for k in 'KYLA' if k not in x['mask']))
        for x in rows('predict.csv'):
            b=[i for i in rows('calibration.csv') if all(i[k]==x[k] for k in ('arm','split','horizon'))]
            self.assertEqual(sum(int(i['n']) for i in b),int(x['windows']))
            self.assertAlmostEqual(sum(float(i['weight']) for i in b),1)
    def test_competition(self):
        x=rows('roomy.csv')
        self.assertEqual(len(x),256)
        self.assertTrue(all(int(r['overlap'])==0 for r in x))
        for cut,count in [('0',88),('1',12)]:
            self.assertEqual(sum(int(r['merged']) for r in x if r['stratum'][-1]==cut),count)
    def test_scope(self):
        scan(HERE)
        for f in HERE.glob('SHA256.txt'):
            for line in f.read_text().splitlines():
                digest,k=line.split()
                self.assertEqual(cfg.sha((HERE/k).read_bytes()),digest,k)

if __name__=='__main__':
    verify()
    setup()
    if sys.argv[1:]==['--scan']: scan(OUT)
    else: unittest.main()
