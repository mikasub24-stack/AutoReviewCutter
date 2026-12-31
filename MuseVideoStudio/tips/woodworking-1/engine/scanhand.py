"""A posable hand made from a photographic scan of a real man's right hand.

Scan: "Male Hand" by Lassi Kaukonen (sketchfab.com/thesidekick), CC BY 4.0,
https://sketchfab.com/3d-models/26b30d91fa114254a8defeca49042434 (rigged, re-posed and colour-graded here).

The scan is given a skeleton at its own joints, skinned, and first re-posed to the rest pose of the
MakeHuman rig, so every pose in poses.json means the same thing for both hands.
"""
import os

import numpy as np
from PIL import Image, ImageFilter

from hand import Hand, _norm, _rot

SCAN = os.environ.get("SCAN_ASSETS", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "scan"))
SCALE = 1.07

# joints picked on the scan seen from above (scan frame, cm): knuckle, middle joint, last joint, tip
JOINTS = {
    1: [(-6.3, 0.9), (-4.25, 4.3), (-2.35, 6.45), (-0.8, 8.05)],
    2: [(-1.1, 1.5), (2.7, 3.3), (5.05, 4.05), (6.95, 4.6)],
    3: [(-1.15, -0.7), (3.45, 0.2), (6.25, 0.62), (8.05, 0.95)],
    4: [(-1.45, -2.5), (2.6, -2.55), (5.2, -2.65), (7.2, -2.4)],
    5: [(-1.9, -4.05), (1.4, -4.95), (3.05, -5.4), (4.45, -5.45)],
}
WRIST = (-8.3, -1.5)
RADIUS = {1: 1.25, 2: 1.0, 3: 1.0, 4: 0.95, 5: 0.85}


def _zmid(V, F, x, y, lean=0.12):
    """Middle of the hand's thickness under (x, y), a little toward the back where the bones run."""
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    for r in (0.0, 0.25, 0.5, 0.9, 1.4):
        zs = []
        for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
            px, py = x + dx, y + dy
            d = (B[:, 1] - C[:, 1]) * (A[:, 0] - C[:, 0]) + (C[:, 0] - B[:, 0]) * (A[:, 1] - C[:, 1])
            d = np.where(np.abs(d) < 1e-12, 1e-12, d)
            b0 = ((B[:, 1] - C[:, 1]) * (px - C[:, 0]) + (C[:, 0] - B[:, 0]) * (py - C[:, 1])) / d
            b1 = ((C[:, 1] - A[:, 1]) * (px - C[:, 0]) + (A[:, 0] - C[:, 0]) * (py - C[:, 1])) / d
            b2 = 1 - b0 - b1
            hit = (b0 >= -1e-9) & (b1 >= -1e-9) & (b2 >= -1e-9)
            zs += list(b0[hit] * A[hit, 2] + b1[hit] * B[hit, 2] + b2[hit] * C[hit, 2])
        if len(zs) >= 2:
            lo, hi = min(zs), max(zs)
            return lo + (hi - lo) * (0.5 + lean)
    raise ValueError("no surface under %r" % ((x, y),))


def _weld(V, F, UV):
    """Join the vertices the texture seams split; keep the texture coordinates per triangle corner."""
    key = np.round(V, 3)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    return V[first], inv[F], UV[F]


def _loop(F, nv, UVf):
    """One step of Loop subdivision: (new faces, operator on positions, number of vertices, new corner UVs)."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    ev, inv, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    nf, ne = len(F), len(ev)
    fe = inv.reshape(3, nf).T                                    # edges (01, 12, 20) of each face
    opp = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])            # corner opposite each of those edges
    boundary = count == 1
    bnd_v = np.zeros(nv, bool)
    bnd_v[ev[boundary].ravel()] = True
    val = np.zeros(nv)
    np.add.at(val, ev.ravel(), 1)

    def op(X):
        wing = np.zeros((ne,) + X.shape[1:], X.dtype)
        np.add.at(wing, inv, X[opp])
        ends = X[ev[:, 0]] + X[ev[:, 1]]
        odd = ends * 0.375 + wing * 0.125
        odd[boundary] = ends[boundary] * 0.5
        ring = np.zeros((nv,) + X.shape[1:], X.dtype)
        np.add.at(ring, ev[:, 0], X[ev[:, 1]])
        np.add.at(ring, ev[:, 1], X[ev[:, 0]])
        n = np.maximum(val, 3)
        beta = np.where(n > 3, 3.0 / (8.0 * n), 3.0 / 16.0)
        shape = (-1,) + (1,) * (X.ndim - 1)
        even = X * (1 - n * beta).reshape(shape) + ring * beta.reshape(shape)
        if bnd_v.any():
            br = np.zeros_like(ring)
            be = ev[boundary]
            np.add.at(br, be[:, 0], X[be[:, 1]])
            np.add.at(br, be[:, 1], X[be[:, 0]])
            even[bnd_v] = 0.75 * X[bnd_v] + 0.125 * br[bnd_v]
        return np.concatenate([even, odd]).astype(X.dtype)

    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    ab, bc, ca = nv + fe[:, 0], nv + fe[:, 1], nv + fe[:, 2]
    nF = np.stack([np.stack([a, ab, ca], 1), np.stack([ab, b, bc], 1), np.stack([ca, bc, c], 1),
                   np.stack([ab, bc, ca], 1)], 1).reshape(-1, 3)
    ua, ub, uc = UVf[:, 0], UVf[:, 1], UVf[:, 2]
    uab, ubc, uca = (ua + ub) / 2, (ub + uc) / 2, (uc + ua) / 2
    nUV = np.stack([np.stack([ua, uab, uca], 1), np.stack([uab, ub, ubc], 1), np.stack([uca, ubc, uc], 1),
                    np.stack([uab, ubc, uca], 1)], 1).reshape(-1, 3, 2)
    return nF, op, nv + ne, nUV


class ScanHand(Hand):
    def __init__(self):
        target = Hand()                                          # the MakeHuman rig whose rest pose we take
        d = np.load(os.path.join(SCAN, "scan_raw.npz"))
        V, F, UVf = _weld(d["V"], d["F"], d["uv"])
        joints = {f: [np.array([x, y, _zmid(V, F, x, y, 0.12 if k < 3 else 0.0)]) for k, (x, y) in
                      enumerate(JOINTS[f])] for f in JOINTS}
        wrist = np.array([WRIST[0], WRIST[1], _zmid(V, F, *WRIST)])
        conv = lambda p: (p - wrist) * SCALE
        V = conv(V)
        joints = {f: [conv(p) for p in js] for f, js in joints.items()}

        self.names = list(target.names)
        self.parent = dict(target.parent)
        head, tail = {}, {}
        for f in range(1, 6):
            for k in range(3):
                n = "finger%d-%d.R" % (f, k + 1)
                head[n], tail[n] = joints[f][k], joints[f][k + 1]
        head["wrist.R"], tail["wrist.R"] = np.zeros(3), 0.3 * joints[3][0]
        for k in range(1, 5):
            n = "metacarpal%d.R" % k
            head[n], tail[n] = 0.3 * joints[k + 1][0], joints[k + 1][0]
        head["lowerarm02.R"], tail["lowerarm02.R"] = np.array([-4.0, 0, 0]), np.zeros(3)
        head["lowerarm01.R"], tail["lowerarm01.R"] = np.array([-8.0, 0, 0]), np.array([-4.0, 0, 0])
        self.head, self.tail = head, tail

        # ---- weights: nearest bone, then smoothed over the surface
        def segd(a, b):
            ab = b - a
            t = np.clip((V - a) @ ab / (ab @ ab), 0, 1)
            return np.linalg.norm(V - a - t[:, None] * ab, axis=1)

        fingers = ["finger%d-%d.R" % (f, k) for f in range(1, 6) for k in (1, 2, 3)]
        dist = [segd(head[n], tail[n] + (0.6 * _norm(tail[n] - head[n]) if n.endswith("-3.R") else 0)) -
                RADIUS[int(n[6])] for n in fingers]
        palm = [segd(np.zeros(3), joints[f][0]) - 1.7 for f in (2, 3, 4, 5)]
        palm.append(segd(np.zeros(3), joints[1][0]) - 1.7)
        palm.append(segd(np.array([-9.0, 0, 0]), np.zeros(3)) - 3.0)
        dist.append(np.min(palm, axis=0))
        owner = np.argmin(np.stack(dist, 1), axis=1)
        W = np.zeros((len(V), len(self.names)))
        root = self.names.index("wrist.R")
        for i, n in enumerate(fingers):
            W[owner == i, self.names.index(n)] = 1
        W[owner == len(fingers), root] = 1
        V0, F, UVf, W, self.tint = _forearm(V, F, UVf, W)        # a long bare forearm, out of frame
        V = V0
        edges = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)
        deg = np.zeros(len(V))
        np.add.at(deg, edges.ravel(), 1)
        for _ in range(14):
            acc = np.zeros_like(W)
            np.add.at(acc, edges[:, 0], W[edges[:, 1]])
            np.add.at(acc, edges[:, 1], W[edges[:, 0]])
            W = 0.4 * W + 0.6 * acc / deg[:, None]
        W /= W.sum(axis=1, keepdims=True)
        self.V, self.W, self.F, self.UVf = V, W, F, UVf

        # ---- delta mush: the scan's own surface detail, carried on a smoothed version of each pose
        self._edges, self._deg = edges, np.maximum(deg, 1)
        src = np.concatenate([edges[:, 0], edges[:, 1]])
        dst = np.concatenate([edges[:, 1], edges[:, 0]])
        first = np.zeros(len(V), int)
        first[src[::-1]] = dst[::-1]
        self._first = first
        S0 = self._smooth(V0)
        self._delta = np.einsum("vij,vi->vj", self._frames(S0), V0 - S0)
        self._subdiv = None
        self._pads = {}

        # ---- re-pose to the MakeHuman rest pose, bone by bone from the knuckles out
        G = {n: np.eye(4) for n in self.names}
        for f in range(1, 6):
            for k in (1, 2, 3):
                n = "finger%d-%d.R" % (f, k)
                p = self.parent[n]
                Gp = G[p] if p in G else np.eye(4)
                h = Gp[:3, :3] @ head[n] + Gp[:3, 3]
                cur = _norm(Gp[:3, :3] @ (tail[n] - head[n]))
                want = _norm(target.tail[n] - target.head[n])
                axis = np.cross(cur, want)
                ang = np.arctan2(np.linalg.norm(axis), cur @ want)
                R = _rot(axis, ang) if np.linalg.norm(axis) > 1e-9 else np.eye(3)
                M = np.eye(4)
                M[:3, :3], M[:3, 3] = R, h - R @ h
                G[n] = M @ Gp
        T = np.stack([G[n] for n in self.names])
        Mv = np.einsum("vb,bij->vij", W, T[:, :3, :])
        self.V = np.einsum("vij,vj->vi", Mv[:, :, :3], V) + Mv[:, :, 3]
        for n in fingers:
            self.head[n] = G[n][:3, :3] @ head[n] + G[n][:3, 3]
            self.tail[n] = G[n][:3, :3] @ tail[n] + G[n][:3, 3]
        for k in range(1, 5):
            self.tail["metacarpal%d.R" % k] = self.head["finger%d-1.R" % (k + 1)]

    # ---------------------------------------------------------------- subdivision
    def subdiv(self):
        if self._subdiv is None:
            F, nv, UVf, ops = self.F, len(self.V), self.UVf, []
            for _ in range(2):
                F, op, nv, UVf = _loop(F, nv, UVf)
                ops.append(op)
            self._subdiv = (ops, F)
            self.uv_fine = UVf
        return self._subdiv

    def _smooth(self, X, iterations=24):
        a, b = self._edges[:, 0], self._edges[:, 1]
        n = len(X)
        for _ in range(iterations):
            acc = np.stack([np.bincount(a, X[b, k], n) + np.bincount(b, X[a, k], n) for k in range(3)], axis=1)
            X = 0.4 * X + 0.6 * acc / self._deg[:, None]
        return X

    def _frames(self, X):
        """Per-vertex frame (columns: tangent, bitangent, normal)."""
        F = self.F
        fn = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
        vn = np.stack([sum(np.bincount(F[:, j], fn[:, k], len(X)) for j in range(3)) for k in range(3)], axis=1)
        vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
        t = X[self._first] - X
        t -= vn * np.sum(t * vn, axis=1, keepdims=True)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
        return np.stack([t, np.cross(vn, t), vn], axis=2)

    def mush(self, P):
        S = self._smooth(P)
        return S + np.einsum("vij,vj->vi", self._frames(S), self._delta)

    def positions(self, pose):
        ops, tris = self.subdiv()
        P = self.mush(self.skin(pose))
        for op in ops:
            P = op(P)
        return P

    def nails(self):
        """Flag per fine vertex: 1 on the nail plates."""
        ops, _ = self.subdiv()
        flag = np.zeros(len(self.V))
        for f in range(1, 6):
            n = "finger%d-3.R" % f
            d, up, fx = self.bone_axes(n)
            h, t = self.head[n], self.tail[n]
            L = np.linalg.norm(t - h)
            cand = np.where(self.W[:, self.names.index(n)] > 0.5)[0]
            rel = self.V[cand] - h
            ax = rel @ d / L
            rad = rel - np.outer(rel @ d, d)
            rr = np.linalg.norm(rad, axis=1) + 1e-9
            flag[cand[(ax > 0.35) & (ax < 1.15) & (rad @ up / rr > 0.55) & (np.abs(rad @ fx) / rr < 0.75)]] = 1
        for op in ops:
            flag = op(flag)
        return flag

    def rest(self):
        """Rest position per fine vertex (wrist at the origin, fingers toward +x, back of the hand +z)."""
        ops, _ = self.subdiv()
        V = self.V.copy()
        for op in ops:
            V = op(V)
        return V

    def shades(self):
        """Brightness per fine vertex (breaks up the repeated forearm texture)."""
        ops, _ = self.subdiv()
        t = self.tint
        for op in ops:
            t = op(t)
        return t


def _forearm(V, F, UVf, W, rings=30, step=1.15, reach=2.3):
    """Carry the open end of the scan on toward the elbow, reusing its own forearm photograph back and forth."""
    edge = {}
    for f in range(len(F)):
        for j in range(3):
            a, b = F[f, j], F[f, (j + 1) % 3]
            edge[(a, b)] = (f, j)
    border = [(a, b) for (a, b) in edge if (b, a) not in edge]
    loop = np.unique([a for a, _ in border])
    c = V[loop].mean(0)
    V, W, F, UVf = list(V), list(W), list(F), list(UVf)
    tint = [1.0] * len(V)
    rng = np.random.default_rng(11)
    index = {a: [a] for a in loop}
    for k in range(1, rings + 1):
        f = k / rings
        grow = 1.0 + 0.42 * np.sin(min(1.0, f * 1.35) * np.pi / 2)
        flat = min(1.0, k / 3)
        shade = 1.0 + 0.035 * np.sin(k * 0.9) + 0.02 * np.sin(k * 2.3 + 1.0)
        for a in loop:
            p = V[a]
            q = np.array([p[0] * (1 - flat) + c[0] * flat - k * step,
                          c[1] + (p[1] - c[1]) * grow, c[2] + (p[2] - c[2]) * grow])
            index[a].append(len(V))
            V.append(q)
            W.append(W[a])
            tint.append(shade + 0.025 * (rng.random() - 0.5))

    def tri(x):                                                  # 0 -> 1 -> 0, so the photograph mirrors
        return 1.0 - abs((x % 2.0) - 1.0)

    # toward the hand in texture units, taken square to each border edge so it stays on the forearm's patch
    into = {}
    for a, b in border:
        f0, j = edge[(a, b)]
        ua, ub, uc = UVf[f0][j], UVf[f0][(j + 1) % 3], UVf[f0][(j + 2) % 3]
        t = (ub - ua) / (np.linalg.norm(ub - ua) + 1e-12)
        n = np.array([-t[1], t[0]])
        if n @ (uc - ua) < 0:
            n = -n
        per_cm = np.linalg.norm(ub - ua) / (np.linalg.norm(V[b] - V[a]) + 1e-9)
        for v in (a, b):
            into.setdefault(v, []).append(n * per_cm * reach)
    mean_into = np.mean([x for v in into.values() for x in v], axis=0)
    into = {v: 0.5 * np.mean(x, axis=0) + 0.5 * mean_into for v, x in into.items()}
    vs = np.array([UVf[edge[(a, b)][0]][(edge[(a, b)][1] + i) % 3][1] for a, b in border for i in (0, 1)])
    mid, squeeze = 0.5 * (vs.min() + vs.max()), 0.548 / max(0.548, vs.max() - vs.min())

    def own(uv, k):                                              # draw the strip in, clear of the neighbouring islands
        w = min(1.0, k / 4)
        return np.array([uv[0], uv[1] + (mid + (uv[1] - mid) * squeeze - uv[1]) * w])

    for a, b in border:
        f0, j = edge[(a, b)]
        ua, ub = UVf[f0][j], UVf[f0][(j + 1) % 3]
        for k in range(rings):
            s0, s1 = tri(k * step / reach), tri((k + 1) * step / reach)
            a0, a1, b0, b1 = index[a][k], index[a][k + 1], index[b][k], index[b][k + 1]
            F.append(np.array([b0, a0, a1]))
            UVf.append(np.array([own(ub + into[b] * s0, k), own(ua + into[a] * s0, k), own(ua + into[a] * s1, k + 1)]))
            F.append(np.array([b0, a1, b1]))
            UVf.append(np.array([own(ub + into[b] * s0, k), own(ua + into[a] * s1, k + 1),
                                 own(ub + into[b] * s1, k + 1)]))
    return np.array(V), np.array(F), np.array(UVf), np.array(W), np.array(tint)


def skin_texture(size=2048):
    """The scan's photograph, enlarged, sharpened and warmed to a light tan."""
    im = Image.open(os.path.join(SCAN, "male_tex_padded.png")).convert("RGB").resize((size, size), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(0.8)).filter(ImageFilter.UnsharpMask(radius=2.6, percent=55, threshold=1))
    a = np.asarray(im, np.float32)
    rng = np.random.default_rng(4)
    grain = np.asarray(Image.fromarray((rng.random((size // 2, size // 2)) * 255).astype(np.uint8)).resize(
        (size, size), Image.BICUBIC), np.float32) / 255.0 - 0.5
    a = a * (1.0 + 0.09 * grain[..., None])                      # pores the photograph is too small to hold
    a = 255.0 * (np.clip(a, 0, 255) / 255.0) ** 0.90              # lift the shadowed creases a little
    a *= np.array([0.93, 0.85, 0.77], np.float32)
    mean = a.reshape(-1, 3).mean(0)
    grey = a @ np.array([0.30, 0.59, 0.11], np.float32)
    a = grey[..., None] + (a - grey[..., None]) * 0.90            # a touch less red
    mean = a.reshape(-1, 3).mean(0)
    a = mean + (a - mean) * 1.04
    # the scan's own lighting left a few hollows nearly black: bring those patches back toward skin
    soft = np.asarray(Image.fromarray(np.clip(a @ np.array([0.30, 0.59, 0.11], np.float32), 0, 255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(size / 90)), np.float32)
    level = float(mean @ np.array([0.30, 0.59, 0.11]))
    gain = np.clip(0.82 * level / np.maximum(soft, 1.0), 1.0, 1.9)
    a = a * gain[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def relief(tex):
    """Creases and folds read from the photograph: a height map, high-pass of its brightness."""
    g = tex.convert("L")
    fine = np.asarray(g.filter(ImageFilter.GaussianBlur(1.5)), np.float32)
    coarse = np.asarray(g.filter(ImageFilter.GaussianBlur(14)), np.float32)
    return np.clip((fine - coarse) / 60.0, -1, 1)
