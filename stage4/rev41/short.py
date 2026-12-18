"""Matched information experiment. Candidate ranking is for simulation only."""
import json
from pathlib import Path
import numpy as np
from response import Online, base, information
from evaluate import scenario, action
from replay import save, OUT

H = (3, 6, 10, 15, 30)


def describe(P, truth, t):
    seq = P[:, :t]
    p = seq[:, -1]
    most = seq.argmax(2)
    high = np.where(seq.max(2) >= .8, most, -1)
    hits = ((high[:, 2:] >= 0) & (high[:, 2:] == high[:, 1:-1])
            & (high[:, 2:] == high[:, :-2]))
    ix = hits.argmax(1)
    called = hits.any(1)
    right = called & (high[np.arange(len(truth)), ix] == truth)
    wrong = called & ~right
    angle = base.GRID[truth]
    cdf = p.cumsum(1)
    error = abs(p @ base.GRID - angle)
    cov = (((cdf < .025).sum(1) <= truth) & ((cdf < .975).sum(1) >= truth))
    stats = dict(n=len(truth), MAE=float(error.mean()),
                 median_MAE=float(abs(base.GRID[(cdf < .5).sum(1)] - angle).mean()),
                 coverage=float(cov.mean()), correct=int(right.sum()), wrong=int(wrong.sum()),
                 unknown=int(sum(~called)), median_s=float(np.median(ix[right]+3)) if right.any() else None)
    return stats, error


def original():
    logs = Path("work/s4/simulation.jsonl")
    P = np.array([json.loads(line)["audit"]["posterior"] for line in logs.open()]).reshape(300, 30, 3)
    return {t: describe(P, np.arange(300) % 3, t)[0] for t in H}


def experiment(n=3000):
    # Evaluate the three candidate likelihoods only once per state.
    online = Online()
    actions = [action(str(v), float(v)) for v in (20, 24, 28)]
    truth = np.arange(n) % 3
    L = np.empty((n, 30, 3, 3, 4))
    pick = np.empty((n, 30), int)
    noise = np.empty((n, 30))
    for i in range(n):
        rng = np.random.default_rng(65101+i)
        for t in range(30):
            s = dict(scenario(), dx=float(rng.uniform(0, 17)), a=float(rng.uniform(-.65, .65)),
                     lateral=float(rng.uniform(-.4, 1.4)), vy=float(rng.uniform(-.35, 1.)))
            pick[i, t] = rng.integers(3)
            noise[i, t] = rng.random()
            L[i, t] = [p["likelihood"] for p in online.forecast(("test", i, 1), s, actions)]
    idx = np.arange(n)
    results = {"original": original()}
    for mismatch in [0., .3]:
        data = {}
        errors = []
        for name in ["random", "information"]:
            p = np.tile(base.PRIOR, (n, 1))
            seq, choices, responses = [], [], []
            for t in range(30):
                ell = L[:, t]
                marginal = (p[:, None, :, None] * ell).sum(2)
                ratio = ell / np.maximum(marginal[:, :, None, :], 1e-300)
                mi = (p[:, None, :, None] * ell * np.log(np.maximum(ratio, 1e-300))).sum((2, 3))
                if t == 0:
                    np.testing.assert_allclose(mi[0], [information(x, p[0]) for x in ell[0]])
                c = pick[:, t] if name == "random" else mi.argmax(1)
                chosen = ell[idx, c]
                generation = (1-mismatch)*chosen[idx, truth] + mismatch*chosen.mean(1)
                obs = (generation.cumsum(1) <= noise[:, t, None]).sum(1)
                p = p * chosen[idx, :, obs]
                p /= p.sum(1, keepdims=True)
                seq.append(p)
                choices.append(c)
                responses.append(obs)
            P = np.stack(seq, axis=1)
            np.savez_compressed(OUT/f"short_{mismatch}_{name}.npz", post=P, truth=truth,
                                action=np.array(choices).T, obs=np.array(responses).T)
            data[name] = {t: describe(P, truth, t)[0] for t in H}
            data[name]["by_theta6"] = {int(a): describe(P[truth == i], truth[truth == i], 6)[0]
                                        for i, a in enumerate(base.GRID)}
            errors.append(describe(P, truth, 6)[1])
        d = errors[1] - errors[0]
        # Paired bootstrap within balanced truth strata.
        ids = np.random.default_rng(64000).integers(n//3, size=(2000, 3, n//3))
        avg = d[ids*3 + np.arange(3)[None, :, None]].mean((1, 2))
        data["delta_MAE6"] = [float(d.mean()), *np.percentile(avg, [2.5, 97.5]).tolist()]
        print(mismatch, data["delta_MAE6"], data["random"][6], data["information"][6])
        results[str(mismatch)] = data
    save("short", results)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    experiment()
