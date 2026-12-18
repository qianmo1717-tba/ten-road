"""Join a frozen query to the complete observed frame. No look-ahead fields."""
import math
import json

ROLES = dict(front="leadId", rear="rearId", left_front="leftLeadId", left_rear="leftRearId",
             right_front="rightLeadId", right_rear="rightRearId")
FIELDS = "v a kind front df lead_a back db lf lb dlf dlb dx lateral vy width lane room half".split()


def ids(raw):
    return [] if raw is None or str(raw) == "" else [int(x) for x in str(raw).split(";")]


def actor(q):
    return dict(recordingId=int(q.recordingId), frame=int(q.frame), trackId=int(q.trackId), laneletIds=ids(q.laneletId),
                position_m=[q.xCenter, q.yCenter], heading_deg=q.heading,
                velocity_mps=[q.xVelocity, q.yVelocity], speed_mps=q.lonVelocity,
                acceleration_mps2=q.lonAcceleration, length_m=q.length, width_m=q.width,
                neighbors={**{k: int(getattr(q, v)) for k, v in ROLES.items()},
                           "left_alongside": ids(q.leftAlongsideId),
                           "right_alongside": ids(q.rightAlongsideId)})


def snapshot(row, fleet, *, simulation=None, entries=None):
    """fleet: exact-frame actor records. entries: known (frame, vehicle) events only."""
    rid, t, target, ramp = (row[k] for k in ("rec", "t", "target", "ramp"))
    if any(type(i) is not int or i < 0 for i in (rid, t, target, ramp)) or target == ramp:
        raise ValueError("identity")
    source = "simulation" if simulation is not None else "exiD"
    if simulation is not None and (not isinstance(simulation.get("scenario"), str)
                                   or not simulation["scenario"] or type(simulation.get("seed")) is not int):
        raise ValueError("simulation identity")
    if any(a['recordingId'] != rid or a['frame'] != t for a in fleet):
        raise ValueError('wrong frame')
    actors = {a["trackId"]: a for a in fleet}
    if len(actors) != len(fleet) or min(actors, default=-1) < 0 or {target, ramp} - actors.keys():
        raise ValueError("incomplete or duplicate actor keys")
    b = actors[target]
    vx, vy = b["velocity_mps"]
    speed = math.hypot(vx, vy)
    if speed <= 0:
        raise ValueError("target tangent undefined")
    def gap(i):
        if i not in actors:
            return None
        a = actors[i]
        dx, dy = (x-y for x, y in zip(a["position_m"], b["position_m"]))
        return abs((dx*vx+dy*vy)/speed) - .5*(a["length_m"]+b["length_m"])
    state = {k: row["state"][k] for k in FIELDS}
    state.update({k: row["state"][k] for k in ("automatic", "cut", "throttle") if k in row["state"]})
    neighbors = b["neighbors"]
    ref = dict(source=source, recordingId=rid, frame=t, target_id=target, ramp_id=ramp,
               front_id=row["front_id"], rear_id=row["rear_id"])
    if simulation is not None:
        ref.update(scenario=simulation["scenario"], seed=simulation["seed"])
    known = [dict(frame=f, trackId=i) for f, i in (entries or []) if f <= t]
    data = dict(ref=ref, frame_rate=25, t_seconds=t/25, time_origin="recording_frame_0",
                lane=state["lane"], state=state, roster=[actors[k] for k in sorted(actors)],
                actor_ids=neighbors, gaps_m={k: gap(neighbors[k]) for k in ROLES},
                competing_entries=known, entries_checked=entries is not None)
    return json.loads(json.dumps(data, allow_nan=False))


def proxy(row):
    u = row["proxy"]
    return dict(code=u["code"], speed=u["speed"], delay=u["delay"],
                source="proxy", policy_type="observed_speed_proxy")
