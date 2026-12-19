"""Offline acceptance regressions. Run without -O from repository root."""
import unittest,tempfile,hashlib
from report71 import *
from check7 import scan as privacy
from config62 import match

OUT=HERE/'results'

class Check(unittest.TestCase):
    def test_70_intact(self):
        for line in (HERE.parent/'SHA256.txt').read_text().splitlines():
            digest,path=line.split(maxsplit=1)
            self.assertEqual(sha((HERE.parent/path).read_bytes()),digest)

    def test_recompute(self):
        with tempfile.TemporaryDirectory() as temp:
            dst=Path(temp)
            report(OUT,dst)
            for p in dst.glob('*.csv'):
                self.assertEqual(p.read_bytes(),(OUT/p.name).read_bytes())

    def test_no_confirmation(self):
        reg=read(OUT/'gate.json')
        self.assertFalse(reg['joint_pass'])
        self.assertEqual(reg['new_confirmation_seeds'],[])
        self.assertIsNone(reg['locked_demand'])
        self.assertEqual(reg['verified_aliases'],{})
        self.assertEqual(len(rows(OUT/'scan.csv')),8)
        votes=Counter(x['q'] for x in rows(OUT/'scan.csv') if x['screen']=='1')
        self.assertEqual([k for k,v in votes.items() if v==2],['7500'])

    def test_permissions(self):
        install()
        for k in ['authority','admission','supply','pre','compute_budget_ms','safety']:
            with self.assertRaises(ValueError):
                match(POLICIES['POST71'],dict(POLICIES['CV71'],**{k:None}))

    def test_negative(self):
        switches=[r for r in rows(OUT/'switches.csv') if r['cell']=='base']
        self.assertEqual([r['seed'] for r in switches],['710017','710058','710244'])
        self.assertEqual(sum(int(r['after'])-int(r['before']) for r in switches),-1)
        rescue=rows(OUT/'reselect.csv')
        self.assertEqual(len({(r['seed'],r['cell']) for r in rescue}),128)
        self.assertEqual(Counter(r['status'] for r in rescue),dict(no_window=116,unchanged=12))
        pairs=rows(OUT/'pairs.csv')
        self.assertEqual(len(pairs),18)
        self.assertEqual(sum(r['versus']=='FIX71' and r['commands']=='0' and r['same_fcd']=='1' for r in pairs),6)
        g=[r for r in pairs if r['versus']=='NO_PRE62']
        self.assertEqual([sum(int(r[k]) for r in g) for k in ('d_dynamic','d_ramp_related','d_static','d_mrm','d_brakes')],
                         [-67,-63,-15,6,12])

    def test_release(self):
        privacy(HERE)
        files={p.relative_to(HERE).as_posix() for p in HERE.rglob('*') if p.is_file()
               and '__pycache__' not in p.parts and p.name!='SHA256.txt'}
        check={}
        for line in (HERE/'SHA256.txt').read_text().splitlines():
            h,path=line.split(maxsplit=1)
            check[path]=h
        self.assertEqual(files,check.keys())
        for path,h in check.items(): self.assertEqual(sha((HERE/path).read_bytes()),h)

if __name__=='__main__': unittest.main()
