"""Three more water cases: a blocked sink trap, a clogged shower head, a toilet that never stops running.

Laid out like repairs.py: x to the right, y toward the viewer, z up. Every beat is its own staged action.
"""
import math

import numpy as np

from scene import mat, material, srgb, lathe, merge, rod, disc, PAINT, PLASTER, CLEAR, VERT
import places as pl
from places import P, B, _ball
from common import clamp01, seg, pulse
from repairs import Job, _cam, group, hand, holding, cyl, move, _n

_ready = False


def materials():
    global _ready
    if _ready:
        return
    _ready = True
    flat = dict(fiber=0.02, pore=0.5, rough=0.9, f0=0.0)
    material("trap_edge", PAINT, srgb(246, 248, 250), rough=0.25, f0=0.06)
    material("trap_in", PLASTER, srgb(122, 142, 166), **flat)
    material("pipe_grey", PAINT, srgb(176, 184, 192), rough=0.35, f0=0.05)
    material("dirty_water", CLEAR, srgb(132, 112, 62), alpha=0.66)
    material("tank_water", CLEAR, srgb(80, 156, 236), alpha=0.34)
    material("gunk", PLASTER, srgb(66, 42, 26), **flat)
    material("bucket_blue", PAINT, srgb(36, 110, 216), rough=0.35, f0=0.04)
    material("nut_white", PAINT, srgb(248, 246, 236), rough=0.3, f0=0.05)
    material("ring_black", PAINT, srgb(30, 30, 34), rough=0.6, f0=0.03)
    material("shower_face", PAINT, srgb(52, 60, 78), rough=0.4, f0=0.04)
    material("nozzle", PAINT, srgb(196, 204, 214), rough=0.3, f0=0.05)
    material("lime", PLASTER, srgb(236, 222, 176), **flat)
    material("vinegar", CLEAR, srgb(238, 204, 84), alpha=0.42)
    material("glass_bowl", CLEAR, srgb(214, 238, 250), alpha=0.20)
    material("brush_white", PAINT, srgb(250, 250, 250), rough=0.6, f0=0.03)
    material("brush_green", PAINT, srgb(30, 168, 106), rough=0.35, f0=0.05)
    material("ptfe", PAINT, srgb(253, 253, 250), rough=0.55, f0=0.03)
    material("wood_pick", PAINT, srgb(214, 170, 108), rough=0.6, f0=0.02)
    material("flap_old", PAINT, srgb(96, 66, 40), rough=0.8, f0=0.02)
    material("flap_new", PAINT, srgb(226, 46, 36), rough=0.45, f0=0.04)


def pour(top, z_end, t, r, name="water_flow", obj=40):
    """A thinner, looser fall of water than the tap stream, in any liquid."""
    x, y, z0 = top
    if z0 - z_end < 0.3 or r <= 0.05:
        return None
    pts = []
    for k in range(13):
        s = k / 12
        w = 0.22 * s * math.sin(s * 11 - t * 21)
        pts.append((x + w, y + w * 0.5, z0 - (z0 - z_end) * s))
    return merge([rod(P(*a), P(*b), r * (1 - 0.3 * i / 12), mat(name), seg=10, obj=obj, flags=16)
                  for i, (a, b) in enumerate(zip(pts, pts[1:]))])


def run(points, r, name, obj=10, joints=True):
    """A smooth bent tube through screen points (no swollen joints)."""
    ms = [rod(P(*a), P(*b), r, mat(name), seg=18, obj=obj) for a, b in zip(points, points[1:])]
    if joints:
        ms += [_ball(P(*p), r, name, obj=obj, seg=18) for p in points[1:-1]]
    return merge(ms)


def plus(p, q):
    return tuple(a + b for a, b in zip(p, q))


# ------------------------------------------------------------------ a blocked sink
class Trap(Job):
    MIN = {"intro": 7.5, "s1": 5.5, "s2": 7.0, "s3": 7.5, "s4": 8.5, "s5": 7.5, "s6": 7.0, "result": 9.5}
    U = [(0.0, 4.0, 16.0)] + [(4 - 4 * math.cos(a), 4.0, 9.0 - 4 * math.sin(a)) for a in np.linspace(0, math.pi, 11)] + [(8.0, 4.0, 15.4)]
    OUT = (9.0, 8.0, -1.0)                                  # where the trap is held while it is cleaned

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def cam(self, key, u):
        wide = _cam((1.0, 2.0, 16.5), 80.0, 156, 164)
        near = _cam((3.0, 4.0, 11.0), 77.0, 86, 108)
        if key == "intro":
            return wide.lerp(_cam((2.0, 4.0, 19.0), 80.0, 104, 130), seg(u, 0.35, 0.75))
        if key == "s1":
            return wide
        if key in ("s2", "s3", "s6"):
            return near.lerp(wide, 0.2)
        if key in ("s4", "s5"):
            return near.lerp(_cam((8.0, 7.0, 9.0), 74.0, 76, 96), seg(u, 0.0, 0.25))
        return wide.lerp(_cam((0.0, 2.0, 24.0), 80.0, 118, 140), pulse(u, 0.15, 0.62, 0.18))

    def room(self):
        wall = "wall_sage" if self.v == 0 else "wall_clay"
        ms = [B(-70, 70, -9.0, -7.0, -20.0, 140.0, wall, bevel=0.0, obj=1),
              B(-70, 70, -7.0, 120.0, -18.0, -16.0, "oak", bevel=0.2, obj=2)]
        for x0, x1, ob in ((-48, -17.4, 3), (17.4, 48, 4)):
            ms.append(B(x0, x1, -7.0, 15.0, 35.0, 37.6, "counter", bevel=0.4, obj=ob))
        ms.append(B(-17.4, 17.4, -7.0, 14.0, 23.4, 25.4, "porcelain", bevel=0.5, obj=5))      # the bowl, cut open at the front
        ms.append(B(-17.4, 17.4, -7.0, -5.0, 25.4, 37.6, "porcelain", bevel=0.4, obj=6))
        ms.append(B(-17.4, -15.4, -5.0, 14.0, 25.4, 37.6, "porcelain", bevel=0.4, obj=7))
        ms.append(B(15.4, 17.4, -5.0, 14.0, 25.4, 37.6, "porcelain", bevel=0.4, obj=8))
        ms.append(disc(P(0.0, 4.0, 25.45), 2.5, mat("chrome"), n=24, obj=9))
        ms.append(disc(P(0.0, 4.0, 25.5), 1.6, mat("dark"), n=20, obj=10))
        ms.append(run([(-9.0, -4.0, 37.0), (-9.0, -4.0, 46.0), (-5.5, -0.8, 47.5), (-2.0, 3.0, 45.4)], 1.25, "chrome", obj=11))
        ms.append(cyl((-9.0, -4.0, 37.4), (-9.0, -4.0, 39.0), 2.4, "chrome", obj=12))
        ms.append(cyl((0.0, 4.0, 23.6), (0.0, 4.0, 16.8), 1.75, "chrome", obj=13))
        ms.append(run([(8.0, 4.0, 15.6), (8.0, 4.0, 18.6), (8.0, -7.2, 18.6)], 1.75, "pipe_grey", obj=14))
        ms.append(cyl((8.0, -7.0, 18.6), (8.0, -5.6, 18.6), 3.0, "nut_white", obj=16))
        return merge(ms)

    def nut(self, c, spin, obj):
        x, y, z = c
        ms = [cyl((x, y, z - 1.1), (x, y, z + 1.1), 2.6, "nut_white", obj=obj, seg_=28)]
        for k in range(8):
            a = spin + k * math.pi / 4
            px, py = x + 2.65 * math.cos(a), y + 2.65 * math.sin(a)
            ms.append(cyl((px, py, z - 1.0), (px, py, z + 1.0), 0.38, "nut_white", obj=obj + 1, seg_=6))
        return merge(ms)

    def trap(self, off=(0.0, 0.0, 0.0), spin1=0.0, spin2=0.0, water=False, loose=0.0):
        pts = [plus(p, off) for p in self.U]
        # cut open down the front, so the clog and the water inside can be seen
        ms = [run([(x, y - 2.6, z) for x, y, z in pts], 2.1, "trap_in", obj=20)]
        side = []
        for i, p in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            tx, tz = _n((b[0] - a[0], 0.0, b[2] - a[2]))[[0, 2]]
            side.append(((p[0] - 1.9 * tz, p[1], p[2] + 1.9 * tx), (p[0] + 1.9 * tz, p[1], p[2] - 1.9 * tx)))
        ms += [run([q[k] for q in side], 0.5, "trap_edge", obj=21) for k in (0, 1)]
        if water:
            ms.append(run(pts, 1.3, "water_flow", obj=26))
        ms.append(self.nut(plus((0.0, 4.0, 16.4 - loose), off), spin1, 22))
        ms.append(self.nut(plus((8.0, 4.0, 15.6 - loose), off), spin2, 24))
        return merge(ms)

    def clog(self, pos):
        x, y, z = pos
        rng = np.random.default_rng(5)
        ms = [_ball(P(x + rng.uniform(-1.3, 1.3), y + rng.uniform(-0.5, 0.5), z + rng.uniform(-0.5, 0.5)), rng.uniform(0.6, 1.0), "gunk", obj=30, seg=8)
              for _ in range(9)]
        for _ in range(12):
            a = (x + rng.uniform(-1.8, 1.8), y + rng.uniform(-0.6, 0.6), z + rng.uniform(-0.6, 0.8))
            b = (a[0] + rng.uniform(-2.0, 2.0), a[1] + rng.uniform(-0.3, 0.3), a[2] + rng.uniform(-1.0, 1.8))
            ms.append(cyl(a, b, 0.15, "gunk", obj=31, seg_=5))
        return merge(ms)

    def bucket(self, x, level=0.0):
        c = P(x, 5.0, -16.0)
        ms = [lathe([(0, 0.01), (0, 5.8), (9.4, 7.6), (10.2, 8.0), (10.2, 7.3), (9.2, 6.9)], c, (0, 0, 1), [mat("bucket_blue")] * 5, seg=40, obj=45)]
        if level > 0.05:
            ms.append(disc(P(x, 5.0, -16.0 + level), 5.8 + level * 0.18, mat("dirty_water"), n=36, obj=46))
        return merge(ms)

    def bowl_water(self, h, name="dirty_water"):
        return B(-15.3, 15.3, -4.9, 13.6, 25.5, 25.5 + h, name, bevel=0.0, obj=40) if h > 0.15 else None

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        ms = [self.room()]
        out = self.OUT
        if key == "intro":
            ms += [self.bowl_water(8.5), self.trap(), self.clog((4.0, 4.0, 5.6))]
            say(0, 8, 41, "Sink won't drain", "red", a)
            if seg(u, 0.35, 0.5) > 0:
                say(14, 8, 5, "Blocked here", "red", seg(u, 0.45, 0.55))
        elif key == "s1":
            k = seg(u, 0.08, 0.55)
            x = 34.0 - 30.0 * k
            ms += [self.bowl_water(8.5), self.trap(), self.clog((4.0, 4.0, 5.6)), self.bucket(x)]
            if u < 0.72:
                ms.append(hand("grab", (x + 8.6, 7.0, -6.6 + 3.0 * seg(u, 0.6, 0.72)), (-0.9, -0.35, -0.15), obj=900))
            say(0, 8, 41, "Bucket underneath", "accent", a)
        elif key == "s2":
            s1, s2 = seg(u, 0.1, 0.42), seg(u, 0.56, 0.88)
            ms += [self.bowl_water(8.5), self.trap(spin1=7 * s1, spin2=7 * s2), self.clog((4.0, 4.0, 5.6)), self.bucket(4.0)]
            if 0.05 < u < 0.46:
                ms.append(hand("grab", (-3.0, 6.2, 16.4), (0.95, -0.28, -0.08), obj=900))
            if 0.52 < u < 0.92:
                ms.append(hand("grab", (11.0, 6.2, 15.6), (-0.95, -0.28, -0.08), obj=900))
            say(0, 8, 41, "Loosen both nuts", "accent", a)
        elif key == "s3":
            d = seg(u, 0.1, 0.32)
            off = (0.0, 0.0, -6.0 * d)
            gone = seg(u, 0.3, 0.78)
            h = 8.5 * (1 - gone)
            ms += [self.bowl_water(h), self.trap(off, 7, 7, loose=1.0), self.clog((4.0, 4.0, 5.6 - 6.0 * d)), self.bucket(4.0, 5.0 * gone)]
            if 0.24 < u < 0.82:
                ms.append(pour((0.0, 4.0, 16.2), -10.0, t, 1.2, "dirty_water"))
                ms.append(pl.splash((0.0, 4.0, -16.0 + 5.0 * gone + 0.2), t, reach=3.0, up=2.2))
            if u < 0.9:
                ms.append(hand("grab", (10.6, 6.6, 5.6 - 6.0 * d), (-0.92, -0.35, 0.18), obj=900))
            say(0, 8, 41, "Let it empty", "accent", a)
        elif key == "s4":
            off = move((0.0, 0.0, -6.0), out, seg(u, 0.02, 0.2), lift=3.0)
            ms += [self.trap(off, 7, 7, loose=1.0), self.bucket(4.0, 5.0)]
            ms.append(hand("grab", plus((10.6, 6.6, 5.6), off), (-0.92, -0.35, 0.18), obj=900))
            mouth = plus((0.0, 4.0, 18.0), off)
            deep = plus((3.0, 4.0, 5.8), off)
            if u < 0.42:
                tip = move(plus((-9.0, 6.0, 26.0), off), deep, seg(u, 0.22, 0.42))
                c = plus((4.0, 4.0, 5.6), off)
            elif u < 0.64:
                k = seg(u, 0.44, 0.62)
                tip = move(deep, plus((-7.0, 7.0, 22.0), off), k, lift=2.0)
                c = plus(tip, (0.4, 0.0, -0.6))
            else:
                k = seg(u, 0.66, 0.84)
                tip = plus((-7.0, 7.0, 22.0), off)
                start = plus(tip, (0.4, 0.0, -0.6))
                c = (start[0] + (-1.0) * k, start[1] - 2.0 * k, start[2] - (start[2] + 10.5) * k * k)
            ms.append(self.clog(c))
            if 0.2 < u < 0.7:
                d = _n((-0.55, 0.25, 0.8))
                end = tuple(np.array(tip) + d * 13.0)
                ms.append(cyl(tip, end, 0.32, "steel", obj=860))
                ms.append(cyl(tip, tuple(np.array(tip) + (1.2, 0.0, 0.3)), 0.32, "steel", obj=861))
                ms.append(holding(tuple(np.array(tip) + d * 11.0), d, (-0.9, 0.5, 0.2), obj=862))
            say(8, 12, 26, "Hook out the clog", "accent", a)
            if u > 0.85:
                say(-6, 12, 2, "Hair and grease", "red", seg(u, 0.85, 0.92))
            del mouth
        elif key == "s5":
            off = out
            ms += [self.trap(off, 7, 7, loose=1.0), self.bucket(4.0, 5.0)]
            ms.append(hand("grab", plus((10.6, 6.6, 5.6), off), (-0.92, -0.35, 0.18), obj=900))
            mouth = plus((0.0, 4.0, 17.6), off)
            d = _n((-0.3, 0.15, 0.94))
            if u < 0.62:
                stroke = 4.5 * math.sin(s * 7.0)
                tip = np.array(plus(mouth, (0.0, 0.0, -5.0 + stroke)))
                ms.append(cyl(tuple(tip), tuple(tip + d * 14.0), 0.35, "brush_green", obj=860))
                for k in range(16):
                    z = tip + d * (0.3 + 0.36 * k)
                    ang = k * 2.4
                    ms.append(cyl(tuple(z), tuple(z + np.array((1.55 * math.cos(ang), 1.55 * math.sin(ang), 0.0))), 0.16, "brush_white", obj=861, seg_=5))
                ms.append(holding(tuple(tip + d * 12.0), d, (-0.9, 0.45, 0.2), obj=862))
                say(8, 12, 26, "Brush it clean", "accent", a)
            else:
                k = seg(u, 0.64, 0.82)
                c = np.array(move(plus(mouth, (-7.0, 4.0, 9.0)), plus(mouth, (0.0, 0.0, 1.4)), k))
                for i in range(16):
                    q0, q1 = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
                    ms.append(cyl(tuple(c + (2.0 * math.cos(q0), 2.0 * math.sin(q0), 0)), tuple(c + (2.0 * math.cos(q1), 2.0 * math.sin(q1), 0)), 0.5, "ring_black", obj=863, seg_=8))
                if u < 0.86:
                    ms.append(hand("grab", tuple(c + (-4.6, 0.6, 2.4)), (0.85, -0.3, -0.4), obj=901))
                say(8, 12, 26, "New seal ring", "green", clamp01((u - 0.66) / 0.08))
        elif key == "s6":
            off = move(out, (0.0, 0.0, 0.0), seg(u, 0.04, 0.36), lift=3.0)
            s1, s2 = seg(u, 0.42, 0.62), seg(u, 0.68, 0.88)
            loose = 1.0 - seg(u, 0.4, 0.45)
            ms += [self.trap(off, 7 - 7 * s1, 7 - 7 * s2, loose=loose), self.bucket(4.0, 5.0)]
            if u < 0.4:
                ms.append(hand("grab", plus((10.6, 6.6, 5.6), off), (-0.92, -0.35, 0.18), obj=900))
            if 0.4 <= u < 0.65:
                ms.append(hand("grab", (-3.0, 6.2, 16.4), (0.95, -0.28, -0.08), obj=900))
            if 0.66 <= u < 0.92:
                ms.append(hand("grab", (11.0, 6.2, 15.6), (-0.95, -0.28, -0.08), obj=900))
            say(0, 8, 41, "Hand-tight is enough", "accent", a)
        else:
            flow = seg(u, 0.1, 0.18) * (1.0 - seg(u, 0.78, 0.84))
            ms += [self.trap(water=flow > 0.2)]
            if flow > 0.05:
                ms.append(pl.stream((-2.0, 3.0, 44.8), 26.0, t, r0=0.5 + 0.7 * flow))
                ms.append(pl.splash((-2.0, 3.0, 26.2), t, reach=3.0, up=2.0))
                ms.append(self.bowl_water(1.1 * flow, "water_flow"))
                ms.append(pl.ripples((0.0, 4.0, 26.75), t, rmax=4.5))
                ms.append(pour((0.0, 4.0, 23.4), 16.6, t, 0.9, obj=41))
            if u < 0.5:
                say(0, 8, 41, "Run the water", "accent", clamp01((u - 0.1) / 0.06))
            else:
                say(0, 8, 41, "Drains fast. No drips!", "green", clamp01((u - 0.5) / 0.06))
                if u > 0.7:
                    ov.append(("badge", P(12, 10, 10), "check", clamp01((u - 0.7) / 0.05)))
        return ms, self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.extend((b.t0 + 1.0 + 1.7 * k, "drip", 0.7) for k in range(int((d - 1.5) / 1.7)))
        elif key == "s1":
            sfx.append((b.t0 + d * 0.55, "tap", 0.7))
        elif key == "s2":
            sfx.extend((b.t0 + d * f, "creak", d * 0.3) for f in (0.1, 0.56))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.26, "water", d * 0.54, 1.4))
        elif key == "s4":
            sfx.append((b.t0 + d * 0.3, "sand", d * 0.3))
            sfx.append((b.t0 + d * 0.84, "tap", 0.8))
        elif key == "s5":
            sfx.append((b.t0 + d * 0.06, "sand", d * 0.54))
            sfx.append((b.t0 + d * 0.82, "snap", 0.6))
        elif key == "s6":
            sfx.extend((b.t0 + d * f, "creak", d * 0.2) for f in (0.42, 0.68))
        else:
            sfx.append((b.t0 + d * 0.12, "water", d * 0.68, 1.7))
            sfx.append((b.t0 + d * 0.8, "ding", 1.0))


# ------------------------------------------------------------------ a shower head full of limescale
HOLES = [(0.0, 0.0)] + [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for n, r in ((6, 2.3), (12, 4.6)) for k in range(n)]
CRUSTED = [i for i in range(len(HOLES)) if i not in (2, 7, 12, 16)]          # the four that still squirt
LAST = [3, 9, 14, 18]                                                        # left for the pick


class Shower(Job):
    MIN = {"intro": 7.5, "s1": 6.0, "s2": 8.0, "s3": 8.0, "s4": 7.0, "s5": 7.0, "s6": 6.0, "result": 9.0}
    A = (0.0, 8.4, 39.2)                                     # the thread where the head screws on
    D = (0.0, 0.78, -0.62)

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def cam(self, key, u):
        wide = _cam((0.0, 6.0, 29.0), 84.0, 98, 116)
        face = _cam((0.0, 11.0, 35.0), 84.0, 64, 84)
        bowl = _cam((-3.0, 8.0, 8.0), 66.0, 90, 110)
        top = _cam((2.0, 10.0, 6.0), 36.0, 64, 84)
        if key == "intro":
            return wide.lerp(face, pulse(u, 0.3, 0.8, 0.2))
        if key == "s1":
            return wide.lerp(face, 0.6)
        if key == "s2":
            return bowl
        if key in ("s3", "s4"):
            return top
        if key == "s5":
            return _cam((0.0, 6.0, 40.0), 80.0, 46, 62)
        if key == "s6":
            return face.lerp(wide, seg(u, 0.6, 0.95))
        return wide.lerp(_cam((0.0, 12.0, 24.0), 82.0, 104, 126), seg(u, 0.1, 0.4))

    def room(self):
        ms = []
        for i in range(-7, 7):
            for k in range(0, 10):
                ms.append(B(i * 8.6 + 0.12, i * 8.6 + 8.48, -8.0, -7.0, -12 + k * 8.6 + 0.12, -12 + k * 8.6 + 8.48, "tile_wall", bevel=0.1, obj=7))
        ms.append(B(-70, 70, -9.0, -7.9, -20, 90, "grout", bevel=0.0, obj=8))
        ms.append(B(-70, 70, -7.0, 90.0, -5.0, 0.0, "counter", bevel=0.6, obj=2))
        ms.append(cyl((0.0, -7.0, 44.0), (0.0, -5.8, 44.0), 3.2, "chrome", obj=3))
        ms.append(run([(0.0, -6.0, 44.0), (0.0, 0.0, 44.0), (0.0, 4.6, 42.2), self.A], 1.2, "chrome", obj=4))
        return merge(ms)

    def thread(self):
        a, d = np.array(self.A), _n(self.D)
        ms = [cyl(tuple(a - d * 0.4), tuple(a + d * 1.8), 1.05, "brass_tap", obj=5)]
        for k in range(5):
            ms.append(cyl(tuple(a + d * (0.1 + 0.34 * k)), tuple(a + d * (0.22 + 0.34 * k)), 1.22, "brass_tap", obj=6))
        return merge(ms)

    def frame(self, A, d):
        d = _n(d)
        u = np.array((1.0, 0.0, 0.0))
        v = _n(np.cross(d, u))
        A = np.array(A, float)
        return lambda s, a=0.0, b=0.0: tuple(A + d * s + u * a + v * b)

    def head(self, A, d, turn=0.0, crust=()):
        at = self.frame(A, d)
        ms = [cyl(at(0.0), at(2.6), 1.9, "chrome", obj=50, seg_=8), cyl(at(2.6), at(4.0), 3.8, "chrome", obj=51, seg_=36),
              cyl(at(4.0), at(6.0), 7.0, "chrome", obj=52, seg_=48), cyl(at(6.0), at(6.3), 6.2, "shower_face", obj=53, seg_=48)]
        c, sn = math.cos(turn), math.sin(turn)
        for i, (x, y) in enumerate(HOLES):
            x, y = x * c - y * sn, x * sn + y * c
            ms.append(cyl(at(6.3, x, y), at(6.75, x, y), 0.45, "nozzle", obj=54, seg_=10))
            if i in crust:
                ms.append(_ball(P(*at(6.75, x, y)), 0.78, "lime", obj=55, seg=8))
                ms.append(_ball(P(*at(6.6, x + 0.55, y + 0.35)), 0.5, "lime", obj=55, seg=8))
        return merge(ms)

    def jets(self, A, d, t, which, speed, wild=False):
        at = self.frame(A, d)
        dn = _n(d)
        rng = np.random.default_rng(11)
        ms = []
        for i in which:
            x, y = HOLES[i]
            start = np.array(at(6.8, x, y))
            vel = dn * speed + (np.array(at(0, x, y)) - np.array(at(0))) * 0.9
            if wild:
                vel = vel + rng.normal(0, 4.0, 3) + (0.0, 0.0, 2.0)
            for k in range(7):
                tau = ((t * 2.0 + k / 7 + i * 0.137) % 1.0) * 1.0
                p = start + vel * tau + np.array((0.0, 0.0, -13.0 * tau * tau))
                q = start + vel * (tau + 0.085) + np.array((0.0, 0.0, -13.0 * (tau + 0.085) ** 2))
                if p[2] > 0.2:
                    ms.append(rod(P(*p), P(*q), 0.22, mat("water_bead"), seg=6, obj=46))
        return group(ms)

    def bowl(self):
        c = P(0.0, 9.0, 0.0)
        ms = [lathe([(0, 0.01), (0, 7.4), (10.0, 10.4), (10.6, 10.8), (10.6, 10.2), (10.0, 9.9)], c, (0, 0, 1), [mat("glass_bowl")] * 5, seg=44, obj=56),
              lathe([(0.2, 0.01), (0.2, 7.2), (7.6, 9.4), (7.6, 0.01)], c, (0, 0, 1), [mat("vinegar")] * 3, seg=44, obj=57)]
        b = P(-19.0, 4.0, 0.0)                                                              # the vinegar bottle
        ms.append(lathe([(0, 0.01), (0, 4.4), (11.0, 4.4), (14.0, 1.6), (17.0, 1.6), (17.0, 0.01)], b, (0, 0, 1), [mat("vinegar")] * 5, seg=28, obj=58))
        ms.append(lathe([(4.0, 4.55), (9.0, 4.55)], b, (0, 0, 1), [mat("plate")], seg=28, obj=59))
        ms.append(lathe([(17.0, 1.9), (18.8, 1.9), (18.8, 0.01)], b, (0, 0, 1), [mat("flap_new")] * 2, seg=20, obj=60))
        return merge(ms)

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        ms = [self.room()]
        A, d = np.array(self.A), _n(self.D)
        down = np.array((0.0, 0.0, -1.0))
        if key == "intro":
            ms += [self.head(tuple(A), d, crust=CRUSTED), self.jets(tuple(A), d, t, (2, 7, 12, 16), 11.0, wild=True)]
            say(0, 6, 50, "Weak, crooked spray", "red", a)
            if u > 0.5:
                say(12, 16, 36, "Limescale", "red", clamp01((u - 0.5) / 0.08))
        elif key == "s1":
            turn = 5.0 * seg(u, 0.18, 0.6)
            off = seg(u, 0.6, 0.72)
            away = seg(u, 0.74, 0.96)
            pos = A + d * 2.6 * off + np.array((16.0, 8.0, -26.0)) * away
            ms += [self.thread(), self.head(tuple(pos), d, turn, CRUSTED)]
            grip = pos + d * 4.6 + np.array((7.4, 1.2 + 1.2 * math.sin(turn * 2.4), 0.6 * math.cos(turn * 2.4)))
            ms.append(hand("grab", tuple(grip), (-0.92, -0.3, 0.2), obj=900))
            say(0, 6, 50, "Twist the head off", "accent", a)
        elif key == "s2":
            k = seg(u, 0.05, 0.34)
            pos = (0.0, 9.0, 27.0 - 14.4 * k)
            ms += [self.thread(), self.bowl(), self.head(pos, down, 0.0, CRUSTED)]
            if u < 0.46:
                ms.append(hand("grab", (7.8, 10.0, pos[2] - 4.6), (-0.9, -0.3, 0.25), obj=900))
            if u > 0.34:
                rng = np.random.default_rng(4)
                for i in range(26):
                    ph, ang, rr = rng.uniform(), rng.uniform(0, 2 * math.pi), rng.uniform(1.0, 8.4)
                    q = (t * 0.55 + ph) % 1.0
                    ms.append(_ball(P(rr * math.cos(ang), 9.0 + rr * math.sin(ang), 1.0 + 7.0 * q), 0.22 + 0.2 * q, "brush_white", obj=61, seg=6))
                say(0, 9, 19, "Vinegar, 30 to 60 min", "accent", clamp01((u - 0.36) / 0.07))
            else:
                say(0, 9, 34, "Soak it", "accent", a)
        elif key in ("s3", "s4"):
            flat = (0.0, 9.0, 0.2)
            up = (0.0, 0.0, 1.0)
            at = self.frame(flat, up)
            if key == "s3":
                n = int(round((len(CRUSTED) - len(LAST)) * seg(u, 0.18, 0.86)))
                order = [i for i in sorted(CRUSTED, key=lambda i: HOLES[i][0]) if i not in LAST]
                left = [i for i in CRUSTED if i not in order[:n]]
                ms += [self.head(flat, up, 0.0, left)]
                if 0.08 < u < 0.92:
                    x = 5.6 * math.sin(s * 5.2)
                    y = 9.0 + 4.4 * math.sin(s * 1.7)
                    ms.append(B(x - 2.2, x + 2.2, y - 1.1, y + 1.1, 7.0, 8.7, "brush_white", bevel=0.25, obj=62))
                    ms.append(B(x - 2.4, x + 2.4, y - 1.2, y + 1.2, 8.7, 9.9, "brush_green", bevel=0.35, obj=63))
                    ms.append(cyl((x + 2.0, y, 9.3), (x + 19.0, y - 3.0, 12.5), 0.85, "brush_green", obj=64))
                    ms.append(holding((x + 16.0, y - 2.4, 11.9), (1.0, -0.18, 0.19), (0.95, -0.25, 0.45), obj=900))
                say(0, 20, 10, "Scrub with a toothbrush", "accent", a)
            else:
                k = clamp01((u - 0.08) / 0.76) * len(LAST)
                i = min(len(LAST) - 1, int(k))
                f = k - i
                left = [h for n_, h in enumerate(LAST) if n_ > i or (n_ == i and f < 0.6)]
                ms += [self.head(flat, up, 0.0, left)]
                if 0.06 < u < 0.9:
                    x, y = HOLES[LAST[i]]
                    tip = np.array(at(6.9, x, y)) + (0.0, 0.0, 3.0 * (1 - math.sin(math.pi * clamp01(f * 1.1))))
                    axis = _n((0.7, -0.1, 0.7))
                    ms.append(cyl(tuple(tip), tuple(tip + axis * 15.0), 0.26, "wood_pick", obj=62, seg_=8))
                    ms.append(holding(tuple(tip + axis * 14.0), axis, (0.95, -0.2, 0.3), obj=900))
                say(0, 20, 10, "Poke each blocked hole", "accent", a)
        elif key == "s5":
            k = seg(u, 0.14, 0.8)
            ms += [self.thread()]
            at = self.frame(tuple(A), d)
            n = int(64 * k)
            pts = [at(0.1 + 1.5 * i / 64, 1.3 * math.cos(2 * math.pi * 3.5 * i / 64), 1.3 * math.sin(2 * math.pi * 3.5 * i / 64)) for i in range(n + 1)]
            ms.append(group([rod(P(*p), P(*q), 0.3, mat("ptfe"), seg=8, obj=65) for p, q in zip(pts, pts[1:])]))
            if 0.06 < u < 0.9:
                th = 2 * math.pi * 3.5 * k
                c = np.array(at(1.0, 5.0 * math.cos(th), 5.0 * math.sin(th)))
                tail = pts[-1] if pts else at(0.1, 1.3, 0.0)
                ms.append(rod(P(*tail), P(*c), 0.22, mat("ptfe"), seg=6, obj=66))
                ms.append(cyl(tuple(c - d * 0.7), tuple(c + d * 0.7), 1.9, "ptfe", obj=67))
                ms.append(cyl(tuple(c - d * 0.8), tuple(c + d * 0.8), 0.9, "brush_green", obj=68))
                ms.append(hand("grab", tuple(c + (2.0, 0.4, 0.0)), (-0.9, -0.3, -0.2), obj=900))
            say(0, 6, 49, "Wrap the thread in tape", "accent", a)
        elif key == "s6":
            k = seg(u, 0.05, 0.3)
            turn = 5.0 * (1 - seg(u, 0.3, 0.72))
            pos = A + d * 2.6 * (1 - seg(u, 0.3, 0.42)) + np.array((12.0, 6.0, -18.0)) * (1 - k)
            ms += [self.thread(), self.head(tuple(pos), d, turn)]
            if u < 0.82:
                grip = pos + d * 4.6 + np.array((7.4, 1.2 + 1.2 * math.sin(turn * 2.4), 0.6 * math.cos(turn * 2.4)))
                ms.append(hand("grab", tuple(grip), (-0.92, -0.3, 0.2), obj=900))
            say(0, 6, 50, "Screw it back on", "accent", a)
        else:
            on = seg(u, 0.14, 0.24) * (1 - seg(u, 0.84, 0.9))
            ms += [self.head(tuple(A), d)]
            if on > 0.05:
                ms.append(self.jets(tuple(A), d, t, range(len(HOLES)), 8.0 + 11.0 * on))
            if u < 0.45:
                say(0, 6, 50, "Water on", "accent", clamp01((u - 0.14) / 0.06))
            else:
                say(0, 6, 50, "Strong, even spray!", "green", clamp01((u - 0.45) / 0.06))
                if u > 0.62:
                    ov.append(("badge", P(14, 10, 40), "check", clamp01((u - 0.62) / 0.05)))
        return ms, self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.append((b.t0 + 0.2, "leak", d - 0.4, 0.55))
        elif key == "s1":
            sfx.append((b.t0 + d * 0.18, "creak", d * 0.42))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.3, "water", 1.0, 0.9))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.1, "sand", d * 0.8))
        elif key == "s4":
            sfx.extend((b.t0 + d * (0.2 + 0.19 * k), "tap", 0.45) for k in range(4))
            sfx.append((b.t0 + d * 0.9, "ding", 0.6))
        elif key == "s5":
            sfx.append((b.t0 + d * 0.16, "zip", d * 0.6))
        elif key == "s6":
            sfx.append((b.t0 + d * 0.3, "creak", d * 0.4))
        else:
            sfx.append((b.t0 + d * 0.16, "leak", d * 0.7, 1.7))
            sfx.append((b.t0 + d * 0.84, "ding", 1.0))


# ------------------------------------------------------------------ a toilet that keeps running
class Toilet(Job):
    MIN = {"intro": 8.0, "s1": 5.5, "s2": 5.5, "s3": 6.5, "s4": 7.0, "s5": 7.0, "s6": 9.0, "result": 11.0}
    HINGE = (-5.2, 1.0, 16.2)
    FULL = 18.0

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def cam(self, key, u):
        wide = _cam((-2.0, 2.0, 16.0), 79.0, 126, 148)
        tank = _cam((-1.0, 1.0, 27.0), 78.0, 82, 104)
        seat = _cam((1.0, 3.0, 22.0), 74.0, 68, 86)
        low = _cam((-2.0, 4.0, 14.0), 79.0, 172, 176)                  # the tank and the bowl it leaks into
        if key == "intro":
            return low.lerp(_cam((-2.0, 4.0, 14.0), 79.0, 160, 166), seg(u, 0.1, 0.9))
        if key == "s1":
            return _cam((-14.0, 0.0, 9.0), 80.0, 72, 92)
        if key == "s2":
            return _cam((-1.0, 2.0, 37.0), 79.0, 134, 156)
        if key == "s3":
            return low
        if key in ("s4", "s5"):
            return seat
        if key == "s6":
            return tank
        return low.lerp(tank, pulse(u, 0.3, 0.75, 0.15) * 0.6)

    def room(self, valve):
        wall = "wall_sage" if self.v == 0 else "wall_clay"
        ms = [B(-70, 70, -11.0, -9.0, -24.0, 140.0, wall, bevel=0.0, obj=1),
              B(-70, 70, -9.0, 120.0, -24.0, -22.0, "screed", bevel=0.0, obj=2)]
        for x0, x1, y0, y1, z0, z1, ob in ((-18, 18, -9, -5.6, 12, 42, 3), (-18, -15.6, -5.6, 8, 12, 42, 4), (15.6, 18, -5.6, 8, 12, 42, 5),
                                           (-18, 18, -5.6, 8, 12, 14.4, 6), (-18, 18, 8, 9.6, 12, 15.6, 7)):
            ms.append(B(x0, x1, y0, y1, z0, z1, "porcelain", bevel=0.6, obj=ob))              # the tank, cut open at the front
        c = P(0.0, 11.0, -22.0)
        ms.append(lathe([(0, 0.01), (0, 7.0), (7.0, 6.0), (15.0, 11.0), (19.0, 12.6), (19.0, 10.4), (13.0, 8.0)], c, (0, 0, 1), [mat("porcelain")] * 6, seg=48, obj=8))
        ms.append(cyl((0.0, 0.0, 12.2), (0.0, 3.0, -3.0), 3.4, "porcelain", obj=9))
        ms.append(disc(P(0.0, 11.0, -7.6), 8.6, mat("puddle"), n=44, obj=10))
        ring = [(3.8 * math.cos(2 * math.pi * k / 20), 1.0 + 3.8 * math.sin(2 * math.pi * k / 20), 14.9) for k in range(21)]
        ms.append(merge([cyl(p, q, 0.7, "pipe_grey", obj=11, seg_=8) for p, q in zip(ring, ring[1:])]))
        ms.append(cyl((-5.6, -1.6, 14.4), (-5.6, -1.6, 36.0), 1.15, "plate", obj=12))           # the overflow tube
        ms.append(cyl((-11.5, -1.0, 14.4), (-11.5, -1.0, 36.0), 1.4, "pipe_grey", obj=13))      # the fill valve
        ms.append(B(-13.8, -8.6, -3.0, 1.6, 36.0, 38.8, "pipe_grey", bevel=0.6, obj=14))
        ms.append(cyl((-10.0, 1.0, 37.0), (-8.0, 1.6, 34.0), 0.8, "pipe_grey", obj=15))
        ms.append(run([(-26.0, -9.0, 2.0), (-26.0, -3.0, 2.0), (-26.0, -3.0, 8.0), (-11.5, -3.0, 8.0), (-11.5, -1.0, 12.4)], 1.0, "chrome", obj=16))
        ms.append(cyl((-26.0, -5.0, 2.0), (-26.0, -0.8, 2.0), 1.6, "brass_tap", obj=17))
        turn = math.pi / 2 * valve
        dx, dz = math.sin(turn) * 3.6, math.cos(turn) * 3.6
        ms.append(cyl((-26.0 - dx, -0.4, 2.0 - dz), (-26.0 + dx, -0.4, 2.0 + dz), 0.9, "valve_red", obj=18))
        return merge(ms)

    def lever(self, press):
        tip = (7.0, 1.0, 37.0 + 3.2 * press)
        ms = [cyl((16.0, 1.0, 37.0), tip, 0.55, "pipe_grey", obj=20),
              cyl((17.6, 1.0, 37.0), (19.6, 1.0, 37.0), 1.6, "chrome", obj=21),
              cyl((19.6, 1.0, 37.0), (20.4, 9.0, 37.0 - 4.0 * press), 0.9, "chrome", obj=22)]
        return merge(ms), tip

    def water(self, h, fill=False, t=0.0):
        ms = []
        if h > 0.3:
            ms.append(B(-15.4, 15.4, -5.4, 7.8, 14.4, 14.4 + h, "tank_water", bevel=0.0, obj=23))
        zf = min(32.0, 18.0 + h)
        ms.append(cyl((-11.5, -1.0, zf - 2.2), (-11.5, -1.0, zf + 2.2), 3.0, "cap_red", obj=24))
        if fill:
            ms.append(pour((-8.0, 1.6, 34.0), 14.4 + max(0.3, h), t, 0.85, obj=25))
            ms.append(pl.ripples((-8.0, 1.6, 14.5 + max(0.3, h)), t, rmax=4.0))
        return group(ms)

    def flapper(self, angle, name, centre=None, crack=False):
        """Hinged at HINGE; `angle` radians open. `centre` places it free in the hand instead."""
        if centre is None:
            h = np.array(self.HINGE)
            c = h + np.array((5.2 * math.cos(angle), 0.0, 5.2 * math.sin(angle)))
            n = np.array((-math.sin(angle), 0.0, math.cos(angle)))
        else:
            c, n, h = np.array(centre, float), _n((0.0, 0.75, 0.66)), None
        ms = [cyl(tuple(c - n * 0.5), tuple(c + n * 0.5), 4.2, name, obj=26, seg_=32),
              cyl(tuple(c + n * 0.5), tuple(c + n * 1.1), 1.4, name, obj=27)]
        if h is not None:
            ms.append(cyl(tuple(h), tuple(c - (c - h) * 0.7), 0.8, name, obj=28))
        if crack:
            a = _n(np.cross(n, (1.0, 0.0, 0.0)))
            b = _n(np.cross(n, a))
            pts = [c + n * 0.62 + a * x + b * y for x, y in ((-4.0, -1.0), (-1.8, 0.6), (-0.4, -0.5), (1.6, 0.8), (3.9, 0.2))]
            ms.append(merge([cyl(tuple(p), tuple(q), 0.24, "lime", obj=29, seg_=6) for p, q in zip(pts, pts[1:])]))
        return merge(ms)

    def chain(self, a, b, slack=1.0):
        a, b = np.array(a, float), np.array(b, float)
        pts = [a + (b - a) * k / 18 + np.array((slack * 2.6 * math.sin(math.pi * k / 18), 0.0, 0.0)) for k in range(19)]
        return merge([_ball(P(*p), 0.42, "steel", obj=30, seg=6) for p in pts])

    def lid(self, off=(0.0, 0.0, 0.0)):
        x, y, z = off
        return B(-19.2 + x, 19.2 + x, -9.0 + y, 10.6 + y, 42.2 + z, 45.2 + z, "porcelain", bevel=1.0, obj=31)

    def trickle(self, t):
        return group([pour((0.0, 4.6, 0.5), -7.4, t, 0.6, obj=32), pl.ripples((0.0, 5.6, -7.4), t, rmax=5.6)])

    def top_of(self, angle):
        h = self.HINGE
        return (h[0] + 5.2 * math.cos(angle), h[1], h[2] + 5.2 * math.sin(angle) + 1.0)

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        F = self.FULL
        valve = {"intro": 0.0, "s1": seg(u, 0.3, 0.62), "s6": 1.0 - seg(u, 0.08, 0.24), "result": 0.0}.get(key, 1.0)
        ms = [self.room(valve)]
        if key == "intro":
            lever, tip = self.lever(0.0)
            ms += [self.flapper(0.09, "flap_old", crack=True), self.chain(self.top_of(0.09), tip), lever, self.water(F - 1.0, True, t), self.lid(), self.trickle(t)]
            say(0, 6, 52, "Running all day", "red", a)
            if u > 0.55:
                say(16, 16, 1, "Leaking into the bowl", "red", clamp01((u - 0.55) / 0.08))
        elif key == "s1":
            lever, tip = self.lever(0.0)
            ms += [self.flapper(0.09, "flap_old", crack=True), self.chain(self.top_of(0.09), tip), lever, self.water(F - 1.0, u < 0.55, t), self.lid()]
            if 0.12 < u < 0.84:
                turn = math.pi / 2 * valve
                ms.append(hand("grab", (-26.0 + math.sin(turn) * 3.0, 0.4, 2.0 + math.cos(turn) * 3.0), (0.9, -0.42, -0.1), obj=900))
            say(-20, 6, 18, "Shut the supply valve", "accent", a)
        elif key == "s2":
            lever, tip = self.lever(0.0)
            k = seg(u, 0.2, 0.85)
            dz = 17.0 * k
            ms += [self.flapper(0.09, "flap_old", crack=True), self.chain(self.top_of(0.09), tip), lever, self.water(F - 1.0), self.lid((0.0, 6.0 * k, dz))]
            if u < 0.85:
                ms.append(hand("grab", (-20.0, 6.0 + 6.0 * k, 43.4 + dz), (0.92, -0.35, -0.1), obj=900))
                ms.append(hand("grab", (20.0, 6.0 + 6.0 * k, 43.4 + dz), (-0.92, -0.35, -0.1), obj=930))
            say(0, 6, 40, "Lift off the lid", "accent", a)
        elif key == "s3":
            press = seg(u, 0.1, 0.22) * (1 - seg(u, 0.72, 0.8))
            angle = 0.09 + 1.1 * press
            lever, tip = self.lever(press)
            gone = seg(u, 0.22, 0.68)
            ms += [self.flapper(angle, "flap_old", crack=True), self.chain(self.top_of(angle), tip, 1.0 - press), lever, self.water((F - 1.0) * (1 - gone))]
            if 0.2 < u < 0.7:
                ms.append(pour((1.5, 6.0, 0.5), -7.4, t, 1.8, obj=32))
                ms.append(pl.splash((1.5, 7.0, -7.4), t, reach=5.0, up=3.4))
            if 0.04 < u < 0.82:
                ms.append(hand("grab", (21.4, 8.6, 37.6 - 4.0 * press), (-0.85, -0.45, -0.25), obj=900))
            say(0, 6, 49, "Flush to empty it", "accent", a)
        elif key == "s4":
            lever, tip = self.lever(0.0)
            k = seg(u, 0.3, 0.55)
            ms += [lever, self.water(0.0)]
            if u < 0.3:
                ms += [self.flapper(0.09, "flap_old", crack=True), self.chain(self.top_of(0.09), tip)]
                ms.append(hand("grab", (self.top_of(0.09)[0] + 2.0, 3.0, 20.0), (-0.85, -0.4, -0.35), obj=900))
            else:
                c = move((0.0, 1.0, 16.6), (7.0, 16.0, 27.0), k, lift=5.0)
                ms += [self.chain((5.0, 1.0, 26.0), tip, 0.4), self.flapper(0, "flap_old", centre=c, crack=True)]
                ms.append(hand("grab", (c[0] + 4.2, c[1] + 0.6, c[2] - 0.6), (-0.9, -0.35, 0.1), obj=900))
                if u > 0.6:
                    say(7, 18, 36, "Warped and cracked", "red", clamp01((u - 0.6) / 0.07))
            if u < 0.6:
                say(0, 6, 43, "Unhook the old flapper", "accent", a)
        elif key == "s5":
            lever, tip = self.lever(0.0)
            k = seg(u, 0.1, 0.45)
            ms += [lever, self.water(0.0)]
            if u < 0.48:
                c = move((9.0, 15.0, 29.0), (0.0, 1.0, 16.6), k, lift=3.0)
                ms += [self.flapper(0, "flap_new", centre=c), self.chain((5.0, 1.0, 26.0), tip, 0.4)]
                ms.append(hand("grab", (c[0] + 4.2, c[1] + 0.6, c[2] + 0.6), (-0.88, -0.35, -0.25), obj=900))
                say(0, 6, 43, "Snap on the new one", "accent", a)
            else:
                c2 = seg(u, 0.55, 0.72)
                low = tuple(np.array((5.0, 1.0, 26.0)) * (1 - c2) + np.array(self.top_of(0.0)) * c2)
                ms += [self.flapper(0.0, "flap_new"), self.chain(low, tip, 0.4 + 0.3 * c2)]
                if u < 0.84:
                    ms.append(hand("grab", (low[0] + 1.6, low[1] + 1.4, low[2] + 0.8), (-0.82, -0.45, -0.35), obj=900))
                say(8, 10, 34, "Leave a little slack", "green", clamp01((u - 0.55) / 0.07))
        elif key == "s6":
            lever, tip = self.lever(0.0)
            up = seg(u, 0.26, 0.84)
            ms += [self.flapper(0.0, "flap_new"), self.chain(self.top_of(0.0), tip, 0.7), lever, self.water(F * up, 0.24 < u < 0.84, t)]
            if 0.03 < u < 0.3:
                turn = math.pi / 2 * valve
                ms.append(hand("grab", (-26.0 + math.sin(turn) * 3.0, 0.4, 2.0 + math.cos(turn) * 3.0), (0.9, -0.42, -0.1), obj=900))
            if u < 0.55:
                say(0, 6, 45, "Water back on", "accent", a)
            else:
                say(0, 6, 45, "Stops below the overflow", "green", clamp01((u - 0.55) / 0.06))
        else:
            press = seg(u, 0.05, 0.09) * (1 - seg(u, 0.22, 0.26))
            angle = 1.15 * press
            lever, tip = self.lever(press)
            h = F * (1 - seg(u, 0.09, 0.24)) if u < 0.3 else F * seg(u, 0.3, 0.6)
            ms += [self.flapper(angle, "flap_new"), self.chain(self.top_of(angle), tip, 0.7 * (1 - press)), lever, self.water(h, 0.28 < u < 0.6, t)]
            if 0.08 < u < 0.27:
                ms.append(pour((1.5, 6.0, 0.5), -7.4, t, 1.8, obj=32))
                ms.append(pl.splash((1.5, 7.0, -7.4), t, reach=5.0, up=3.4))
            if 0.01 < u < 0.2:
                ms.append(hand("grab", (21.4, 8.6, 37.6 - 4.0 * press), (-0.85, -0.45, -0.25), obj=900))
            if u > 0.62:
                k = 1 - seg(u, 0.64, 0.8)
                ms.append(self.lid((0.0, 4.0 * k, 30.0 * k)))
                if u < 0.82:
                    ms.append(hand("grab", (-20.0, 6.0 + 4.0 * k, 43.4 + 30.0 * k), (0.92, -0.35, -0.1), obj=930))
                    ms.append(hand("grab", (20.0, 6.0 + 4.0 * k, 43.4 + 30.0 * k), (-0.92, -0.35, -0.1), obj=960))
            if u < 0.62:
                say(0, 6, 49, "Test flush", "accent", a)
            else:
                say(0, 6, 52, "Quiet. No more running!", "green", clamp01((u - 0.66) / 0.06))
                if u > 0.84:
                    ov.append(("badge", P(15, 14, 2), "check", clamp01((u - 0.84) / 0.05)))
        return ms, self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.append((b.t0 + 0.2, "water", d - 0.4, 0.7))
        elif key == "s1":
            sfx.append((b.t0 + 0.1, "water", d * 0.52, 0.6))
            sfx.append((b.t0 + d * 0.3, "creak", d * 0.32))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.2, "slide", d * 0.3))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.12, "snap", 0.8))
            sfx.append((b.t0 + d * 0.22, "water", d * 0.48, 1.9))
        elif key == "s4":
            sfx.append((b.t0 + d * 0.28, "snap", 0.6))
        elif key == "s5":
            sfx.append((b.t0 + d * 0.45, "snap", 0.8))
            sfx.append((b.t0 + d * 0.72, "snap", 0.5))
        elif key == "s6":
            sfx.append((b.t0 + d * 0.08, "creak", d * 0.16))
            sfx.append((b.t0 + d * 0.26, "water", d * 0.58, 1.3))
        else:
            sfx.append((b.t0 + d * 0.05, "snap", 0.8))
            sfx.append((b.t0 + d * 0.09, "water", d * 0.17, 1.9))
            sfx.append((b.t0 + d * 0.3, "water", d * 0.3, 1.1))
            sfx.append((b.t0 + d * 0.85, "ding", 1.0))


CASES = {"trap": Trap, "shower": Shower, "toilet": Toilet}
