"""Fit joint angles so the hand holds a pen (or other tool) naturally. Writes poses.json."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from hand import Hand

h = Hand()
ops, _ = h.subdiv()
S = np.eye(len(h.V))
for op in ops:
    S = op(S)
S = S.astype(np.float32)

def nz(v):
    return v / np.linalg.norm(v)

def pose_from(x):
    p = {}
    p["finger1-1.R"] = (x[0], x[1], x[2]); p["finger1-2.R"] = (x[3], 0, 0); p["finger1-3.R"] = (x[4], 0, 0)
    p["finger2-1.R"] = (x[5], x[6], 0); p["finger2-2.R"] = (x[7], 0, 0); p["finger2-3.R"] = (0.6 * x[7], 0, 0)
    p["finger3-1.R"] = (x[8], x[9], 0); p["finger3-2.R"] = (x[10], 0, 0); p["finger3-3.R"] = (0.55 * x[10], 0, 0)
    p["finger4-1.R"] = (x[11], 0.04, 0); p["finger4-2.R"] = (x[12], 0, 0); p["finger4-3.R"] = (0.6 * x[12], 0, 0)
    p["finger5-1.R"] = (x[13], 0.10, 0); p["finger5-2.R"] = (x[14], 0, 0); p["finger5-3.R"] = (0.6 * x[14], 0, 0)
    return p

def skin_cage(x):
    return h.skin(pose_from(x))

def seg_dist(P, tip, u, L):
    s = np.clip((P - tip) @ u, 0, L)
    return np.linalg.norm(P - tip - np.outer(s, u), axis=1), (P - tip) @ u

pt = h.pad_index(1, 0.55)
pi = h.pad_index(2, 0.55, 0.25)
pm = h.pad_index(3, 0.45, 1.6)
pads = S[[pt, pi, pm]]
R_PEN, PEN_L = 0.55, 13.0

PRIOR = np.array([0.1, -0.1, 0.0, 0.3, 0.3,  0.55, 0.0, 0.7,  0.95, -0.03, 1.0,  1.2, 1.3, 1.3, 1.35])
PSIG  = np.array([0.6, 0.6, 0.5, 0.45, 0.45, 0.45, 0.2, 0.45, 0.35, 0.12, 0.35,  0.15, 0.15, 0.15, 0.15])
LO    = np.array([-0.9, -1.0, -0.9, -0.3, -0.4, 0.0, -0.35, 0.0, 0.2, -0.15, 0.3, 0.6, 0.7, 0.7, 0.7])
HI    = np.array([ 1.1,  0.9,  0.9,  1.1,  1.2, 1.5,  0.30, 1.6, 1.6,  0.12, 1.7, 1.6, 1.7, 1.7, 1.8])

def residuals(z, cage=None):
    x = z[:15]
    tip = z[15:18]
    az, el = z[18], z[19]
    u = np.array([-np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    cage = skin_cage(x) if cage is None else cage
    P = pads @ cage
    r = []
    d, s = seg_dist(P, tip, u, PEN_L)
    for k, (st, w) in enumerate(((4.6, 6.0), (4.2, 6.0), (5.2, 4.0))):
        r.append((d[k] - R_PEN) * w)
        r.append((s[k] - st) * 0.8)
    # pen rests in the web between thumb and index
    web = 0.5 * (h.head["finger2-1.R"] + h.head["finger1-2.R"]) + np.array([-0.3, 0.3, 1.0])
    dw, sw = seg_dist(web[None], tip, u, PEN_L)
    r.append((dw[0] - R_PEN - 0.35) * 2.0)
    r.append((sw[0] - 9.8) * 0.15)
    # nothing passes through the pen
    dv, sv = seg_dist(cage, tip, u, PEN_L)
    pen = np.maximum(0, R_PEN + 0.02 - dv)
    pen = np.sort(pen)[-60:]
    r.extend(pen * 5.0)
    # writing tip sits below and in front of the fingers
    r.extend((tip - np.array([17.5, 4.0, -6.2])) * np.array([0.10, 0.08, 0.08]))
    # the writing tip shows beyond the fingers when seen from above
    high = cage[cage[:, 2] > tip[2] + 0.3]
    hd = np.linalg.norm(high[:, :2] - tip[:2], axis=1)
    r.extend(np.sort(np.maximum(0, 1.7 - hd))[-25:] * 1.2)
    lowest = cage[:, 2].min()
    r.append(max(0.0, tip[2] - (lowest - 0.35)) * 3.0)  # tip is below every finger
    r.append((el - 0.72) * 0.8)
    r.append((az - 0.35) * 0.6)
    r.extend((x - PRIOR) / PSIG * 0.25)
    return np.array(r)

def lm(z, iters=60):
    lam = 1e-2
    r = residuals(z)
    for it in range(iters):
        J = np.zeros((len(r), len(z)))
        for j in range(len(z)):
            dz = np.zeros_like(z); dz[j] = 1e-4
            J[:, j] = (residuals(z + dz) - r) / 1e-4
        g = J.T @ r
        H = J.T @ J
        while True:
            step = -np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-3), g)
            z2 = z + step
            z2[:15] = np.clip(z2[:15], LO, HI)
            r2 = residuals(z2)
            if r2 @ r2 < r @ r:
                z, r, lam = z2, r2, lam * 0.4
                break
            lam *= 5
            if lam > 1e5:
                return z, r
    return z, r

rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
best = None
for trial in range(8):
    z0 = np.concatenate([PRIOR + rng.normal(0, 0.2, 15), [17.5, 4.0, -6.2], [0.35, 0.75]])
    z0[:15] = np.clip(z0[:15], LO, HI)
    z, r = lm(z0, 40)
    c = r @ r
    cage = skin_cage(z[:15])
    u = np.array([-np.cos(z[19]) * np.cos(z[18]), np.cos(z[19]) * np.sin(z[18]), np.sin(z[19])])
    d, s = seg_dist(pads @ cage, z[15:18], u, PEN_L)
    dv, _ = seg_dist(cage, z[15:18], u, PEN_L)
    print("trial", trial, "cost", round(float(c), 3), "pad d", d.round(2), "s", s.round(2), "min", round(float(dv.min()), 2), flush=True)
    if best is None or c < best[0]:
        best = (c, z, u)
c, z, u = best
pose = pose_from(z[:15])
out = {"pen": {"bones": pose, "tip": z[15:18].tolist(), "dir": u.tolist()}}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "poses.json"), "w"), indent=1,
          default=lambda o: float(o))
print(np.round(z, 2).tolist())
