import unittest
from measure import *

class Checks(unittest.TestCase):
    def test_lane(self):
        r=dict(laneHistory='1.0:U_0 3.2:A_1 5.0:A_2 9.0:T_1',nominalIndex='4')
        self.assertEqual(actual_at(r,0),(None,None))
        self.assertEqual(actual_at(r,3.0),('U_0',1))
        self.assertEqual(actual_at(r,3.2),('A_1',1))
        self.assertEqual(actual_at(r,9.0),('T_1',2))
        self.assertEqual(logical('R_0'),0)
        self.assertEqual(logical('A_0'),0)
        with self.assertRaises(ValueError):actual_at(r,1.1)

    def test_tail(self):
        stopped=[(j,1066,-20.62,0,269.999,'A_0') for j in range(50)]
        clear=[(50,1066,-19,0,269.999,'A_0'),(51,1066,-17,0,269.999,'A_1')]
        r=event('R0001','CH',2,stopped+clear)
        self.assertEqual((r['peakSlow_s'],r['slow10'],r['static'],r['status']),(10,1,1,'reject'))
        self.assertEqual(event('R0001','CH',2,stopped)['status'],'incomplete')
        stopped[25]=(25,1066,-20.62,1,269.999,'A_0')
        self.assertEqual(event('R0001','CH',2,stopped+clear)['peakSlow_s'],5)

    def test_packages(self):
        for d in [BASE,*sorted((ROOT/'results').iterdir())]:
            for line in (d/'SHA256.txt').read_text().splitlines():
                expected,file=line.split('  ')
                self.assertEqual(digest((d/file).read_bytes()),expected)
                if file.endswith('.zip'):
                    with zipfile.ZipFile(d/file) as z:self.assertIsNone(z.testzip())

    def test_pairing(self):
        folder=ROOT/'results/pairs'
        r=read(folder/'runs.csv')
        self.assertEqual(len(r),180)
        for key in CASES:
            rows=[x for x in r if x['case']==key]
            self.assertEqual({x['arm'] for x in rows},set(ARMS))
            self.assertEqual(len({x['mainHash'] for x in rows}),1)
        self.assertEqual(len(read(folder/'candidates.csv')),968)
        self.assertEqual(sum(int(x['static']) for x in r if x['arm']=='base'),104)
        self.assertEqual(sum(int(x['slow10']) for x in r if x['arm']=='base'),113)

if __name__=='__main__':unittest.main()
