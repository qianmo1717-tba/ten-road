"""Paired comparisons. Local logs contain private observations and must stay ignored."""
import json, hashlib
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
from response import HERE, base, Online, Belief, W
from evaluate import metrics, fp
from extract import SPLIT
from external import OUT, RECS

NAMES = ["old0", "old1", "old2", "new0", "new1", "new2"]


def save(name, obj):
    (HERE / (name + ".json")).write_bytes((json.dumps(
        obj, allow_nan=False, separators=(",", ":")) + "\n").encode())


def paired(g, y, p, records):
    group = np.array([g == r for r in records], int)
    idx = np.random.default_rng(64000).integers(len(records), size=(2000, len(records)))
    def delta(a, b, denom):
        n = group @ denom.astype(float)
        v = group @ ((a - b) * denom)
        d = n[idx].sum(1)
        boots = v[idx].sum(1)[d > 0] / d[d > 0]
        if not n.sum():
            return None
        return [float(v.sum()/n.sum()), *np.percentile(boots, [2.5, 97.5]).tolist(), len(boots)]
    loss = -np.log(np.maximum(p[np.arange(len(y)), :, y], 1e-9))
    top = p.argmax(2)
    result = {"Y_recall": delta((top[:, 5] == 1)*1., (top[:, 2] == 1)*1., y == 1),
              "FPR": delta((top[:, 5] == 1)*1., (top[:, 2] == 1)*1., y != 1)}
    for a, b in [(5, 2), (5, 4), (5, 3), (2, 1)]:
        result[NAMES[a] + "-" + NAMES[b]] = delta(loss[:, a], loss[:, b], y >= 0)
    return result, loss


def replay(split):
    src = (OUT if split == "E3" else Path("work/s4")) / (split + ".jsonl")
    records = RECS if split == "E3" else SPLIT[split]
    old, new, online = base.Filter(proxy=True), Belief(proxy=True), Online()
    counts, reasons, tags, windows, updates = (Counter() for _ in range(5))
    targets = defaultdict(list)
    examples = {}
    rows, paths = [], []
    with (OUT / (split + "_audit.jsonl")).open("w") as log:
        for r in map(json.loads, src.open()):
            key = (r["rec"], r["target"])
            s, u, t = r["state"], r["proxy"], r["t"]
            windows[key] += 1
            k, tag = base.labels(r)
            tags[k + "_" + tag] += 1
            a, b = [f.observe(key, t, t+25, s, None, None, k, w, proxy=u,
                              usable=tag != "constrained") for f, w in [(old, W), (new, online.weights)]]
            assert a["forecast"]["mask"] == b["forecast"]["mask"]
            assert b["reason"] not in ("unaligned", "duplicate_or_overlap")
            reasons[b["reason"]] += 1
            log.write(json.dumps(dict(row=r, tag=tag, old=a, new=b), allow_nan=False)+"\n")
            if windows[key] <= 6:
                updates[key] += int(b["reason"] == "updated")
                if b["identified_deg"] is not None:
                    targets[key].append(b["identified_deg"])
            m = b["forecast"]
            if m["status"] == "failure":
                counts["failed"] += 1
                counts["known_failed"] += int(k != "?")
                continue
            p = np.array(a["forecast"]["probabilities"] + m["probabilities"])
            assert np.allclose(p.sum(1), 1) and not p[:, ~np.array(m["mask"])].any()
            if tag != "target_censored":
                xy = np.array([q["xy"] for q in r["future"]])
                errors = {}
                for mode, path in m["paths"].items():
                    d = np.linalg.norm(np.array(path["points"], object)[:, 1:3].astype(float) - xy, axis=1)
                    errors[mode] = [d.mean(), d[-1]]
                paths.append([errors[base.MODES[i]] for i in p.argmax(1)] +
                             [np.min(list(errors.values()), axis=0)])
            if k == "?":
                continue
            y = base.MODES.index(k)
            rows.append((y, p, [r["rec"], windows[key], s["kind"] == "truck", tag == "constrained", r["site"]]))
            if (y == 1) != (p[5].argmax() == 1):
                typ = "miss" if y == 1 else "false_alarm"
                if typ not in examples or abs(p[5, 1] - (y == 1)) > examples[typ]["error"]:
                    examples[typ] = dict(label=k, tag=tag, kind=s["kind"], error=abs(p[5, 1] - (y == 1)),
                                         oldY=p[2, 1], newY=p[5, 1])
    y, p, g = map(np.array, zip(*rows))
    ci, loss = paired(g[:, 0], y, p, records)
    def group(h):
        if not h.any():
            return {"n": 0}
        return dict(n=int(h.sum()), nll=loss[h].mean(0).tolist(),
                    Y=[fp(y[h], p[h, i].argmax(1)) | dict(
                        trueY=int(sum(y[h] == 1)), hit=int(sum((y[h] == 1) & (p[h, i].argmax(1) == 1))))
                       for i in (2, 5)])
    groups = {"first6": g[:, 1] <= 6, "later": g[:, 1] > 6, "truck": g[:, 2] == 1,
              "other": g[:, 2] == 0, "constrained": g[:, 3] == 1,
              "truck_limited": (g[:, 2] == 1) & (g[:, 3] == 1)}
    groups.update({f"site{i}": g[:, 4] == i for i in np.unique(g[:, 4])})
    groups.update({m: y == i for i, m in enumerate(base.MODES)})
    summaries = {}
    errors = np.mean(paths, axis=0)
    for i, name in enumerate(NAMES):
        summ = metrics(y, p[:, i])[0]
        summ["ADE_FDE"] = errors[i].tolist()
        summaries[name] = summ
    if split == "E2":
        reference = json.loads((HERE.parent / "results/holdout.json").read_text())
        for i in range(3):
            for name in ("NLL", "Brier", "ECE", "matrix"):
                np.testing.assert_allclose(summaries[NAMES[i]][name], reference["models"][i][name], atol=1e-12, rtol=0)
    six = [q for q in windows if windows[q] >= 6]
    result = dict(input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                  source_sha256=hashlib.sha256(src.with_suffix(".inputs").read_bytes()).hexdigest(),
                  queries=sum(windows.values()), targets=len(windows), counts=counts, updates=reasons, labels=tags,
                  unresolved=sum(v for k, v in tags.items() if k.startswith("?")),
                  six=dict(n=len(six), updates=Counter(updates[q] for q in six),
                           classified=sum(q in targets for q in six), any_first6=len(targets)),
                  models=summaries, ci=ci, groups={k: group(h) for k, h in groups.items()},
                  records={r: group(g[:, 0] == r) for r in records},
                  n_paths=len(paths), best=errors[-1].tolist(), examples=examples)
    save(split, result)
    print(split, ci, result["six"])
    for name, s in summaries.items():
        print(name, s["matrix"][1], s["falseY"], s["NLL"], s["Brier"], s["ECE"])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    for split in ["E2", "E3"]:
        replay(split)
