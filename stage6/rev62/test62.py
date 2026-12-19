import unittest
from config62 import POLICIES,protocol,match,check_release
from driver62 import Driver,step_speed
from traffic61 import Car,W
from measure62 import stock
from paired62 import contrast,simultaneous,evaluate


class Audit(unittest.TestCase):
    def test_seal(self):
        self.assertTrue(check_release())

    def test_registry(self):
        p=protocol()
        self.assertEqual(len(p['designs']),8)
        self.assertTrue(p['designs']['B7']['is_reference_only'])
        self.assertEqual(p['confirmation_seeds'],[])
        self.assertFalse(any(p['formal'].values()))

    def test_authority_drift(self):
        for k,v in [('compute_budget_ms',201),('activation_m',-120),('safety','other'),
                    ('pre',False),('supply','other'),('information_set','truth')]:
            with self.assertRaises(ValueError):
                match(POLICIES['DET62'],dict(POLICIES['MIX62'],**{k:v}))

    def test_identity_not_counts(self):
        r=stock({'a','b'},{'a'},{'b'},set(),set())
        self.assertEqual(r['balance'],0)
        self.assertEqual(r['bad_ids'],['a','b'])

    def test_gap_missing_pair(self):
        self.assertIsNone(contrast('x','y','z',None,{})['D_M'])

    def test_paired_metrics(self):
        a=dict(inputs={'a':1},modes=[[31,1621]],cohort='a',issues=[],stock={},events={},
               failures=[],collisions=[],M=dict(passed=11,delay=1),R=dict(passed=5))
        b=dict(a,M=dict(passed=10,delay=1.5),R=dict(passed=3))
        d=contrast('x','y','z',a,b)
        self.assertEqual((d['D_flow'],d['D_M'],d['D_delay']),(18,1,-.5))
        self.assertEqual(contrast('x','y','z',a,dict(b,cohort='b'))['paired_status'],'invalid')
        self.assertEqual(contrast('x','y','z',dict(a,events={'gap2':1}),b)['safety'],'failed')

    def test_zero_boundary(self):
        self.assertEqual(simultaneous([[0,0,0]]*30,100)['passes'],
                         dict(total_flow=False,mainline_release=True,mainline_delay=True))
        with self.assertRaises(ValueError):
            simultaneous([[6,1,0]]*29)

    def test_formal_exclusions(self):
        r=[dict(seed=n,policy_id='FULL_AP',paired_policy_id='P3_AP',paired_status='complete',
           formal=True,authority_verified=True,near_saturation=True,fresh=True,demand_group='fixture',
           safety='passed',D_flow=6,D_M=0,D_delay=0) for n in range(30)]
        for k,v in [('safety','failed'),('seed',1),('fresh',False),('authority_verified',False),
                    ('D_delay',None),('policy_id','MIX62'),('near_saturation',False)]:
            self.assertEqual(evaluate([dict(r[0],**{k:v})]+r[1:],range(30),[])['status'],'blocked')
        self.assertEqual(evaluate(r,range(30),[4])['status'],'blocked')

    def test_pre_bounds(self):
        for a in (-3.5,-1.,0.,1.):
            e=Car('R1',10.,16.,-W,a=a)
            for speed in (0.,16.,25.):
                self.assertTrue(-3.50001<=(step_speed(e,speed,1)-16)/.2<=1.00001)

    def test_queue_transfer(self):
        types={'R1':('R_CH',),'R2':('R_CA',)}
        lanes={'R1':'A_0','R2':'R_0'}
        f={'R1':Car('R1',5.,16.,-W),'R2':Car('R2',-50.,16.,-W)}
        for arm in POLICIES:
            d=Driver(arm,61102)
            q,a=d.cycle(1,f,lanes,types)
            self.assertEqual(bool(a),POLICIES[arm]['pre'])
            self.assertFalse(any(x['launch'] for x in a))
            v,b=d.cycle(2,{'R2':f['R2']},lanes,types)
            self.assertGreater(v['revision'],q['revision'])
            self.assertEqual(b[0]['role'],'head')


if __name__=='__main__':
    unittest.main()
