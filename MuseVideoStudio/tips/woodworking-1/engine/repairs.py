"""Three repairs shown from the broken state to the working one: a tiled floor, a dripping tap, a dead light switch.

Every beat (intro, s1…, result) is its own staged action, so Muse only writes the words. Laid out in screen
terms like places.py: x to the right, y toward the viewer, z up.
"""
import math

import numpy as np

from scene import Camera, Light, mat, material, srgb, box, rod, lathe, merge, ribbon, disc, prism, ccw, rot_y, rot_z, PAINT, PLASTER, CLEAR, UNLIT, VERT
import places as pl
import props
from places import P, B, _ball
from common import Schedule, clamp01, ease, seg, pulse
from film import Scene, chrome, setup

KINDS = ("tile", "tap", "light")
_ready = False


def _materials():
    global _ready
    pl._materials()
    if _ready:
        return
    _ready = True
    flat = dict(fiber=0.03, pore=0.6, rough=0.93, f0=0.0)
    material("screed", PLASTER, srgb(150, 146, 138), **flat)
    material("crack", PLASTER, srgb(62, 58, 52), **flat)
    material("old_tile", PAINT, srgb(176, 152, 112), rough=0.55, f0=0.02)
    material("stain", PLASTER, srgb(112, 98, 78), **flat)
    material("adhesive", PLASTER, srgb(112, 116, 120), fiber=0.02, pore=0.4, rough=0.6, f0=0.03)
    material("adhesive_rib", PLASTER, srgb(146, 150, 154), fiber=0.02, pore=0.4, rough=0.6, f0=0.03)
    for name, col in (("tile_a0", (236, 238, 234)), ("tile_b0", (48, 92, 134)), ("tile_a1", (236, 218, 188)), ("tile_b1", (190, 96, 58))):
        material(name, PAINT, srgb(*col), rough=0.09, f0=0.07)
    material("grout_new", PLASTER, srgb(226, 224, 216), **flat)
    material("haze", CLEAR, srgb(206, 200, 184), alpha=0.42)
    material("shine", CLEAR, srgb(255, 255, 255), alpha=0.45)
    material("chalk", UNLIT, srgb(40, 110, 230))
    material("spacer", PAINT, srgb(255, 250, 235), rough=0.4, f0=0.04)
    material("rubber", PAINT, srgb(44, 44, 50), rough=0.62, f0=0.03)
    material("level_body", PAINT, srgb(244, 188, 24), rough=0.35, f0=0.05)
    material("bubble", UNLIT, srgb(150, 236, 110))
    material("counter", PLASTER, srgb(92, 94, 102), fiber=0.02, pore=0.8, rough=0.3, f0=0.06)
    material("towel", PLASTER, srgb(210, 196, 166), fiber=0.3, pore=0.8, rough=0.97, f0=0.0)
    material("cap_red", PAINT, srgb(214, 44, 40), rough=0.3, f0=0.05)
    material("washer_old", PAINT, srgb(64, 46, 28), rough=0.8, f0=0.02)
    material("washer_new", PAINT, srgb(232, 52, 40), rough=0.45, f0=0.04)
    material("wall_sage", PLASTER, srgb(174, 190, 172), fiber=0.02, pore=0.25, rough=0.95, f0=0.0)
    material("wall_clay", PLASTER, srgb(204, 170, 142), fiber=0.02, pore=0.25, rough=0.95, f0=0.0)
    material("plate", PAINT, srgb(246, 244, 238), rough=0.22, f0=0.06)
    material("plate_old", PAINT, srgb(206, 184, 128), rough=0.5, f0=0.03)
    material("scorch", CLEAR, srgb(70, 52, 34), alpha=0.28)
    material("dark", PAINT, srgb(34, 34, 40), rough=0.4, f0=0.04)
    material("spark", UNLIT, srgb(255, 232, 96))
    material("bulb_off", PAINT, srgb(196, 204, 214), rough=0.05, f0=0.12)
    material("bulb_on", UNLIT, srgb(255, 232, 130))
    material("ray", UNLIT, srgb(255, 214, 72))
    material("panel_grey", PAINT, srgb(188, 194, 202), rough=0.4, f0=0.04)
    material("breaker_on", PAINT, srgb(48, 172, 84), rough=0.4, f0=0.04)


def _cam(target, tilt, land, vert, azim=0.0):
    a = 180.0 + azim - (90.0 if VERT else 0.0)
    return Camera(P(*target), vert if VERT else land, tilt, a, 24.0)


def group(ms):
    """One mesh from a list of parts; nothing at all yet is fine."""
    return merge(ms) if ms else None


def _n(v):
    v = np.array(v, float)
    return v / (np.linalg.norm(v) + 1e-9)


def _w(v):
    """A screen direction in world terms."""
    return np.array((-v[0], v[1], v[2]), float)


def long_arm(m, anchor):
    """Draw the forearm out so that its end always lies outside the frame."""
    d = m.P.reshape(-1, 3) - anchor
    r = np.linalg.norm(d, axis=1)
    a = d[r > 0.9 * r.max()].mean(axis=0)
    a /= np.linalg.norm(a) + 1e-9
    along = d @ a
    d = d + a * (np.clip(along - 15.0, 0.0, None) * 1.6)[:, None]
    m.P = (d + anchor).reshape(m.P.shape).astype(m.P.dtype)
    return m


def hand(pose, anchor, fingers, back=(0, 0, 1), obj=900):
    """A hand at screen point `anchor`: fingers pointing along `fingers`, the back of the hand toward `back`."""
    x = _n(_w(fingers))
    z = _w(back)
    z = _n(z - x * (x @ z))
    R = np.stack([x, np.cross(z, x), z], axis=1)
    at = np.array(P(*anchor))
    return long_arm(props.hand_on(pose, at, R, obj=obj), at)


def holding(anchor, axis, arm, obj=900):
    """A fist closed round a tool handle running along `axis`, the forearm reaching off toward `arm`."""
    d = _n(_w(axis))
    a = _w(arm)
    fwd = -(a - d * (a @ d))
    at = np.array(P(*anchor))
    return long_arm(props.hand_on("fist", at, props.frame_from(fwd, d), obj=obj), at)


def cyl(p0, p1, r, name, obj=1, seg_=20):
    return rod(P(*p0), P(*p1), r, mat(name), seg=seg_, obj=obj)


def move(p0, p1, u, lift=0.0):
    u = ease(u)
    return tuple(a + (b - a) * u + (lift * math.sin(math.pi * u) if i == 2 else 0.0) for i, (a, b) in enumerate(zip(p0, p1)))


def screwdriver(tip, spin=0.0, hold=True, obj=860, scale=1.0, lean=(0.45, 0.55, 0.70), arm=(1.0, 0.35, 0.15)):
    """`lean`: which way the handle rises from the screw; `arm`: where the forearm goes, so it can keep off the work."""
    d = _n(lean)
    t = np.array(tip, float)
    at = lambda s: tuple(t + d * s * scale)
    ms = [cyl(at(0), at(5.2), 0.34 * scale, "steel", obj=obj), cyl(at(5.2), at(11.5), 1.05 * scale, "grip_red", obj=obj + 1)]
    ms.append(cyl(at(6.0), at(10.6), 1.12 * scale, "grip_red", obj=obj + 1, seg_=6 + 2 * (int(spin * 4) % 2)))
    if hold:
        ms.append(holding(at(9.0), d, arm, obj=obj + 2))
    return merge(ms)


class Job:
    """One repair: `draw(key, u, s, t)` stages the beat, `cam(key, u)` films it."""
    MIN = {}
    last = "result"

    def __init__(self, variant):
        _materials()
        self.v = int(variant) % 2

    def light(self):
        return Light(center=(0, 0, 0), radius=70.0)

    def relight(self, light, key, u):
        pass

    def sounds(self, key, b, sfx):
        pass


# ------------------------------------------------------------------ 1. a tiled floor
class Tile(Job):
    MIN = {"intro": 7.5, "s1": 6.0, "s2": 8.0, "s3": 10.0, "s4": 6.5, "s5": 8.5, "s6": 7.5, "s7": 6.5, "result": 8.0}
    XS = (-27.0, -15.0, -3.0, 9.0, 21.0, 27.0)          # the last column is narrow: its tiles have to be cut
    YS = (-30.0, -18.0, -6.0, 6.0, 18.0, 30.0)
    G = 0.3                                              # half a joint
    Z0, Z1 = 0.45, 1.35

    def cam(self, key, u):
        y = -5.0 if VERT else 3.0                        # the tall frame wants the floor lower than the wide one
        if key == "s1":
            return _cam((-3, y - 1, 0), 30.0 - 4 * u, 132, 142)
        if key == "s2":
            return _cam((0, y - 2 + 4 * u, 0), 40.0, 134, 152)
        if key == "s4":
            return _cam((-2, y, 0), 46.0, 116, 136)
        if key == "s5":
            k = seg(u, 0.55, 0.85)
            return _cam((17 - 9 * k, 34 - (34 - y) * k, 0), 38.0, 80 + 56 * k, 98 + 45 * k)
        if key == "result":
            k = ease(u)
            return _cam((0, y, 0), 30.0 + 26.0 * k, 150 - 16 * k, 164 - 10 * k, azim=-9 + 18 * k)
        return _cam((0.0, y, 0.0), 32.0, 150.0, 160.0)

    # geometry ---------------------------------------------------
    def room(self):
        ms = [B(-90, 90, -46, 110, -2.0, 0.0, "screed", bevel=0.0, obj=1)]
        ms.append(B(-70, 70, -35, -31.5, 0.0, 34.0, "wall_sage", bevel=0.1, obj=2))
        ms.append(B(-70, 70, -31.5, -30.6, 0.0, 3.2, "plate", bevel=0.25, obj=3))
        for x0, x1, y0, y1, z0, z1, ob in ((-52, -28.5, -30, 16, 0, 1.6, 4), (-52, -50, -30, 16, 1.6, 13, 5), (-30.5, -28.5, -30, 16, 1.6, 13, 6),
                                            (-50, -30.5, -30, -28, 1.6, 13, 7), (-50, -30.5, 14, 16, 1.6, 13, 8)):
            ms.append(B(x0, x1, y0, y1, z0, z1, "porcelain", bevel=0.7, obj=ob))          # the bathtub
        return merge(ms)

    def colour(self, i, j):
        return "tile_%s%d" % ("a" if (i + j) % 2 else "b", self.v)

    def tile(self, i, j, lift=0.0, obj=None):
        x0, x1, y0, y1 = self.XS[i] + self.G, self.XS[i + 1] - self.G, self.YS[j] + self.G, self.YS[j + 1] - self.G
        return B(x0, x1, y0, y1, self.Z0 + lift, self.Z1 + lift, self.colour(i, j), bevel=0.22, obj=obj or 100 + j * 6 + i)

    def centre(self, i, j):
        return (self.XS[i] + self.XS[i + 1]) / 2, (self.YS[j] + self.YS[j + 1]) / 2

    def full(self, lift=None, narrow=True):
        ms = []
        for j in range(5):
            for i in range(5 if narrow else 4):
                ms.append(self.tile(i, j, lift(i, j) if lift else 0.0))
        return merge(ms)

    def spacers(self, upto=99):
        ms, k = [], 0
        for j in range(1, 5):
            for i in range(1, 5):
                if k < upto:
                    x, y = self.XS[i], self.YS[j]
                    ms.append(B(x - 1.3, x + 1.3, y - 0.26, y + 0.26, 0.5, 1.6, "spacer", bevel=0.05, obj=200))
                    ms.append(B(x - 0.26, x + 0.26, y - 1.3, y + 1.3, 0.5, 1.6, "spacer", bevel=0.05, obj=200))
                k += 1
        return group(ms)

    def adhesive(self, rows):
        """`rows` 0..5 rows spread so far, each swept left to right."""
        ms = []
        for j in range(5):
            f = clamp01(rows - j)
            if f <= 0:
                continue
            x1 = -27.0 + 54.0 * f
            ms.append(B(-27, x1, self.YS[j], self.YS[j + 1], 0.0, 0.2, "adhesive", bevel=0.0, obj=90 + j))
            y = self.YS[j] + 1.0
            while y < self.YS[j + 1] - 0.5:
                ms.append(cyl((-26.8, y, 0.2), (x1 - 0.2, y, 0.2), 0.34, "adhesive_rib", obj=96, seg_=8))
                y += 1.8
        return group(ms)

    def broken(self):
        ms = []
        shapes = (((-24, -24), (-13, -26), (-11, -17), (-17, -13), (-25, -16)), ((-6, -10), (4, -12), (2, -3), (-3, 1)),
                  ((10, 6), (20, 4), (22, 13), (14, 17), (9, 13)), ((-22, 9), (-14, 7), (-12, 18), (-21, 19)), ((8, -26), (18, -24), (14, -17)),
                  ((-4, 19), (6, 21), (3, 27), (-6, 26)))
        for k, poly in enumerate(shapes):
            top = 0.7 + 0.12 * (k % 3)
            ms.append(prism(ccw(np.array([(-x, y) for x, y in poly], float)), 0.0, top, mat=mat("old_tile"), bevel=0.2, obj=30 + k))
            mx, my = sum(x for x, _ in poly) / len(poly), sum(y for _, y in poly) / len(poly)
            (ax, ay), (bx, by) = poly[0], poly[len(poly) // 2]
            ms.append(ribbon([P(ax, ay, top), P(mx + 0.9, my - 0.6, top), P(mx - 0.5, my + 0.8, top), P(bx, by, top)], 0.3, mat("crack"), z=top + 0.04, obj=50 + k))
        rng = np.random.default_rng(4)
        for k in range(7):
            x, y = rng.uniform(-22, 22), rng.uniform(-25, 26)
            pts = [(x, y)]
            for _ in range(7):
                x, y = x + rng.uniform(-3.4, 3.8), y + rng.uniform(-1.5, 3.2)
                pts.append((x, y))
            ms.append(ribbon([P(a, b, 0.04) for a, b in pts], 0.34, mat("crack"), z=0.05 + 0.003 * k, obj=40))
        for k in range(60):
            x, y, r = rng.uniform(-26, 26), rng.uniform(-28, 30), rng.uniform(0.25, 0.9)
            ms.append(B(x - r, x + r, y - r * 0.7, y + r * 0.7, 0.0, r * 0.8, "old_tile" if k % 3 else "crack", bevel=0.2, obj=45))
        for k, (x, y, r) in enumerate(((-9, 14, 5.5), (15, -9, 4.0), (-18, -4, 3.2))):
            ms.append(disc(P(x, y, 0.08 + 0.004 * k), r, mat("stain"), n=26, obj=46))
        return merge(ms)

    # tools ------------------------------------------------------
    def trowel(self, x, y):
        ms = [B(x - 0.35, x + 0.35, y - 6, y + 6, 0.45, 5.0, "steel", bevel=0.08, obj=800)]
        for k in range(9):
            ms.append(B(x - 0.35, x + 0.35, y - 6 + k * 1.4, y - 5.4 + k * 1.4, 0.0, 0.5, "steel", bevel=0.05, obj=800))
        for dy in (-3.4, 3.4):
            ms.append(cyl((x, y + dy, 4.8), (x + 1.2, y + dy, 7.6), 0.4, "steel_dark", obj=801))
        ms.append(cyl((x + 1.2, y - 4.4, 7.8), (x + 1.2, y + 4.4, 7.8), 1.15, "tool_handle", obj=802))
        ms.append(holding((x + 1.2, y + 0.6, 7.8), (0, 1, 0), (0.8, 0.85, 0.28), obj=803))
        return merge(ms)

    def mallet(self, x, y, up):
        z = self.Z1 + 0.1 + 7.5 * up
        ms = [cyl((x, y, z), (x, y, z + 5.0), 2.5, "rubber", obj=810)]
        d = _n((0.72, 0.62, 0.28 + 0.45 * up))
        a = np.array((x, y, z + 2.5), float)
        ms.append(cyl(tuple(a), tuple(a + d * 13), 0.95, "tool_handle", obj=811))
        ms.append(holding(tuple(a + d * 11), d, (0.85, 0.7, 0.3), obj=812))
        return merge(ms)

    def float_tool(self, x, y):
        ms = [B(x - 5.5, x + 5.5, y - 3.0, y + 3.0, self.Z1 + 0.05, self.Z1 + 1.2, "rubber", bevel=0.4, obj=820),
              B(x - 5.5, x + 5.5, y - 3.0, y + 3.0, self.Z1 + 1.2, self.Z1 + 1.9, "level_body", bevel=0.2, obj=821)]
        for dy in (-1.9, 1.9):
            ms.append(cyl((x, y + dy, self.Z1 + 1.8), (x, y + dy, self.Z1 + 4.6), 0.55, "tool_handle", obj=822))
        ms.append(cyl((x, y - 2.9, self.Z1 + 4.9), (x, y + 2.9, self.Z1 + 4.9), 1.05, "tool_handle", obj=823))
        ms.append(holding((x, y + 0.3, self.Z1 + 4.9), (0, 1, 0), (1.0, 0.0, 0.34), obj=824))
        return merge(ms)

    def level(self, x, y, drop):
        z = self.Z1 + drop
        ms = [B(x - 17, x + 17, y - 1.3, y + 1.3, z, z + 2.6, "level_body", bevel=0.35, obj=830),
              B(x - 3.0, x + 3.0, y - 0.9, y + 0.9, z + 2.6, z + 2.75, "dark", bevel=0.05, obj=831),
              _ball(P(x, y, z + 2.9), 0.75, "bubble", obj=832)]
        for dx in (-1.1, 1.1):
            ms.append(B(x + dx - 0.1, x + dx + 0.1, y - 0.9, y + 0.9, z + 2.75, z + 3.1, "plate", bevel=0.02, obj=833))
        return merge(ms)

    def cutter(self, u):
        """The cutter in front of the floor: score (u < .5), snap, then the offcut is free."""
        ms = [B(9, 33, 33, 52, 0.0, 1.0, "dark", bevel=0.3, obj=840)]
        for y in (34.0, 51.0):
            ms.append(B(19.0, 23.0, y - 1.0, y + 1.0, 1.0, 5.6, "cap_red", bevel=0.4, obj=841))
        ms.append(cyl((21.0, 34.0, 5.2), (21.0, 51.0, 5.2), 0.5, "chrome", obj=842))
        yk = 49.0 - 13.0 * seg(u, 0.1, 0.42)
        ms.append(cyl((21.0, yk, 2.9), (21.0, yk, 3.9), 1.0, "steel_dark", obj=843))
        ms.append(B(19.8, 22.2, yk - 1.3, yk + 1.3, 3.7, 6.0, "level_body", bevel=0.4, obj=844))
        ms.append(cyl((21.0, yk, 6.0), (23.5, yk + 3.5, 10.0), 0.55, "chrome", obj=845))
        ms.append(cyl((23.0, yk + 2.8, 9.2), (25.0, yk + 5.6, 12.4), 1.0, "rubber", obj=846))
        if u < 0.5:
            ms.append(holding((24.2, yk + 4.4, 11.0), _n((2.5, 3.5, 4.0)), (1.0, 0.1, 0.12), obj=847))
        return merge(ms)

    # beats ------------------------------------------------------
    def draw(self, key, u, s, t):
        ms, ov = [self.room()], []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        if key == "intro":
            ms.append(self.broken())
            say(-2, 2, 6, "Cracked old floor", "red", a)
        elif key == "s1":
            ux, uy = seg(u, 0.1, 0.45), seg(u, 0.5, 0.85)
            x_tip, y_tip = -27 + 54 * uy, -30 + 60 * ux
            if ux > 0:
                ms.append(ribbon([P(-3, -30, 0.1), P(-3, y_tip, 0.1)], 0.55, mat("chalk"), z=0.12, obj=60))
            if uy > 0:
                ms.append(ribbon([P(-27, 6, 0.1), P(x_tip, 6, 0.1)], 0.55, mat("chalk"), z=0.14, obj=61))
            if 0.06 < u < 0.9:
                tip = P(-3, y_tip, 0.2) if u < 0.47 else P(x_tip, 6, 0.2)
                ms.append(props.pen_hand(tip, yaw=-2.1))
            if u > 0.86:
                ov.append(("badge", P(-3, 6, 6), "check", clamp01((u - 0.86) / 0.08)))
            say(12, -16, 4, "Start from the centre", "accent", a)
        elif key == "s2":
            rows = 5.0 * clamp01((u - 0.05) / 0.88)
            ms.append(self.adhesive(rows))
            j = min(4, int(rows))
            f = clamp01(rows - j)
            if 0.04 < u < 0.95:
                ms.append(self.trowel(-27 + 54 * f, (self.YS[j] + self.YS[j + 1]) / 2))
            say(0, -30, 9, "Notched trowel: even ridges", "accent", a)
        elif key == "s3":
            ms.append(self.adhesive(5.0))
            order = [(i, j) for j in range(5) for i in range(4)]
            p = clamp01((u - 0.03) / 0.9) * len(order)
            placed = 0
            for k, (i, j) in enumerate(order):
                q = (p - k) * 1.25
                if q <= 0:
                    continue
                drop = 1.0 - ease(q)
                wob = 0.35 * ((i * 3 + j * 5) % 3) / 2.0
                ms.append(self.tile(i, j, 9.0 * drop + wob))
                if q >= 1:
                    placed += 1
                if k == min(len(order) - 1, int(p)):                 # the hand stays with the tile being set
                    cx, cy = self.centre(i, j)
                    ms.append(hand("flat", (cx + 0.5, cy + 0.5, self.Z1 + 9.0 * drop + wob + 1.6), (-0.55, -0.72, -0.28), obj=900))
            ms.append(self.spacers(max(0, placed - 5)))
            say(0, -32, 10, "Tiles + spacers", "accent", a)
        elif key == "s4":
            ms.append(self.adhesive(5.0))
            spots = ((0, 1), (1, 2), (2, 1), (3, 2), (2, 3), (1, 3))
            p = clamp01(u / 0.68) * len(spots)
            done = {c for k, c in enumerate(spots) if p > k + 0.62}
            ms.append(self.full(lambda i, j: 0.0 if (i, j) in done or u > 0.68 else 0.35 * ((i * 3 + j * 5) % 3) / 2.0, narrow=False))
            ms.append(self.spacers())
            if u < 0.68:
                k = min(len(spots) - 1, int(p))
                q = p - k
                up = 1.0 - ease(q / 0.6) if q < 0.6 else ease((q - 0.6) / 0.4)
                cx, cy = self.centre(*spots[k])
                ms.append(self.mallet(cx, cy, up))
            else:
                ms.append(self.level(-3, 0, 9.0 * (1 - seg(u, 0.68, 0.8))))
                if u > 0.84:
                    ov.append(("badge", P(-3, 0, 12), "check", clamp01((u - 0.84) / 0.08)))
                    say(-3, -20, 6, "Perfectly level", "green", clamp01((u - 0.84) / 0.08))
        elif key == "s5":
            ms.append(self.adhesive(5.0))
            ms.append(self.full(narrow=False))
            ms.append(self.spacers())
            ms.append(self.cutter(u))
            col = "tile_a%d" % self.v
            gap = 1.1 * seg(u, 0.5, 0.56)
            if u < 0.5:
                ms.append(B(15.3, 26.7, 36.3, 47.7, 1.0, 1.9, col, bevel=0.2, obj=850))
                yk = 49.0 - 13.0 * seg(u, 0.1, 0.42)
                if u > 0.12:
                    ms.append(ribbon([P(21, 47.6, 1.93), P(21, max(36.4, yk), 1.93)], 0.3, mat("steel_dark"), z=1.93, obj=851))
                say(14, 34, 9, "1. Score once", "accent", a)
            else:
                ms.append(B(15.3 - gap, 21 - gap, 36.3, 47.7, 1.0, 1.9, col, bevel=0.2, obj=850))
                # the offcut flies to the narrow gap, then the other four follow
                go = seg(u, 0.62, 0.8)
                cx, cy, cz = move((24.0 + gap, 42.0, 1.45), (24.0, 24.0, (self.Z0 + self.Z1) / 2), (u - 0.62) / 0.18, lift=10.0)
                w = 2.7
                ms.append(B(cx - w, cx + w, cy - 5.7, cy + 5.7, cz - 0.45, cz + 0.45, self.colour(4, 4), bevel=0.2, obj=852))
                if 0.6 < u < 0.82:
                    ms.append(hand("grab", (cx + 1.0, cy + 1.0, cz + 1.2), (-0.6, -0.6, -0.5), obj=900))
                if u < 0.64:
                    say(14, 34, 9, "2. Snap it clean", "accent", a)
                for k, j in enumerate((3, 2, 1, 0)):
                    q = seg(u, 0.8 + 0.035 * k, 0.86 + 0.035 * k)
                    if q > 0:
                        ms.append(self.tile(4, j, 9.0 * (1 - q)))
        elif key == "s6":
            d = -62.0 + 124.0 * clamp01((u - 0.05) / 0.86)
            ms.append(self.adhesive(5.0))
            ms.append(self.full())
            ms.append(self.grout(d))
            for j in range(5):
                for i in range(5):
                    cx, cy = self.centre(i, j)
                    if cx + cy < d - 5:
                        ms.append(B(self.XS[i] + 0.3, self.XS[i + 1] - 0.3, self.YS[j] + 0.3, self.YS[j + 1] - 0.3, self.Z1 + 0.01, self.Z1 + 0.05, "haze", bevel=0.0, obj=210))
            if 0.04 < u < 0.93:
                x = max(-24.0, min(24.0, d / 2 + 12.0 * math.sin(s * 3.2)))
                ms.append(self.float_tool(x, max(-27.0, min(27.0, d - x))))
            say(0, -32, 9, "Press grout into every joint", "accent", a)
        elif key == "s7":
            p = 5.0 * clamp01((u - 0.05) / 0.84)
            ms.append(self.adhesive(5.0))
            ms.append(self.full())
            ms.append(self.grout(99))
            for j in range(5):
                f = clamp01(p - j)
                x_front = -27 + 54 * f if j % 2 == 0 else 27 - 54 * f
                for i in range(5):
                    cx = self.centre(i, j)[0]
                    wiped = f >= 1 or (f > 0 and (cx < x_front if j % 2 == 0 else cx > x_front))
                    if not wiped:
                        ms.append(B(self.XS[i] + 0.3, self.XS[i + 1] - 0.3, self.YS[j] + 0.3, self.YS[j + 1] - 0.3, self.Z1 + 0.01, self.Z1 + 0.05, "haze", bevel=0.0, obj=210))
            j = min(4, int(p))
            f = clamp01(p - j)
            if 0.04 < u < 0.91:
                x = -27 + 54 * f if j % 2 == 0 else 27 - 54 * f
                y = (self.YS[j] + self.YS[j + 1]) / 2 + 2.5 * math.sin(s * 9)
                ms.append(props.sponge(P(x, y, self.Z1 + 0.1), rz=0.3, hand=False))
                ms.append(hand("flat", (x + 0.6, y + 0.8, self.Z1 + 2.5), (-0.75, -0.62, -0.22), obj=781))
            say(0, -32, 9, "Wipe off the haze", "accent", a)
        else:
            ms.append(self.adhesive(5.0))
            ms.append(self.full())
            ms.append(self.grout(99))
            d = -90.0 + ((s * 38.0) % 180.0)
            for j in range(5):
                for i in range(5):
                    cx, cy = self.centre(i, j)
                    if abs(cx + cy - d) < 9:
                        ms.append(B(self.XS[i] + 1.2, self.XS[i + 1] - 1.2, self.YS[j] + 1.2, self.YS[j + 1] - 1.2, self.Z1 + 0.01, self.Z1 + 0.04, "shine", bevel=0.0, obj=211))
            say(0, -22, 8, "New floor. Done!", "green", clamp01(s / 0.4))
            if s > 1.0:
                ov.append(("badge", P(0, 4, 10), "check", clamp01((s - 1.0) / 0.3) * (1 - seg(u, 0.55, 0.62))))
        return ms, self.cam(key, u), ov

    def grout(self, upto):
        ms = []
        step = 3.0
        for x in self.XS:
            y = -30.0
            while y < 30.0:
                if x + y < upto:
                    ms.append(B(x - 0.34, x + 0.34, y, min(30.0, y + step), 0.2, self.Z1 - 0.14, "grout_new", bevel=0.0, obj=220))
                y += step
        for y in self.YS:
            x = -27.0
            while x < 27.0:
                if x + y < upto:
                    ms.append(B(x, min(27.0, x + step), y - 0.34, y + 0.34, 0.2, self.Z1 - 0.15, "grout_new", bevel=0.0, obj=221))
                x += step
        return group(ms)

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "s2":
            sfx.extend((b.t0 + d * (0.05 + 0.176 * j), "slide", d * 0.15) for j in range(5))
        elif key == "s3":
            sfx.extend((b.t0 + d * (0.03 + 0.045 * k) + 0.2, "tap", 0.45) for k in range(0, 20, 2))
        elif key == "s4":
            sfx.extend((b.t0 + d * 0.68 * (k + 0.6) / 6, "mallet", 0.8) for k in range(6))
            sfx.append((b.t0 + d * 0.86, "ding", 0.7))
        elif key == "s5":
            sfx.append((b.t0 + d * 0.1, "chisel", 0.6))
            sfx.append((b.t0 + d * 0.5, "snap", 0.9))
            sfx.extend((b.t0 + d * (0.84 + 0.035 * k), "tap", 0.5) for k in range(4))
        elif key in ("s6", "s7"):
            sfx.extend((b.t0 + 0.4 + k * 1.3, "slide", 0.9) for k in range(int((d - 1.0) / 1.3)))
        elif key == "result":
            sfx.append((b.t0 + 1.0, "ding", 1.0))


# ------------------------------------------------------------------ 2. a dripping tap
class Tap(Job):
    MIN = {"intro": 7.5, "s1": 6.0, "s2": 5.5, "s3": 7.0, "s4": 8.0, "s5": 7.0, "s6": 9.0, "result": 10.0}
    X, Y = 0.0, -5.0                                     # where the tap stands
    NOZ = (0.0, 6.5, 7.0)
    TRAY = {"cap": (13.5, 12.0, 0.9), "screw": (18.0, 12.5, 0.9), "handle": (23.0, 8.0, 0.9), "bonnet": (14.5, 4.5, 0.9), "cart": (22.0, -1.5, 2.2)}
    HOME = {"cap": (0.0, -5.0, 16.0), "screw": (0.0, -5.0, 15.6), "handle": (0.0, -5.0, 13.4), "bonnet": (0.0, -5.0, 10.0), "cart": (0.0, -5.0, 9.0)}

    def cam(self, key, u):
        wide = _cam((3.0, 1.0, 5.0), 60.0, 92, 126)
        near = _cam((2.0, -3.0, 11.5), 64.0, 82, 112)
        if key == "intro":
            # mở đầu dí sát miệng vòi đang nhỏ giọt, rồi lùi ra thấy cả vòi và chậu
            return _cam((0.0, 6.5, 4.0), 74.0, 40, 52, azim=48.0).lerp(_cam((0.0, 1.0, 6.0), 60.0, 74, 100), seg(u, 0.4, 0.62))
        if key == "s1":
            return _cam((-7.0, -6.0, 7.0), 68.0, 76, 104)
        if key in ("s2", "s3"):
            return near.lerp(wide, seg(u, 0.55, 0.85) * 0.6)
        if key == "s4":
            return near.lerp(wide, seg(u, 0.5, 0.8) * 0.7)
        if key == "s5":
            return wide.lerp(_cam((20.0, -2.5, 2.0), 42.0, 34, 46), seg(u, 0.0, 0.22))
        if key == "s6":
            return near.lerp(wide, 0.55 - 0.55 * seg(u, 0.2, 0.6))
        k = ease(u)
        return _cam((0.0, 2.0, 5.0), 60.0 + 6 * k, 74 + 16 * k, 98 + 22 * k, azim=-8 + 16 * k)

    def room(self, valve):
        ms = []
        for x0, x1, y0, y1 in ((-44, -11, -20, 26), (11, 44, -20, 26), (-11, 11, -20, -0.5), (-11, 11, 17, 26)):
            ms.append(B(x0, x1, y0, y1, -3.0, 0.0, "counter", bevel=0.25, obj=2))
        ms.append(B(-11.4, 11.4, -0.9, 17.4, -7.0, -5.2, "porcelain", bevel=0.4, obj=4))
        for x0, x1, y0, y1 in ((-11.4, -10.2, -0.9, 17.4), (10.2, 11.4, -0.9, 17.4), (-10.2, 10.2, -0.9, 0.3), (-10.2, 10.2, 16.2, 17.4)):
            ms.append(B(x0, x1, y0, y1, -5.2, 0.6, "porcelain", bevel=0.5, obj=5))
        ms.append(disc(P(0, 8.0, -5.15), 1.2, mat("chrome"), n=24, obj=6))
        for i in range(-6, 6):
            for k in range(0, 6):
                ms.append(B(i * 8.6 + 0.12, i * 8.6 + 8.48, -21.0, -20.0, -3 + k * 8.6 + 0.12, -3 + k * 8.6 + 8.48, "tile_wall", bevel=0.1, obj=7))
        ms.append(B(-60, 60, -22.0, -20.9, -10, 60, "grout", bevel=0.0, obj=8))
        ms.append(B(-60, 60, 22.0, 23.6, -70.0, -3.0, "cabinet", bevel=0.2, obj=14))
        for x0 in (-44.0, -14.5, 15.0):
            ms.append(B(x0, x0 + 28.0, 23.6, 24.4, -52.0, -6.5, "cabinet", bevel=0.6, obj=15))
            ms.append(_ball(P(x0 + 24.5, 25.2, -12.0), 1.1, "chrome", obj=16))
        ms.append(B(10.8, 31.0, -6.0, 16.5, 0.0, 0.45, "towel", bevel=0.2, obj=9))
        # the shut-off valve on the wall
        ms.append(cyl((-15.0, -18.4, 0.0), (-15.0, -18.4, 11.0), 0.9, "chrome", obj=10))
        ms.append(_ball(P(-15.0, -18.4, 8.0), 1.9, "brass_tap", obj=11))
        ms.append(cyl((-15.0, -20.0, 8.0), (-15.0, -16.2, 8.0), 1.1, "brass_tap", obj=12))
        turn = math.pi / 2 * valve
        dx, dz = math.sin(turn) * 3.6, math.cos(turn) * 3.6
        ms.append(cyl((-15.0 - dx, -15.8, 8.0 - dz), (-15.0 + dx, -15.8, 8.0 + dz), 0.85, "valve_red", obj=13))
        # base, body and spout: these never come off
        x, y = self.X, self.Y
        ms.append(lathe([(0, 0.01), (0, 3.7), (0.8, 3.5), (1.5, 2.5)], P(x, y, 0), (0, 0, 1), [mat("chrome")] * 3, seg=40, obj=20))
        ms.append(cyl((x, y, 1.4), (x, y, 10.0), 2.3, "chrome", obj=21, seg_=32))
        path = [(x, y + 1.0, 7.6), (x, y + 4.0, 9.4), (x, y + 8.0, 9.6), (x, y + 11.0, 8.8), (x, y + 11.5, 7.2)]
        for a, b in zip(path, path[1:]):
            ms.append(cyl(a, b, 1.35, "chrome", obj=22))
            ms.append(_ball(P(*b), 1.36, "chrome", obj=23))
        ms.append(cyl((x, y + 11.5, 7.3), (x, y + 11.5, 6.8), 1.5, "steel_dark", obj=24))
        return merge(ms)

    def pool(self, depth):
        """Water standing in the basin, its surface square to the walls."""
        return B(-10.2, 10.2, 0.3, 16.2, -5.2, -5.05 + 0.9 * depth, "water_flow", bevel=0.0, obj=49)

    # the parts that come off --------------------------------------
    def part(self, name, pos, spin=0.0, washer="washer_old", washer_off=(0.0, 0.0, 0.0)):
        x, y, z = pos
        if name == "cap":
            return merge([cyl((x, y, z - 0.35), (x, y, z + 0.35), 1.35, "cap_red", obj=30), _ball(P(x, y, z + 0.3), 0.5, "cap_red", obj=30)])
        if name == "screw":
            return merge([cyl((x, y, z - 0.6), (x, y, z), 0.3, "steel_dark", obj=31), cyl((x, y, z), (x, y, z + 0.35), 0.72, "steel", obj=31)])
        if name == "handle":
            ms = [cyl((x, y, z), (x, y, z + 2.2), 1.6, "chrome", obj=32)]
            for k in range(4):
                a = spin + k * math.pi / 2 + 0.3
                e = (x + 4.2 * math.cos(a), y + 4.2 * math.sin(a), z + 1.3)
                ms.append(cyl((x, y, z + 1.3), e, 0.7, "chrome", obj=33))
                ms.append(_ball(P(*e), 1.05, "chrome", obj=34))
            return merge(ms)
        if name == "bonnet":
            poly = [(-x + 2.7 * math.cos(spin + k * math.pi / 3), y + 2.7 * math.sin(spin + k * math.pi / 3)) for k in range(6)]
            return merge([prism(ccw(np.array(poly, float)), z, z + 2.0, mat=mat("chrome"), bevel=0.25, obj=35),
                          cyl((x, y, z + 2.0), (x, y, z + 3.0), 1.7, "chrome", obj=36)])
        # the cartridge: stands in the body, lies on the towel
        lie = z < 4.0
        at = (lambda s: (x + s, y, z)) if lie else (lambda s: (x, y, z + s))
        ms = [cyl(at(-2.6), at(2.6), 1.45, "brass_tap", obj=37), cyl(at(2.6), at(5.4), 0.75, "brass_tap", obj=38),
              cyl(at(-0.4), at(0.4), 1.75, "brass_tap", obj=39)]
        wx, wy, wz = washer_off
        o = at(-3.0)
        if washer:
            d = (0.45, 0, 0) if lie else (0, 0, 0.45)
            ms.append(cyl((o[0] - d[0] + wx, o[1] + wy, o[2] - d[2] + wz), (o[0] + d[0] + wx, o[1] + wy, o[2] + d[2] + wz), 1.7, washer, obj=40))
            if washer == "washer_old":
                ms.append(cyl((o[0] - 0.6 + wx, o[1] + 1.4 + wy, o[2] + 0.9 + wz), (o[0] + 0.6 + wx, o[1] + 1.75 + wy, o[2] - 0.2 + wz), 0.14, "crack", obj=41))
        return merge(ms)

    def assembled(self, turn=0.0):
        return merge([self.part("bonnet", self.HOME["bonnet"]), self.part("handle", self.HOME["handle"], spin=turn),
                      self.part("cap", self.HOME["cap"])])

    def wrench(self, pos, turn, hold=True):
        x, y, z = pos
        a = 0.45 + turn
        d = (math.cos(a), math.sin(a), 0.06)
        at = lambda s: (x + d[0] * s, y + d[1] * s, z + d[2] * s)
        ms = []
        for k in range(20):
            q0, q1 = math.pi * 2 * k / 20, math.pi * 2 * (k + 1) / 20
            ms.append(cyl((x + 3.2 * math.cos(q0), y + 3.2 * math.sin(q0), z), (x + 3.2 * math.cos(q1), y + 3.2 * math.sin(q1), z), 0.6, "steel", obj=870, seg_=8))
        ms.append(cyl(at(3.4), at(15.0), 0.75, "steel", obj=871))
        ms.append(cyl(at(10.0), at(15.4), 1.0, "grip_blue", obj=872))
        if hold:
            ms.append(holding(at(13.0), _n(d), (0.55, 0.75, 0.45), obj=873))
        return merge(ms)

    def drips(self, t, rate):
        ms = []
        nx, ny, nz = self.NOZ
        if rate > 0.05:
            q = (t * 1.15) % 1.0
            if q < 0.72:
                z = nz - 0.6 - (nz - 0.6 + 4.9) * (q / 0.72) ** 2
                r = 1.15 * rate
                ms.append(_ball(P(nx, ny, z), r, "water_bead", obj=47))
                ms.append(lathe([(0, r * 0.9), (r * 2.4, 0.01)], P(nx, ny, z), (0, 0, 1), [mat("water_bead")], seg=10, obj=47))
            else:
                ms.append(pl.ripples((nx, ny, -5.0), (q - 0.72) / 0.84, rmax=3.6))
            ms.append(_ball(P(nx, ny, nz - 0.3), 0.7 * rate * min(1.0, q * 1.4), "water_bead", obj=48))
        return group(ms)

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        valve = 0.0
        if key == "s1":
            valve = seg(u, 0.25, 0.62)
        elif key in ("s2", "s3", "s4", "s5", "s6"):
            valve = 1.0
        elif key == "result":
            valve = 1.0 - seg(u, 0.03, 0.16)
        ms = [self.room(valve)]
        H, T = self.HOME, self.TRAY
        if key == "intro":
            ms += [self.assembled(), self.drips(t, 1.0), self.pool(0.3)]
            say(0, -19, 27, "Dripping all night", "red", pulse(u, 0.56, 0.98, 0.06))
            if u < 0.5:
                say(3.0, 12.0, 1.0, "Drip... drip... drip", "red", pulse(u, 0.05, 0.48, 0.06))
        elif key == "s1":
            ms += [self.assembled(), self.drips(t, 1.0 - seg(u, 0.4, 0.8))]
            if 0.08 < u < 0.82:
                turn = math.pi / 2 * valve
                ms.append(hand("grab", (-15.0 - math.sin(turn) * 3.0, -15.2, 8.0 - math.cos(turn) * 3.0), (0.9, -0.42, 0.1), obj=880))
            say(-6, -19, 27, "Shut the water off", "accent", a)
        elif key == "s2":
            flick = seg(u, 0.42, 0.55)
            cap = move(H["cap"], T["cap"], (u - 0.45) / 0.45, lift=9.0) if u > 0.45 else (H["cap"][0], H["cap"][1], H["cap"][2] + 0.8 * flick)
            ms += [self.part("bonnet", H["bonnet"]), self.part("handle", H["handle"]), self.part("cap", cap), self.part("screw", H["screw"])]
            if 0.08 < u < 0.62:
                k = seg(u, 0.1, 0.36)
                tip = move((4.5, -1.0, 20.0), (1.25, -4.5, 15.6 + 1.2 * flick), k)
                ms.append(screwdriver(tip))
            say(0, -19, 29, "Pop the cap off", "accent", a)
        elif key == "s3":
            out = seg(u, 0.12, 0.42)
            screw = (H["screw"][0], H["screw"][1], H["screw"][2] + 2.4 * out)
            if u > 0.5:
                screw = move((0, -5, 18.0), T["screw"], (u - 0.5) / 0.18, lift=6.0)
            handle = move(H["handle"], T["handle"], (u - 0.7) / 0.22, lift=11.0) if u > 0.7 else H["handle"]
            ms += [self.part("cap", T["cap"]), self.part("bonnet", H["bonnet"]), self.part("handle", handle), self.part("screw", screw)]
            if 0.06 < u < 0.46:
                ms.append(screwdriver((screw[0], screw[1], screw[2] + 0.4), spin=s * 3))
            if 0.68 < u < 0.93:
                ms.append(hand("grab", (handle[0] + 1.2, handle[1] + 0.8, handle[2] + 3.0), (-0.55, -0.6, -0.55), obj=900))
            say(0, -19, 29, "Unscrew the handle", "accent", a)
        elif key == "s4":
            spin = -1.5 * seg(u, 0.12, 0.38)
            lift = 2.0 * seg(u, 0.12, 0.38)
            bonnet = move((0, -5, 12.0), T["bonnet"], (u - 0.42) / 0.18, lift=8.0) if u > 0.42 else (0, -5, H["bonnet"][2] + lift)
            if u < 0.64:
                cart = H["cart"]
            elif u < 0.78:
                cart = (0.0, -5.0, H["cart"][2] + 5.5 * seg(u, 0.64, 0.78))
            else:
                cart = move((0.0, -5.0, H["cart"][2] + 5.5), T["cart"], (u - 0.78) / 0.18, lift=4.0)
            ms += [self.part("cap", T["cap"]), self.part("screw", T["screw"]), self.part("handle", T["handle"]),
                   self.part("bonnet", bonnet, spin=spin), self.part("cart", cart)]
            if 0.05 < u < 0.42:
                ms.append(self.wrench((0, -5, H["bonnet"][2] + lift + 1.0), spin))
            if 0.62 < u < 0.96:
                top = (cart[0] + (5.0 if cart[2] < 4 else 0.0), cart[1], cart[2] + (1.0 if cart[2] < 4 else 5.6))
                ms.append(hand("grab", (top[0] + 0.3, top[1] + 0.5, top[2]), (-0.55, -0.55, -0.62), obj=900))
            say(0, -19, 30, "Out comes the cartridge", "accent", a)
        elif key == "s5":
            off = seg(u, 0.25, 0.45)
            on = seg(u, 0.58, 0.8)
            ms += [self.part("cap", T["cap"]), self.part("screw", T["screw"]), self.part("handle", T["handle"]), self.part("bonnet", T["bonnet"])]
            if u < 0.5:
                woff = (-3.6 * off, -2.4 * off, -1.6 * off)
                ms.append(self.part("cart", T["cart"], washer="washer_old", washer_off=woff))
                if 0.14 < u < 0.47:                                  # tua vít dẹt cạy ron cũ ra
                    near = seg(u, 0.14, 0.24)
                    tip = (18.6 + woff[0] - 3.0 * (1 - near), -1.5 + woff[1], 4.0 + woff[2] + 2.0 * (1 - near))
                    ms.append(screwdriver(tip, lean=(-0.75, -0.15, 0.64), arm=(-1.0, -0.2, 0.3), scale=0.75))
                say(19, -1.5, 7.0, "Worn and cracked", "red", a)
            else:
                woff = (-6.0 * (1 - on), 0.0, 0.0)
                ms.append(self.part("cart", T["cart"], washer="washer_new", washer_off=woff))
                ms.append(cyl((14.2, -4.4, 0.6), (15.0, -4.4, 0.6), 1.7, "washer_old", obj=42))
                if u < 0.8:
                    ov.append(("arrow", P(12.6, -1.5, 5.2), P(17.6, -1.5, 5.0), -0.25, max(0.05, seg(u, 0.52, 0.66))))
                else:
                    ov.append(("badge", P(22, -1.5, 6.5), "check", clamp01((u - 0.82) / 0.06)))
                say(19, -1.5, 7.6, "Push the new one on", "green", clamp01((u - 0.56) / 0.1))
        elif key == "s6":
            # back together, in reverse
            cart = move(T["cart"], (0, -5, 14.5), u / 0.14, lift=4.0) if u < 0.14 else (0.0, -5.0, 14.5 - 5.5 * seg(u, 0.14, 0.24))
            ms.append(self.part("cart", cart, washer="washer_new"))
            bonnet = T["bonnet"] if u < 0.26 else move(T["bonnet"], (0, -5, 12.0), (u - 0.26) / 0.12, lift=8.0)
            spin = 0.0
            if u >= 0.38:
                k = seg(u, 0.4, 0.55)
                bonnet = (0, -5, 12.0 - 2.0 * k)
                spin = 1.5 * k
            ms.append(self.part("bonnet", bonnet, spin=spin))
            if 0.39 < u < 0.57:
                ms.append(self.wrench((0, -5, bonnet[2] + 1.0), spin - 1.5))
            handle = T["handle"] if u < 0.58 else move(T["handle"], H["handle"], (u - 0.58) / 0.12, lift=11.0)
            screw = T["screw"] if u < 0.72 else move(T["screw"], H["screw"], (u - 0.72) / 0.08, lift=8.0)
            cap = T["cap"] if u < 0.9 else move(T["cap"], H["cap"], (u - 0.9) / 0.07, lift=7.0)
            ms += [self.part("handle", handle), self.part("screw", screw), self.part("cap", cap)]
            if 0.12 < u < 0.25:
                ms.append(hand("grab", (0.4, -4.2, cart[2] + 5.6), (-0.55, -0.55, -0.62), obj=900))
            if 0.58 < u < 0.71:
                ms.append(hand("grab", (handle[0] + 1.2, handle[1] + 0.8, handle[2] + 3.0), (-0.55, -0.6, -0.55), obj=900))
            if 0.8 < u < 0.89:
                ms.append(screwdriver((screw[0], screw[1], screw[2] + 0.4), spin=s * 3))
            say(0, -19, 29, "Put it back together", "accent", a)
        else:
            on = seg(u, 0.2, 0.3) * (1.0 - seg(u, 0.66, 0.74))
            turn = 1.9 * on
            ms.append(self.assembled(turn=turn))
            nx, ny, nz = self.NOZ
            level = -4.95
            if on > 0.04:
                ms.append(pl.stream((nx, ny, nz - 0.4), level, t, r0=0.5 + 0.75 * on))
                ms.append(pl.splash((nx, ny, level + 0.2), t, reach=3.4, up=2.6))
                ms.append(pl.ripples((nx, ny, level + 0.1), t, rmax=5.0))
            w = seg(u, 0.24, 0.66) * (1.0 - seg(u, 0.74, 0.98))
            if w > 0.05:
                ms.append(self.pool(w))
            if 0.18 < u < 0.33 or 0.63 < u < 0.77:
                e = (4.2 * math.cos(turn + 0.3), 4.2 * math.sin(turn + 0.3))
                ms.append(hand("grab", (e[0] + 0.4, self.Y + e[1] + 0.5, 15.6), (-0.8, -0.35, -0.48), obj=900))
            if u < 0.2:
                say(-6, -19, 27, "Water back on", "accent", clamp01(s / 0.3))
            elif u < 0.68:
                say(0, -19, 27, "Full flow", "accent", pulse(u, 0.28, 0.68, 0.04))
            else:
                say(0, -19, 27, "Not a single drip", "green", clamp01((u - 0.74) / 0.05))
                if u > 0.82:
                    ov.append(("badge", P(12, -10, 14), "check", clamp01((u - 0.82) / 0.05)))
        return ms, self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        landing = lambda until: [((k + 0.72) / 1.15, k) for k in range(int(until * 1.15) + 1) if b.t0 <= (k + 0.72) / 1.15 < until]
        if key == "intro":
            sfx.extend((at, "drip", 1.0) for at, _ in landing(b.t1))
        elif key == "s1":
            sfx.extend((at, "drip", 0.7) for at, _ in landing(b.t0 + d * 0.55))
            sfx.append((b.t0 + d * 0.25, "creak", d * 0.35))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.45, "snap", 0.6))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.12, "creak", d * 0.3))
            sfx.append((b.t0 + d * 0.92, "tap", 0.6))
        elif key == "s4":
            sfx.append((b.t0 + d * 0.12, "creak", d * 0.26))
            sfx.extend((b.t0 + d * f, "tap", 0.6) for f in (0.6, 0.96))
        elif key == "s5":
            sfx.append((b.t0 + d * 0.8, "snap", 0.7))
            sfx.append((b.t0 + d * 0.86, "ding", 0.6))
        elif key == "s6":
            sfx.extend((b.t0 + d * f, "tap", 0.55) for f in (0.24, 0.38, 0.7, 0.8, 0.97))
            sfx.append((b.t0 + d * 0.41, "creak", d * 0.13))
        elif key == "result":
            sfx.append((b.t0 + d * 0.03, "creak", d * 0.12))
            sfx.append((b.t0 + d * 0.21, "water", d * 0.52, 1.6))
            sfx.append((b.t0 + d * 0.82, "ding", 1.0))


# ------------------------------------------------------------------ 3. a dead switch and a lamp
class Switch(Job):
    MIN = {"intro": 7.5, "s1": 5.5, "s2": 6.0, "s3": 7.0, "s4": 7.0, "s5": 8.5, "s6": 6.5, "result": 9.0}
    WIRES = (("wire_red", (-1.6, 0.4, 12.6), (-5.4, 5.0, 12.8), "COM"), ("wire_black", (0.2, 0.4, 8.2), (-4.6, 5.0, 7.4), "L1"),
             ("wire_green", (1.8, 0.4, 10.4), (5.0, 4.4, 9.4), "Earth"))
    INTRO = "Dead switch. Sparking!"
    STRIP = "Strip 1 cm of each wire"
    DONE = "Let there be light!"
    TEST_AT = (1.0, 2.8, 8.2)
    TERMS = ((-6.2, 12.8), (-6.2, 7.4), (6.2, 9.6))       # (x, z) of the screw terminals, well clear of the body
    ON_AT = 0.27                                          # part of the result beat at which it comes alive

    def cam(self, key, u):
        wide = _cam((0.0, 2.0, 19.0), 82.0, 104, 126)
        near = _cam((0.0, 3.0, 11.0), 76.0, 58, 74)
        if key == "intro":
            return wide.lerp(_cam((1.0, 3.0, 12.0), 80.0, 72, 96), pulse(u, 0.3, 0.85, 0.2))
        if key == "s1":
            return wide.lerp(_cam((-12.0, 3.0, 28.0), 80.0, 62, 80), seg(u, 0.0, 0.2))
        if key in ("s2", "s3", "s4", "s5"):
            return near
        if key == "s6":
            return near.lerp(wide, seg(u, 0.6, 0.95) * 0.5)
        return _cam((0.0, 2.0, 17.0), 80.0, 76, 100).lerp(wide, seg(u, 0.12, 0.5))

    def light(self):
        return Light(center=(0, 0, 18), radius=62.0)

    def relight(self, light, key, u):
        if key == "result":
            on = seg(u, self.ON_AT - 0.01, self.ON_AT + 0.02)
            light.exposure = 0.34 + 0.66 * on
            light.suncol = (1.55 + 0.35 * on, 1.56 + 0.12 * on, 1.62 - 0.34 * on)
        else:
            light.exposure = 0.34 if key == "intro" else 0.66
            light.suncol = (1.55, 1.56, 1.62)

    def room(self):
        wall = "wall_sage" if self.v == 0 else "wall_clay"
        ms = [B(-50, 50, -3.0, 0.0, -16.0, 70.0, wall, bevel=0.0, obj=1),
              B(-50, 50, 0.0, 26.0, -18.0, -16.0, "oak", bevel=0.2, obj=2),
              B(-50, 50, 0.0, 0.8, -16.0, -12.5, "plate", bevel=0.2, obj=3)]
        ms.append(B(-4.0, 4.0, 0.0, 0.12, 5.4, 15.2, "cabinet_in", bevel=0.05, obj=4))       # the back box
        ms.append(B(12.0, 34.0, 0.5, 9.0, -16.0, -5.0, "cabinet", bevel=0.8, obj=5))
        ms.append(lathe([(0, 2.4), (5.0, 3.4), (7.0, 1.4), (7.6, 1.5)], P(25, 5, -5), (0, 0, 1), [mat("brick")] * 3, seg=28, obj=6))
        for k in range(7):
            ang = k * 0.9
            ms.append(cyl((25, 5, 2.0), (25 + 4.6 * math.cos(ang), 5 + 2.0 * math.sin(ang), 8.0 + 2.2 * math.sin(k * 2.1)), 0.7, "grass_blade", obj=7, seg_=8))
        return merge(ms)

    def lamp(self, on):
        x, y = 12.0, 6.0
        ms = [cyl((x, y, 70.0), (x, y, 37.0), 0.28, "dark", obj=50),
              lathe([(0, 7.2), (0.4, 7.2), (5.0, 2.4), (6.6, 1.2), (6.8, 0.01)], P(x, y, 30.6), (0, 0, 1), [mat("dark")] * 4, seg=36, obj=51),
              _ball(P(x, y, 29.6), 2.9, "bulb_on" if on > 0.5 else "bulb_off", obj=52, seg=24)]
        if on > 0.5:                                      # short rays round the bulb
            for k in range(7):
                q = math.radians(180 + 30 * k)
                p0 = (x + 4.4 * math.cos(q), y, 29.0 + 4.4 * math.sin(q))
                p1 = (x + 7.2 * math.cos(q), y, 29.0 + 7.2 * math.sin(q))
                ms.append(cyl(p0, p1, 0.36, "ray", obj=53, seg_=8))
        return merge(ms)

    def breaker(self, off):
        x, z = -13.0, 28.0
        ms = [B(x - 5.5, x + 5.5, 0.0, 1.6, z - 7, z + 7, "panel_grey", bevel=0.5, obj=60)]
        for k, dx in enumerate((-3.0, 0.0, 3.0)):
            down = off if k == 1 else 0.0
            ms.append(B(x + dx - 1.2, x + dx + 1.2, 1.6, 2.4, z - 3.4, z + 3.4, "plate", bevel=0.2, obj=61))
            dz = 1.6 - 3.2 * down
            ms.append(B(x + dx - 0.8, x + dx + 0.8, 2.4, 4.0, z + dz - 1.0, z + dz + 1.0, "cap_red" if down > 0.5 else "breaker_on", bevel=0.3, obj=62 + k))
        return merge(ms)

    def old_switch(self, pos, tilt):
        x, y, z = pos
        c, sn = math.cos(tilt), math.sin(tilt)
        rot = lambda dx, dz: (x + dx * c - dz * sn, z + dx * sn + dz * c)
        ms = merge([B(x - 4.6, x + 4.6, y, y + 1.1, z - 5.6, z + 5.6, "plate_old", bevel=0.5, obj=70),
                    B(x - 1.8, x + 1.8, y + 1.1, y + 2.2, z - 2.8, z + 2.8, "plate_old", bevel=0.3, obj=71)])
        R = rot_y(tilt)                                  # x is mirrored in the world, so this turns (dx, dz) the same way
        piv = np.array(P(x, y, z))
        ms = [ms.xform(R, piv - R @ piv)]
        for a_, b_ in (((-3.6, 4.4), (-0.6, 1.2)), ((-0.6, 1.2), (-1.6, -1.0)), ((-1.6, -1.0), (1.4, -3.8))):
            (ax, az), (bx, bz) = rot(*a_), rot(*b_)
            ms.append(cyl((ax, y + 2.35, az), (bx, y + 2.35, bz), 0.18, "crack", obj=72, seg_=6))
        return merge(ms)

    def mech(self, y):
        """The new switch: the block behind the plate, with its terminals."""
        ms = [B(-2.8, 2.8, y - 1.4, y + 0.4, 5.6, 15.0, "plate", bevel=0.35, obj=73),
              B(-1.8, 1.8, y + 0.4, y + 1.2, 7.4, 13.2, "panel_grey", bevel=0.25, obj=74)]
        for tx, tz in self.TERMS:
            x0, x1 = sorted((tx, -2.6 if tx < 0 else 2.6))
            ms.append(B(x0, x1, y - 1.4, y - 1.0, tz - 0.35, tz + 0.35, "brass_tap", bevel=0.1, obj=75))       # strap, behind
            ms.append(B(tx - 1.0, tx + 1.0, y - 1.0, y + 0.4, tz - 1.1, tz + 1.1, "brass_tap", bevel=0.2, obj=75))
            ms.append(cyl((tx, y + 0.4, tz), (tx, y + 0.8, tz), 0.6, "steel", obj=76))
        return merge(ms)

    def plate(self, y, pressed):
        ms = [B(-4.8, 4.8, y, y + 1.1, 4.2, 16.4, "plate", bevel=0.55, obj=80)]
        ms.append(B(-2.1, 2.1, y + 1.1, y + (1.7 if pressed else 2.2), 10.3, 13.9, "plate", bevel=0.25, obj=81))
        ms.append(B(-2.1, 2.1, y + 1.1, y + (2.2 if pressed else 1.7), 6.7, 10.3, "plate", bevel=0.25, obj=82))
        return merge(ms)

    def screws(self, y, n):
        ms = []
        for z in (15.0, 5.6)[:n]:
            ms.append(cyl((0, y + 1.1, z), (0, y + 1.45, z), 0.6, "steel", obj=83))
        return group(ms)

    def wires(self, ends, bare):
        """`ends`: where each wire stops; `bare`: how much copper shows on each."""
        ms = []
        for k, ((name, start, _, _), end) in enumerate(zip(self.WIRES, ends)):
            mid = ((start[0] + end[0]) / 2, max(start[1], end[1]) * 0.8 + 0.6, (start[2] + end[2]) / 2 - 0.9)
            d = _n(np.array(end) - np.array(mid))
            cut = tuple(np.array(end) - d * 1.5 * bare[k])
            for a, b in ((start, mid), (mid, cut)):
                ms.append(cyl(a, b, 0.52, name, obj=90 + k, seg_=12))
            ms.append(_ball(P(*mid), 0.53, name, obj=90 + k, seg=10))
            if bare[k] > 0.03:
                ms.append(cyl(cut, end, 0.28, "copper", obj=95 + k, seg_=10))
        return merge(ms)

    def loose(self):
        return [w[2] for w in self.WIRES]

    def seated(self, y):
        return [(tx + (0.8 if tx < 0 else -0.8), y - 0.3, tz) for tx, tz in self.TERMS]

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        off = {"intro": 0.0, "s1": seg(u, 0.45, 0.6), "result": 1.0 - seg(u, 0.1, 0.16)}.get(key, 1.0)
        on = 1.0 if key == "result" and u > self.ON_AT else 0.0
        ms = [self.room(), self.breaker(off), self.lamp(on)]
        if key == "intro":
            ms.append(self.old_switch((0.6, 0.3, 10.0), -0.24))
            for k, (dx, dz, r) in enumerate(((-4.6, 16.6, 1.7), (-3.4, 18.2, 1.0), (-6.0, 18.0, 0.7), (-5.8, 15.2, 0.5))):
                ms.append(cyl((dx, 0.05 + 0.02 * k, dz), (dx, 0.12 + 0.02 * k, dz), r, "scorch", obj=77, seg_=20))
            if (t * 2.3) % 1.0 < 0.22:
                rng = np.random.default_rng(int(t * 23))
                for _ in range(7):
                    d = _n((rng.uniform(-1, 1), rng.uniform(0.2, 1), rng.uniform(-1, 1)))
                    p0 = np.array((-2.8, 2.6, 14.6))
                    ms.append(cyl(tuple(p0 + d * 0.6), tuple(p0 + d * rng.uniform(1.8, 3.6)), 0.14, "spark", obj=78, seg_=6))
            say(0, 3, 21, self.INTRO, "red", a)
        elif key == "s1":
            ms.append(self.old_switch((0.6, 0.3, 10.0), -0.24))
            if 0.2 < u < 0.8:
                k = seg(u, 0.22, 0.45)
                tip = move((-9.0, 14.0, 20.0), (-13.0, 4.1, 30.0 - 3.2 * off), k)
                ms.append(hand("point", tip, (-0.35, -0.8, 0.45), back=(0, 0.3, 1), obj=900))
            say(-13, 3, 40, "Breaker OFF first", "accent" if u < 0.6 else "green", a)
        elif key == "s2":
            ms.append(self.old_switch((0.6, 0.3, 10.0), -0.24))
            k = seg(u, 0.08, 0.35) * (1 - seg(u, 0.82, 0.95))
            tip = np.array(move((9.0, 14.0, 18.0), self.TEST_AT, k))
            d = _n((0.62, 0.55, 0.5))
            ms.append(cyl(tuple(tip), tuple(tip + d * 2.6), 0.22, "steel", obj=860))
            ms.append(cyl(tuple(tip + d * 2.6), tuple(tip + d * 15.0), 0.85, "cap_red", obj=861))
            ms.append(_ball(P(*(tip + d * 6.0)), 1.15, "bulb_off", obj=862))
            ms.append(holding(tuple(tip + d * 12.6), d, (1.0, 0.45, 0.0), obj=863))
            if u > 0.5:
                say(1, 3, 18.5, "No light = safe to touch", "green", clamp01((u - 0.5) / 0.08))
            else:
                say(1, 3, 18.5, "Test it", "accent", a)
        elif key == "s3":
            away = seg(u, 0.5, 0.85)
            pos = (0.6 + 20.0 * away, 0.3 + 6.0 * seg(u, 0.35, 0.5) + 6.0 * away, 10.0 - 24.0 * away ** 2)
            if away < 1.0:
                ms.append(self.old_switch(pos, -0.24 - 1.4 * away))
            ms.append(self.wires(self.loose(), (0, 0, 0)) if u > 0.42 else None)
            if 0.04 < u < 0.36:
                ms.append(screwdriver((0.4, 2.7, 13.9), spin=s * 3))
            if 0.38 < u < 0.82:
                ms.append(hand("grab", (pos[0] + 3.4, pos[1] + 2.2, pos[2] - 1.0), (-0.75, -0.55, 0.25), obj=900))
            say(0, 3, 21, "Old one out", "accent", a)
        elif key == "s4":
            bare = [seg(u, 0.22 + 0.24 * k, 0.3 + 0.24 * k) for k in range(3)]
            ms.append(self.wires(self.loose(), bare))
            k = min(2, int(clamp01((u - 0.08) / 0.72) * 3))
            end = np.array(self.WIRES[k][2], float)
            q = bare[k]
            if 0.08 < u < 0.82:
                side = -1.0 if end[0] < 0 else 1.0
                jaw = end + np.array((-side * 1.4 + side * 3.0 * q, 0.2, 0.0))
                ms.append(props.pliers(P(*jaw), back=tuple(_w((side * 0.55, 0.45, -0.7))), open_=max(0.0, 0.5 - seg(u, 0.14 + 0.24 * k, 0.21 + 0.24 * k)),
                                       arm=tuple(_w((side * 0.9, 0.5, -0.2)))))
            say(0, 3, 21, self.STRIP, "accent", a)
        elif key == "s5":
            m = seg(u, 0.04, 0.2)
            y = 5.0
            ms.append(self.mech(y + 9.0 * (1 - m)))
            seats = self.seated(y)
            ends = [move(w[2], seats[k], seg(u, 0.22 + 0.17 * k, 0.32 + 0.17 * k, fn=lambda v: clamp01(v))) for k, w in enumerate(self.WIRES)]
            ms.append(self.wires(ends, (1, 1, 1)))
            k = int(clamp01((u - 0.22) / 0.51) * 3)
            if 0.2 < u < 0.33 or 0.39 < u < 0.5 or 0.56 < u < 0.67:
                k = min(2, k)
                e = ends[k]
                ms.append(hand("grab", (e[0] + (-1.2 if k < 2 else 1.2), e[1] + 1.0, e[2] - 0.6), (0.7 if k < 2 else -0.7, -0.6, 0.3), obj=900))
            if 0.75 < u < 0.96:
                tx, tz = self.TERMS[min(2, int((u - 0.75) / 0.07))]
                out = -1.0 if tx < 0 else 1.0                       # the hand stays outside, off the wires
                ms.append(screwdriver((tx, y + 0.9, tz), spin=s * 3, scale=0.7, lean=(0.8 * out, 0.1, 0.6), arm=(out, 0.3, 0.2)))
            for i, (_, _, _, name) in enumerate(self.WIRES):
                k_ = seg(u, 0.32 + 0.17 * i, 0.36 + 0.17 * i)
                if k_ > 0:
                    tx, tz = self.TERMS[i]
                    say(tx + (-3.4 if tx < 0 else 3.4), y + 1.0, tz + (1.6 if i == 0 else -1.6), name, "accent" if i < 2 else "green", k_)
        elif key == "s6":
            y = 5.0 * (1 - seg(u, 0.06, 0.4))
            if u < 0.42:
                ms.append(self.wires([(e[0], e[1] - 5.0 + y if e[1] > 1.0 else e[1], e[2]) for e in self.seated(5.0)], (1, 1, 1)))
                ms.append(self.mech(y))
            py = 14.0 * (1 - seg(u, 0.4, 0.58)) if u > 0.4 else None
            if py is not None:
                ms.append(self.plate(py, False))
            n = (1 if u > 0.72 else 0) + (1 if u > 0.88 else 0)
            ms.append(self.screws(0.0, n))
            if 0.62 < u < 0.92:
                ms.append(screwdriver((0.0, 1.5, 15.0 if u < 0.77 else 5.6), spin=s * 3, scale=0.8))
            say(0, 3, 22, "Screw it back in place", "accent", a)
        else:
            ms += [self.plate(0.0, on > 0), self.screws(0.0, 2)]
            if u < 0.2:
                tip = move((-9.0, 14.0, 20.0), (-13.0, 4.1, 26.8 + 3.2 * (1 - off)), seg(u, 0.02, 0.1))
                ms.append(hand("point", tip, (-0.35, -0.8, 0.45), back=(0, 0.3, 1), obj=900))
                say(-13, 3, 40, "Power back on", "accent", pulse(u, 0.02, 0.2, 0.04))
            self.use(ms, u)
            if u > self.ON_AT + 0.15:
                say(12, 8, 19, self.DONE, "green", clamp01((u - self.ON_AT - 0.15) / 0.05))
            if u > self.ON_AT + 0.28:
                ov.append(("badge", P(0, 4, 22), "check", clamp01((u - self.ON_AT - 0.28) / 0.05) * (1 - seg(u, 0.86, 0.92))))
        return ms, self.cam(key, u), ov

    def use(self, ms, u):
        """What the hand does once the power is back: here, press the switch."""
        if 0.2 <= u < 0.4:
            press = seg(u, 0.2, 0.27) * (1 - seg(u, 0.31, 0.39))
            tip = (0.4 + 3.0 * (1 - press), 2.4 + 9.0 * (1 - press), 11.4 - 3.0 * (1 - press))
            ms.append(hand("point", tip, (-0.3, -0.85, 0.35), back=(0, 0.3, 1), obj=900))

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.extend((b.t0 + k / 2.3, "crack", 0.35) for k in range(1, int(d * 2.3), 2))
        elif key == "s1":
            sfx.append((b.t0 + d * 0.52, "snap", 0.9))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.5, "ding", 0.6))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.06, "drill", d * 0.28))
            sfx.append((b.t0 + d * 0.84, "tap", 0.7))
        elif key == "s4":
            sfx.extend((b.t0 + d * (0.24 + 0.24 * k), "snap", 0.6) for k in range(3))
        elif key == "s5":
            sfx.extend((b.t0 + d * (0.32 + 0.17 * k), "tap", 0.55) for k in range(3))
            sfx.append((b.t0 + d * 0.75, "drill", d * 0.18))
        elif key == "s6":
            sfx.append((b.t0 + d * 0.57, "tap", 0.7))
            sfx.append((b.t0 + d * 0.64, "drill", d * 0.27))
        elif key == "result":
            sfx.append((b.t0 + d * 0.13, "snap", 0.9))
            sfx.append((b.t0 + d * (self.ON_AT - 0.01), "snap", 1.0))
            sfx.append((b.t0 + d * (self.ON_AT + 0.15), "ding", 1.0))


JOBS = {"tile": Tile, "tap": Tap, "light": Switch}


def jobs():
    """Every case the engine can stage: the three above plus the water and electric ones in their own files."""
    import repairs_power
    import repairs_water
    return {**JOBS, **repairs_water.CASES, **repairs_power.CASES}


def build(tip):
    setup()
    _materials()
    spec = tip["spec"]
    every = jobs()
    kind = spec.get("repair") if spec.get("repair") in every else "tile"
    job = every[kind](spec.get("variant") or 0)
    S = Schedule(tip, minimum={key: job.MIN.get(key, 5.0) for key, _, _ in tip["beats"]})
    light = job.light()
    sfx = []
    beats = list(S.beats.values())
    for b in beats:
        job.sounds(b.key, b, sfx)

    def frame(t):
        k = max([0] + [i for i, b in enumerate(beats) if b.t0 <= t])
        b = beats[k]
        u = clamp01((t - b.t0) / max(b.t1 - b.t0, 1e-6))
        s = max(0.0, t - b.t0)
        job.relight(light, b.key, u)
        objs, cam, ov = job.draw(b.key, u, s, t)
        if k and s < 0.7:                                   # glide from where the last step left the camera
            prev = job.cam(beats[k - 1].key, 1.0)
            if np.linalg.norm(prev.target - job.cam(b.key, 0.0).target) < 18.0:      # nhảy xa thì cắt, khỏi lia qua chỗ trống
                cam = prev.lerp(cam, ease(s / 0.7))
        low = 1790 if VERT else 1072                        # «You need» sits low, clear of the broken part
        top = [(*it[:3], low) if it[0] == "tools" else it for it in chrome(S, t, tip["n"], tip["title"], tip["tools"])]
        return [o for o in objs if o is not None], cam, top + ov

    return Scene(S, frame, sfx, light)
