"""4.1 response and short-history diagnostic interface. No vehicle commands."""
import sys
from pathlib import Path
import json
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import model as base
from interface import Online as Original

W = base.load()


def design(s, u):
    """Finite margins relative to the 4.0 label conditions, using only current inputs."""
    D = 2 + s["v"] * (1.6 if s["kind"] == "truck" else 1.2)
    f = min(0., .1 * (s["front"] - D) + .32 * s["df"] + .4 * s["lead_a"])
    gain = u["speed"] - s["v"] - .5 * s["a"]
    dx = s["dx"] + gain
    brake = (-s["a"] + f - .2) / .12
    opening = (gain - .3) / .7
    return np.array([1., np.clip(brake, -4, 3), np.clip(opening, -4, 2),
                     np.tanh(brake), np.tanh(opening),
                     float(s["front"] > D), np.tanh(min(dx, 65 - dx) / 3),
                     float(s["lane"] == "O"), max(-3., min(0., brake, opening))])


def information(likelihood, prior):
    """Expected reduction of posterior entropy in nats for a single observation."""
    L = np.asarray(likelihood)
    marginal = prior @ L
    ratio = np.divide(L, marginal, out=np.ones_like(L), where=marginal > 0)
    return max(0., float(prior @ (L * np.log(np.maximum(ratio, 1e-300))).sum(1)))


def median_angle(p):
    return int(base.GRID[np.searchsorted(np.cumsum(p), .5)])


class Belief(base.Filter):
    def reset(self):
        super().reset()
        self.streak = {}

    def observe(self, key, start, end, s, plan, executed, obs, weights, *,
                proxy=None, aligned=True, usable=True):
        u = proxy if self.proxy and executed is None else executed
        valid = aligned and end == start + 25 and start >= self.end.get(key, -1)
        before_end = self.end.get(key)
        matrix = weights(s, u) if valid and u is not None else W
        e = super().observe(key, start, end, s, plan, executed, obs, matrix,
                            proxy=proxy, aligned=aligned, usable=usable and not s.get("cut", False))
        p = np.array(e["posterior"])
        winner = int(p.argmax())
        last, count = self.streak.get(key, (None, 0))
        if e["reason"] == "updated" and p[winner] >= .8:
            count = count + 1 if last == winner and before_end == start else 1
            self.streak[key] = (winner, count)
        elif valid and u is not None:
            self.streak.pop(key, None)
            count = 0
        e.update(mean_deg=float(p @ base.GRID), median_deg=median_angle(p),
                 identified_deg=int(base.GRID[winner]) if count >= 3 and e["reason"] == "updated" else None,
                 streak=count, entropy=float(-p @ np.log(np.maximum(p, 1e-300))))
        return e


class Online(Original):
    def __init__(self):
        self.belief = Belief()
        self.beta = np.array(json.loads((HERE / "fit.json").read_text())["beta"])

    def weights(self, s, u):
        # Replace only Y:K log odds. Reuse original mask, costs, other logits and paths.
        x, _ = base.features(s, u)
        w = W.copy()
        z = design(s, u)
        odds = z @ self.beta if z[5] and z[7] else -20.
        w[0, 1] += odds - np.dot(x, W[:, 1] - W[:, 0])
        return w

    def forecast(self, key, state, candidates):
        p = self.belief.get(key)
        out = []
        for u in candidates:
            m = base.predict(state, u, self.weights(state, u), p)
            m["information_nats"] = information(m["likelihood"], p) if (
                m["status"] == "choice" and not state.get("cut", False)) else 0.
            out.append(m)
        return out
