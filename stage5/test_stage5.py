import hashlib
import json
import unittest
import numpy as np
from geometry import (Car, W, gate, advance, scan, adjacency, exit_path, recheck, on, handoff)
from policy import actions, observe, PairedSession, predict_options, close
from experiment import play, compare, scene
from export import expand
from witnesses import sample, replay
from run import HERE, SETS
from example import two_gaps


class Windows(unittest.TestCase):
    def test_clock_and_one_frame(self):
        self.assertFalse(scan(sample(),150,span=0)['windows'])
        w=scan(sample(),150)['windows'][0]
        self.assertEqual(w['first'],150)
        self.assertEqual(recheck(w,sample(),149),'early')
        self.assertEqual(recheck(w,sample(),159),'expired')
        self.assertEqual(handoff(sample(),150,w,150)['start_window_s'],[30.,31.6])

    def test_wrong_order_and_zero(self):
        f=sample()
        w=scan(f,0)['windows'][0]
        self.assertEqual(adjacency(f),(2,0))
        f[0]=f[0]._replace(x=30.)
        self.assertEqual(recheck(w,f,0),'pair_changed')
        with self.assertRaises(ValueError):
            handoff(f,0,w,0)

    def test_witnesses(self):
        r=replay()
        self.assertEqual(len(r['unique']),5)
        self.assertEqual(r['unique'][1]['labels'],['longitudinal','timing'])
        self.assertEqual(r['checks']['states'],['unchecked','timeout','infeasible'])
        self.assertEqual(r['checks']['competitor']['at_entry'],'pair_changed')
        self.assertEqual(r['checks']['first_fully_clear_tick'],111)
        self.assertFalse(r['paths']['rear_accelerates']['scan']['windows'])
        self.assertTrue(r['paths']['rear_keeps']['scan']['windows'])

    def test_ramp_blockage(self):
        for x in (14.,31.):
            f=sample()
            f[8]=Car(8,x,20.,-W)
            self.assertEqual(gate(advance(f,5)),'ramp_conflict')
            self.assertEqual(scan(f,0)['status'],'infeasible')

    def test_stop(self):
        f=sample()
        self.assertAlmostEqual(exit_path(f)[-1][1],24.+400/7,4)
        self.assertEqual(exit_path(f)[-1][-1],0.)
        f[1]=f[1]._replace(x=235.)
        self.assertEqual(gate(advance(f,5)),'stop_distance')

    def test_expand(self):
        r=expand(sample(13.1,.35),100,12)
        self.assertGreater(r['raw'],len(r['unique']))
        self.assertTrue(any('longitudinal' in w['labels'] for w in r['unique']))
        self.assertTrue(all(not c['allow_execution'] for c in r['conditional']))


class Interaction(unittest.TestCase):
    def test_forced_and_failure(self):
        for x,state in [(20.,'forced'),(6.,'failure')]:
            f=sample(9.)
            f[2]=Car(2,x,20.,a=-1.)
            s=observe(f,0,2)
            b=PairedSession().forecast(s,actions(f))
            self.assertEqual(b['candidates'][0]['status'],state)
            row=predict_options(f,0,b,'M2',0.)[0]
            if state=='forced':
                self.assertEqual(row['probabilities'],{'K':1.})
            else:
                self.assertIsNone(row['score'])

    def test_probability_and_no_future(self):
        f=scene(3)
        session=PairedSession()
        s=observe(f,0,3)
        b=session.forecast(s,actions(f))
        for arm in ('M0','M1','M2'):
            for r in predict_options(f,0,b,arm):
                self.assertAlmostEqual(sum(z['p'] for z in r['branches']),1)
                self.assertEqual({z['pre'] for z in r['branches']},{r['action']})
                z=sum(r['probabilities'][u['obs']]*u['value'] for u in r['branches'] if u['obs']!='?')
                if r['action']=='hold':
                    self.assertAlmostEqual(z,r['score'])
        self.assertEqual(b['beliefs'],session.posterior_snapshot(s))
        self.assertFalse(close(session,b,actions(f)[0],'Y',cut=True)['updated'])
        self.assertEqual(close(session,b,actions(f)[0],'Y')['reason'],'duplicate_or_overlap')

    def test_censor(self):
        for k in (3,11252):
            a,b=[play(k,arm,drop=1.) for arm in ('M1','M2')]
            self.assertIsNone(compare(a,b)['first_diff_s'])
            self.assertEqual(b['history'][0]['observed'],'?')

    def test_boundary(self):
        a,b=[play(11252,arm) for arm in ('M1','M2')]
        z=compare(a,b)
        self.assertEqual(z['first_diff_s'],1.)
        self.assertEqual(z['gain_s'],-.2)
        h=b['history'][0]
        p=np.array(h['likelihood'])*h['prior']['posterior']
        np.testing.assert_allclose(p/p.sum(),h['post'])
        self.assertEqual(h['post'],b['history'][1]['prior']['posterior'])
        self.assertEqual(b['path'][:5],a['path'][:5])

    def test_threshold(self):
        self.assertEqual([two_gaps(p)['first'] for p in (.30,.55,9/14,.75)],['BC','BC','tie','AB'])

    def test_reproduce_examples(self):
        examples=json.loads((HERE/'examples.json').read_bytes())
        for case in examples.values():
            for run in case['runs']:
                r=play(run['seed'],run['arm'])
                self.assertEqual(run['path'],r['path'])
                self.assertEqual(run['status'],r['status'])

    def test_frozen(self):
        self.assertFalse(set(SETS['dev']) & set(SETS['independent']))
        for key in ('geometry','policy','experiment','run'):
            sha=hashlib.sha256((HERE/(key+'.py')).read_bytes()).hexdigest()
            self.assertIn(sha,(HERE/'protocol.md').read_text(encoding='utf8'))
