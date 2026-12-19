import hashlib
import json
import unittest
from unittest.mock import patch
from revision import HERE, ERRORS, simulate, terminal, guard, TRIM
from experiment import play, compare
from followup import replay


class Checks(unittest.TestCase):
    def test_base(self):
        for line in (HERE.parent/'SHA256.txt').read_text().splitlines():
            digest,name = line.split()
            self.assertEqual(hashlib.sha256((HERE.parent/name).read_bytes()).hexdigest(),digest)
        for seed in (0,1,3,11252,170,510314,553010):
            for arm in ('M1','M2'):
                old = simulate(seed,arm,eps=-1,rescue=False)
                self.assertEqual(old['path'],play(seed,arm)['path'])

    def test_guard(self):
        def rows(a,b):
            return [dict(action='hold',score=a),dict(action='gentle',score=b)]
        self.assertTrue(guard(rows(.1,0),rows(0,.001))[1]['veto'])
        self.assertFalse(guard(rows(.1,0),rows(0,.00101))[1]['veto'])
        with self.assertRaises(ValueError):
            guard(rows(.1,None),rows(0,.01))

    def test_near_tie(self):
        a,b = [simulate(11252,k) for k in ('M1','M2')]
        self.assertTrue(b['history'][1]['guard']['veto'])
        self.assertEqual(a['path'],b['path'])
        self.assertEqual(b['completion_s'],5.)

    def test_real_change_in_commands(self):
        a,b = [simulate(553010,k) for k in ('M1','M2')]
        self.assertEqual(compare(a,b)['first_diff_s'],1.)
        self.assertEqual(a['path'][:5],b['path'][:5])
        self.assertEqual((a['status'],b['status']),('stopped','stopped'))
        self.assertEqual(simulate(553010,'M2',drop=1.)['path'],a['path'])

    def test_same_pair_and_exit(self):
        for i in (170,180,201,236):
            r = simulate(i,'M2')
            self.assertEqual(play(i,'M2')['status'],'stopped')
            for err in ERRORS:
                z = terminal(r['decision_state'],r['path'][:10],True,err)
                sel = z['selected']
                self.assertFalse(sel['allow_execution'])
                self.assertLessEqual(sel['launch_s'],3.6)
                self.assertEqual((sel['front_id'],sel['rear_id']),r['plan']['pair'])
                self.assertEqual(sel['abort_from_launch'][-1][-1],0.)
                self.assertEqual(z['path'][10][1],TRIM[r['plan']['code']]+err)

    def test_loss_and_timeout(self):
        r = simulate(180,'M2')
        f = r['decision_state']
        with patch('revision.recheck',return_value='pair_changed'):
            z = terminal(f,r['path'][:10])
            self.assertEqual(z['reason'],'launch_rejected')
            self.assertEqual(z['path'][-1][3],0.)
            self.assertIsNone(z['selected'])
        for state in ('timeout','unchecked'):
            with patch('revision.scan',return_value=dict(status=state,windows=[])):
                z = terminal(f,r['path'][:10])
                self.assertIsNone(z['plan'])
                self.assertEqual(z['status'],'stopped')

    def test_background_regression(self):
        for seed in (551058,551455,551769,551987,552377,552455):
            r = json.loads(json.dumps(simulate(seed,'M2')))
            hit = replay(r,False)['first']
            self.assertGreater(hit[0],33)
            self.assertEqual(hit[1:],[0,3])
            self.assertEqual(replay(r,True)['hits'],0)


if __name__=='__main__':
    unittest.main()
