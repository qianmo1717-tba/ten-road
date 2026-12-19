import unittest
import math
from copy import deepcopy
from plant import (Car, W, JMAX, AMAX, HORIZON, integrate, audit, quintic, braking_room)
from cases import check_inputs, cases, read52, build
from simulate6 import run, reconstruct
from control import solve, WEIGHTS


class Model(unittest.TestCase):
    def test_constant_speed_and_task_example(self):
        c = Car(1,100.,20.)
        self.assertEqual(integrate(c,0.)[0].x,102.)
        for _ in range(2):
            c = integrate(c,-1.)[0]
        for a,b in zip((c.x,c.v,c.a),(103.99866666666667,19.98,-.2)):
            self.assertAlmostEqual(a,b,places=10)

    def test_clip_and_receipt(self):
        c = Car(1,100.,20.,a=1.9)
        d,j,t,stop = integrate(c,10.)
        self.assertAlmostEqual(j,1.)
        self.assertEqual(d.a,AMAX)
        self.assertLess(reconstruct(c,d,(j,t,stop)),1e-10)
        self.assertEqual(integrate(Car(1,0.,10.),20.)[1],JMAX)

    def test_stop_hold_and_restart(self):
        c = Car(1,10.,.1,a=-2.)
        d,j,t,stop = integrate(c,0.)
        self.assertTrue(stop)
        self.assertAlmostEqual(t,.05)
        self.assertAlmostEqual(d.x,10.0025)
        self.assertEqual((d.v,d.a),(0.,0.))
        self.assertEqual(integrate(d,-4.)[0],d)
        self.assertGreater(integrate(d,2.)[0].v,0.)
        self.assertLess(braking_room(Car(1,205.,20.)),0.)

    def test_zero_crossing_before_step_end(self):
        d,j,h,stop = integrate(Car(1,0.,.001,a=-.1),4.)
        self.assertTrue(stop)
        self.assertLess(h,.025)

    def test_six_conditions(self):
        a = quintic(20)
        self.assertEqual(a.at(20),(-W,0.,0.))
        self.assertEqual(a.at(50),(0.,0.,0.))
        b = quintic(24,a.at(24),-W,30)
        for x,y in zip(b.at(24),a.at(24)):
            self.assertAlmostEqual(x,y,places=12)
        self.assertEqual(b.at(54),(-W,0.,0.))
        self.assertTrue(b.valid(2))
        self.assertFalse(quintic(20,steps=24).valid(2))

    def test_interstep_and_impact(self):
        f={0:Car(0,0.,0.),1:Car(1,7.005,0.)}
        hits,_=audit(f,f,(),[])
        self.assertEqual(hits,[('swept2',0,1)])
        f[1]=Car(1,4.,0.)
        hits,_=audit(f,f,(),[])
        self.assertEqual({a[0] for a in hits},{'collision','dynamic','gap2','swept2'})


class ClosedLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=check_inputs()
        cls.config={c['name']:c for c in cases()}

    def scene(self,name):
        return run(self.config[name])

    def test_input_gate(self):
        for k,z in [('lanes',[]),('lanes',[9]),('id',1)]:
            data=deepcopy(self.data)
            data['snapshot']['vehicles'][0][k]=z
            with self.assertRaises(ValueError):
                read52(data,3)
        with self.assertRaises(ValueError):
            read52(self.data,4)
        data=deepcopy(self.data)
        data['candidate']['rear_id']=3
        with self.assertRaises(ValueError):
            read52(data,3)

    def test_horizon_costs(self):
        p,seq,r=solve(read52(self.data,3))
        self.assertEqual(len(seq)*2,HORIZON)
        t=next(t for t in r['trials'] if t['name']==p.name)
        self.assertAlmostEqual(t['cost'],sum(t['terms'][k]*w for k,w in WEIGHTS.items()))
        self.assertGreater(t['end_room'],0.)

    def test_future_pair(self):
        x=self.scene('exit_563098')['summary']['reference']
        self.assertEqual(x['initial_pair'],(2,0))
        self.assertEqual(x['actual_at_launch_request'],(2,3))

    def test_reconstructed_order(self):
        x=self.scene('R0009')['summary']
        self.assertEqual(x['changes'][:2],[[0,1,2,0],[11,1,0,3]])

    def test_dual_and_withdraw(self):
        x=self.scene('sample')['summary']
        self.assertGreater(x['ledger'][1]['dual_steps'],0)
        self.assertFalse(x['violation_steps'])
        d=self.scene('cut')
        self.assertTrue(d['cycles'][2]['withdraw'])
        self.assertEqual(d['summary']['ledger'][1]['status'],'unmerged')
        self.assertFalse(d['summary']['failure'])

    def test_ownership(self):
        for name in ['queue_0','queue_1']:
            d=self.scene(name)
            x=d['summary']['ledger']
            self.assertEqual(x[1]['complete'],x[7]['grant'])
            self.assertEqual(x[7]['launches'][0],[30,0,3])
            self.assertLess(x[1]['line'],x[7]['line'])
            self.assertFalse(d['summary']['failure'])
            self.assertTrue(all(len(z['applied'])==2 for z in d['frames'][1:]))
        x=self.scene('queue_pending')['summary']['ledger']
        self.assertEqual(x[7]['status'],'outside')
        self.assertEqual(x[1]['status'],'merged_not_crossed')

    def test_faults(self):
        x=self.scene('timeout')['summary']['exceptions']
        self.assertEqual([e['action'] for e in x],['stop','old_rechecked'])
        x=self.scene('cut_timeout')['summary']['exceptions'][0]
        self.assertEqual(x['action'],'return_stop')
        self.assertIsNotNone(x['attempts'][0][1])
        self.assertNotEqual(x['attempts'][0][1],'ok')
        self.assertTrue(x['verified'])

    def test_minimum_risk_is_failure(self):
        for name in ['late_cut','no_exit']:
            d=self.scene(name)
            self.assertEqual(d['first_failure']['code'],'minimum_risk')
            self.assertFalse(d['summary']['exceptions'][-1]['verified'])
            self.assertTrue(d['summary']['ledger'][1]['follow_incomplete'])


if __name__=='__main__':
    unittest.main()
