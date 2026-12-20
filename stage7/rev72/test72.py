"""Verify public projections, paired identity, negative controls and release isolation."""
from analysis72 import *
from figure import build
from law import population
import unittest,tempfile,subprocess
import xml.etree.ElementTree as ET

PREP=HERE.parents[1]/'stage8/prep'
class Audit(unittest.TestCase):
    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            make(d)
            subprocess.run([sys.executable,'-B','-c',
                "from native import *;summary(Path(sys.argv[1]),Path(sys.argv[2]))",OUT,d],cwd=HERE,check=True)
            for f in d.glob('*.csv'): self.assertEqual(f.read_bytes(),(OUT/f.name).read_bytes(),f.name)
            self.assertEqual(len(list(d.glob('*.csv'))),10)
            build(d/'gain.svg')
            self.assertEqual((d/'gain.svg').read_bytes(),(PREP/'gain.svg').read_bytes())
            ET.parse(PREP/'gain.svg')
    def test_replay(self):
        bank={(int(r['seed']),r['arm']):r for r in packed(OUT/'mechanism.zip')}
        for seed in (710003,720812,720858,721023):
            for r in group(seed):
                self.assertEqual(bank[seed,r['arm']],{k:str(v) for k,v in r.items()})
    def test_information(self):
        x=[r for r in read(OUT/'bounds.csv') if r['group']=='new'][0]
        self.assertEqual([int(x[k]) for k in ['n','replan','updated','score_shift','any_gain','one_gain','actual_gain']],
                         [1024,981,714,478,8,0,0])
        rows=read(OUT/'network.csv')
        self.assertEqual([sum(int(r[k]) for r in rows) for k in ['updates','reused','calls','prior','prob','scores','chosen']],
                         [43,27,475,119,119,53,0])
    def test_law(self):
        for modes in ['KYLA','KYA','YL','KA','Y','A']:
            for v in (16.,22.,27.):
                s={'v':20.}
                u={'speed':v}
                m={'paths':{k:True for k in modes}}
                est=population(s,u,m,None)
                approx=np.mean([orig.oracle(s,u,m,(i+.5)/500) for i in range(500)],axis=0)
                self.assertTrue(np.allclose(est,approx,atol=1e-6))
    def test_negative_control(self):
        x=next(r for r in read(OUT/'stress.csv') if r['react']=='0' and r['right']=='post_replay')
        self.assertEqual((x['wins'],x['loss'],x['switches']),('0','0','0'))
        for row in packed(OUT/'competition.zip'):
            for m in ('ignore','mean','retain','post71'):
                for k in ('stay','cut','both'): self.assertLessEqual(int(row[m+'_'+k]),int(row['upper_'+k]))
    def test_no_promotion(self):
        g=json.loads((OUT/'gate.json').read_text())
        for key in ['joint_pass','safety_pass','new_confirmation_seeds','locked_demand','verified_aliases','formal_stage8_started']:
            self.assertFalse(g[key])
        for r in read(PREP/'evidence.csv'):
            for k in ('source','script'): self.assertTrue((HERE.parents[1]/r[k]).is_file())
    def test_release(self):
        for root in (HERE.parent,OLD.parent,HERE):
            files={}
            for line in (root/'SHA256.txt').read_text().splitlines():
                h,name=line.split(maxsplit=1)
                self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),h,name)
                files[name]=h
            if root==HERE:
                self.assertEqual(set(files),{p.relative_to(HERE).as_posix() for p in HERE.rglob('*')
                    if p.is_file() and p.name!='SHA256.txt' and '__pycache__' not in p.parts})
        subprocess.run([sys.executable,'-B','-c',"from check7 import *;scan(HERE/'rev72');scan(Path(sys.argv[1]))",PREP],
                       cwd=HERE.parent,check=True)
if __name__=='__main__': unittest.main()
