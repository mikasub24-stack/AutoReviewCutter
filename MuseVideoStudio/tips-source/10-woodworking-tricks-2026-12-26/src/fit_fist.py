"""A closed fist round a handle: the fingers curl alike (so the hand stays natural), then the handle is
seated inside them. Writes the "grip" pose."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scanhand import ScanHand  # noqa: E402

h = ScanHand()
R_H = float(sys.argv[1]) if len(sys.argv) > 1 else 1.3


def bones(x):
    mcp, pip, dip, t1x, t1y, t1z, t2, t3 = x
    out = {"finger1-1.R": (t1x, t1y, t1z), "finger1-2.R": (t2, 0, 0), "finger1-3.R": (t3, 0, 0)}
    for f, more, spread in ((2, -0.06, -0.03), (3, 0.0, 0.0), (4, 0.04, 0.03), (5, 0.10, 0.08)):
        out["finger%d-1.R" % f] = (mcp + more, spread, 0)
        out["finger%d-2.R" % f] = (pip, 0, 0)
        out["finger%d-3.R" % f] = (dip, 0, 0)
    return out


natural = np.array([1.15, 1.35, 0.75, 0.45, -0.25, 0.45, 0.35, 0.25])
touch = []
for f in (2, 3, 4):
    for k in (1, 2, 3):
        touch.append(np.where(h.W[:, h.names.index("finger%d-%d.R" % (f, k))] > 0.75)[0])
touch += [np.where(h.W[:, h.names.index("finger1-%d.R" % k)] > 0.75)[0] for k in (2, 3)]
thumb_tip = h.pad_index(1, 0.8, 0.0)
index_mid = h.pad_index(2, 0.2, 0.0)


MID_Y = float(np.mean([h.mush(h.skin(bones(natural)))[h.pad_index(f, 0.3, 0.0)][1] for f in (2, 3, 4, 5)]))


def seat(c, yaw):
    """The point of the handle's axis that lies across the middle of the palm, and the axis direction."""
    axis = np.array([np.sin(yaw), np.cos(yaw), 0.0])
    return c + axis * (MID_Y - c[1]) / axis[1], axis


def res(z):
    x, yaw = z[:8], z[11]
    c, axis = seat(z[8:11], yaw)
    V = h.mush(h.skin(bones(x)))
    d = V - c
    rad = np.linalg.norm(d - np.outer(d @ axis, axis), axis=1)
    r = [(np.sort(rad[i])[:14].mean() - R_H - 0.05) * 1.6 for i in touch]
    near = np.abs(d @ axis) < 5.0
    pen = np.where(near, np.maximum(0, R_H - 0.1 - rad), 0)
    r.extend(np.sort(pen)[-120:] * 0.6)
    r.extend((x - natural) * np.array([2.0, 2.0, 2.0, 1.0, 1.0, 1.0, 1.5, 1.5]))
    r.append(yaw)
    r.append((np.linalg.norm(V[thumb_tip] - V[index_mid]) - 1.8) * 0.6)      # the thumb closes onto the fingers
    return np.array(r)


def lm(z, iters=60):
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


V0 = h.mush(h.skin(bones(natural)))
c0 = np.mean([V0[h.pad_index(f, 0.5, 0.0)] for f in (2, 3, 4)], axis=0) * 0.5 + np.mean(
    [V0[h.pad_index(f, 0.05, 0.0)] for f in (2, 3, 4)], axis=0) * 0.5
best = None
for off in ((0, 0, 0), (-1.0, 0, 0.5), (1.0, 0, -0.5), (2.5, 0, -1.0)):
    z, r = lm(np.concatenate([natural, c0 + off, [0.0]]))
    print("start", off, "cost", round(float(r @ r), 2))
    if best is None or r @ r < best[1] @ best[1]:
        best = (z, r)
z, r = best
V = h.mush(h.skin(bones(z[:8])))
c, axis = seat(z[8:11], z[11])
d = V - c
rad = np.linalg.norm(d - np.outer(d @ axis, axis), axis=1)
inside = rad[np.abs(d @ axis) < 5.0]
print("cost", round(float(r @ r), 2), "radius", np.array([np.sort(rad[i])[:14].mean() for i in touch]).round(2),
      "pose", z[:8].round(2), "anchor", c.round(2), "yaw", round(float(z[11]), 2),
      "deepest", round(float(R_H - inside.min()), 2), "buried", int((inside < R_H - 0.25).sum()))
p = os.path.join(HERE, "poses_scan.json")
out = json.load(open(p))
out["fist"] = {"bones": bones(z[:8]), "anchor": c.tolist(), "axis": axis.tolist()}
json.dump(out, open(p, "w"), indent=1)
