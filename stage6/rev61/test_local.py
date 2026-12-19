import unittest
from guard import stop_room,conflicts,threats,RESERVE
from local import run,baseline
from plant import Car,W
from cases import cases
from experiments import suite


class GuardTests(unittest.TestCase):
    def test_original_inputs(self):
        self.assertEqual([c for g,c in suite() if g=='original'],list(cases()))

    def test_delayed_brake(self):
        c=Car(1,190.,20.,-W)
        self.assertAlmostEqual(stop_room(c,0)-stop_room(c),4.)
        self.assertLess(stop_room(c._replace(x=205.),0),0.)
        self.assertLess(stop_room(c._replace(a=1.)),stop_room(c))
        with self.assertRaises(ValueError):
            stop_room(c._replace(a=8.))

    def test_advisory_and_veto(self):
        e=Car(1,0.,20.,-W)
        f={9:Car(9,12.,20.,W)}
        alert=threats(e,f)
        self.assertTrue(alert)
        self.assertFalse(conflicts(e,f,alert))
        for x,y in [(1.,W),(12.,W-.1)]:
            f[9]=f[9]._replace(x=x,y=y)
            self.assertEqual(conflicts(e,f,threats(e,f)),[9])

    def test_no_lookahead(self):
        out=[run(dict(name='event',seed=3,visible=20,offset=1,cut=cut,steps=18))
             for cut in (36,None)]
        for d in out:
            self.assertIn(8,d['cycles'][0]['veto'])
        self.assertEqual(out[0]['frames'][:17],out[1]['frames'][:17])
        self.assertEqual([[r['issued'] for r in d['cycles'][:8]] for d in out][0],
                         [r['issued'] for r in out[1]['cycles'][:8]])

    def test_unseen_return(self):
        c=dict(name='late_cut',seed=3,cut=36)
        self.assertEqual(run(c,baseline)['summary']['failure'],'minimum_risk')
        d=run(c)
        self.assertFalse(d['summary']['failure'])
        self.assertFalse(d['summary']['violation_steps'])
        self.assertEqual(d['cycles'][8]['chosen'],'return_stop_38')
        self.assertEqual(d['summary']['ledger'][1]['status'],'unmerged')
        self.assertEqual(d['frames'][-1]['vehicles'][1][2],0.)

    def test_upstream_is_separate(self):
        for g,c in suite():
            if c['name']=='no_exit':
                self.assertEqual(run(c)['summary']['failure'],'minimum_risk')
            if c['name']=='early_no_exit':
                d=run(c)
                self.assertFalse(d['summary']['failure'])
                self.assertEqual(d['summary']['ledger'][1]['end_v'],0.)
                self.assertGreaterEqual(d['frames'][-1]['nose_room'][1],RESERVE-1e-7)

    def test_queue_identity(self):
        for pre in (False,True):
            rows=run(dict(name='q',kind='queue',pre=pre))['summary']['ledger']
            self.assertEqual(rows[1]['complete'],rows[7]['grant'])
            self.assertLess(rows[1]['line'],rows[7]['line'])


if __name__=='__main__':
    unittest.main()
