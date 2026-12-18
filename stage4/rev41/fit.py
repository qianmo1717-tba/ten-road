"""E1-only fit and recording-out diagnostics. No E2/E3 reads."""
import hashlib, json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from response import HERE, base, design


def fit(x, y):
    penalty = np.ones(x.shape[1])
    penalty[0] = 0
    def objective(b):
        z = x @ b
        return (np.logaddexp(0., z).sum() - y @ z + .5 * (b * penalty) @ b,
                x.T @ (expit(z) - y) + penalty * b)
    res = minimize(objective, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B",
                   options={"ftol": 1e-13})
    assert res.success, res.message
    return res.x


def main():
    src = Path("work/s4/E1.jsonl")
    data = []
    for r in map(json.loads, src.open()):
        k, _ = base.labels(r)
        s, u = r["state"], r["proxy"]
        why, _ = base.screen(s, u)
        if k in ("K", "Y") and not why["K"] and not why["Y"]:
            data.append((r["rec"], design(s, u), int(k == "Y")))
    rec, x, y = map(np.array, zip(*data))
    p = np.zeros(len(y))
    for a in np.unique(rec):
        h = rec != a
        p[~h] = expit(x[~h] @ fit(x[h], y[h]))
    result = dict(beta=fit(x, y).round(10).tolist(), E1_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                  n=len(y), positives=int(y.sum()), records=len(np.unique(rec)),
                  binary_oof_05=dict(tp=int(y[p >= .5].sum()), predicted=int(sum(p >= .5))),
                  binary_oof_brier=float(np.mean((p - y)**2)))
    print(result)
    (HERE / "fit.json").write_bytes((json.dumps(result, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
