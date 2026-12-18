"""Local-only observed rosters. Publish counts and checksums, never per-track rows."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import pandas as pd
from jsonschema import Draft202012Validator
from adapter import PairedSession, HERE, encode
from snapshot import actor, snapshot, proxy, ROLES
from extract import DIR, SPLIT, LANES

OUT = Path("work/s42")


def frames(rec, wanted):
    meta = pd.read_csv(DIR / f"{rec:02}_recordingMeta.csv").iloc[0]
    assert meta.recordingId == rec and meta.frameRate == 25
    cols = "recordingId frame trackId xCenter yCenter heading xVelocity yVelocity length width lonVelocity lonAcceleration laneletId leftAlongsideId rightAlongsideId".split()
    df = pd.read_csv(DIR / f"{rec:02}_tracks.csv", usecols=cols+list(ROLES.values()),
                     dtype={k: str for k in cols[-3:]}, keep_default_na=False)
    assert not df.duplicated(["trackId","frame"]).any()
    # Previous frame and current frame only. Do not read the future cut labels.
    sub = df[df.frame.isin(set(wanted) | {f-1 for f in wanted})]
    lanes = LANES[int(meta.locationId)]
    def lane(z):
        a = set(map(int, str(z).split(";")))
        return "".join(c for c, group in zip("ROL", lanes) if group & a)
    frames_at = {int(t): part for t, part in sub.groupby("frame")}
    for t in sorted(wanted):
        prev = {q.trackId: lane(q.laneletId) for q in frames_at[t-1].itertuples()} if t-1 in frames_at else {}
        fleet, events = [], []
        for q in frames_at[t].itertuples():
            fleet.append(actor(q))
            if prev.get(q.trackId) == "L" and "O" in lane(q.laneletId):
                events.append((t, q.trackId))
        yield t, fleet, events if prev else None


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    input_path = Path("work/s4/E1.jsonl")
    by_rec = defaultdict(lambda: defaultdict(list))
    for row in map(json.loads, input_path.open()):
        by_rec[row["rec"]][row["t"]].append(row)
    assert set(by_rec) <= set(SPLIT["E1"])
    session = PairedSession()
    counts = Counter(unresolved_raw_links=0)
    validated = set()
    validator = Draft202012Validator(json.loads((HERE/"forecast.schema.json").read_bytes()))
    local = OUT / "snapshots.jsonl"
    with local.open("wb") as w:
        for rec in SPLIT["E1"]:
            for t, fleet, events in frames(rec, by_rec[rec]):
                for row in by_rec[rec][t]:
                    s = snapshot(row, fleet, entries=events)
                    counts["queries"] += 1
                    roster = {a["trackId"] for a in fleet}
                    counts["id_zero_frames_with_query"] += 0 in roster
                    for k in ROLES:
                        i = s["actor_ids"][k]
                        if i >= 0 and i not in roster:
                            counts["unresolved_raw_links"] += 1
                    counts["raw_vs_projected_front"] += s["actor_ids"]["front"] != row["front_id"]
                    counts["raw_vs_projected_rear"] += s["actor_ids"]["rear"] != row["rear_id"]
                    counts["current_entry_frames_with_query"] += bool(events)
                    counts["alongside"] += bool(s["actor_ids"]["left_alongside"] or s["actor_ids"]["right_alongside"])
                    u = proxy(row)
                    batch = session.forecast(s, [u])
                    status = batch["candidates"][0]["status"]
                    counts[status] += 1
                    if (rec, status) not in validated:
                        validator.validate(batch)
                        validated.add((rec, status))
                    assert session.close(batch, u["code"], None, None)["reason"] == "proxy_or_recording"
                    w.write((encode(dict(snapshot=s, proxy=u))+"\n").encode())
    assert counts["queries"] == sum(len(g) for d in by_rec.values() for g in d.values())
    result = dict(split="E1", counts=counts, recordings=len(SPLIT["E1"]),
                  validated_record_status_examples=len(validated),
                  with_queries=sum(bool(d) for d in by_rec.values()),
                  input_sha256=hashlib.sha256(input_path.read_bytes()).hexdigest(),
                  private_sha256=hashlib.sha256(local.read_bytes()).hexdigest())
    print(result)
    (HERE/"audit.json").write_bytes((json.dumps(result, indent=2)+"\n").encode())


if __name__ == "__main__":
    run()
