"""Exploratory one-step candidate comparison. Never executes an action or updates belief."""
import json
import numpy as np
from response import Online
from replay import OUT, save


def probe(split):
    live = Online()
    gains = {}
    order = {}
    with (OUT / (split + "_audit.jsonl")).open() as f:
        for line in f:
            z = json.loads(line)
            e, r = z["new"], z["row"]
            key = tuple(e["target_key"])
            order[key] = order.get(key, 0) + 1
            if order[key] > 6:
                continue
            # Include all queries, even if later censored. Use pre-window belief only.
            live.belief.by_id[key] = np.array(e["before"])
            u = r["proxy"]
            candidates = [dict(u, speed=max(0., u["speed"]+d), code=str(d)) for d in (0, -1, 1)]
            preds = live.forecast(key, r["state"], candidates)
            np.testing.assert_allclose(preds[0]["probabilities"], e["forecast"]["probabilities"])
            gains.setdefault(key, []).append([m["information_nats"] for m in preds])
    a = np.array([rows for rows in gains.values() if len(rows) == 6])
    cur = a[:, :, 0].sum(1)
    best = a.max(2).sum(1)
    return dict(n=len(a), mean_sum_actual_proxy=float(cur.mean()), mean_sum_best=float(best.mean()),
                median_sum_gain=float(np.median(best - cur)),
                unchanged=int(sum(abs(best - cur) < 1e-10)),
                chosen_counts=np.bincount(a.argmax(2).ravel(), minlength=3).tolist())


if __name__ == "__main__":
    result = {k: probe(k) for k in ["E2", "E3"]}
    print(result)
    save("probe", result)
