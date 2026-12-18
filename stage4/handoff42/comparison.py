"""Summarize paired logs without imputing missing decisions or outcomes."""
from collections import Counter

FIELDS = ("ranking", "plan", "executed", "lateral", "outcome")


def compare(event_id, steps, *, finished):
    """Steps share an initial event reference. A higher outcome is better."""
    if not steps or not event_id:
        raise ValueError("empty event")
    times = [s["frame"] for s in steps]
    if times != sorted(set(times)):
        raise ValueError("invalid clock")
    result = dict(event_id=event_id, finished=finished, n_steps=len(steps),
                  first_difference={}, comparison={}, outcome_delta=None)
    for field in FIELDS:
        pairs = [(s["frame"], s["M1"].get(field), s["M2"].get(field)) for s in steps]
        if field == "outcome":
            pairs = pairs[-1:] if finished else []
        known = [(t, a, b) for t, a, b in pairs if a is not None and b is not None]
        different = [t for t, a, b in known if a != b]
        result["first_difference"][field] = min(different, default=None)
        if different:
            status = "different"
        elif not known or len(known) != len(pairs):
            status = "missing"
        else:
            status = "same" if finished else "same_until_cutoff"
        result["comparison"][field] = status
        if field == "outcome" and known:
            _, a, b = known[-1]
            result["outcome_delta"] = b - a
    return result


def summarize(events):
    if len(set(e["event_id"] for e in events)) != len(events):
        raise ValueError("duplicate event")
    delta = [e["outcome_delta"] for e in events if e["outcome_delta"] is not None]
    return dict(n_events=len(events), paired_outcomes=len(delta),
                negative=sum(v < 0 for v in delta), unchanged=sum(v == 0 for v in delta),
                positive=sum(v > 0 for v in delta),
                comparisons={k: dict(Counter(e["comparison"][k] for e in events)) for k in FIELDS})
