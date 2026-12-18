"""4.2 handoff, frozen 4.1 model. No ranking, vehicle execution or control authority."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rev41"))
from response import Online, base, median_angle

WEIGHTS = {f: hashlib.sha256((HERE.parent / f).read_bytes()).hexdigest()
           for f in ("weights.json", "rev41/fit.json")}


def encode(x):
    return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(x):
    return hashlib.sha256(encode(x).encode()).hexdigest()


def identity(s):
    r = s["ref"]
    if s["frame_rate"] != 25 or s["t_seconds"] != r["frame"]/25:
        raise ValueError("clock")
    if r["source"] == "exiD":
        return ("exiD", r["recordingId"], r["target_id"])
    if r["source"] == "simulation":
        return ("simulation", r["scenario"], r["seed"], r["recordingId"], r["target_id"])
    raise ValueError("unknown source")


def action(u):
    if (not isinstance(u["code"], str) or not u["code"] or not u["policy_type"] or
            u["source"] not in ("proxy", "plan", "executed") or
            (u["source"] == "proxy") != (u["policy_type"] == "observed_speed_proxy")):
        raise ValueError("action source")
    if any(type(u[k]) not in (float, int) or not np.isfinite(u[k]) or u[k] < 0
           for k in ("speed", "delay")):
        raise ValueError("speed/delay")
    return {k: u[k] for k in ("code", "speed", "delay")}


def entropy(p):
    return float(-p @ np.log(np.maximum(p, 1e-300)))


def summary(p, count=0, end=None, streak=0):
    return dict(prior=base.PRIOR.tolist(), posterior=p.tolist(), confidence=float(p.max()),
                entropy=entropy(p), mean_deg=float(p @ base.GRID), median_deg=median_angle(p),
                streak=streak, n_updates=count, last_observation_frame=end,
                identified_deg=int(base.GRID[p.argmax()]) if streak >= 3 else None)


def branch_table(m, arm, p, cut):
    if m["status"] == "failure":
        return dict(branches=[], information_nats=None)
    prob = m["probabilities"][int(arm[-1])]
    L = np.array(m["likelihood"])
    rows = []
    for j, mode in enumerate(base.MODES):
        q = prob[j]
        if not m["mask"][j] and q != 0:
            raise ValueError("masked branch")
        post, kl = None, 0.
        if arm != "M0" and q > 0:
            if not np.isclose(q, p @ L[:, j]):
                raise ValueError("marginal mismatch")
            post = p.copy()
            if arm == "M2" and not cut and m["status"] == "choice" and np.ptp(L[:, j]) >= 1e-10:
                post = p * L[:, j] / q
                kl = max(0., float(post @ (np.log(np.maximum(post, 1e-300)) -
                                           np.log(np.maximum(p, 1e-300)))))
            if not np.isclose(post.sum(), 1):
                raise ValueError("invalid posterior")
        rows.append(dict(pre_action_id=m["code"], observation_value=mode, probability=q,
                         posterior_after=None if post is None else post.tolist(),
                         entropy_after=None if post is None else entropy(post),
                         kl_nats=kl, next_policy_ref=None))
    if not np.isclose(sum(prob), 1):
        raise ValueError("invalid branch sum")
    return dict(branches=rows, information_nats=sum(z["probability"]*z["kl_nats"] for z in rows))


def path_slot():
    return dict(status="unchecked", feasible=None, allow_execution=False,
                reason="missing_approach_and_exit", ramp_approach_path=None,
                start_window_s=None, alignment_position_m=None, alignment_speed_mps=None,
                lateral_duration_s=None, abort_or_exit_path=None, rear_holds_speed_checked=False,
                backup_action=None, swept_area_checked=False, downstream_checked=False)


class PairedSession:
    """M0 has no theta, M1 is immutable, only M2 stores evidence."""
    def __init__(self):
        self._live = Online()
        self._counts = {}
        self._available = {}

    def reset(self):
        self._live.reset()
        self._counts.clear()
        self._available.clear()

    def posterior_snapshot(self, s):
        key = identity(s)
        b = self._live.belief
        end = b.end.get(key)
        if end is not None and s["ref"]["frame"] < self._available[key]:
            raise ValueError("posterior contains later evidence")
        streak = b.streak.get(key, (None, 0))[1] if end == s["ref"]["frame"] else 0
        return dict(M0=None, M1=summary(base.PRIOR), M2=summary(
            b.get(key), self._counts.get(key, 0), end, streak))

    def forecast(self, s, candidates):
        beliefs = self.posterior_snapshot(s)
        if not candidates or len({u["code"] for u in candidates}) != len(candidates):
            raise ValueError("empty or duplicate candidate")
        if any(u["source"] == "executed" for u in candidates):
            raise ValueError("execution belongs to close")
        if any(u["source"] == "proxy" for u in candidates) and s["ref"]["source"] != "exiD":
            raise ValueError("proxy belongs to observed data")
        clean = [action(u) for u in candidates]
        models = self._live.forecast(identity(s), s["state"], clean)
        rows = []
        for u, m in zip(candidates, models):
            arms = {}
            for arm, v in beliefs.items():
                p = None if v is None else np.array(v["posterior"])
                arms[arm] = branch_table(m, arm, p, s["state"].get("cut", False))
            rows.append(dict(pre_action={k: u[k] for k in ("code","source","policy_type","speed","delay")},
                             status=m["status"], mask=m["mask"], reasons=m["why"], arms=arms,
                             target_response_paths={k: v["points"] for k, v in m["paths"].items()},
                             path_scope="target_tangent_1s_partial_lateral", ramp=path_slot()))
        batch = dict(schema_version="4.2", model_version="4.1", weights_sha256=WEIGHTS,
                     snapshot=s, beliefs=beliefs, candidates=rows)
        return json.loads(encode(batch | dict(receipt=digest(batch))))

    def close(self, batch, plan_code, actual, observation):
        """Final executed action may differ from plan. The frozen model recomputes it."""
        data = dict(batch)
        receipt = data.pop("receipt")
        if digest(data) != receipt:
            raise ValueError("forecast changed")
        s = batch["snapshot"]
        key = identity(s)
        ref = s["ref"]
        start = ref["frame"]
        plan = next((v["pre_action"] for v in batch["candidates"]
                     if v["pre_action"]["code"] == plan_code), None)
        if plan is None:
            raise ValueError("unknown plan")
        def skip(reason):
            return dict(ref=ref, receipt=receipt, reason=reason, updated=False)
        if ref["source"] != "simulation" or plan["source"] != "plan":
            return skip("proxy_or_recording")
        if not actual or actual.get("final") is not True:
            return skip("missing_execution")
        u = actual.get("action") or {}
        if u.get("source") != "executed" or u.get("policy_type") == "observed_speed_proxy":
            return skip("invalid_source")
        if (not observation or any(x.get("ref") != ref or x.get("end") != start+25
                                   for x in (actual, observation))
                or observation.get("code") != u.get("code")
                or observation.get("source") != "observed"
                or type(observation.get("available_frame")) is not int
                or observation.get("available_frame", -1) < start+25):
            return skip("unaligned")
        if start < self._available.get(key, -1):
            return skip("duplicate_or_overlap")
        if self.posterior_snapshot(s) != batch["beliefs"]:
            return skip("stale_forecast")
        encode([actual, observation])
        mode = observation.get("mode")
        event = self._live.belief.observe(
            key, start, start+25, s["state"], action(plan), action(u), mode, self._live.weights,
            usable=observation.get("usable") is True and not observation.get("forced", False)
            and not observation.get("competing_entry", False))
        updated = event["reason"] == "updated"
        self._available[key] = observation["available_frame"]
        if updated:
            self._counts[key] = self._counts.get(key, 0) + 1
        return dict(ref=ref, receipt=receipt, reason=event["reason"], updated=updated,
                    planned=plan, executed=u, observation=observation, audit=event)
