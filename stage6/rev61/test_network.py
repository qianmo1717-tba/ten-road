import unittest
from traffic61 import parse_frame,feedback_room,request
from guard import stop_room
from plant import Car,W


class Adapter(unittest.TestCase):
    def test_centres(self):
        types={'M1':('M_TH',12.,2.5,0.),'R1':('R_CA',4.7,1.85,0.)}
        n,f,lanes=parse_frame('@11|M1,U_0,798,20,0,-16.875|R1,R_0,292,16,0,-20.625',types)
        self.assertEqual((n,f['M1'].x,f['R1'].x,f['R1'].y),(11,-8.,-10.35,-W))
        self.assertEqual(lanes['R1'],'R_0')
        self.assertEqual(request(n,f,lanes,types,set())['reason'],'monitor')

    def test_average_acceleration(self):
        c=Car('R1',210.,16.,-W)
        self.assertLess(feedback_room(c),stop_room(c))
        self.assertAlmostEqual(feedback_room(c,0)-feedback_room(c),3.2)

    def test_no_human_control_or_overtake(self):
        f={'R1':Car('R1',25.,16.,-W),'R2':Car('R2',1.,15.,-W)}
        self.assertIsNone(request(1,f,dict.fromkeys(f,'A_0'),
                                  {'R1':('R_CH',),'R2':('R_CA',)},set()))

    def test_brake_before_limit(self):
        c=Car('R1',212.,16.3,-W)
        r=request(1,{'R1':c},{'R1':'A_0'},{'R1':('R_CA',)},set())
        self.assertEqual(r['action'],'brake')
        self.assertLess(r['target'],c.v)


if __name__=='__main__':
    unittest.main()
