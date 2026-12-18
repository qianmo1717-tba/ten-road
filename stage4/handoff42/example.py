"""Synthetic fixtures only. Neither executes a command nor estimates traffic benefit."""
import json
from adapter import HERE, PairedSession, base
from snapshot import snapshot, ROLES
from evaluate import scenario

PLAN = dict(code="approach", source="plan", policy_type="gentle_acceleration", speed=25., delay=0.)
KEEP = dict(code="hold", source="plan", policy_type="maintain", speed=24., delay=0.)


def fixture(t=0, rec=1, **changes):
    s = dict(scenario(), a=-.18)
    s.update(changes)
    def car(i, x, y):
        z = dict.fromkeys(ROLES, -1)
        z.update(left_alongside=[], right_alongside=[])
        return dict(recordingId=rec, frame=t, trackId=i, laneletIds=[100 if y == 0 else 101 if y>0 else 102],
                    position_m=[x, y], heading_deg=0., velocity_mps=[24., 0.], speed_mps=24.,
                    acceleration_mps2=s["a"] if i == 0 else 0., length_m=5., width_m=2., neighbors=z)
    fleet = [car(0, 0., 0.), car(1, 10., -3.7), car(2, s["front"]+5., 0.),
             car(3, -s["back"]-5., 0.), car(4, 47., 3.7), car(5, -53., 3.7)]
    fleet[0]["neighbors"].update(front=2, rear=3, left_front=4, left_rear=5, right_front=1)
    return dict(rec=rec, t=t, target=0, ramp=1, front_id=2, rear_id=3, state=s), fleet


def demo(t=0, rec=1, **changes):
    return snapshot(*fixture(t, rec, **changes), simulation=dict(scenario="fixture", seed=42), entries=[])


def records(batch, mode="Y", sent=PLAN):
    ref = batch["snapshot"]["ref"]
    stamp = dict(ref=ref, end=ref["frame"]+25)
    actual = dict(stamp, action=dict(sent, source="executed"), final=True)
    observed = dict(stamp, mode=mode, usable=True, code=sent["code"], source="observed",
                    available_frame=stamp["end"])
    return actual, observed


def two_gaps(p):
    ab = .15 + .70*p
    return dict(p=p, AB=round(ab, 10), BC=.6,
                first="tie" if abs(ab-.6)<1e-12 else "AB" if ab>.6 else "BC",
                pre_action=PLAN["code"], control_benefit=None)


def weighted(arm, values):
    """values: externally supplied opportunity probabilities by feasible response."""
    branches = arm["branches"]
    if not branches:
        return None
    result = 0.
    for z in branches:
        if z["probability"] > 0:
            x = values[z["observation_value"]]
            if not 0 <= x <= 1:
                raise ValueError("invalid conditional probability")
            result += z["probability"] * x
    return result


def run():
    session = PairedSession()
    first = session.forecast(demo(), [PLAN, KEEP])
    trace = []
    for t in (0, 25, 50, 75):
        batch = session.forecast(demo(t), [PLAN, KEEP])
        c = batch["candidates"][0]
        a, o = records(batch)
        e = session.close(batch, PLAN["code"], a, o)
        trace.append(dict(frame=t, before=batch["beliefs"]["M2"],
                          pY={k: arm["branches"][1]["probability"] for k, arm in c["arms"].items()},
                          plan=PLAN["code"], sent_fixture=a["action"]["code"], mode=o["mode"],
                          after=e["audit"]["posterior"], next_policy=None, control_benefit=None))
    # Constructed sensitivity case, selected to straddle the ranking threshold.
    # Repeated states are controlled inputs, not a physically continuous trajectory.
    session.reset()
    switch = []
    for t in (0, 25, 50, 75):
        row, fleet = fixture(t, room=False, dx=19., a=-.23, lf=0.)
        fleet[1]["position_m"][0] = 19.
        fleet[4]["position_m"][0] = 5.
        s = snapshot(row, fleet, simulation=dict(scenario="two_modes", seed=42))
        batch = session.forecast(s, [PLAN])
        candidate = batch["candidates"][0]
        assert candidate["mask"] == [True, True, False, False]
        rankings = {}
        for name, arm in candidate["arms"].items():
            rankings[name] = two_gaps(arm["branches"][1]["probability"])
            assert abs(weighted(arm, {"K":.15,"Y":.85})-rankings[name]["AB"]) < 1e-9
        event = session.close(batch, PLAN["code"], *records(batch))
        switch.append(dict(frame=t, before=batch["beliefs"]["M2"]["posterior"],
                           rankings=rankings, synthetic_mode="Y", after=event["audit"]["posterior"]))
    for filename, result in [("synthetic.json", first), ("checks.json", dict(
            source="synthetic", trace=trace, threshold=9/14,
            selected_sensitivity_case=switch,
            ranking_only=[two_gaps(p) for p in (.30, .55, .75)],
            opportunity_ranking_changes=1, pre_action_changes=0, transitions=2,
            executed_comparisons=0, traffic_benefit=None))]:
        (HERE / filename).write_bytes((json.dumps(result, indent=2, allow_nan=False)+"\n").encode())


if __name__ == "__main__":
    run()
