import unittest
import numpy as np
from model import PRIOR,Filter,predict,load,labels
from interface import Online
from evaluate import scenario,action

class Tests(unittest.TestCase):
    def setUp(self):
        self.w=load()
        self.s=scenario()
        self.plan=action()
        self.sent=action("final",20.)
        self.key=("test",64001,"B")
        self.c=("test",64001,"C")
        self.live=Online()
        self.act=dict(key=self.key,start=0,end=25,action=self.sent,final=True)
        self.obs=dict(key=self.key,start=0,end=25,code="final",mode="Y",usable=True)
    def run_event(self,**kw):
        params=dict(key=self.key,start=0,state=self.s,plan=self.plan,actual=self.act,observation=self.obs)
        return self.live.close(**dict(params,**kw))["audit"]
    def test_brake(self):
        e=self.run_event(state=dict(self.s,front=18.,lead_a=-1.),observation=dict(self.obs,mode="K"))
        self.assertEqual(e["reason"],"no_information")
        self.assertEqual(e["posterior"],e["before"])
    def test_rewritten(self):
        e=self.run_event()
        self.assertEqual(e["used"],self.sent)
        expected=np.array(predict(self.s,self.sent,self.w)["likelihood"])[:,1]
        np.testing.assert_allclose(e["posterior"],expected/expected.sum())
        self.assertFalse(np.allclose(expected,np.array(predict(self.s,self.plan,self.w)["likelihood"])[:,1]))
    def test_no_execution(self):
        for a in [None,dict(self.act,final=False)]:
            self.assertEqual(self.run_event(actual=a)["reason"],"missing_execution")
    def test_identity_and_reset(self):
        self.run_event()
        self.assertFalse(np.allclose(self.live.belief.get(self.key),PRIOR))
        np.testing.assert_equal(self.live.belief.get(self.c),PRIOR)
        c=self.run_event(key=self.c,actual=dict(self.act,key=self.c),observation=dict(self.obs,key=self.c,mode="A"))
        self.assertFalse(np.allclose(self.live.belief.get(self.key),c["posterior"]))
        self.live.reset()
        np.testing.assert_equal(self.live.belief.get(self.key),PRIOR)
    def test_alignment(self):
        for x in [dict(key=self.c),dict(start=1),dict(end=26),dict(code="plan")]:
            self.assertEqual(self.run_event(observation=dict(self.obs,**x))["reason"],"unaligned")
    def test_duplicate_overlap(self):
        a=self.run_event()
        for i in (0,10,24,25):
            e=self.run_event(start=i,actual=dict(self.act,start=i,end=i+25),observation=dict(self.obs,start=i,end=i+25))
            self.assertEqual(e["reason"],"updated" if i==25 else "duplicate_or_overlap")
            self.assertEqual(a["posterior"],e["before"])
    def test_unsupported(self):
        e=self.run_event(state=dict(self.s,room=False),observation=dict(self.obs,mode="L"))
        self.assertEqual(e["reason"],"unsupported")
        self.assertEqual(e["posterior"],e["before"])
    def test_failure(self):
        e=self.run_event(state=dict(self.s,back=0.))
        self.assertEqual(e["reason"],"failure")
        self.assertFalse(e["forecast"]["paths"])
    def test_probability_paths(self):
        p,q,r=self.live.forecast(self.key,self.s,[self.plan,self.sent,action("later",24.,3.)])
        self.assertNotEqual(p["probabilities"],q["probabilities"])
        self.assertFalse(r["mask"][1])
        for model in [p,q,r]:
            v=np.array(model["probabilities"])
            np.testing.assert_allclose(v.sum(1),1.)
            self.assertFalse(v[:,~np.array(model["mask"])].any())
            for path in model["paths"].values():
                self.assertEqual([z[0] for z in path["points"]],[.2,.4,.6,.8,1.])
        np.testing.assert_equal(self.live.belief.get(self.key),PRIOR)
    def test_no_av(self):
        with self.assertRaises(ValueError):predict(dict(self.s,automatic=True),self.sent,self.w)
    def test_labels(self):
        for k,dv,dx,ln,tag in [("K",0,10,"O","following"),("Y",-.6,11,"O","extra_decel_opening"),
                               ("L",-.6,11,"L","vacated"),("A",.6,-.1,"O","ahead"),("?",-.6,10,"O","ambiguous")]:
            row=dict(state=self.s,cuts=[],future=[dict(xy=[24,0],v=24+dv,lane=ln,ramp=[24+dx,0],clear=30)])
            self.assertEqual(labels(row),(k,tag))
            self.assertEqual(labels(dict(row,cuts=[[1]]))[0],"?")
if __name__=="__main__":unittest.main()
