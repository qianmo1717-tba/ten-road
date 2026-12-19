import hashlib
import json
import unittest
from copy import deepcopy
from bridge import HERE, clock, elapsed, frame42, measured, restore, observe
from motion import reference, inspect, curve, W, move, margin
from handoff import integrate, export, timeout
from check52 import HISTORY, NEW, simulate
from queue52 import fixture, search
from regress import regress
from revision import decide, PairedSession, actions, close
from experiment import scene


class Transfer(unittest.TestCase):
    def test_clock(self):
        for n in range(51):
            t = clock('A',tick=n)
            self.assertEqual(t,clock('A',step=2*n))
            self.assertEqual(t,clock('A',frame=5*n))
            self.assertIsNone(clock('A',step=2*n+1)['frame'])
        with self.assertRaises(ValueError):
            elapsed(clock('a',tick=1),clock('b',tick=1))

    def test_reject_missing_and_duplicate(self):
        f = scene(3)
        s = observe(f,0,3)
        self.assertIn(0,frame42(s)['vehicles'])
        s['roster'][0]['laneletIds'] = []
        with self.assertRaises(ValueError):
            frame42(s)
        m = measured(f,3,0)
        self.assertEqual(restore(m),f)
        m['vehicles'].append(m['vehicles'][0])
        with self.assertRaises(ValueError):
            restore(m)

    def test_future_and_receipts(self):
        f = scene(3)
        s = observe(f,0,3)
        z = PairedSession()
        a = z.forecast(s,actions(f))
        before = decide(f,0,a,'M2')
        original = frame42(s)
        s['future'] = dict(mode='Y',cut=True,truth=60)
        s['roster'][0]['future'] = 'A'
        self.assertEqual(original,frame42(s))
        b = z.forecast(s,actions(f))
        self.assertEqual(before,decide(f,0,b,'M2'))
        self.assertFalse(z.close(a,'hold',None,None)['updated'])
        self.assertEqual(a['beliefs'],z.posterior_snapshot(s))
        close(z,a,actions(f)[0],'Y')
        self.assertFalse(close(z,a,actions(f)[0],'Y')['updated'])

    def test_jerk(self):
        q = integrate(integrate((100.,20.,0.),-1.),-1.)
        for x,y in zip(q,(103.99866666666667,19.98,-.2)):
            self.assertAlmostEqual(x,y)
        for command in (None,-100.):
            with self.assertRaises(ValueError):
                integrate((1.,.01,0.),command)

    def test_boundaries(self):
        self.assertEqual(curve(0),(-W,0.,0.))
        self.assertEqual(curve(3),(0.,0.,0.))
        for k in range(16):
            state = curve(k*.2)
            self.assertEqual(curve(0.,state,-W),state)
            self.assertEqual(curve(3.,state,-W),(-W,0.,0.))

    def test_transfer(self):
        r = export(3,injected_timeout=True)
        self.assertEqual(elapsed(r['initial_observation']['time'],r['snapshot']['time']),2.)
        self.assertEqual(r['timeout_action']['fallback'],'brake_reference')
        self.assertIsNone(r['first_control']['first_command'])
        for h in r['branch']:
            for a in h['alternatives']:
                if a['branches']:
                    self.assertAlmostEqual(sum(b['p'] for b in a['branches']),1.)
                    self.assertTrue(all(b['pre']==a['action'] for b in a['branches']))
        exits = r['review']['abort_from_progress']
        self.assertEqual(len(exits),16)
        for x in exits:
            self.assertEqual(x['path'][-1][-1],-W)
            self.assertAlmostEqual(x['path'][-1][-2],0.)
        def walk(obj):
            if isinstance(obj,dict):
                self.assertIs(obj.get('allow_execution',False),False)
                for v in obj.values():
                    walk(v)
            elif isinstance(obj,list):
                for v in obj:
                    walk(v)
        walk(r)

    def test_queue(self):
        a,b = fixture(),fixture(0.)
        self.assertEqual(a['search']['windows'][0]['pair'],[2,0])
        self.assertEqual(a['recomputed']['windows'][0]['pair'],[0,3])
        self.assertAlmostEqual(a['positions'][-1][4]-b['positions'][-1][4],1.25)
        self.assertFalse(a['check']['violations'])
        for snap,q,actor,rev in [(a['initial'],a['queue'],7,1),(a['actual'],a['queue'],1,1),
                                   (a['actual'],a['next_queue'],7,1)]:
            with self.assertRaises(ValueError):
                search(snap,q,actor,rev)
        wrong = deepcopy(a['actual'])
        wrong['time']['origin'][2] = 33
        with self.assertRaises(ValueError):
            search(wrong,a['next_queue'],7,2)
        fail = fixture(fail=True)
        self.assertIsNone(fail['recomputed'])
        self.assertFalse(any(x['search_owner'] for x in fail['next_queue']['entries']))

    def test_history(self):
        for i in HISTORY:
            r = simulate(i,'M2')
            self.assertIn('overlap',inspect(reference(r,False)[0])['first'])
            result = inspect(reference(r)[0])
            self.assertGreaterEqual(result['steps'],100)
            self.assertFalse(result['first'])

    def test_failures(self):
        x = regress()
        self.assertEqual(x['timeout_no_exit']['fallback'],'minimum_risk_required')
        self.assertEqual(x['insufficient_road']['status'],'infeasible')
        self.assertEqual(x['budget']['status'],'timeout')
        self.assertEqual(x['reversal']['rows'][11][-2:],[0,3])
        cut = x['cut']
        self.assertLess(cut['check']['first']['changed_pair']['step'],cut['check']['first']['overlap']['step'])
        self.assertTrue(all(not a['violations'] for a in cut['withdrawal_checks'].values()))
        self.assertFalse(cut['allow_execution'])

    def test_integrity(self):
        for folder in (HERE.parent,HERE.parent/'rev51',HERE.parents[1]/'stage4'/'handoff42'):
            for line in (folder/'SHA256.txt').read_text().splitlines():
                digest,file = line.split(maxsplit=1)
                p = (HERE.parents[1] if file.startswith('stage4/') else folder)/file
                self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),digest)
        for report in ('summary.json','confirm.json'):
            data = json.loads((HERE/report).read_bytes())
            for name,h in data['freeze'].items():
                self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(),h)
        self.assertFalse(set(NEW)&set(HISTORY))


if __name__=='__main__':
    unittest.main()
