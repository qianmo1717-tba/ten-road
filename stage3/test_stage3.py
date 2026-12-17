import unittest,itertools,json,math,zipfile,csv,uuid
from pathlib import Path
from dataclasses import replace
import numpy as np
from response import *
from ingest import validate,BANK

ROOT=Path(__file__).parent

class Checks(unittest.TestCase):
    def test_design(self):
        allrows=[]
        for j in range(16):
            rows=[(s.cost,s.benefit,s.adjacent,s.front,s.vehicle,s.lead_a,s.cut) for _,b,s in design() if b==j]
            self.assertEqual(len(rows),8)
            for a,b in itertools.combinations(range(7),2):
                from collections import Counter
                self.assertEqual(sorted(Counter((r[a],r[b]) for r in rows).values()),[2]*4)
            allrows+=rows
        self.assertEqual(len(set(allrows)),128)
    def test_gate(self):
        for k,block,s in design():
            out=evaluate(s)
            self.assertEqual(out['informative'],not k.startswith('F'))
            self.assertAlmostEqual(sum(out['prob'].values()),1)
            for b in ACTIONS:self.assertEqual(out['prob'][b]==0,bool(out['why'][b]))
        self.assertEqual(evaluate(State(front=24,lead_a=-1,back=22))['state'],'failure')
        self.assertEqual(evaluate(State(front=46,adjacent=True))['modes'],'KYLA')
        self.assertEqual(evaluate(State(front=46,adjacent=True,cut=True))['modes'],'KYA')
        self.assertEqual(evaluate(State(front=46,adjacent=True,lateral_ok=False))['prob']['L'],0)
        self.assertEqual(evaluate(State(),Approach(available=2))['modes'],'K')
        self.assertEqual(label(evaluate(State()),'K'),'opportunity_not_taken')
        with self.assertRaises(ValueError):evaluate(State(vehicle='CA'))
    def test_contrasts(self):
        s=State()
        val=evaluate(s,theta=30)['prob']['Y']
        self.assertGreater(evaluate(s,theta=60)['prob']['Y'],val)
        self.assertLess(evaluate(s,theta=30,style=1.5)['prob']['Y'],val)
        self.assertAlmostEqual(evaluate(s,theta=30,scale=20,lam=6)['prob']['Y'],val)
        self.assertAlmostEqual(sum(population(s).values()),1.)
        d=json.loads((ROOT/'3E/identification.json').read_text())
        self.assertEqual(np.linalg.matrix_rank(d['full_X']),2)
        self.assertEqual(np.linalg.matrix_rank(d['bad_X']),1)
        np.testing.assert_allclose(*d['collinear_predictions'])
    def test_pilot(self):
        for j in range(16):
            keys=[k for k,(b,v) in BANK.items() if b in (-1,j)]+['C2']
            rows=[dict(id=k,index=i,display=BANK[k][1]['modes'],choice=BANK[k][1]['modes'][0],reason='自身时间',seconds=10) for i,k in enumerate(keys,1)]
            obj={'version':'3B-1.0','session':str(uuid.uuid4()),'group':j,'miss':0,'log':rows}
            self.assertEqual(sum(r['informative'] for r in validate(obj)),12)
            rows[4]['choice']='L'
            with self.assertRaises(ValueError):validate(obj)
    def test_releases(self):
        def read(path):
            with (ROOT/path).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
        q=read('3A/codebook.csv')
        self.assertEqual(len(q),46)
        self.assertEqual(sum(r['law']!='0' for r in q),27)
        self.assertTrue(all(int(r['n_A'])+int(r['n_B'])==1226 for r in q))
        self.assertEqual(len(read('3A/comparisons.csv')),44)
        self.assertEqual(len(read('3E/replications.csv')),500)
        self.assertEqual(len(read('3B/cards.csv')),134)
        t=json.loads((ROOT/'3C/v53_types.json').read_text())
        self.assertEqual((t['M_TH']['actionStepLength'],t['R_TH']['actionStepLength']),('0.6','0.2'))
        x=read('3C/background.csv')
        self.assertEqual(len(x),60)
        self.assertEqual([sum(int(r[f]) for r in x) for f in ['slow10','static','slide']],[15,8,25])
    def test_local_only(self):
        p=ROOT.parent/'private_stage3'/'stage4_features.csv'
        if not p.exists():self.skipTest('public checkout')
        with p.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
        dev={r['key'] for r in rows if r['fold']=='dev'}
        hold={r['key'] for r in rows if r['fold']=='holdout'}
        self.assertEqual((len(dev),len(hold),len(dev&hold)),(981,245,0))
        self.assertTrue(all(r['driving_theta']=='unknown' for r in rows))
if __name__=='__main__':unittest.main()
