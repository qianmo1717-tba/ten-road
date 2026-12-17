"""Independent release checks. No local FCD or SUMO needed."""
import csv
import io
import unittest
import zipfile
from v53 import BASE, ROOT, CASES, NEW, PARAMS, read, sequence
from check53 import Observation

OUT=ROOT/'results'/'v53'

class Release(unittest.TestCase):
    def test_reconstruct_v5_demand(self):
        with zipfile.ZipFile(BASE/'baseline.zip') as z:
            for k in CASES:
                data=z.read(f'04_运行配置与摘要/{k}/demand.csv')
                self.assertEqual(sequence(k),list(csv.DictReader(io.StringIO(data.decode('utf-8-sig')))))
        self.assertEqual(len(set(NEW+CASES)),120)
        self.assertEqual(PARAMS['step'],{'R_TH':{'actionStepLength':'0.2'}})

    def test_brake_episode(self):
        obs=Observation()
        for tick in (1,2,4):
            line=b'<vehicle id="M0001" x="1" y="2" speed="3" pos="4" lane="A_1" acceleration="-3.000"/>'
            obs(tick,b'M0001',b'A_1',line)
        self.assertEqual(obs.hard[b'M'],2)

    def test_reconcile(self):
        runs=read(OUT/'runs.csv')
        self.assertEqual(len(runs),360)
        keys={(r['case'],r['arm']):r for r in runs}
        self.assertEqual(len(keys),360)
        reviews=set()
        with zipfile.ZipFile(OUT/'events.zip') as z:
            for (k,a),r in keys.items():
                self.assertEqual(r['demandSHA256'],keys[k,'reference']['demandSHA256'])
                path=f"{r['batch']}/{a}/{k}.csv"
                raw=z.read(path).decode('utf-8-sig')
                events=list(csv.DictReader(io.StringIO(raw)))
                self.assertEqual(len(events),96)
                self.assertEqual(len({x['id'] for x in events}),96)
                for f in ('slow10','static'):
                    self.assertEqual(sum(x[f]=='1' for x in events),int(r[f]))
                if a=='step':
                    reviews.update((k,x['id']) for x in events if x['status']!='screened')
        self.assertEqual(reviews,{(r['case'],r['id']) for r in read(OUT/'review.csv')})
        z=read(OUT/'paired.csv')
        self.assertEqual(len(z),240)
        for p in z:
            key=p['label']+'_N_'+p['seed']
            for f in ('static','slow10','M_observedLoss','D_main','brakeM'):
                self.assertAlmostEqual(float(p[f]),float(keys[key,p['arm']][f])-float(keys[key,'reference'][f]),places=5)

    def test_reference_and_new(self):
        runs=read(OUT/'runs.csv')
        old={r['case']:r for r in read(ROOT/'results/trials/runs.csv') if r['arm']=='space'}
        for r in runs:
            if r['batch']=='old' and r['arm']=='reference':
                for f in ('static','slow10','slide','slope','D_main','D_speed','M_observedLoss'):
                    self.assertEqual(r[f],old[r['case']][f])
        new=[r for r in runs if r['batch']=='new' and r['arm']=='step']
        self.assertEqual(len(new),60)
        self.assertEqual(sum(int(r['static']) for r in new),8)
        self.assertEqual(sum(int(r['slow10']) for r in new),15)
        self.assertTrue(all(int(r[f])==0 for f in ('warnings','collisions','unfinished','teleport') for r in new))

if __name__=='__main__':unittest.main()
