"""Geometry, materials, camera and the bridge to the C++ renderer.

World units are centimetres, z is up, +y points away from the viewer.
"""
import ctypes
import math
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
# VERTICAL=1 draws the Shorts version: the same view turned a quarter turn into a 9:16 frame, so what the
# wide frame shows side to side the tall frame shows top to bottom, nothing cut away.
VERT = os.environ.get("VERTICAL") == "1"
W, H = (1080, 1920) if VERT else (1920, 1080)
ZOOM = 1.06                                       # the tall frame sits a touch closer

# ------------------------------------------------------------------ materials
MSTRIDE = 40
_mats = []
_mat_names = {}
_textures = []


def srgb(r, g, b):
    return tuple((c / 255.0) ** 2.2 for c in (r, g, b))


def material(name, type, a=(0.5, 0.5, 0.5), b=(0, 0, 0), **kw):
    m = np.zeros(MSTRIDE, np.float32)
    m[0] = type
    m[1:4] = a
    m[4:7] = b
    m[7] = kw.get("spacing", 0.6)
    m[8] = kw.get("warp", 1.2)
    m[9] = kw.get("pith_v", 0.0)
    m[10] = kw.get("pith_w", -9.0)
    m[11] = kw.get("fiber", 0.5)
    m[12] = kw.get("pore", 0.12)
    m[13] = kw.get("rough", 0.42)
    m[14] = kw.get("f0", 0.04)
    inlay = kw.get("inlay")  # (offsets, half width, depth, top, colour)
    if inlay:
        offs, hw, depth, top, col = inlay
        m[15] = len(offs)
        m[16:16 + len(offs)] = offs
        m[18] = hw
        m[19] = depth
        m[20] = top
        m[21:24] = col
    m[24] = kw.get("alpha", 1.0)
    m[25] = kw.get("tex", -1)
    m[26] = kw.get("u0", 0.0)
    m[27] = kw.get("v0", 0.0)
    m[28] = kw.get("su", 1.0)
    m[29] = kw.get("sv", 1.0)
    m[30] = kw.get("seed", 0.0)
    m[32] = kw.get("metal", 0.0)
    m[31] = kw.get("detail", -1) + 1             # grain map (texture index) for wood
    m[33] = kw.get("detail_k", 1.0)
    if name in _mat_names:
        _mats[_mat_names[name]] = m
    else:
        _mat_names[name] = len(_mats)
        _mats.append(m)
    return _mat_names[name]


def mat(name):
    return _mat_names[name]


def texture(img):
    """Register an RGBA PIL image, returns its index."""
    arr = np.array(img.convert("RGBA"), np.uint8)
    _textures.append(arr)
    return len(_textures) - 1


WOOD, PLASTER, METAL, PAINT, MATTE, CLEAR, TEXTURED, UNLIT, SKIN = range(9)

# flags
NO_SHADOW, NO_AO_MAP, NO_AO_SELF, TRANSPARENT, SMOOTH = 1, 4 | 0, 4, 8, 16


# ------------------------------------------------------------------ meshes
class Mesh:
    __slots__ = ("P", "L", "N", "C", "M", "O", "F")

    def __init__(self, P, L=None, N=None, mat=0, obj=0, flags=0, C=None):
        P = np.asarray(P, np.float32).reshape(-1, 3, 3)
        n = len(P)
        self.P = P
        self.L = P.copy() if L is None else np.asarray(L, np.float32).reshape(-1, 3, 3)
        if N is None:
            fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
            N = np.repeat(fn[:, None, :], 3, axis=1)
        self.N = np.asarray(N, np.float32).reshape(-1, 3, 3)
        self.C = np.ones((n, 3, 4), np.float32) if C is None else np.asarray(C, np.float32).reshape(-1, 3, 4)
        self.M = np.full(n, mat, np.int32) if np.isscalar(mat) else np.asarray(mat, np.int32)
        self.O = np.full(n, obj, np.int32)
        self.F = np.full(n, flags, np.int32)

    def copy(self):
        m = Mesh.__new__(Mesh)
        for k in Mesh.__slots__:
            setattr(m, k, getattr(self, k).copy())
        return m

    def xform(self, R=None, t=(0, 0, 0)):
        m = self.copy()
        t = np.asarray(t, np.float32)
        if R is not None:
            R = np.asarray(R, np.float32)
            m.P = m.P @ R.T
            m.N = m.N @ R.T
        m.P = m.P + t
        return m

    def moved(self, dx=0.0, dy=0.0, dz=0.0, rz=0.0, pivot=(0, 0, 0), rx=0.0, ry=0.0):
        """Rotate about pivot (z, then y, then x) and translate."""
        pivot = np.asarray(pivot, float)
        R = rot_x(rx) @ rot_y(ry) @ rot_z(rz)
        t = pivot - R @ pivot + np.array([dx, dy, dz])
        return self.xform(R, t)

    def set(self, mat=None, obj=None, flags=None):
        if mat is not None:
            self.M[:] = mat
        if obj is not None:
            self.O[:] = obj
        if flags is not None:
            self.F[:] = flags
        return self


def merge(meshes):
    m = Mesh.__new__(Mesh)
    for k in Mesh.__slots__:
        setattr(m, k, np.concatenate([getattr(x, k) for x in meshes]))
    return m


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def area2(poly):
    p = np.asarray(poly, float)
    return float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def ccw(poly):
    p = np.asarray(poly, float)
    # drop repeated points
    keep = [0]
    for i in range(1, len(p)):
        if np.linalg.norm(p[i] - p[keep[-1]]) > 1e-5:
            keep.append(i)
    if len(keep) > 1 and np.linalg.norm(p[keep[-1]] - p[keep[0]]) < 1e-5:
        keep.pop()
    p = p[keep]
    return p if area2(p) > 0 else p[::-1].copy()


def triangulate(p):
    """Ear clipping for a simple CCW polygon; returns index triples."""
    idx = list(range(len(p)))
    tris = []

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    guard = 0
    while len(idx) > 3 and guard < 20000:
        guard += 1
        n = len(idx)
        best = None
        for k in range(n):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % n]
            a, b, c = p[i], p[j], p[l]
            cr = cross(a, b, c)
            if cr <= 1e-9:
                continue
            others = np.array([p[m] for m in idx if m not in (i, j, l)])
            if len(others):
                d1 = (b[0] - a[0]) * (others[:, 1] - a[1]) - (b[1] - a[1]) * (others[:, 0] - a[0])
                d2 = (c[0] - b[0]) * (others[:, 1] - b[1]) - (c[1] - b[1]) * (others[:, 0] - b[0])
                d3 = (a[0] - c[0]) * (others[:, 1] - c[1]) - (a[1] - c[1]) * (others[:, 0] - c[0])
                if np.any((d1 >= -1e-9) & (d2 >= -1e-9) & (d3 >= -1e-9)):
                    continue
            best = k
            break
        if best is None:
            # degenerate: drop the flattest vertex
            flat = min(range(n), key=lambda k: abs(cross(p[idx[k - 1]], p[idx[k]], p[idx[(k + 1) % n]])))
            idx.pop(flat)
            continue
        tris.append((idx[best - 1], idx[best], idx[(best + 1) % len(idx)]))
        idx.pop(best)
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def _edge_normals(p):
    d = np.roll(p, -1, axis=0) - p
    n = np.stack([d[:, 1], -d[:, 0]], axis=1)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def inset(p, b):
    n = _edge_normals(p)
    n1 = np.roll(n, 1, axis=0)
    den = 1 + np.sum(n1 * n, axis=1)
    off = (n1 + n) / np.maximum(den, 0.35)[:, None]
    return p - off * b


def prism(poly, z0, z1, mat=0, bevel=0.08, obj=0, flags=0, bottom=True, smooth_deg=28.0, side_mat=None):
    """Extruded polygon with a small chamfer on the top edges."""
    p = ccw(poly)
    n = len(p)
    en = _edge_normals(p)
    b = min(bevel, (z1 - z0) * 0.45)
    top = inset(p, b) if b > 0 else p
    tris = triangulate(p)
    P, N, Mi = [], [], []
    for (i, j, k) in tris:
        P.append([[*top[i], z1], [*top[j], z1], [*top[k], z1]])
        N.append([[0, 0, 1]] * 3)
        Mi.append(mat)
        if bottom:
            P.append([[*p[i], z0], [*p[k], z0], [*p[j], z0]])
            N.append([[0, 0, -1]] * 3)
            Mi.append(mat)
    cos_s = math.cos(math.radians(smooth_deg))
    sm = side_mat if side_mat is not None else mat
    for i in range(n):
        j = (i + 1) % n
        ni = en[i]
        a = en[i - 1] + ni if np.dot(en[i - 1], ni) > cos_s else ni
        c = en[j] + ni if np.dot(en[j], ni) > cos_s else ni
        a = a / np.linalg.norm(a)
        c = c / np.linalg.norm(c)
        zt = z1 - b
        A = [*p[i], z0]
        B = [*p[j], z0]
        Cc = [*p[j], zt]
        D = [*p[i], zt]
        na, nc = [a[0], a[1], 0], [c[0], c[1], 0]
        P.append([A, B, Cc])
        N.append([na, nc, nc])
        P.append([A, Cc, D])
        N.append([na, nc, na])
        Mi += [sm, sm]
        if b > 0:
            E = [*top[j], z1]
            F = [*top[i], z1]
            k = 0.7071
            ma, mc = [a[0] * k, a[1] * k, k], [c[0] * k, c[1] * k, k]
            P.append([D, Cc, E])
            N.append([ma, mc, mc])
            P.append([D, E, F])
            N.append([ma, mc, ma])
            Mi += [mat, mat]
    return Mesh(P, N=N, mat=np.array(Mi), obj=obj, flags=flags)


def box(x0, y0, x1, y1, z0, z1, mat=0, bevel=0.08, **kw):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat=mat, bevel=bevel, **kw)


def lathe(profile, p0, direction, mats, seg=28, obj=0, flags=16):
    """Surface of revolution. profile = [(s, r)], mats = one material per band."""
    p0 = np.asarray(p0, float)
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    a = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(a, d)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ang = np.linspace(0, 2 * math.pi, seg + 1)
    ring = np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v
    P, L, N, Mi = [], [], [], []
    for k in range(len(profile) - 1):
        s0, r0 = profile[k]
        s1, r1 = profile[k + 1]
        ds, dr = s1 - s0, r1 - r0
        ln = math.hypot(ds, dr) or 1.0
        nr, ns = ds / ln, -dr / ln
        for i in range(seg):
            q = [p0 + d * s0 + ring[i] * r0, p0 + d * s0 + ring[i + 1] * r0,
                 p0 + d * s1 + ring[i + 1] * r1, p0 + d * s1 + ring[i] * r1]
            l = [[s0, r0 * ang[i], r0], [s0, r0 * ang[i + 1], r0], [s1, r1 * ang[i + 1], r1], [s1, r1 * ang[i], r1]]
            nn = [ring[i] * nr + d * ns, ring[i + 1] * nr + d * ns, ring[i + 1] * nr + d * ns, ring[i] * nr + d * ns]
            for t in ((0, 1, 2), (0, 2, 3)):
                P.append([q[t[0]], q[t[1]], q[t[2]]])
                L.append([l[t[0]], l[t[1]], l[t[2]]])
                N.append([nn[t[0]], nn[t[1]], nn[t[2]]])
                Mi.append(mats[k])
    return Mesh(P, L=L, N=N, mat=np.array(Mi), obj=obj, flags=flags)


def rod(p0, p1, r, mat, seg=14, obj=0, caps=True, flags=16):
    p0 = np.asarray(p0, float)
    d = np.asarray(p1, float) - p0
    L = np.linalg.norm(d)
    prof = [(0, 0.001), (0, r), (L, r), (L, 0.001)] if caps else [(0, r), (L, r)]
    return lathe(prof, p0, d, [mat] * (len(prof) - 1), seg=seg, obj=obj, flags=flags)


def ribbon(points, width, mat, z=None, obj=0, flags=1 | 4, taper=0.0):
    """Flat line drawn on a surface: points are (x, y) or (x, y, z)."""
    pts = np.asarray(points, float)
    if pts.shape[1] == 2:
        pts = np.concatenate([pts, np.full((len(pts), 1), 0.0 if z is None else z)], axis=1)
    if len(pts) < 2:
        return None
    d = np.diff(pts[:, :2], axis=0)
    ln = np.linalg.norm(d, axis=1)
    keep = ln > 1e-6
    P = []
    hw = width * 0.5
    for i in np.nonzero(keep)[0]:
        t = d[i] / ln[i]
        nrm = np.array([-t[1], t[0], 0]) * hw
        ext = np.array([t[0], t[1], 0]) * hw * 0.55
        a, b = pts[i] - ext, pts[i + 1] + ext
        P.append([a - nrm, b - nrm, b + nrm])
        P.append([a - nrm, b + nrm, a + nrm])
    if not P:
        return None
    n = len(P)
    N = np.tile(np.array([0, 0, 1.0]), (n, 3, 1))
    return Mesh(P, N=N, mat=mat, obj=obj, flags=flags)


def disc(center, r, mat, n=20, obj=0, flags=1 | 4):
    c = np.asarray(center, float)
    a = np.linspace(0, 2 * math.pi, n + 1)
    P = [[c, c + [r * math.cos(a[i]), r * math.sin(a[i]), 0], c + [r * math.cos(a[i + 1]), r * math.sin(a[i + 1]), 0]]
         for i in range(n)]
    N = np.tile(np.array([0, 0, 1.0]), (n, 3, 1))
    return Mesh(P, N=N, mat=mat, obj=obj, flags=flags)


# ------------------------------------------------------------------ camera
class Camera:
    """Orbit camera: looks at `target` from `dist`, tilted from straight-down."""

    def __init__(self, target=(0, 0, 0), dist=150.0, tilt=14.0, azim=0.0, fov=20.4, shift=(0, 0), roll=0.0):
        self.target = np.array(target, float)
        self.dist = float(dist)
        self.tilt = float(tilt)
        self.azim = float(azim)
        self.fov = float(fov)
        self.shift = tuple(shift)
        self.roll = float(roll)

    def lerp(self, o, t):
        f = lambda a, b: a + (b - a) * t
        return Camera(f(self.target, o.target), math.exp(f(math.log(self.dist), math.log(o.dist))), f(self.tilt, o.tilt),
                      f(self.azim, o.azim), f(self.fov, o.fov),
                      (f(self.shift[0], o.shift[0]), f(self.shift[1], o.shift[1])), f(self.roll, o.roll))

    def framing(self):
        """(azimuth, vertical field of view, principal point shift) as actually filmed."""
        if not VERT:
            return self.azim, self.fov, self.shift
        fov = 2 * math.degrees(math.atan(960.0 / 540.0 * math.tan(math.radians(self.fov) * 0.5) / ZOOM))
        return self.azim + 90.0, fov, (-self.shift[1] * ZOOM, self.shift[0] * ZOOM)

    def basis(self):
        t, a, r = math.radians(self.tilt), math.radians(self.framing()[0]), math.radians(self.roll)
        back = np.array([math.sin(a) * math.sin(t), -math.cos(a) * math.sin(t), math.cos(t)])
        eye = self.target + back * self.dist
        up = np.array([-math.sin(a), math.cos(a), 0.0])
        f = -back
        right = np.cross(f, up)
        right /= np.linalg.norm(right)
        u = np.cross(right, f)
        u2 = u * math.cos(r) + right * math.sin(r)
        return eye, f, np.cross(f, u2), u2

    def project(self, p):
        eye, f, right, up = self.basis()
        d = np.asarray(p, float) - eye
        z = d @ f
        _, fov, shift = self.framing()
        fy = (H * 0.5) / math.tan(math.radians(fov) * 0.5)
        x = W * 0.5 + shift[0] + fy * (d @ right) / z
        y = H * 0.5 + shift[1] - fy * (d @ up) / z
        return np.stack([x, y], axis=-1)

    def packed(self):
        eye, f, right, up = self.basis()
        _, fov, shift = self.framing()
        return np.array([*eye, *(eye + f), *up, math.radians(fov), shift[0], shift[1]], np.float32)


# ------------------------------------------------------------------ renderer bridge
_lib = None


def _load():
    global _lib
    if _lib is None:
        # Muse: bộ vẽ đã dịch sẵn (render.dll trên Windows, librender.so trên Linux); TIPS_RENDER_LIB chỉ chỗ khác nếu có
        _lib = ctypes.CDLL(os.environ.get("TIPS_RENDER_LIB") or os.path.join(HERE, "render.dll" if os.name == "nt" else "librender.so"))
        _lib.render.restype = None
    return _lib


class Light:
    def __init__(self, sun=(-0.52, 0.43, 0.74), suncol=(1.74, 1.60, 1.40), soft=0.09,
                 sky=(0.47, 0.52, 0.62), ground=(0.37, 0.31, 0.26), center=(0, 0, 0), radius=62.0,
                 exposure=0.75, ao=0.62, walls=()):
        self.__dict__.update(sun=sun, suncol=suncol, soft=soft, sky=sky, ground=ground, center=center,
                             radius=radius, exposure=exposure, ao=ao, walls=tuple(walls))

    def packed(self):
        sun = (-self.sun[1], self.sun[0], self.sun[2]) if VERT else self.sun   # same light on screen
        flat = [float(v) for seg in self.walls for v in seg]
        return np.array([*sun, *self.suncol, self.soft, *self.sky, *self.ground, *self.center,
                         self.radius, self.exposure, self.ao, len(self.walls), *flat], np.float32)


_tex_cache = [None, None, -1]


def _packed_textures():
    if _tex_cache[2] != len(_textures):
        info = []
        off = 0
        for t in _textures:
            info += [off, t.shape[1], t.shape[0]]
            off += t.size
        data = np.concatenate([t.ravel() for t in _textures]) if _textures else np.zeros(4, np.uint8)
        _tex_cache[0] = data
        _tex_cache[1] = np.array(info or [0, 1, 1], np.int32)
        _tex_cache[2] = len(_textures)
    return _tex_cache[0], _tex_cache[1]


_prev = [None, None, None]          # what went into the last picture, and the picture


def render(meshes, cam, light=None, size=(W, H), ss=2):
    light = light or Light()
    meshes = [m for m in meshes if m is not None]
    m = merge(meshes)
    lib = _load()
    out = np.empty((size[1], size[0], 3), np.uint8)
    tex, info = _packed_textures()
    mats = np.stack(_mats).astype(np.float32)
    camv = cam.packed()
    if size != (W, H):
        camv = camv.copy()
        camv[10] *= size[0] / W
        camv[11] *= size[1] / H
    lv = light.packed()
    c = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    P = np.ascontiguousarray(m.P, np.float32)
    L = np.ascontiguousarray(m.L, np.float32)
    N = np.ascontiguousarray(m.N, np.float32)
    C = np.ascontiguousarray(m.C, np.float32)
    M, O, F = (np.ascontiguousarray(a) for a in (m.M, m.O, m.F))
    # a held moment: exactly the same geometry, camera and light as the frame before gives exactly the same picture
    key = (size, ss, len(_textures))
    now = (P, L, N, C, M, O, F, mats, camv, lv)
    if _prev[0] == key and all(np.array_equal(a, b) for a, b in zip(now, _prev[1])):
        return _prev[2].copy()
    lib.render(ctypes.c_int(size[0]), ctypes.c_int(size[1]), ctypes.c_int(ss), ctypes.c_int(len(P)), c(P), c(L), c(N), c(C),
               c(M), c(O), c(F), c(mats), c(camv), c(lv), c(tex), c(info), c(out), None)
    img = _grade(out)
    _prev[:] = key, [a.copy() for a in now], img
    return img.copy()


# a gentle S curve and a little sharpening, so the picture reads as crisp on a phone
_CURVE = [int(round(255 * min(1.0, max(0.0, v / 255 - 0.028 * math.sin(2 * math.pi * v / 255))))) for v in range(256)]


def _grade(img):
    from PIL import ImageEnhance, ImageFilter
    im = Image.fromarray(img).point(_CURVE * 3)
    im = ImageEnhance.Color(im).enhance(1.05)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.0, percent=55, threshold=2))
    return np.array(im)
