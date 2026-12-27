"""Settle the handle grip on the scanned hand: start from the grip fitted to the MakeHuman hand and nudge it."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scanhand import ScanHand  # noqa: E402

h = ScanHand()
mh = json.load(open(os.path.join(HERE, "poses.json")))["grip"]
names = [("finger1-1.R", (0, 1, 2)), ("finger1-2.R", (0,)), ("finger1-3.R", (0,))]
for f in (2, 3, 4, 5):
    names += [("finger%d-1.R" % f, (0, 1)), ("finger%d-2.R" % f, (0,)), ("finger%d-3.R" % f, (0,))]
x0 = np.array([mh["bones"][n][i] for n, ids in names for i in ids], float)


def bones(x):
    out, k = {}, 0
    for n, ids in names:
        v = list(mh["bones"][n])
        for i in ids:
            v[i] = x[k]
            k += 1
        out[n] = tuple(v)
    return out


R_H = 1.45
pads = [h.pad_index(f, 0.55, 0.0) for f in (1, 2, 3, 4, 5)]
mids = [h.pad_index(f, 0.15, 0.0) for f in (2, 3, 4, 5)]
bi = {f: [h.names.index("finger%d-%d.R" % (f, k)) for k in (1, 2, 3)] for f in (1, 2, 3, 4, 5)}
touch = []
for f, ks in ((1, (2, 3)), (2, (2, 3)), (3, (2, 3)), (4, (2, 3)), (5, (2, 3))):
    for k in ks:
        touch.append((f, np.where(h.W[:, h.names.index("finger%d-%d.R" % (f, k))] > 0.6)[0]))
fingers = np.where(h.W[:, sum(bi.values(), [])].sum(axis=1) > 0.5)[0]
c0 = np.array(mh["anchor"], float)
a0 = np.arctan2(mh["axis"][0], mh["axis"][1])


def res(z):
    x, c, yaw = z[:len(x0)], z[len(x0):-1], z[-1]
    axis = np.array([np.sin(yaw), np.cos(yaw), 0.0])
    V = h.mush(h.skin(bones(x)))

    def radial(P):
        d = P - c
        return np.linalg.norm(d - np.outer(d @ axis, axis), axis=1)

    r = []
    rad = radial(V)
    for f, idx in touch:                        # every finger segment rests against the handle
        r.append((np.sort(rad[idx])[:12].mean() - R_H - 0.05) * (3.0 if f > 1 else 2.0))
    near = np.abs((V - c) @ axis) < 5.0
    pen = np.where(near, np.maximum(0, R_H - 0.15 - radial(V)), 0)
    r.extend(np.sort(pen)[-90:] * 3.0)
    r.extend((x - x0) * 0.7)
    r.extend((c - c0) * 0.25)
    r.append((yaw - a0) * 2.0)
    return np.array(r)


def lm(z, iters=40):
    lam = 1e-2
    r = res(z)
    for _ in range(iters):
        J = np.zeros((len(r), len(z)))
        for j in range(len(z)):
            dz = np.zeros_like(z)
            dz[j] = 1e-4
            J[:, j] = (res(z + dz) - r) / 1e-4
        g, H = J.T @ r, J.T @ J
        while True:
            z2 = z - np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-3), g)
            r2 = res(z2)
            if r2 @ r2 < r @ r:
                z, r, lam = z2, r2, lam * 0.4
                break
            lam *= 5
            if lam > 1e5:
                return z, r
    return z, r


z, r = lm(np.concatenate([x0, c0, [a0]]))
V = h.mush(h.skin(bones(z[:len(x0)])))
c, yaw = z[len(x0):-1], z[-1]
axis = np.array([np.sin(yaw), np.cos(yaw), 0.0])
d = V - c
rad = np.linalg.norm(d - np.outer(d @ axis, axis), axis=1)
print("cost", round(float(r @ r), 2), "segment radius", np.array([np.sort(rad[i])[:12].mean() for _, i in touch]).round(2),
      "anchor", c.round(2), "angle change", round(float(np.abs(z[:len(x0)] - x0).max()), 2))
p = os.path.join(HERE, "poses_scan.json")
out = json.load(open(p))
out.pop("grip_mh", None)
out["grip"] = {"bones": bones(z[:len(x0)]), "anchor": c.tolist(), "axis": axis.tolist()}
json.dump(out, open(p, "w"), indent=1)
