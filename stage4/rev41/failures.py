"""Post-hoc counts distinguishing initial brake from sustained speed loss."""
from collections import Counter
import json
import numpy as np
from replay import OUT, save


def check(split):
    out = {"miss": Counter(), "false_alarm": Counter()}
    with (OUT / (split + "_audit.jsonl")).open() as f:
        for line in f:
            row = json.loads(line)
            event = row["new"]
            m = event["forecast"]
            if m["status"] == "failure" or event["obs"] == "?":
                continue
            pred = np.argmax(m["probabilities"][2]) == 1
            if pred == (event["obs"] == "Y"):
                continue
            c = out["false_alarm" if pred else "miss"]
            r = row["row"]
            s, u, z = r["state"], r["proxy"], r["future"][-1]
            c["n"] += 1
            c["a_below_minus_02"] += int(s["a"] < -.2)
            c["predicted_gain_above_03"] += int(u["speed"] - s["v"] - .5*s["a"] > .3)
            c["speed_drop_above_02"] += int(z["v"] - s["v"] < -.2)
            c["actual_gain_above_03"] += int(z["ramp"][0] - z["xy"][0] - s["dx"] > .3)
    return out


if __name__ == "__main__":
    save("failures", {s: check(s) for s in ("E2", "E3")})
