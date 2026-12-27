"""A posable right hand built from the CC0 MakeHuman base mesh.

Canonical hand frame (cm): origin at the wrist, +x toward the fingers, +z out of
the back of the hand, +y toward the thumb side.
"""
import json
import os
import numpy as np

ASSETS = os.environ.get("HAND_ASSETS", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "hand"))

FINGERS = {1: "thumb", 2: "index", 3: "middle", 4: "ring", 5: "little"}


def _load_obj():
    verts, faces, groups = [], [], []
    group = None
    with open(os.path.join(ASSETS, "base.obj")) as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append([float(t) for t in line.split()[1:4]])
            elif line.startswith("g "):
                group = line.split()[1]
            elif line.startswith("f "):
                faces.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
                groups.append(group)
    return np.array(verts, float) * 10.0, faces, groups


def _rot(axis, ang):
    a = axis / (np.linalg.norm(axis) + 1e-12)
    x, y, z = a
    c, s = np.cos(ang), np.sin(ang)
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def _norm(v):
    return v / (np.linalg.norm(v) + 1e-12)


class Hand:
    def __init__(self):
        V, faces, groups = _load_obj()
        rig = json.load(open(os.path.join(ASSETS, "rig.default.json")))
        bones = rig.get("bones", rig)
        weights = json.load(open(os.path.join(ASSETS, "weights.default.json")))["weights"]

        group_verts = {}
        for f, g in zip(faces, groups):
            group_verts.setdefault(g, set()).update(f)

        def joint(spec):
            if spec.get("strategy") == "CUBE":
                return V[sorted(group_verts[spec["cube_name"]])].mean(axis=0)
            return V[spec["vertex_indices"]].mean(axis=0)

        names = ["lowerarm01.R", "lowerarm02.R", "wrist.R"]
        names += ["metacarpal%d.R" % i for i in range(1, 5)]
        names += ["finger%d-%d.R" % (i, j) for i in range(1, 6) for j in (1, 2, 3)]
        self.names = names
        head = {n: joint(bones[n]["head"]) for n in names}
        tail = {n: joint(bones[n]["tail"]) for n in names}
        self.parent = {n: (bones[n].get("parent") if bones[n].get("parent") in names else None) for n in names}

        # canonical frame
        wrist = head["wrist.R"]
        fwd = _norm(head["finger3-1.R"] - wrist)
        side = head["finger2-1.R"] - head["finger5-1.R"]
        side = _norm(side - fwd * side.dot(fwd))  # toward thumb side
        dorsal = _norm(np.cross(fwd, side))
        # make sure "dorsal" points out of the back of the hand: the thumb tip sits palm-side
        if (tail["finger1-3.R"] - wrist).dot(dorsal) > 0:
            dorsal = -dorsal
            side = -side
        R = np.stack([fwd, np.cross(dorsal, fwd), dorsal])
        conv = lambda p: (np.asarray(p) - wrist) @ R.T
        self.head = {n: conv(head[n]) for n in names}
        self.tail = {n: conv(tail[n]) for n in names}
        allV = conv(V)

        # weights for the whole right arm; keep vertices that mostly belong to hand bones
        nv = len(V)
        W = np.zeros((nv, len(names)))
        total = np.zeros(nv)
        for bone, lst in weights.items():
            if not lst:
                continue
            arr = np.array(lst)
            idx = arr[:, 0].astype(int)
            total[idx] += arr[:, 1]
            if bone in names:
                W[idx, names.index(bone)] += arr[:, 1]
        own = W.sum(axis=1) / np.maximum(total, 1e-9)
        keep = (own > 0.97) & (allV[:, 0] > -11.0)
        body_faces = [f for f, g in zip(faces, groups) if g == "body" and all(keep[i] for i in f)]
        used = sorted(set(i for f in body_faces for i in f))
        remap = {v: k for k, v in enumerate(used)}
        self.V = allV[used]
        W = W[used]
        self.W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-9)
        self.F = np.array([[remap[i] for i in f] for f in body_faces])
        self._subdiv = None
        self._pads = {}
        self._color = self._paint()

    # ---------------------------------------------------------------- posing
    def bone_axes(self, n):
        d = _norm(self.tail[n] - self.head[n])
        up = np.array([0.0, 0.0, 1.0])
        if n.startswith("finger1"):
            # the thumb's nail faces sideways and up in the rest pose
            up = _norm(np.array([0.0, 0.75, 0.65]))
        up = _norm(up - d * up.dot(d))
        flex = np.cross(up, d)
        return d, up, _norm(flex)

    def transforms(self, pose):
        """pose: {bone: (flex, spread, twist)} in radians -> 4x4 per bone."""
        G = {}

        def get(n):
            if n in G:
                return G[n]
            flex, spread, twist = pose.get(n, (0.0, 0.0, 0.0))
            d, up, fx = self.bone_axes(n)
            R = _rot(up, spread) @ _rot(fx, flex) @ _rot(d, twist)
            h = self.head[n]
            M = np.eye(4)
            M[:3, :3] = R
            M[:3, 3] = h - R @ h
            p = self.parent[n]
            G[n] = get(p) @ M if p else M
            return G[n]

        return [get(n) for n in self.names]

    def skin(self, pose, pts=None, W=None):
        pts = self.V if pts is None else pts
        W = self.W if W is None else W
        T = np.stack(self.transforms(pose))  # (B,4,4)
        M = np.einsum("vb,bij->vij", W, T[:, :3, :])
        return np.einsum("vij,vj->vi", M[:, :, :3], pts) + M[:, :, 3]

    def pad_index(self, finger, along=0.62, side=0.0):
        """Rest-pose vertex index on the palm side of a finger's last bone."""
        key = (finger, along, side)
        if key not in self._pads:
            n = "finger%d-3.R" % finger
            d, up, fx = self.bone_axes(n)
            h, t = self.head[n], self.tail[n]
            L = np.linalg.norm(t - h)
            bi = self.names.index(n)
            cand = np.where(self.W[:, bi] > 0.5)[0]
            rel = self.V[cand] - h
            ax = rel @ d / L
            target_dir = _norm(-up + fx * side)
            rad = rel - np.outer(rel @ d, d)
            score = rad @ target_dir - np.abs(ax - along) * 2.5
            self._pads[key] = cand[np.argmax(score)]
        return self._pads[key]

    # ---------------------------------------------------------------- appearance
    def _paint(self):
        """Per-vertex colour (linear RGB) plus a nail flag."""
        V = self.V
        base = np.array([0.52, 0.29, 0.19])
        col = np.tile(base, (len(V), 1))
        nail = np.zeros(len(V))
        for f in range(1, 6):
            n = "finger%d-3.R" % f
            d, up, fx = self.bone_axes(n)
            h, t = self.head[n], self.tail[n]
            L = np.linalg.norm(t - h)
            bi = self.names.index(n)
            cand = np.where(self.W[:, bi] > 0.6)[0]
            rel = V[cand] - h
            ax = rel @ d / L
            rad = rel - np.outer(rel @ d, d)
            rr = np.linalg.norm(rad, axis=1) + 1e-9
            updot = rad @ up / rr
            lat = np.abs(rad @ fx) / rr
            isnail = (ax > 0.36) & (ax < 1.12) & (updot > 0.55) & (lat < 0.78)
            nail[cand[isnail]] = 1.0
            # warmer fingertips
            tip = np.clip((ax - 0.35) / 0.6, 0, 1)
            col[cand] = col[cand] * (1 - 0.35 * tip[:, None]) + np.array([0.55, 0.24, 0.18]) * (0.35 * tip[:, None])
        # redder, slightly darker knuckles on the back of the hand
        for n in self.names:
            if not n.startswith("finger"):
                continue
            h = self.head[n]
            d2 = np.sum((V - (h + np.array([0, 0, 0.8]))) ** 2, axis=1)
            k = np.exp(-d2 / 0.75) * (V[:, 2] > h[2])
            col = col * (1 - 0.45 * k[:, None]) + np.array([0.40, 0.17, 0.12]) * (0.45 * k[:, None])
        # the palm is lighter and pinker than the back
        palm = np.clip((-V[:, 2] - 0.2) / 1.2, 0, 1)
        col = col * (1 - 0.6 * palm[:, None]) + np.array([0.62, 0.35, 0.26]) * (0.6 * palm[:, None])
        col[nail > 0.5] = np.array([0.58, 0.27, 0.23])
        return np.concatenate([col, nail[:, None]], axis=1)

    # ---------------------------------------------------------------- subdivision
    def subdiv(self):
        """Two levels of Catmull-Clark as a sparse linear operator on the cage."""
        if self._subdiv is None:
            nv = len(self.V)
            F = self.F
            ops = []
            for _ in range(2):
                F, op, nv = _catmull_clark(F, nv)
                ops.append(op)
            tris = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
            self._subdiv = (ops, tris)
        return self._subdiv

    def mesh(self, pose):
        """Return (positions, rest positions, colours, triangles) of the smooth hand."""
        ops, tris = self.subdiv()
        P = self.skin(pose)
        rest = self.V
        C = self._color
        for op in ops:
            P = op(P)
            rest = op(rest)
            C = op(C)
        return P, rest, C, tris


def _catmull_clark(F, nv):
    nf = len(F)
    edges = {}
    fe = np.zeros((nf, 4), int)
    ef = []
    ev = []
    for i, f in enumerate(F):
        for k in range(4):
            a, b = int(f[k]), int(f[(k + 1) % 4])
            key = (a, b) if a < b else (b, a)
            j = edges.get(key)
            if j is None:
                j = len(ev)
                edges[key] = j
                ev.append(key)
                ef.append([])
            ef[j].append(i)
            fe[i, k] = j
    ne = len(ev)
    ev = np.array(ev)
    boundary_e = np.array([len(x) == 1 for x in ef])
    f0 = np.array([x[0] for x in ef])
    f1 = np.array([x[1] if len(x) > 1 else x[0] for x in ef])
    # vertex adjacency
    val = np.zeros(nv)
    np.add.at(val, F.ravel(), 1)
    bnd_v = np.zeros(nv, bool)
    bnd_v[ev[boundary_e].ravel()] = True
    nedge = np.zeros(nv)
    np.add.at(nedge, ev.ravel(), 1)

    def op(X):
        fp = X[F].mean(axis=1)
        mid = (X[ev[:, 0]] + X[ev[:, 1]]) * 0.5
        ep = (X[ev[:, 0]] + X[ev[:, 1]] + fp[f0] + fp[f1]) * 0.25
        ep[boundary_e] = mid[boundary_e]
        favg = np.zeros((nv,) + X.shape[1:])
        np.add.at(favg, F.ravel(), np.repeat(fp, 4, axis=0))
        favg /= np.maximum(val, 1)[:, None]
        ravg = np.zeros_like(favg)
        np.add.at(ravg, ev[:, 0], mid)
        np.add.at(ravg, ev[:, 1], mid)
        ravg /= np.maximum(nedge, 1)[:, None]
        n = np.maximum(nedge, 3)[:, None]
        vp = (favg + 2 * ravg + (n - 3) * X) / n
        if bnd_v.any():
            bs = np.zeros_like(favg)
            bc = np.zeros(nv)
            be = ev[boundary_e]
            bm = mid[boundary_e]
            np.add.at(bs, be[:, 0], bm)
            np.add.at(bs, be[:, 1], bm)
            np.add.at(bc, be.ravel(), 1)
            bv = 0.5 * X + 0.5 * bs / np.maximum(bc, 1)[:, None]
            vp[bnd_v] = bv[bnd_v]
        return np.concatenate([vp, fp, ep])

    newF = np.zeros((nf * 4, 4), int)
    for k in range(4):
        newF[k::4, 0] = F[:, k]
        newF[k::4, 1] = nv + nf + fe[:, k]
        newF[k::4, 2] = nv + np.arange(nf)
        newF[k::4, 3] = nv + nf + fe[:, (k - 1) % 4]
    return newF, op, nv + nf + ne
