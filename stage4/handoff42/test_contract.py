import hashlib
import json
import unittest
from copy import deepcopy
import numpy as np
from jsonschema import Draft202012Validator
from adapter import HERE, PairedSession, base, encode, identity
from snapshot import snapshot
from example import PLAN, KEEP, demo, fixture, records, two_gaps, weighted
from comparison import compare, summarize


class TestHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((HERE/"forecast.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)

    def setUp(self):
        self.session = PairedSession()

    def batch(self, **kw):
        return self.session.forecast(demo(**kw), [PLAN, KEEP])

    def close(self, batch, **kw):
        return self.session.close(batch, PLAN["code"], *records(batch, **kw))

    def test_schema_and_determinism(self):
        b = self.batch()
        self.validator.validate(b)
        self.assertEqual(b, self.batch())
        self.assertEqual(json.loads(encode(b)), b)
        self.assertEqual(b, json.loads((HERE/"synthetic.json").read_bytes()))
        with self.assertRaises(ValueError):
            self.batch(a=float("nan"))

    def test_normalization_and_mask(self):
        for kw in [{}, dict(front=12., lead_a=-1.), dict(room=False), dict(back=0.), dict(cut=True)]:
            b = self.batch(**kw)
            self.validator.validate(b)
            for c in b["candidates"]:
                for name, arm in c["arms"].items():
                    rows = arm["branches"]
                    if c["status"] == "failure":
                        self.assertEqual(rows, [])
                        self.assertIsNone(arm["information_nats"])
                        continue
                    self.assertAlmostEqual(sum(r["probability"] for r in rows), 1.)
                    for r, allowed in zip(rows, c["mask"]):
                        self.assertEqual(c["pre_action"]["code"], r["pre_action_id"])
                        self.assertIsNone(r["next_policy_ref"])
                        if not allowed:
                            self.assertEqual(r["probability"], 0.)
                            self.assertIsNone(r["posterior_after"])
                        elif name == "M0":
                            self.assertIsNone(r["posterior_after"])
                        else:
                            self.assertAlmostEqual(sum(r["posterior_after"]), 1.)
                    if kw.get("cut") or c["status"] == "forced" or name != "M2":
                        self.assertEqual(arm["information_nats"], 0.)

    def test_no_lookahead(self):
        row, fleet = fixture()
        row["state"]["theta_truth"] = 60
        x = snapshot(row, fleet)
        row.update(future=[1], cuts=[[1]], label="Y", executed=PLAN, theta_truth=0)
        y = snapshot(row, fleet, entries=[(1, 5)])
        self.assertEqual(x, snapshot(row, fleet))
        self.assertEqual(y["competing_entries"], [])
        self.assertNotIn("theta_truth", x["state"])
        self.assertEqual(self.session.forecast(x,[PLAN]), self.session.forecast(snapshot(row,fleet),[PLAN]))

    def test_frame_and_identity(self):
        row, fleet = fixture(125)
        fleet[0]["neighbors"].update(front=0, rear=-1, right_front=-1000, left_alongside=[1, 2])
        s = snapshot(row, fleet)
        self.assertEqual(s["actor_ids"], fleet[0]["neighbors"])
        self.assertEqual(s["t_seconds"], 5.)
        self.assertEqual(s["ref"]["target_id"], 0)
        self.assertNotEqual(identity(s), identity(snapshot(*fixture(125, 2))))
        self.assertIsNone(s["gaps_m"]["right_front"])
        fleet[0]["frame"] += 1
        with self.assertRaises(ValueError):
            snapshot(row, fleet)

    def test_proxy_never_executed(self):
        s = snapshot(*fixture())
        b = self.session.forecast(s, [dict(PLAN, source="proxy", policy_type="observed_speed_proxy")])
        self.assertEqual(self.close(b)["reason"], "proxy_or_recording")
        self.assertEqual(self.session.posterior_snapshot(s)["M2"]["n_updates"], 0)
        a, o = records(self.batch())
        a["action"]["source"] = "proxy"
        self.assertEqual(self.session.close(self.batch(), PLAN["code"], a, o)["reason"], "invalid_source")

    def test_bayes_isolation_and_rewrite(self):
        b = self.batch()
        before = deepcopy(b["beliefs"])
        b["beliefs"]["M2"]["posterior"][0] = 0.
        self.assertEqual(self.session.posterior_snapshot(demo()), before)
        with self.assertRaises(ValueError):
            self.close(b)
        b = self.batch()
        e = self.close(b, sent=KEEP)
        self.assertTrue(e["updated"])
        self.assertEqual(e["executed"]["code"], KEEP["code"])
        m2 = b["candidates"][1]["arms"]["M2"]
        np.testing.assert_allclose(e["audit"]["posterior"], m2["branches"][1]["posterior_after"])
        self.assertAlmostEqual(m2["information_nats"], before["M2"]["entropy"] -
            sum(r["probability"]*(r["entropy_after"] or 0) for r in m2["branches"]))
        later = self.batch(t=25)
        self.assertEqual(later["beliefs"]["M1"], before["M1"])
        self.assertEqual(later["beliefs"]["M2"]["n_updates"], 1)
        self.assertEqual(self.batch(rec=2)["beliefs"], before)
        self.assertEqual(self.close(b)["reason"], "duplicate_or_overlap")
        self.session.reset()
        self.assertEqual(self.batch(), b)

    def test_no_update(self):
        for kw, mode, reason in [({"throttle":True}, "K", "no_information"),
                                 ({"room":False}, "L", "unsupported"), ({"back":0.}, "K", "failure"),
                                 ({"cut":True}, "Y", "insufficient")]:
            self.session.reset()
            e = self.close(self.batch(**kw), mode=mode)
            self.assertEqual(e["reason"], reason)
            self.assertFalse(e["updated"])
        for patch in [dict(usable=False), dict(forced=True), dict(competing_entry=True),
                      dict(code="other"), dict(available_frame=24), dict(ref={}), dict(source="truth")]:
            self.session.reset()
            b = self.batch()
            a, o = records(b)
            self.assertFalse(self.session.close(b, PLAN["code"], None, o)["updated"])
            self.assertFalse(self.session.close(b, PLAN["code"], a, dict(o, **patch))["updated"])

    def test_late_and_stale(self):
        b, stale = self.batch(), self.batch(t=50)
        a, o = records(b)
        self.session.close(b, PLAN["code"], a, dict(o, available_frame=30))
        with self.assertRaises(ValueError):
            self.batch(t=25)
        self.assertEqual(self.close(stale)["reason"], "stale_forecast")
        self.assertEqual(self.batch(t=30)["beliefs"]["M2"]["n_updates"], 1)

    def test_unchecked_paths(self):
        for kw in [{}, dict(room=False), dict(throttle=True), dict(back=0.)]:
            c = self.batch(**kw)["candidates"][0]
            self.assertFalse(c["ramp"]["allow_execution"])
            self.assertIsNone(c["ramp"]["feasible"])
            self.assertIsNone(c["ramp"]["abort_or_exit_path"])
            self.assertEqual(c["ramp"]["status"], "unchecked")
            for path in c["target_response_paths"].values():
                self.assertEqual([p[0] for p in path], [.2, .4, .6, .8, 1.])

    def test_ranking(self):
        rows = [two_gaps(p) for p in (.3,.55,.75,9/14)]
        self.assertEqual([r["first"] for r in rows], ["BC","BC","AB","tie"])
        self.assertEqual([r["AB"] for r in rows], [.36,.535,.675,.6])
        self.assertEqual(len({r["pre_action"] for r in rows}), 1)
        arm = self.batch()["candidates"][0]["arms"]["M2"]
        self.assertAlmostEqual(weighted(arm, dict.fromkeys(base.MODES, .5)), .5)
        with self.assertRaises(KeyError):
            weighted(arm, {"K":.15,"Y":.85})

    def test_posterior_to_order_only(self):
        log = json.loads((HERE/"checks.json").read_bytes())["selected_sensitivity_case"]
        self.assertEqual([r["rankings"]["M1"]["first"] for r in log], ["BC"]*4)
        self.assertEqual([r["rankings"]["M2"]["first"] for r in log], ["BC","BC","BC","AB"])
        for a, b in zip(log, log[1:]):
            self.assertEqual(a["after"], b["before"])
        for r in log:
            self.assertEqual(len({v["pre_action"] for v in r["rankings"].values()}), 1)
            self.assertTrue(all(v["control_benefit"] is None for v in r["rankings"].values()))

    def test_followup(self):
        a = dict(ranking="AB", plan="keep", executed="keep", lateral=False, outcome=2)
        one = dict(frame=0, M1=a, M2=dict(a, ranking="BC"))
        two = dict(frame=25, M1=a, M2=dict(a, executed="delay", outcome=1))
        events = [compare("late", [one, two], finished=True), compare("tie", [one], finished=True),
                  compare("cutoff", [one], finished=False)]
        self.assertEqual(events[0]["first_difference"]["executed"], 25)
        d = summarize(events)
        self.assertEqual((d["n_events"],d["paired_outcomes"],d["negative"],d["unchanged"]), (3,2,1,1))
        self.assertEqual(d["comparisons"]["executed"], dict(different=1,same=1,same_until_cutoff=1))

    def test_hashes(self):
        for folder in (HERE.parent, HERE.parent/"rev41"):
            for line in (folder/"SHA256.txt").read_text(encoding="utf-8-sig").splitlines():
                sha, path = line.split("  ", 1)
                self.assertEqual(hashlib.sha256((HERE.parents[1]/path).read_bytes()).hexdigest(), sha)


if __name__ == "__main__":
    unittest.main()
