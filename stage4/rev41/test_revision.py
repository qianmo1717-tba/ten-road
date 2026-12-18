import unittest
import numpy as np
from response import Online, base, W, information
from evaluate import action, scenario
from diagnostics import enumerate_choices
from short import describe


class Revision(unittest.TestCase):
    def setUp(self):
        self.live = Online()
        self.s = dict(scenario(), a=-.3)
        self.u = action("sent", 25.)
        self.key = ("case", 1, "B")

    def event(self, t=0, s=None, k="Y", actual=True, **changes):
        stamp = dict(key=self.key, start=t, end=t+25)
        sent = dict(**stamp, action=self.u, final=True) if actual else None
        obs = dict(stamp, code="sent", mode=k, usable=True)
        obs.update(changes)
        return self.live.close(self.key, t, s or self.s, action(), sent, obs)["audit"]

    def test_execution_and_reset(self):
        plans = self.live.forecast(self.key, self.s, [action(), self.u])
        self.assertNotEqual(plans[0]["probabilities"], plans[1]["probabilities"])
        self.assertEqual(self.event(actual=False)["reason"], "missing_execution")
        self.assertEqual(self.event(code="plan")["reason"], "unaligned")
        self.assertEqual(self.event(key=("case", 2, "C"))["reason"], "unaligned")
        e = self.event()
        self.assertEqual(e["forecast"]["likelihood"], plans[1]["likelihood"])
        self.assertEqual(e["reason"], "updated")
        for i in (0, 10, 24):
            self.assertEqual(self.event(i)["reason"], "duplicate_or_overlap")
        np.testing.assert_equal(self.live.belief.get(("case", 1, "C")), base.PRIOR)
        self.live.reset()
        np.testing.assert_equal(self.live.belief.get(self.key), base.PRIOR)

    def test_no_signal(self):
        for field in [dict(front=18., lead_a=-1.), dict(front=17., kind="truck"), dict(throttle=True)]:
            s = dict(self.s, **field)
            for i in range(100):
                m = self.live.forecast(self.key, dict(s, dx=i/10), [self.u])[0]
                self.assertEqual(m["information_nats"], 0.)
                self.assertFalse(m["mask"][1])
            e = self.event(k="K", s=s)
            self.assertEqual(e["reason"], "no_information")
            self.assertEqual(e["before"], e["posterior"])
            self.live.reset()

    def test_rejections(self):
        self.assertEqual(self.event(s=dict(self.s, back=0.))["reason"], "failure")
        self.assertEqual(self.event(25, s=dict(self.s, room=False), k="L")["reason"], "unsupported")
        self.assertEqual(self.event(50, s=dict(self.s, cut=True))["reason"], "insufficient")
        self.assertEqual(self.event(75, usable=False)["reason"], "insufficient")
        np.testing.assert_equal(self.live.belief.get(self.key), base.PRIOR)

    def test_streak(self):
        self.live.belief.by_id[self.key] = np.array([.001, .001, .998])
        for t in (0, 25):
            self.assertIsNone(self.event(t)["identified_deg"])
        self.assertIsNone(self.event(25)["identified_deg"])
        self.assertEqual(self.event(50)["identified_deg"], 60)
        self.assertIsNone(self.event(75, forced=True)["identified_deg"])
        self.assertEqual(self.event(100)["streak"], 1)
        self.assertEqual(self.event(150)["streak"], 1)

    def test_mask_and_odds(self):
        for s in [self.s, dict(self.s, room=False), dict(self.s, front=29.)]:
            m = self.live.forecast(self.key, s, [self.u])[0]
            old = base.predict(s, self.u, W)
            self.assertEqual(old["mask"], m["mask"])
            for k, path in m["paths"].items():
                self.assertEqual(old["paths"][k]["points"], path["points"])
            p = np.array(m["probabilities"])
            np.testing.assert_allclose(p.sum(1), 1)
            self.assertFalse(p[:, ~np.array(m["mask"])].any())
            l, a = [np.array(z["likelihood"]) for z in (m, old)]
            np.testing.assert_allclose(l[:, 3]/l[:, 0], a[:, 3]/a[:, 0])
            if s["front"] == 29.:
                self.assertLess(p[:, 1].max(), 1e-7)

    def test_information(self):
        l = np.eye(3)
        self.assertAlmostEqual(information(l, base.PRIOR), np.log(3))
        self.assertAlmostEqual(information(np.ones((3, 1)), base.PRIOR), 0.)
        row = dict(new=dict(reason="updated", forecast=dict(likelihood=l)))
        np.testing.assert_allclose(enumerate_choices([row]*6, "new"), [np.log(3), 1, 1])

    def test_wrong_first_call(self):
        p = np.eye(3)[[0]*3 + [1]*3][None, :, :]
        a, _ = describe(p, np.array([1]), 6)
        self.assertEqual((a["correct"], a["wrong"]), (0, 1))

    def test_no_auto(self):
        with self.assertRaises(ValueError):
            self.live.forecast(self.key, dict(self.s, automatic=True), [self.u])


if __name__ == "__main__":
    unittest.main()
