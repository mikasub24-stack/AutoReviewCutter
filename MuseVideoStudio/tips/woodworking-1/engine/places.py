"""Where a plumbing job actually lives: a bathroom, under the kitchen sink, or a garden tap.

The tip opens here with the joint leaking, goes to the bench for the repair, and comes back here with the
new joint in place and the water running. Everything is laid out in screen terms (x to the right, y toward
the viewer, z up); the camera looks from the +y side, so world x is -x.
"""
import math

import numpy as np

import props
from scene import Camera, Mesh, mat, material, srgb, box, rod, lathe, merge, ribbon, disc, METAL, PAINT, PLASTER, CLEAR, UNLIT, VERT

PLACES = ("bathroom", "kitchen", "garden")
NAMES = {"bathroom": "Bathroom", "kitchen": "Under the kitchen sink", "garden": "Garden tap"}
R = 1.6                                               # pipe radius (3.2 outside diameter)

_ready = False


def _materials():
    global _ready
    if _ready:
        return
    _ready = True
    material("tile_wall", PAINT, srgb(214, 228, 232), rough=0.14, f0=0.06)
    material("tile_floor", PLASTER, srgb(158, 152, 142), fiber=0.02, pore=0.35, rough=0.55, f0=0.04)
    material("grout", PLASTER, srgb(150, 152, 150), fiber=0.02, pore=0.6, rough=0.95, f0=0.0)
    material("porcelain", PAINT, srgb(244, 244, 240), rough=0.06, f0=0.08)
    material("porcelain_in", PAINT, srgb(196, 200, 204), rough=0.1, f0=0.06)
    material("chrome", METAL, (0.82, 0.84, 0.87), rough=0.08)
    material("mirror", UNLIT, srgb(176, 204, 216))
    material("glint", UNLIT, srgb(232, 244, 250))
    material("brass_tap", METAL, (0.86, 0.66, 0.32), rough=0.24)
    material("galvanized", METAL, (0.58, 0.60, 0.63), rough=0.36)
    material("valve_red", PAINT, srgb(206, 44, 34), rough=0.3, f0=0.05)
    material("brick", PLASTER, srgb(166, 92, 66), fiber=0.04, pore=0.6, rough=0.95, f0=0.0)
    material("mortar", PLASTER, srgb(190, 182, 168), fiber=0.02, pore=0.6, rough=0.95, f0=0.0)
    material("grass", PLASTER, srgb(76, 122, 48), fiber=0.3, pore=0.8, rough=0.95, f0=0.0)
    material("grass_blade", PAINT, srgb(100, 156, 56), rough=0.6, f0=0.02)
    material("cabinet", PAINT, srgb(214, 200, 176), rough=0.45, f0=0.04)
    material("cabinet_in", PLASTER, srgb(120, 104, 86), fiber=0.06, pore=0.2, rough=0.9, f0=0.0)
    material("water_flow", CLEAR, srgb(70, 150, 235), alpha=0.62)
    material("water_bead", PAINT, srgb(120, 186, 246), rough=0.03, f0=0.14)
    material("water_shine", PAINT, srgb(226, 244, 255), rough=0.03, f0=0.14)
    material("puddle", CLEAR, srgb(70, 140, 220), alpha=0.55)


def P(x, y, z):
    return (-float(x), float(y), float(z))


def B(x0, x1, y0, y1, z0, z1, name, bevel=0.1, obj=1, flags=0):
    return box(-x1, y0, -x0, y1, z0, z1, mat=mat(name), bevel=bevel, obj=obj, flags=flags)


def _ball(c, r, name, obj=1, seg=14):
    prof = [(-r * math.cos(math.pi * k / 8), max(0.001, r * math.sin(math.pi * k / 8))) for k in range(9)]
    return lathe(prof, c, (0, 0, 1), [mat(name)] * 8, seg=seg, obj=obj)


def tube(points, r, name, obj=10):
    """A run of pipe through screen points, with a round bend at every corner."""
    ms = []
    for a, b in zip(points, points[1:]):
        ms.append(rod(P(*a), P(*b), r, mat(name), seg=18, obj=obj))
    for p in points[1:-1]:
        ms.append(_ball(P(*p), r * 1.16, name, obj=obj + 1, seg=18))
    return merge(ms)


def collar(c, axis, name, r=R * 1.38, length=5.0, obj=14):
    """A coupling around the pipe, centred on screen point c, running along `axis`."""
    a = np.array(axis, float) / np.linalg.norm(axis)
    c = np.array(c, float)
    ms = [rod(P(*(c - a * length / 2)), P(*(c + a * length / 2)), r, mat(name), seg=22, obj=obj)]
    for s in (-1, 1):                                       # the two raised rims
        e = c + a * s * (length / 2 - 0.3)
        ms.append(rod(P(*(e - a * 0.3)), P(*(e + a * 0.3)), r * 1.08, mat(name), seg=22, obj=obj))
    return merge(ms)


def stream(top, z_end, t, r0=0.95, obj=40):
    """Water falling from a spout: a clear rope that ripples, with bright threads running down it."""
    x, y, z0 = top
    h = z0 - z_end
    if h <= 0.2:
        return None
    n = 22
    pts = []
    for k in range(n + 1):
        s = k / n
        wob = 0.07 * s * math.sin(s * 14 - t * 23)
        pts.append((x + wob, y + wob * 0.6, z0 - h * s, r0 * (1 - 0.28 * s) * (1 + 0.08 * math.sin(s * h * 2.2 - t * 31))))
    ms = []
    for (ax, ay, az, ar), (bx, by, bz, br) in zip(pts, pts[1:]):
        d = np.array(P(bx, by, bz)) - np.array(P(ax, ay, az))
        ln = float(np.linalg.norm(d))
        ms.append(lathe([(0, ar), (ln, br)], P(ax, ay, az), d, [mat("water_flow")], seg=14, obj=obj, flags=16))
    for i in range(4):
        s = (t * 1.9 + i * 0.27) % 1.0
        za = z0 - h * s
        ang = i * 1.9
        ox, oy = math.cos(ang) * r0 * 0.55, abs(math.sin(ang)) * r0 * 0.7
        ms.append(rod(P(x + ox, y + oy, za), P(x + ox, y + oy, max(z_end, za - 1.3)), 0.13, mat("water_shine"), seg=6, obj=obj + 1))
    return merge(ms)


def splash(c, t, seed=3, n=28, reach=3.6, up=2.8, obj=43):
    rng = np.random.default_rng(seed)
    x, y, z = c
    ms = []
    for i in range(n):
        ang, sp, ph = rng.uniform(0, 2 * math.pi), rng.uniform(0.45, 1.0), rng.uniform()
        u = (t * 2.3 + ph) % 1.0
        d = reach * sp * u
        h = up * sp * 4 * u * (1 - u)
        r = 0.30 * (1 - 0.55 * u)
        ms.append(_ball(P(x + d * math.cos(ang), y + d * math.sin(ang), z + h), r, "water_bead", obj=obj, seg=8))
    return merge(ms)


def ripples(c, t, rmax=5.0, obj=44):
    x, y, z = c
    ms = []
    for i in range(3):
        u = (t * 1.1 + i / 3.0) % 1.0
        r = 0.8 + (rmax - 0.8) * u
        a = np.linspace(0, 2 * math.pi, 41)
        pts = [P(x + r * math.cos(q), y + r * math.sin(q) * 0.8, z) for q in a]
        ms.append(ribbon(pts, 0.36 * (1 - u) + 0.08, mat("water_shine"), z=z + 0.03, obj=obj))
    return merge(ms)


def spray(c, direction, t, seed=9, n=90, speed=17.0, g=38.0, z_floor=0.1, obj=46):
    """A pressurised leak: beads thrown out of the crack, falling on their own arcs."""
    rng = np.random.default_rng(seed)
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    c = np.array(c, float)
    ms = []
    for i in range(n):
        v = (d + rng.normal(0, 0.24, 3)) * speed * rng.uniform(0.55, 1.0)
        ph = rng.uniform()
        life = 0.9
        tau = ((t / life + ph) % 1.0) * life
        p = c + v * tau + np.array([0.0, 0.0, -0.5 * g * tau * tau])
        if p[2] < z_floor:
            continue
        vel = v + np.array([0.0, 0.0, -g * tau])
        tail = vel / (np.linalg.norm(vel) + 1e-9) * 0.75
        ms.append(rod(P(*(p - tail)), P(*p), 0.17 * rng.uniform(0.7, 1.25), mat("water_bead"), seg=6, obj=obj))
    return merge(ms) if ms else None


def puddle(x, y, r, t, obj=48):
    """Water on the floor, spreading."""
    ms = [disc(P(x, y, 0.12), r, mat("puddle"), n=36, obj=obj)]
    rng = np.random.default_rng(21)
    for i in range(7):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.6, 1.0) * r
        ms.append(disc(P(x + d * math.cos(a), y + d * math.sin(a) * 0.7, 0.13 + 0.001 * i), r * rng.uniform(0.22, 0.4),
                       mat("puddle"), n=18, obj=obj))
    ms.append(ripples((x, y, 0.14), t, rmax=r * 0.8, obj=obj + 1))
    return merge(ms)


def flow_arrows(path, t, obj=50):
    """Little chevrons travelling along the outside of the pipe: the water is running through it."""
    pts = [np.array(p, float) for p in path]
    seg = [np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])]
    total = sum(seg)
    ms = []
    gap = 8.0
    for i in range(int(total // gap)):
        s = (t * 9.0 + i * gap) % total
        acc = 0.0
        for k, ln in enumerate(seg):
            if acc + ln >= s:
                d = (pts[k + 1] - pts[k]) / ln
                p = pts[k] + d * (s - acc) + np.array([0.0, R * 1.5, 0.0])
                side = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.5 else np.array([1.0, 0.0, 0.0])
                for sg in (-1, 1):
                    ms.append(rod(P(*(p - d * 1.0 + side * sg * 0.95)), P(*(p + d * 0.5)), 0.24, mat("water_bead"), seg=8, obj=obj))
                break
            acc += ln
    return merge(ms) if ms else None


# ------------------------------------------------------------------ the three places
def _floor(name, grout=True):
    ms = [box(-200, -3, 200, 160, -2.0, 0.0, mat=mat(name), bevel=0, obj=1, bottom=False, flags=1 | 32)]
    if grout:
        for k in range(-9, 10):
            ms.append(ribbon([P(k * 11.0, 0, 0.03), P(k * 11.0, 90, 0.03)], 0.22, mat("grout"), z=0.03, obj=2))
        for k in range(1, 9):
            ms.append(ribbon([P(-100, k * 11.0, 0.035), P(100, k * 11.0, 0.035)], 0.22, mat("grout"), z=0.035, obj=2))
    return ms


def _static(place):
    ms = []
    if place == "bathroom":
        ms += _floor("tile_floor")
        ms.append(B(-70, 70, -3.0, -0.08, 0, 70, "grout", bevel=0, flags=32))
        for i in range(-8, 9):
            for k in range(0, 8):
                ms.append(B(i * 8.6 + 0.12, i * 8.6 + 8.48, -0.3, 0.02, k * 8.6 + 0.12, k * 8.6 + 8.48, "tile_wall", bevel=0.1, obj=3))
        # washbasin with its bowl and rim
        ms.append(B(-4, 20, 0.02, 14.0, 27.5, 29.6, "porcelain", bevel=0.8, obj=5))      # bottom of the bowl
        ms.append(B(-3, 19, 1.4, 12.4, 29.6, 29.7, "porcelain_in", bevel=0.0, obj=6))
        for x0, x1, y0, y1 in ((-4, 20, 0.02, 1.8), (-4, 20, 11.6, 14.0), (-4, -1.6, 1.8, 11.6), (17.6, 20, 1.8, 11.6)):
            ms.append(B(x0, x1, y0, y1, 29.6, 33.0, "porcelain", bevel=0.8, obj=5))
        ms.append(disc(P(8, 7.6, 29.73), 1.0, mat("chrome"), n=20, obj=7))                  # drain
        # mirror above the basin
        ms.append(B(-1, 17, 0.02, 0.6, 46, 64, "chrome", bevel=0.3, obj=8))
        ms.append(B(0, 16, 0.6, 0.75, 47, 63, "mirror", bevel=0.0, obj=9))
        for x0, z0, ln, rr in ((2.0, 54.0, 7.0, 0.32), (4.4, 52.5, 4.0, 0.18)):
            ms.append(rod(P(x0, 0.82, z0), P(x0 + ln * 0.75, 0.82, z0 + ln), rr, mat("glint"), seg=6, obj=9))
        # the toilet, so the room is clearly the bathroom
        ms.append(B(27, 41, 0.02, 6.5, 14, 29, "porcelain", bevel=1.4, obj=50))              # cistern
        ms.append(B(26.4, 41.6, 0.02, 7.2, 29, 30.8, "porcelain", bevel=0.7, obj=51))        # lid
        ms.append(rod(P(34, 3.4, 30.8), P(34, 3.4, 31.6), 1.1, mat("chrome"), obj=52))
        ms.append(lathe([(0, 3.6), (4.0, 3.4), (9.0, 6.2), (12.5, 7.0)], P(34, 12.0, 0), (0, 0, 1), [mat("porcelain")] * 3, seg=36, obj=53))
        ms.append(lathe([(0, 0.01), (0.0, 7.4), (1.6, 7.4), (1.6, 4.6), (0.2, 4.4)], P(34, 12.0, 12.5), (0, 0, 1), [mat("porcelain")] * 4, seg=40, obj=54))
        ms.append(disc(P(34, 12.0, 12.9), 4.4, mat("porcelain_in"), n=36, obj=55))
        ms.append(B(30, 38, 5.0, 10.0, 0.0, 14.0, "porcelain", bevel=1.0, obj=53))
        # wall tap
        ms.append(tube([(8, 0, 41), (8, 7.6, 41), (8, 7.6, 39.2)], 0.95, "chrome", obj=20))
        ms.append(collar((8, 0.5, 41), (0, 1, 0), "chrome", r=2.0, length=1.0, obj=22))
        ms.append(rod(P(8, 4, 41.8), P(8, 4, 43.6), 0.6, mat("chrome"), obj=23))
        ms.append(rod(P(5.8, 4, 43.6), P(10.2, 4, 43.6), 0.5, mat("chrome"), obj=23))
        ms.append(collar((-32, 0.6, 9), (0, 1, 0), "chrome", r=2.6, length=1.2, obj=24))
    elif place == "kitchen":
        ms += _floor("tile_floor")
        ms.append(B(-70, 70, -3.0, 0.0, 0, 70, "wall_paint", bevel=0, flags=32))
        ms.append(B(-29, 29, -0.1, 0.05, 0, 26, "cabinet_in", bevel=0, obj=3))
        for x0, x1 in ((-32, -28.5), (28.5, 32)):
            ms.append(B(x0, x1, 0.05, 15.5, 0, 26, "cabinet", bevel=0.2, obj=4))
        ms.append(B(-35, 35, 0.05, 17.5, 26, 29, "granite_grey", bevel=0.4, obj=5))
        ms.append(B(-6, 20, 3.0, 15.5, 29.0, 29.7, "stainless", bevel=0.25, obj=6))
        ms.append(B(-4, 18, 4.6, 14.0, 29.7, 29.76, "porcelain_in", bevel=0.0, obj=7))
        ms.append(tube([(8, 2.2, 29), (8, 2.2, 42), (8, 9.5, 42), (8, 9.5, 39.4)], 0.95, "chrome", obj=20))
        ms.append(rod(P(12.5, 2.4, 29), P(12.5, 2.4, 33), 0.8, mat("chrome"), obj=22))
        ms.append(rod(P(12.5, 2.4, 33), P(16, 2.4, 34.2), 0.55, mat("chrome"), obj=22))
    else:
        ms += _floor("grass", grout=False)
        ms.append(B(-75, 75, -3.0, -0.35, 0, 56, "mortar", bevel=0, flags=32))
        for k in range(0, 15):
            off = 4.6 if k % 2 else 0.0
            for i in range(-8, 9):
                ms.append(B(i * 9.2 + off + 0.25, i * 9.2 + off + 8.95, -0.6, 0.0, k * 3.7 + 0.25, k * 3.7 + 3.45, "brick", bevel=0.18, obj=3))
        rng = np.random.default_rng(8)
        for i in range(360):
            x, y = rng.uniform(-48, 48), rng.uniform(0.6, 30)
            h = rng.uniform(0.7, 2.4)
            ms.append(rod(P(x, y, 0), P(x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.4, 0.4), h), 0.12, mat("grass_blade"), seg=4, obj=4, caps=False))
        ms.append(collar((-32, 0.6, 7), (0, 1, 0), "galvanized", r=2.5, length=1.2, obj=24))
    return merge(ms)


# pipe run, joint being repaired, spout, and where the water lands
LAYOUT = {
    "bathroom": {"path": [(-32, 0, 9), (-32, 3.4, 9), (8, 3.4, 9), (8, 3.4, 27.6)], "joint": (-10, 3.4, 9), "axis": (1, 0, 0),
                 "spout": (8, 7.6, 39.2), "land": 29.8, "valve": (-23, 3.4, 9), "leak_dir": (0.15, 0.55, 0.85)},
    "kitchen": {"path": [(8, 9.5, 29), (8, 9.5, 11), (-6, 9.5, 11), (-6, 9.5, 17), (-6, 0, 17)], "joint": (1, 9.5, 11), "axis": (1, 0, 0),
                "spout": (8, 9.5, 39.4), "land": 29.8, "valve": (-6, 9.5, 14.2), "upright": True, "leak_dir": (-0.2, 0.75, 0.55)},
    "garden": {"path": [(-32, 0, 7), (-32, 3.4, 7), (7, 3.4, 7), (7, 3.4, 23), (7, 8.6, 23)], "joint": (-10, 3.4, 7), "axis": (1, 0, 0),
               "spout": (7, 9.4, 20.6), "land": 1.0, "valve": (-23, 3.4, 7), "leak_dir": (0.1, 0.6, 0.8)},
}

CUT = 4.6                                            # half-length of the piece that is sawn out
_cache = {}


def _run(path, joint):
    """The pipe run with the damaged length left out (it is drawn on its own, so it can be sawn out)."""
    jx, jy, jz = joint
    ms = []
    for a, b in zip(path, path[1:]):
        on = abs(a[1] - jy) < 0.1 and abs(b[1] - jy) < 0.1 and abs(a[2] - jz) < 0.1 and abs(b[2] - jz) < 0.1
        if on and min(a[0], b[0]) < jx < max(a[0], b[0]):
            sg = 1.0 if b[0] > a[0] else -1.0
            ms.append(rod(P(*a), P(jx - sg * CUT, jy, jz), R, mat("pvc"), seg=18, obj=10))
            ms.append(rod(P(jx + sg * CUT, jy, jz), P(*b), R, mat("pvc"), seg=18, obj=10))
        else:
            ms.append(rod(P(*a), P(*b), R, mat("pvc"), seg=18, obj=10))
    for p in path[1:-1]:
        ms.append(_ball(P(*p), R * 1.16, "pvc", obj=11, seg=18))
    return merge(ms)


def _damaged(lay, lay_down=0.0):
    """The bad length with its cracked joint; lay_down 0..1 drops it on the floor."""
    jx, jy, jz = lay["joint"]
    ms = [rod(P(jx - CUT, jy, jz), P(jx + CUT, jy, jz), R * 1.002, mat("pvc"), seg=18, obj=13),
          collar(lay["joint"], lay["axis"], "pvc", r=R * 1.3, length=4.6)]
    crack = [(jx - 1.4, jy + R * 1.34, jz + 0.9), (jx - 0.3, jy + R * 1.44, jz - 0.1), (jx + 0.5, jy + R * 1.4, jz + 0.5),
             (jx + 1.5, jy + R * 1.3, jz - 0.8)]
    for a, b in zip(crack, crack[1:]):
        ms.append(rod(P(*a), P(*b), 0.22, mat("steel_dark"), seg=6, obj=16))
    m = merge(ms)
    if lay_down > 0:
        k = lay_down * lay_down                                  # it speeds up as it falls
        fwd = min(1.0, lay_down * 1.6)
        m = m.moved(dz=-(jz - R * 1.35) * k, dy=6.5 * fwd, rz=0.22 * fwd, pivot=P(jx, jy, jz))
    return m


def _new_piece(lay, off=(0.0, 0.0, 0.0)):
    """A fresh length of pipe with a coupling on each end; `off` moves it (screen terms) while it goes in."""
    jx, jy, jz = lay["joint"]
    ox, oy, oz = off
    ms = [rod(P(jx - CUT + ox, jy + oy, jz + oz), P(jx + CUT + ox, jy + oy, jz + oz), R * 1.004, mat("pvc"), seg=18, obj=13)]
    for sg in (-1, 1):
        ms.append(collar((jx + sg * CUT + ox, jy + oy, jz + oz), lay["axis"], "pvc_grey", r=R * 1.42, length=3.8))
    return merge(ms)


def _valve(lay, closed):
    """The shut-off valve handle: along the pipe = open, across it = closed."""
    x, y, z = lay["valve"]
    a = math.pi / 2 * closed
    if lay.get("upright"):
        dx, dz = math.sin(a) * 3.2, math.cos(a) * 3.2
        return rod(P(x - dx, y + 3.7, z - dz), P(x + dx, y + 3.7, z + dz), 0.75, mat("valve_red"), obj=33)
    dx, dy = math.cos(a) * 3.2, math.sin(a) * 3.2
    return rod(P(x - dx, y - dy, z + 3.6), P(x + dx, y + dy, z + 3.6), 0.75, mat("valve_red"), obj=33)


def _fixed_parts(place):
    if place in _cache:
        return _cache[place]
    lay = LAYOUT[place]
    ms = [_static(place), _run(lay["path"], lay["joint"])]
    if lay["valve"]:
        x, y, z = lay["valve"]
        if lay.get("upright"):
            ms.append(collar(lay["valve"], (0, 0, 1), "brass_tap", r=R * 1.34, length=3.6, obj=30))
            ms.append(rod(P(x, y, z), P(x, y + 3.7, z), 0.55, mat("brass_tap"), obj=31))
        else:
            ms.append(collar(lay["valve"], (1, 0, 0), "brass_tap", r=R * 1.34, length=3.6, obj=30))
            ms.append(rod(P(x, y, z), P(x, y, z + 3.6), 0.55, mat("brass_tap"), obj=31))
    if place == "garden":
        ms.append(tube([(7, 8.6, 23), (7, 9.4, 23), (7, 9.4, 20.6)], 1.05, "brass_tap", obj=32))
        ms.append(collar((7, 8.0, 23), (0, 1, 0), "brass_tap", r=2.0, length=2.4, obj=34))
        ms.append(rod(P(7, 7.6, 23), P(7, 7.6, 25.6), 0.55, mat("brass_tap"), obj=35))
        ms.append(rod(P(4.6, 7.6, 25.6), P(9.4, 7.6, 25.6), 0.6, mat("valve_red"), obj=35))
        # an open bucket under the tap
        ms.append(lathe([(0, 0.01), (0, 5.2), (12.0, 6.6), (12.4, 6.9), (12.4, 6.3), (0.8, 5.0)], P(7, 9.4, 0), (0, 0, 1),
                        [mat("galvanized")] * 5, seg=36, obj=36))
    _cache[place] = merge(ms)
    return _cache[place]


def times(fixed, since, off):
    """Where the visit is: how far the valve is shut, and how the damaged / new piece sits."""
    if fixed:
        return {"shut": 1.0 - _smooth((since - 2.35) / 0.7), "in": _smooth((since - 0.35) / 1.7), "flow": since - 3.1}
    d = since - off                                          # seconds after «turn the water off»
    return {"shut": _smooth((d - 0.45) / 0.8), "d": d, "leak": 1.0 - _smooth((d - 0.9) / 0.8),
            "cut1": (d - 1.75) / 0.85, "cut2": (d - 2.75) / 0.85, "drop": min(1.0, max(0.0, (d - 3.7) / 0.6))}


def _smooth(k):
    k = min(1.0, max(0.0, k))
    return k * k * (3 - 2 * k)


def _cutting(lay, k, side, since):
    """A hacksaw going down through the pipe at one side of the bad joint (k = 0..1)."""
    jx, jy, jz = lay["joint"]
    x = jx + side * CUT
    z = jz + R - 2 * R * _smooth(k)
    stroke = 3.2 * math.sin(since * 2 * math.pi * 2.6)
    wx, wy, _ = P(x, jy, 0)
    return props.hacksaw((wx, wy + 0.4), (0.0, 1.0), z, stroke=stroke, obj=720, hand=True)


def meshes(place, fixed, t, since, off=4.0):
    """Everything in the room at time t. `since` = seconds since this visit began."""
    lay = LAYOUT[place]
    T = times(fixed, since, off)
    objs = [_fixed_parts(place)]
    jx, jy, jz = lay["joint"]
    if fixed:
        k = T["in"]
        away = (0.0, 9.0 * (1 - k), -3.5 * (1 - k))
        objs.append(_new_piece(lay, away))
        if 0.02 < since < 2.35:
            import repairs
            lift = 7.0 * _smooth((since - 1.9) / 0.45)
            objs.append(repairs.hand("grab", (jx + 1.0, jy + away[1] + 2.2, jz + away[2] + 2.0 + lift), (-0.25, -0.75, -0.6), obj=900))
    else:
        objs.append(_damaged(lay, T["drop"]))
        if 0.0 <= T["cut1"] <= 1.0:
            objs.append(_cutting(lay, T["cut1"], -1, since))
        elif 0.0 <= T["cut2"] <= 1.0:
            objs.append(_cutting(lay, T["cut2"], 1, since))
        for key, side in (("cut1", -1), ("cut2", 1)):
            if T[key] > 0.15:                                    # the kerf left behind
                objs.append(collar((jx + side * CUT, jy, jz), lay["axis"], "steel_dark", r=R * 1.03, length=0.3 * min(1.0, T[key]), obj=17)
                            if T["drop"] <= 0 else None)
    if lay["valve"]:
        x, y, z = lay["valve"]
        objs.append(_valve(lay, T["shut"]))
        turning = (-0.1 < T["d"] - 0.2 < 1.25) if not fixed else (2.1 < since < 3.35)
        if turning:
            import repairs
            a = math.pi / 2 * T["shut"]
            if lay.get("upright"):
                at = (x + math.sin(a) * 2.4, y + 4.6, z + math.cos(a) * 2.4)
                objs.append(repairs.hand("grab", at, (0.75, -0.6, -0.2), obj=910))
            else:
                at = (x + math.cos(a) * 2.4, y + math.sin(a) * 2.4, z + 4.6)
                objs.append(repairs.hand("grab", at, (0.55, -0.45, -0.7), obj=910))
    spout = lay["spout"]
    if fixed:
        k = min(1.0, max(0.0, T["flow"] / 0.5))              # the valve opens, then the water arrives
        if k > 0:
            end = spout[2] - (spout[2] - lay["land"]) * k
            objs.append(stream(spout, end, t, r0=1.35))
            objs.append(flow_arrows(lay["path"] if place != "kitchen" else lay["path"][::-1], t))
            if k >= 1.0:
                hit = (spout[0], spout[1], lay["land"])
                if place == "garden":
                    level = min(10.6, 1.0 + max(0.0, T["flow"] - 0.5) * 1.5)
                    objs[-2] = stream(spout, level, t, r0=1.35)
                    objs.append(disc(P(7, 9.4, level), 4.9 + level * 0.11, mat("water_flow"), n=40, obj=37))
                    hit = (spout[0], spout[1], level)
                if place != "garden":                      # nước dâng trong lòng chậu
                    w = min(7.5, 1.5 + max(0.0, T["flow"] - 0.5) * 1.8)
                    objs.append(disc(P(hit[0], hit[1], lay["land"] + 0.12), w * (0.72 if place == "kitchen" else 0.62), mat("puddle"), n=40, obj=37))
                    hit = (hit[0], hit[1], lay["land"] + 0.14)
                objs.append(splash(hit, t))
                objs.append(ripples((hit[0], hit[1], hit[2] + 0.02), t, rmax=4.6))
    else:
        k = T["leak"]
        if k > 0.02:
            objs.append(spray((jx, jy + R * 1.45, jz + 0.3), lay["leak_dir"], t, n=int(90 * k), speed=17.0 * (0.45 + 0.55 * k)))
            objs.append(spray((jx - 0.6, jy + R * 1.45, jz), (-0.75, 0.55, 0.25), t, seed=14, n=int(36 * k), speed=12.0 * (0.45 + 0.55 * k)))
            if place == "kitchen":
                objs.append(splash((jx, jy + 1.5, 0.4), t, seed=5, n=max(2, int(16 * k))))
            drip = (t * 1.6) % 1.0                               # the tap only dribbles: the pressure is lost at the joint
            objs.append(_ball(P(spout[0], spout[1], spout[2] - 6.0 * drip * drip), 0.34, "water_bead", obj=47, seg=8))
        objs.append(puddle(jx + 1.0, jy + 6.5, min(9.0, 3.6 + min(since, off + 1.2) * 0.7), t))
    return [o for o in objs if o is not None]


def camera(place, fixed, u, since=0.0, off=4.0):
    """In on the joint first when broken; out to the whole run when fixed."""
    lay = LAYOUT[place]
    jx, jy, jz = lay["joint"]
    wide = ((1.0, 4.0, 22.0), 140.0, 70.0)
    close = ((jx + 1.0, jy + 3.0, jz + 2.0), 66.0, 70.0)
    if fixed:
        a, b = close, wide
        k = _smooth((since - 4.4) / 2.0)
    else:
        a, b = wide, close
        k = _smooth((since - max(1.6, off - 2.6)) / 2.0)
    target = [p + (q - p) * k for p, q in zip(a[0], b[0])]
    dist = a[1] + (b[1] - a[1]) * k
    tilt = a[2] + (b[2] - a[2]) * k
    azim = 180.0 + 5.0 * (u - 0.5)
    if not fixed:                                               # lùi ra một chút khi cưa cho tay khỏi choán khung
        dist *= 1.0 + 0.12 * _smooth((since - off - 1.0) / 0.7) * (1.0 - _smooth((since - off - 4.2) / 0.9))
    if not fixed:                                               # swing round a little so the saw is seen side on
        azim += (-15.0 if VERT else 30.0) * _smooth((since - off - 1.0) / 0.7) * (1.0 - _smooth((since - off - 4.2) / 0.9))
    if VERT:                                                    # the tall frame turns the camera; turn it back
        azim -= 90.0
        dist *= 1.18
    return Camera(P(*target), dist, tilt, azim, 24.0)


def frame(place, fixed, t, t0, t1, off=None):
    """(meshes, camera, overlays) for a visit running from t0 to t1. `off`: seconds in, when the water is shut."""
    _materials()
    since = t - t0
    u = since / max(t1 - t0, 1e-6)
    off = off if off is not None else max(3.0, (t1 - t0) - 5.6)
    lay = LAYOUT[place]
    jx, jy, jz = lay["joint"]
    T = times(fixed, since, off)
    ov = []
    fade = min(1.0, max(0.0, (since - 0.3) / 0.3)) * min(1.0, max(0.0, (t1 - t - 0.1) / 0.3))
    if fade > 0:
        ov.append(("pill", P(-6, 4, 49) if place != "garden" else P(-6, 4, 42), NAMES[place], "dark", fade))
        above = P(jx, jy + 4, jz + 8.5)
        if not fixed:
            if T["d"] < 0.3:
                ov.append(("pill", above, "Cracked joint", "red", fade))
            elif T["cut1"] < 0:
                x, y, z = lay["valve"]
                at_ = P(x - 9.0, y + 4, z + 1.0) if lay.get("upright") else P(x, y + 4, z + 9.0)   # khỏi đè thẻ tên mẹo
                ov.append(("pill", at_, "1. Water off first", "accent", fade))
            elif T["drop"] < 0.5:
                ov.append(("pill", above, "2. Saw out the bad piece", "accent", fade))
            else:
                ov.append(("pill", above, "Cut both ends clean", "green", fade))
                ov.append(("pill", P(jx, jy + 10, 1.0), "Cracked piece", "red", fade))
        elif since < 2.3:
            ov.append(("pill", above, "New piece + 2 couplings", "accent", fade))
        elif since < 4.4:
            ov.append(("pill", above, "Water back on", "accent", fade))
        else:
            ov.append(("pill", above, "Water on - no leaks", "green", fade))
    return meshes(place, fixed, t, since, off), camera(place, fixed, u, since, off), ov
