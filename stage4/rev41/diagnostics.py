"""Post-hoc fixed-design information diagnostic and calibration plot."""
import json
from collections import defaultdict
import numpy as np
from replay import HERE, OUT, save


def enumerate_choices(events, version):
    # Rows are joint masses of each observable sequence and the three latent classes.
    mass = np.ones((1, 3)) / 3
    for row in events:
        event = row[version]
        if event["reason"] != "updated":
            continue
        L = np.array(event["forecast"]["likelihood"])
        mass = (mass[:, None, :] * L.T[None, :, :]).reshape(-1, 3)
        mass = mass[mass.sum(1) > 0]
    assert np.isclose(mass.sum(), 1)
    p = mass.sum(1)
    posterior = mass / p[:, None]
    info = (mass * np.log(np.maximum(3 * posterior, 1e-300))).sum()
    return np.array([info, mass.max(1).sum(), p[posterior.max(1) >= .8].sum()])


def diagnostics(split):
    sample = defaultdict(list)
    with (OUT / (split + "_audit.jsonl")).open() as f:
        for line in f:
            z = json.loads(line)
            key = tuple(z["new"]["target_key"])
            if len(sample[key]) < 6:
                sample[key].append(z)
    six = [seq for seq in sample.values() if len(seq) == 6]
    out = dict(n=len(six))
    for name in ["old", "new"]:
        a = np.array([enumerate_choices(seq, name) for seq in six])
        out[name] = dict(mean_nats=a[:, 0].mean(), median_nats=np.median(a[:, 0]),
                         expected_MAP_accuracy=a[:, 1].mean(), prob_max_ge_08=a[:, 2].mean())
    return out


def calibration():
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 390" width="760" height="390">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="sans-serif" fill="#213148" font-size="13">']
    for x, label, c in [(225, "4.0 M2", "#a65020"), (405, "4.1 M2", "#036976")]:
        svg.append(f'<circle cx="{x}" cy="20" r="5" fill="{c}"/><text x="{x+13}" y="25">{label}</text>')
    for x, split in [(58, "E2"), (436, "E3")]:
        data = json.loads((HERE / (split + ".json")).read_text())
        svg.append(f'<text x="{x}" y="47" font-size="16">{split}   n = {data["models"]["new2"]["n"]}</text>')
        for i in range(6):
            a, b = x + i*54, 332 - i*54
            svg.append(f'<path d="M{x} {b}h270 M{a} 62v270" stroke="#d8e0e7"/>')
            svg.append(f'<text x="{a}" y="352" text-anchor="middle">{i/5:.1f}</text>')
            svg.append(f'<text x="{x-9}" y="{b+5}" text-anchor="end">{i/5:.1f}</text>')
        svg.append(f'<path d="M{x} 332l270 -270" stroke="#8193a8" stroke-dasharray="5 4"/>')
        for name, color in [("old2", "#a65020"), ("new2", "#036976")]:
            for _, n, conf, acc in data["models"][name]["bins"]:
                svg.append(f'<circle cx="{x+270*conf}" cy="{332-270*acc}" r="{3+min(5,n**.25)}" '
                           f'fill="{color}" fill-opacity=".62"><title>{name}, n={n}</title></circle>')
    svg.append('<text x="380" y="380" text-anchor="middle">Mean confidence</text>'
               '<text transform="translate(14 200) rotate(-90)" text-anchor="middle">Accuracy</text></g></svg>')
    (HERE / "calibration.svg").write_bytes(("\n".join(svg)+"\n").encode())


if __name__ == "__main__":
    calibration()
    d = {split: diagnostics(split) for split in ("E2", "E3")}
    save("information", d)
    print(d)
