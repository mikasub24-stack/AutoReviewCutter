"""Fit the other hand poses: flat press, grab a board from above, fist on a handle."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "posefit.py")).read().split("def seg_dist")[0])

def lm(res, z, lo, hi, iters=45):
    lam = 1e-2
    r = res(z)
    for _ in range(iters):
        J = np.zeros((len(r), len(z)))
        for j in range(len(z)):
            dz = np.zeros_like(z); dz[j] = 1e-4
            J[:, j] = (res(z + dz) - r) / 1e-4
        g = J.T @ r
        H = J.T @ J
        while True:
            step = -np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-3), g)
            z2 = np.clip(z + step, lo, hi)
            r2 = res(z2)
            if r2 @ r2 < r @ r:
                z, r, lam = z2, r2, lam * 0.4
                break
            lam *= 5
            if lam > 1e5:
                return z, r
    return z, r

pads5 = S[[h.pad_index(f, 0.6, 0.0) for f in (1, 2, 3, 4, 5)]]
mids = {f: h.pad_index(f, 0.3, 0.0) for f in (2, 3, 4, 5)}

def solve(res, z0, lo, hi, trials=5, seed=1):
    rng = np.random.default_rng(seed)
    best = None
    for t in range(trials):
        z = np.clip(z0 + rng.normal(0, 0.15, len(z0)) * (t > 0), lo, hi)
        z, r = lm(res, z, lo, hi)
        if best is None or r @ r < best[0]:
            best = (r @ r, z)
    return best

LOA = np.array([-0.9, -1.1, -1.0, -0.5, -0.5, -0.1, -0.35, 0.0, -0.1, -0.2, 0.0, -0.1, 0.0, -0.1, 0.0])
HIA = np.array([ 1.2,  1.0,  1.0,  1.2,  1.3,  1.6,  0.45, 1.7, 1.6,  0.2, 1.7, 1.6, 1.7, 1.6, 1.8])

# ---- grab a flat strip (width 8 cm) from above: thumb on one edge, fingers on the other
def grab_res(z):
    x, c = z[:15], z[15:18]
    cage = skin_cage(x)
    P = pads5 @ cage
    r = []
    half = 4.35
    want = [c + [0.0, half, 0.0], c + [1.2, -half, 0.0], c + [0.2, -half, 0.0], c + [-1.0, -half - 0.2, 0.3]]
    for k, w in enumerate((3.0, 2.0, 2.5, 0.7)):
        r.extend((P[k] - want[k]) * w * 0.5)
    # the board (a box under the fingers) must not be pierced
    top = c[2] + 0.55
    inside = (np.abs(cage[:, 1] - c[1]) < 4.0) & (cage[:, 2] < top)
    r.extend(np.sort(np.where(inside, top - cage[:, 2], 0))[-30:] * 1.5)
    prior = np.array([0.0, 0.2, 0.2, 0.1, 0.2, 0.7, 0.2, 0.6, 0.7, -0.05, 0.6, 0.8, 0.6, 0.9, 0.6])
    r.extend((x - prior) * 0.45)
    r.append((c[2] + 6.0) * 0.25)
    r.append((c[0] - 12.0) * 0.1)
    return np.array(r)

# ---- fist around a handle that runs across the palm
R_H = 1.55
def grip_res(z):
    x, c = z[:15], z[15:18]
    yaw = z[18]
    axis = np.array([np.sin(yaw), np.cos(yaw), 0.0])
    cage = skin_cage(x)
    r = []
    P = pads5 @ cage
    M = cage[[mids[f] for f in (2, 3, 4, 5)]]
    for k, f in enumerate((2, 3, 4, 5)):
        for pt, w in ((P[f - 1], 2.0), (M[k], 1.4)):
            d = pt - c
            r.append((np.linalg.norm(d - axis * (d @ axis)) - R_H) * w)
    d = P[0] - c
    r.append((np.linalg.norm(d - axis * (d @ axis)) - R_H - 0.2) * 1.5)
    r.append((d @ axis - 2.6) * 0.6)
    rel = cage - c
    ax = rel @ axis
    dist = np.linalg.norm(rel - np.outer(ax, axis), axis=1)
    pen = np.where(np.abs(ax) < 5.5, np.maximum(0, R_H - 0.12 - dist), 0)
    r.extend(np.sort(pen)[-60:] * 2.5)
    prior = np.array([0.3, -0.2, 0.3, 0.4, 0.5, 1.1, 0.0, 1.2, 1.15, 0.0, 1.3, 1.2, 1.3, 1.2, 1.25])
    r.extend((x - prior) * 0.5)
    r.extend((c - np.array([9.5, -0.3, -3.6])) * 0.35)
    r.append(yaw * 0.8)
    return np.array(r)

out = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "poses.json")))

cost, z = solve(grab_res, np.array([0.0, 0.2, 0.2, 0.1, 0.2, 0.7, 0.2, 0.6, 0.7, -0.05, 0.6, 0.8, 0.6, 0.9, 0.6, 12, 0, -6.0]),
                np.concatenate([LOA, [-20, -20, -20]]), np.concatenate([HIA, [30, 20, 20]]))
print("grab", round(float(cost), 2), np.round(z[15:], 2), np.round(pads5 @ skin_cage(z[:15]) - z[15:18], 1).tolist())
out["grab"] = {"bones": pose_from(z[:15]), "anchor": z[15:18].tolist()}

cost, z = solve(grip_res, np.array([0.3, -0.2, 0.3, 0.4, 0.5, 1.1, 0.0, 1.2, 1.15, 0.0, 1.3, 1.2, 1.3, 1.2, 1.25, 9.5, -0.3, -3.6, 0.0]),
                np.concatenate([LOA, [-20, -20, -20, -0.6]]), np.concatenate([HIA, [30, 20, 20, 0.6]]))
print("grip", round(float(cost), 2), np.round(z[15:], 2))
yaw = z[18]
out["grip"] = {"bones": pose_from(z[:15]), "anchor": z[15:18].tolist(), "axis": [float(np.sin(yaw)), float(np.cos(yaw)), 0.0]}

flat = np.array([-0.15, 0.1, 0.1, 0.05, 0.1, 0.16, 0.04, 0.18, 0.18, -0.01, 0.2, 0.22, 0.22, 0.28, 0.25])
cage = skin_cage(flat)
P = pads5 @ cage
out["flat"] = {"bones": pose_from(flat), "anchor": [float(P[1:3, 0].mean()), float(P[1:3, 1].mean()), float(cage[:, 2].min())]}
point = np.array([0.3, -0.3, 0.2, 0.5, 0.5, 0.08, 0.0, 0.08, 1.15, -0.02, 1.35, 1.25, 1.4, 1.3, 1.45])
cage = skin_cage(point)
P = pads5 @ cage
out["point"] = {"bones": pose_from(point), "anchor": [float(P[1, 0] + 0.4), float(P[1, 1]), float(P[1, 2] - 0.4)]}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "poses.json"), "w"), indent=1, default=float)
