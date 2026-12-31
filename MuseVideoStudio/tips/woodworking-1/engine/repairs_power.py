"""Three more electric cases: a burnt wall socket, a cracked plug, a flickering wall light.

Laid out like repairs.py: x to the right, y toward the viewer, z up. Every beat is its own staged action.
"""
import math

import numpy as np

from scene import Light, mat, material, srgb, lathe, merge, disc, rot_y, PAINT, PLASTER, CLEAR, UNLIT
import props
from places import P, B, _ball
from common import clamp01, seg, pulse
from repairs import Job, Switch, _cam, hand, cyl, move, screwdriver, _n, _w

_ready = False


def materials():
    global _ready
    if _ready:
        return
    _ready = True
    material("cord", PAINT, srgb(238, 236, 228), rough=0.45, f0=0.04)
    material("cord_cut", PAINT, srgb(206, 202, 192), rough=0.6, f0=0.02)
    material("tape_black", PAINT, srgb(22, 22, 26), rough=0.3, f0=0.05)
    material("strip_body", PAINT, srgb(214, 218, 226), rough=0.3, f0=0.05)
    material("lamp_red", PAINT, srgb(206, 58, 44), rough=0.3, f0=0.05)
    material("frost_on", UNLIT, srgb(255, 238, 168))
    material("shade_glass", CLEAR, srgb(236, 224, 190), alpha=0.0)
    material("burnt", PLASTER, srgb(28, 22, 18), fiber=0.02, pore=0.5, rough=0.95, f0=0.0)


def sparks(ms, at, t, n=6, seed=23):
    """A short crackle every half second."""
    if (t * 2.1) % 1.0 < 0.2:
        rng = np.random.default_rng(int(t * seed))
        for _ in range(n):
            d = _n((rng.uniform(-1, 1), rng.uniform(0.1, 1), rng.uniform(0.0, 1)))
            p0 = np.array(at, float)
            ms.append(cyl(tuple(p0 + d * 0.5), tuple(p0 + d * rng.uniform(1.6, 3.4)), 0.15, "spark", obj=78, seg_=6))


def bezier(pts, n=18):
    """A soft run through four control points."""
    a, b, c, d = (np.array(p, float) for p in pts)
    out = []
    for k in range(n + 1):
        s = k / n
        out.append(tuple(a * (1 - s) ** 3 + b * 3 * s * (1 - s) ** 2 + c * 3 * s * s * (1 - s) + d * s ** 3))
    return out


def line(points, r, name, obj=90, seg_=12):
    ms = [cyl(p, q, r, name, obj=obj, seg_=seg_) for p, q in zip(points, points[1:])]
    ms += [_ball(P(*p), r, name, obj=obj, seg=seg_) for p in points[1:-1]]
    return merge(ms)


# ------------------------------------------------------------------ a burnt wall socket
class Socket(Switch):
    MIN = {"intro": 7.5, "s1": 5.5, "s2": 6.0, "s3": 7.0, "s4": 8.0, "s5": 8.5, "s6": 6.5, "result": 9.5}
    WIRES = (("wire_brown", (-1.6, 0.4, 12.6), (-5.4, 5.0, 12.8), "L"), ("wire_blue", (0.2, 0.4, 8.2), (-4.6, 5.0, 7.4), "N"),
             ("wire_green", (1.8, 0.4, 10.4), (5.0, 4.4, 9.4), "Earth"))
    INTRO = "Burnt socket. Danger!"
    STRIP = "Cut off the burnt ends"
    DONE = "Safe and working!"
    TEST_AT = (1.4, 2.6, 10.3)
    TERMS = ((-6.2, 13.0), (-6.2, 7.8), (6.2, 10.4))      # L, N and earth
    ON_AT = 0.45
    scorched = False

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def room(self):
        wall = "wall_clay" if self.v == 0 else "wall_sage"
        return merge([B(-50, 50, -3.0, 0.0, -16.0, 70.0, wall, bevel=0.0, obj=1),
                      B(-50, 50, 0.0, 26.0, -18.0, -16.0, "oak", bevel=0.2, obj=2),
                      B(-50, 50, 0.0, 0.8, -16.0, -12.5, "plate", bevel=0.2, obj=3),
                      B(-4.0, 4.0, 0.0, 0.12, 5.4, 15.2, "cabinet_in", bevel=0.05, obj=4),
                      B(11.0, 34.0, 0.5, 9.0, -16.0, -5.0, "cabinet", bevel=0.8, obj=5)])

    def lamp(self, on):
        """A table lamp on the cabinet: it shows the socket is live again."""
        x, y = 21.0, 5.0
        ms = [lathe([(0, 0.01), (0, 4.0), (1.0, 3.6), (1.4, 0.8)], P(x, y, -5.0), (0, 0, 1), [mat("dark")] * 3, seg=32, obj=50),
              cyl((x, y, -4.0), (x, y, 6.0), 0.6, "brass_tap", obj=51),
              _ball(P(x, y, 7.2), 2.0, "bulb_on" if on > 0.5 else "bulb_off", obj=52),
              lathe([(0, 6.0), (7.0, 3.4)], P(x, y, 5.2), (0, 0, 1), [mat("frost_on" if on > 0.5 else "lamp_red")], seg=36, obj=53)]
        if on > 0.5:
            for k in range(9):
                q = math.radians(10 + 20 * k)
                p0 = (x + 7.6 * math.cos(q), y, 9.0 + 7.6 * math.sin(q))
                p1 = (x + 10.6 * math.cos(q), y, 9.0 + 10.6 * math.sin(q))
                ms.append(cyl(p0, p1, 0.36, "ray", obj=54, seg_=8))
        return merge(ms)

    def face(self, x, y, z, name, burnt=False):
        ms = [cyl((x, y, z), (x, y + 0.5, z), 3.9, "plate_old" if burnt else "panel_grey", obj=81, seg_=36),
              cyl((x, y + 0.5, z), (x, y + 0.65, z), 3.2, name, obj=82, seg_=36)]
        for dx in (-1.4, 1.4):
            ms.append(cyl((x + dx, y + 0.65, z), (x + dx, y + 0.85, z), 0.62, "dark", obj=83, seg_=14))
        ms.append(B(x - 0.4, x + 0.4, y + 0.6, y + 1.3, z + 2.2, z + 3.2, "steel", bevel=0.1, obj=84))       # earth clips
        ms.append(B(x - 0.4, x + 0.4, y + 0.6, y + 1.3, z - 3.2, z - 2.2, "steel", bevel=0.1, obj=85))
        return ms

    def old_switch(self, pos, tilt):
        x, y, z = pos
        ms = merge([B(x - 5.4, x + 5.4, y, y + 1.1, z - 5.8, z + 5.8, "plate_old", bevel=0.5, obj=70)] + self.face(x, y + 1.1, z, "plate_old", True))
        R = rot_y(tilt)
        piv = np.array(P(x, y, z))
        ms = [ms.xform(R, piv - R @ piv)]
        # soot: a brown halo, a dark middle round the hole that arced, and specks thrown outwards
        marks = [(1.4, 0.2, 2.2, "scorch"), (2.2, 1.1, 1.5, "scorch"), (0.6, -0.9, 1.4, "scorch"), (1.5, 0.1, 1.15, "burnt")]
        rng = np.random.default_rng(5)
        for _ in range(26):
            q, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.9, 3.4)
            marks.append((1.6 + d * math.cos(q), 0.3 + d * math.sin(q) * 0.9, rng.uniform(0.12, 0.62) * (1.2 - d / 4.6), "burnt"))
        for k, (dx, dz, r, name) in enumerate(marks):
            ms.append(cyl((x + dx, y + 1.95 + 0.004 * k, z + dz), (x + dx, y + 2.02 + 0.004 * k, z + dz), r, name, obj=72, seg_=14))
        return merge(ms)

    def plate(self, y, pressed):
        ms = [B(-5.4, 5.4, y, y + 1.1, 4.5, 16.3, "plate", bevel=0.55, obj=80)]
        ms += self.face(0.0, y + 1.1, 10.4, "plate")
        return merge(ms)

    def screws(self, y, n):
        ms = [cyl((dx, y + 1.1, 10.4), (dx, y + 1.45, 10.4), 0.55, "steel", obj=86) for dx in (-4.7, 4.7)[:n]]
        return merge(ms) if ms else None

    def wires(self, ends, bare):
        ms = super().wires(ends, bare)
        if self.scorched:
            extra = []
            for k, ((_, start, _, _), end) in enumerate(zip(self.WIRES, ends)):
                if bare[k] < 0.05:
                    mid = ((start[0] + end[0]) / 2, max(start[1], end[1]) * 0.8 + 0.6, (start[2] + end[2]) / 2 - 0.9)
                    d = _n(np.array(end) - np.array(mid))
                    extra.append(cyl(tuple(np.array(end) - d * 2.0), tuple(np.array(end) + d * 0.15), 0.6, "burnt", obj=99 + k, seg_=12))
            ms = merge([ms] + extra)
        return ms

    def draw(self, key, u, s, t):
        self.scorched = key in ("s3", "s4")
        ms, cam, ov = super().draw(key, u, s, t)
        if key == "result":
            # the lamp's own plug goes into the new socket
            k = seg(u, 0.24, 0.42)
            at = move((12.0, 14.0, -3.0), (0.0, 2.9, 10.4), k, lift=3.0)
            tail = (at[0], at[1] + 4.2, at[2])
            ms.append(cyl(at, tail, 2.9, "strip_body", obj=110, seg_=28))
            ms.append(line(bezier((tail, (at[0] + 6.0, at[1] + 8.0, at[2] - 14.0), (18.0, 12.0, -14.0), (21.0, 8.0, -5.0))), 0.6, "cord", obj=111))
            if 0.14 < u < 0.47:
                ms.append(hand("grab", (at[0] + 3.6, at[1] + 2.6, at[2] + 0.4), (-0.85, -0.45, 0.1), obj=930))
        return ms, cam, ov

    def use(self, ms, u):
        pass


# ------------------------------------------------------------------ a cracked plug, rewired on the bench
class Plug(Job):
    MIN = {"intro": 7.5, "s1": 5.5, "s2": 6.0, "s3": 7.0, "s4": 7.5, "s5": 10.0, "s6": 8.5, "result": 9.5}
    AT = (-2.0, 4.0)                                          # where the plug is worked on
    HOME = (-19.6, 4.0)                                       # plugged into the strip

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def light(self):
        return Light(center=(0, 0, 0), radius=60.0)

    def relight(self, light, key, u):
        on = seg(u, 0.42, 0.45) if key == "result" else 0.0
        light.exposure = 0.78 + 0.26 * on

    def cam(self, key, u):
        wide = _cam((-2.0, -1.0, 0.0), 40.0, 112, 138, azim=0.0)
        near = _cam((-1.0, 4.0, 0.0), 32.0, 62, 82)
        if key == "intro":
            return wide.lerp(_cam((-16.0, 4.0, 1.0), 36.0, 66, 86), pulse(u, 0.3, 0.85, 0.2))
        if key == "s1":
            return wide.lerp(near, seg(u, 0.55, 0.95))
        if key in ("s2", "s3", "s4"):
            return near
        if key in ("s5", "s6"):
            return _cam((-1.0, 4.0, 0.0), 30.0, 52, 70)
        return near.lerp(wide, seg(u, 0.05, 0.35))

    def bench(self):
        ms = [B(-90, 90, -130, 130, -2.0, 0.0, "bench", bevel=0.0, obj=1),
              B(-30.0, -19.6, -8.0, 16.0, 0.0, 3.6, "strip_body", bevel=0.9, obj=2)]            # the power strip
        for y in (-2.0, 10.0):
            ms.append(disc(P(-24.8, y, 3.65), 3.4, mat("panel_grey"), n=28, obj=3))
            ms.append(disc(P(-24.8, y - 1.3, 3.7), 0.6, mat("dark"), n=12, obj=4))
            ms.append(disc(P(-24.8, y + 1.3, 3.7), 0.6, mat("dark"), n=12, obj=4))
        ms.append(line([(-25.0, -8.0, 1.2), (-28.0, -18.0, 1.0), (-42.0, -22.0, 1.0)], 1.2, "dark", obj=5))
        return merge(ms)

    def lamp(self, on):
        x, y = 20.0, -10.0
        ms = [lathe([(0, 0.01), (0, 5.0), (1.2, 4.4), (1.8, 0.9)], P(x, y, 0.0), (0, 0, 1), [mat("dark")] * 3, seg=36, obj=10),
              cyl((x, y, 1.0), (x - 2.0, y - 1.0, 13.0), 0.7, "brass_tap", obj=11),
              _ball(P(x - 2.4, y - 0.6, 12.6), 2.4, "bulb_on" if on > 0.5 else "bulb_off", obj=12),
              lathe([(0, 7.0), (6.0, 2.6), (6.4, 0.01)], P(x - 2.4, y - 1.2, 11.4), (0, 0, 1), [mat("lamp_red")] * 2, seg=40, obj=13)]
        if on > 0.5:
            ms.append(disc(P(x - 4.0, y + 8.0, 0.06), 9.0, mat("frost_on"), n=44, obj=14))      # the pool of light
            for k in range(11):
                q = math.radians(36 * k)
                p0 = (x - 2.4 + 8.4 * math.cos(q), y - 1.0 + 8.4 * math.sin(q), 11.0)
                p1 = (x - 2.4 + 12.0 * math.cos(q), y - 1.0 + 12.0 * math.sin(q), 11.0)
                ms.append(cyl(p0, p1, 0.36, "ray", obj=15, seg_=8))
        return merge(ms)

    def cord(self, end):
        """From the lamp to the cut end `end`, arriving level from the right."""
        x, y = end
        pts = bezier(((20.0, -5.4, 1.4), (26.0, 14.0, 1.4), (x + 17.0, y, 1.6), (x, y, 1.6)), 26)
        return line(pts, 1.25, "cord", obj=20)

    def pins(self, x, y):
        ms = []
        for dy in (-2.3, 2.3):
            ms.append(cyl((x - 4.4, y + dy, 1.7), (x - 8.6, y + dy, 1.7), 0.7, "steel", obj=30))
            ms.append(_ball(P(x - 8.6, y + dy, 1.7), 0.7, "steel", obj=30))
        return ms

    def old_plug(self, x, y, cord_bare=True):
        ms = self.pins(x, y)
        ms.append(B(x - 4.6, x + 4.6, y - 4.8, y + 4.8, 0.0, 3.6, "plate_old", bevel=1.2, obj=31))
        crack = ((-3.4, -3.4), (-0.6, -0.8), (-1.6, 1.2), (1.2, 3.6), (0.2, 4.6))
        for a, b in zip(crack, crack[1:]):
            ms.append(cyl((x + a[0], y + a[1], 3.65), (x + b[0], y + b[1], 3.65), 0.26, "burnt", obj=32, seg_=6))
        ms.append(B(x + 2.4, x + 4.4, y - 4.9, y + 4.9, -0.05, 3.75, "tape_black", bevel=0.6, obj=33))
        if cord_bare:
            for dy, name in ((-0.7, "wire_brown"), (0.8, "wire_blue")):
                ms.append(line([(x + 4.4, y + dy, 1.8), (x + 6.4, y + dy * 2.6, 2.6), (x + 8.0, y + dy, 1.8)], 0.42, name, obj=34))
                ms.append(cyl((x + 6.0, y + dy * 2.4, 2.55), (x + 6.9, y + dy * 2.5, 2.65), 0.3, "copper", obj=35))
        return merge(ms)

    def base(self, x, y, grip=0.0, screwed=0):
        """The new plug, opened: floor, low walls, two live terminals, the earth in the middle, the cord grip."""
        ms = self.pins(x, y)
        ms.append(B(x - 4.6, x + 4.6, y - 5.0, y + 5.0, 0.0, 0.8, "plate", bevel=0.3, obj=36))
        for x0, x1, y0, y1 in ((-4.6, 4.6, -5.0, -4.2), (-4.6, 4.6, 4.2, 5.0), (-4.6, -3.9, -4.2, 4.2), (3.9, 4.6, -4.2, -1.6), (3.9, 4.6, 1.6, 4.2)):
            ms.append(B(x + x0, x + x1, y + y0, y + y1, 0.8, 2.4, "plate", bevel=0.2, obj=37))
        for tx, ty in ((-2.8, 2.3), (-2.8, -2.3), (-0.6, 0.0)):
            ms.append(B(x + tx - 1.0, x + tx + 1.0, y + ty - 0.9, y + ty + 0.9, 0.8, 1.5, "brass_tap", bevel=0.15, obj=38))
        gy = 6.5 * (1 - grip)
        if grip > 0.01:
            ms.append(B(x + 1.8, x + 3.2, y - 3.0 + gy, y + 3.0 + gy, 2.6, 3.4, "strip_body", bevel=0.25, obj=39))
            for dy in (-2.3, 2.3)[:screwed]:
                ms.append(cyl((x + 2.5, y + dy + gy, 3.4), (x + 2.5, y + dy + gy, 3.75), 0.55, "steel", obj=40))
        return merge(ms)

    def closed(self, x, y, lift=0.0):
        ms = [B(x - 4.7, x + 4.7, y - 5.1, y + 5.1, 0.9 + lift, 4.2 + lift, "plate", bevel=1.4, obj=41),
              cyl((x - 0.8, y, 4.2 + lift), (x - 0.8, y, 4.55 + lift), 0.8, "steel", obj=42)]
        return merge(ms)

    def cores(self, sheath_x, y, ends, bare):
        ms = []
        for k, ((name, ty), end) in enumerate(zip((("wire_brown", 2.3), ("wire_blue", -2.3), ("wire_green", 0.0)), ends)):
            start = (sheath_x, y + ty * 0.18, 1.7)
            d = _n(np.array(end) - np.array(start))
            cut = tuple(np.array(end) - d * 1.4 * bare[k])
            mid = ((start[0] + cut[0]) / 2, (start[1] + cut[1]) / 2 + ty * 0.16, 1.9)
            ms.append(line([start, mid, cut], 0.5, name, obj=50 + k))
            if bare[k] > 0.03:
                ms.append(cyl(cut, end, 0.28, "copper", obj=55 + k, seg_=10))
        return merge(ms)

    def seats(self):
        x, y = self.AT
        return [(x - 2.8, y + 2.3, 1.75), (x - 2.8, y - 2.3, 1.75), (x - 0.6, y, 1.75)]

    def fan(self, spread):
        x, y = self.AT
        return [(x - 2.0 - 1.6 * spread, y + 4.4 * spread, 1.7), (x - 2.0 - 1.6 * spread, y - 4.4 * spread, 1.7), (x - 3.4 - 2.0 * spread, y, 1.7)]

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        ax, ay = self.AT
        hx, hy = self.HOME
        on = 1.0 if key == "result" and u > 0.43 else 0.0
        ms = [self.bench(), self.lamp(on)]
        top = (-1.0, -6.0, 4.0)
        if key == "intro":
            # the old plug sits in the strip, its pins hidden inside it
            ms += [self.old_plug(hx + 4.6, hy), self.cord((hx + 13.0, hy))]
            sparks(ms, (hx + 11.6, hy, 3.0), t)
            say(-14, -4, 5, "Cracked plug. Danger!", "red", a)
        elif key == "s1":
            k = seg(u, 0.3, 0.75)
            x = (hx + 4.6) + (ax - (hx + 4.6)) * k
            ms += [self.old_plug(x, hy), self.cord((x + 8.2, ay))]
            if 0.1 < u < 0.9:
                ms.append(hand("grab", (x + 0.6, hy + 5.6, 3.0), (-0.25, -0.95, -0.2), obj=900))
            say(*top, "Unplug it first", "accent", a)
        elif key == "s2":
            cut = seg(u, 0.45, 0.5)
            away = seg(u, 0.55, 0.9)
            ms += [self.old_plug(ax - 26.0 * away, ay - 16.0 * away, cord_bare=cut < 0.5), self.cord((ax + 8.2 + 1.4 * cut, ay))]
            if u < 0.62:
                jaw = (ax + 8.6, ay, 2.0)
                k = seg(u, 0.05, 0.35)
                at = move((ax + 14.0, ay + 16.0, 12.0), jaw, k)
                ms.append(props.pliers(P(*at), back=tuple(_w((0.35, 0.8, 0.5))), open_=1.0 - seg(u, 0.38, 0.47), kind="cutter",
                                       arm=tuple(_w((0.6, 0.7, 0.4)))))
            say(*top, "Cut off the old plug", "accent", a)
        elif key == "s3":
            slide = seg(u, 0.42, 0.72)
            sx = ax + 2.4 + 2.6 * slide
            ms += [self.cord((sx, ay))]
            if slide < 1.0:
                # the outer sleeve comes away as one piece, uncovering the three cores
                x0 = ax - 3.0 - 12.0 * slide
                ms.append(cyl((x0, ay, 1.6 + 5.0 * slide * slide), (x0 + 5.6, ay, 1.6 + 5.0 * slide * slide), 1.3, "cord_cut", obj=21))
            if slide > 0.05:
                ms.append(self.cores(sx, ay, self.fan(seg(u, 0.72, 0.92)), (0, 0, 0)))
            if 0.06 < u < 0.74:
                at = move((ax + 6.0, ay + 16.0, 12.0), (ax + 2.4 - 6.0 * slide, ay, 2.2), seg(u, 0.06, 0.34))
                ms.append(props.pliers(P(*at), back=tuple(_w((0.15, 0.85, 0.5))), open_=max(0.0, 1.0 - seg(u, 0.34, 0.42)),
                                       arm=tuple(_w((0.3, 0.85, 0.45)))))
            say(*top, "Strip the outer sleeve", "accent", a)
        elif key == "s4":
            bare = [seg(u, 0.2 + 0.25 * k, 0.28 + 0.25 * k) for k in range(3)]
            ends = self.fan(1.0)
            ms += [self.cord((ax + 5.0, ay)), self.cores(ax + 5.0, ay, ends, bare)]
            k = min(2, int(clamp01((u - 0.08) / 0.75) * 3))
            if 0.08 < u < 0.86:
                e = ends[k]
                q = bare[k]
                jaw = (e[0] + 1.4 - 2.6 * q, e[1], e[2] + 0.3)
                side = (-0.7, 0.7, 0.3) if k != 1 else (-0.7, -0.3, 0.6)
                ms.append(props.pliers(P(*jaw), back=tuple(_w(side)), open_=max(0.0, 0.6 - seg(u, 0.12 + 0.25 * k, 0.2 + 0.25 * k)),
                                       arm=tuple(_w((side[0], side[1], 0.35)))))
            say(*top, "Now strip each core", "accent", a)
        elif key == "s5":
            come = seg(u, 0.02, 0.14)
            seats = self.seats()
            ms += [self.base(ax - 24.0 * (1 - come), ay)]
            ends = [move(self.fan(1.0)[k], seats[k], seg(u, 0.2 + 0.2 * k, 0.3 + 0.2 * k), lift=2.0) for k in range(3)]
            ms += [self.cord((ax + 5.0, ay)), self.cores(ax + 5.0, ay, ends, (1, 1, 1))]
            k = min(2, max(0, int((u - 0.18) / 0.2)))
            if 0.18 + 0.2 * k < u < 0.3 + 0.2 * k:
                e = ends[k]
                ms.append(hand("grab", (e[0] - 0.6, e[1] + 1.2, e[2] + 1.0), (0.55, -0.75, -0.3), obj=900))
            if 0.3 + 0.2 * k <= u < 0.385 + 0.2 * k and u < 0.9:
                e = seats[k]
                ms.append(screwdriver((e[0], e[1], 2.2), spin=s * 3, scale=0.7, lean=(-0.85, -0.2, 0.5), arm=(-1.0, -0.3, 0.2)))
            for i, (e, name) in enumerate(zip(seats, ("L  brown", "N  blue", "Earth"))):
                kk = seg(u, 0.3 + 0.2 * i, 0.35 + 0.2 * i)
                if kk > 0:
                    off = ((-10.0, 4.6), (-10.0, -4.0), (-0.5, -9.0))[i]
                    say(e[0] + off[0], e[1] + off[1], 3.0, name, "accent" if i < 2 else "green", kk)
        elif key == "s6":
            grip = seg(u, 0.05, 0.22)
            screwed = (1 if u > 0.34 else 0) + (1 if u > 0.48 else 0)
            lid = seg(u, 0.56, 0.74)
            ms += [self.cord((ax + 5.0, ay))]
            if lid < 1.0:
                ms += [self.base(ax, ay, grip, screwed), self.cores(ax + 5.0, ay, self.seats(), (1, 1, 1))]
            else:
                ms += self.pins(ax, ay)
            if 0.03 < u < 0.22:
                ms.append(hand("grab", (ax + 2.6, ay + 3.6 + 6.5 * (1 - grip), 3.6), (-0.25, -0.9, -0.3), obj=900))
            if 0.24 < u < 0.52:
                side = -1.0 if u < 0.38 else 1.0                     # the far screw from the back, the near one from the front
                ms.append(screwdriver((ax + 2.5, ay + 2.3 * side, 3.9), spin=s * 3, scale=0.65,
                                      lean=(0.25, 0.8 * side, 0.55), arm=(0.3, side, 0.2)))
            if lid > 0.01:
                z = 10.0 * (1 - lid)
                ms.append(self.closed(ax, ay, z))
                if u < 0.8:
                    ms.append(hand("grab", (ax + 2.6, ay + 6.6, 3.4 + z), (-0.45, -0.88, -0.2), obj=900))
            if 0.8 < u < 0.96:
                ms.append(screwdriver((ax - 0.8, ay, 4.7), spin=s * 3, scale=0.7, lean=(-0.8, -0.25, 0.55), arm=(-1.0, -0.3, 0.2)))
            say(*top, "Clamp the cord" if u < 0.55 else "Close it up", "accent", a)
        else:
            k = seg(u, 0.18, 0.4)
            x = ax + ((hx + 4.6) - ax) * k
            z = 4.0 * math.sin(math.pi * k)
            body = merge(self.pins(x, ay) + [self.closed(x, ay)])
            body.P = body.P + np.array((0.0, 0.0, z), body.P.dtype)
            ms += [body, self.cord((x + 4.6, ay))]
            if 0.1 < u < 0.48:
                ms.append(hand("grab", (x + 0.8, ay + 5.8, 3.4 + z), (-0.2, -0.95, -0.2), obj=900))
            if u > 0.55:
                say(-6, -4, 6, "Safe and solid!", "green", clamp01((u - 0.55) / 0.06))
            if u > 0.7:
                ov.append(("badge", P(-14, 12, 4), "check", clamp01((u - 0.7) / 0.05)))
        return ms, self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.extend((b.t0 + 0.4 + k / 1.05, "crack", 0.35) for k in range(int((d - 1.0) * 1.05)))
        elif key == "s1":
            sfx.append((b.t0 + d * 0.32, "snap", 0.7))
            sfx.append((b.t0 + d * 0.76, "tap", 0.6))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.45, "snap", 1.0))
        elif key == "s3":
            sfx.append((b.t0 + d * 0.38, "snap", 0.6))
            sfx.append((b.t0 + d * 0.44, "slide", d * 0.24))
        elif key == "s4":
            sfx.extend((b.t0 + d * (0.21 + 0.25 * k), "snap", 0.6) for k in range(3))
        elif key == "s5":
            sfx.extend((b.t0 + d * (0.3 + 0.2 * k), "drill", d * 0.07) for k in range(3))
            sfx.extend((b.t0 + d * (0.29 + 0.2 * k), "tap", 0.45) for k in range(3))
        elif key == "s6":
            sfx.append((b.t0 + d * 0.2, "tap", 0.6))
            sfx.extend((b.t0 + d * f, "drill", d * 0.08) for f in (0.26, 0.4, 0.82))
            sfx.append((b.t0 + d * 0.74, "snap", 0.8))
        else:
            sfx.append((b.t0 + d * 0.4, "snap", 0.9))
            sfx.append((b.t0 + d * 0.55, "ding", 1.0))


# ------------------------------------------------------------------ a flickering wall light
class Sconce(Switch):
    MIN = {"intro": 7.5, "s1": 5.5, "s2": 6.0, "s3": 7.5, "s4": 7.0, "s5": 9.0, "s6": 8.0, "result": 9.0}
    WIRES = Socket.WIRES
    PORTS = ((-6.0, 4.4, 14.2), (-6.0, 4.4, 6.6), (6.2, 4.4, 10.4))          # where the lever connectors sit

    def __init__(self, variant):
        super().__init__(variant)
        materials()

    def cam(self, key, u):
        wide = _cam((-2.0, 3.0, 18.0), 82.0, 104, 126)
        near = _cam((0.0, 4.0, 11.0), 78.0, 62, 80)
        if key == "intro":
            return wide.lerp(_cam((0.0, 5.0, 16.0), 82.0, 74, 98), pulse(u, 0.3, 0.85, 0.2))
        if key == "s1":
            return wide.lerp(_cam((-12.0, 3.0, 28.0), 80.0, 62, 80), seg(u, 0.0, 0.2))
        if key in ("s2", "s3"):
            return _cam((1.0, 5.0, 15.0), 80.0, 72, 94)
        if key in ("s4", "s5"):
            return near
        if key == "s6":
            return near.lerp(_cam((1.0, 5.0, 16.0), 80.0, 76, 98), seg(u, 0.4, 0.7))
        return _cam((-1.0, 4.0, 16.0), 81.0, 82, 108).lerp(wide, seg(u, 0.2, 0.55))

    def relight(self, light, key, u):
        if key == "result":
            on = seg(u, 0.2, 0.23)
            light.exposure = 0.36 + 0.66 * on
            light.suncol = (1.55 + 0.35 * on, 1.56 + 0.12 * on, 1.62 - 0.34 * on)
        else:
            light.exposure = 0.5 if key == "intro" else 0.68
            light.suncol = (1.55, 1.56, 1.62)

    def room(self):
        wall = "wall_sage" if self.v == 0 else "wall_clay"
        return merge([B(-50, 50, -3.0, 0.0, -16.0, 70.0, wall, bevel=0.0, obj=1),
                      B(-50, 50, 0.0, 26.0, -18.0, -16.0, "oak", bevel=0.2, obj=2),
                      B(-50, 50, 0.0, 0.8, -16.0, -12.5, "plate", bevel=0.2, obj=3),
                      B(-4.0, 4.0, 0.0, 0.12, 5.4, 15.2, "cabinet_in", bevel=0.05, obj=4),
                      B(14.0, 34.0, 0.5, 9.0, -16.0, -6.0, "cabinet", bevel=0.8, obj=5)])

    def base_plate(self, off, old):
        x, y, z = off
        name = "plate_old" if old else "plate"
        return merge([cyl((x, y, 10.4 + z), (x, y + 1.3, 10.4 + z), 6.8, name, obj=60, seg_=40),
                      cyl((x, y + 1.3, 10.4 + z), (x, y + 2.0, 10.4 + z), 4.6, name, obj=61, seg_=40),
                      cyl((x, y + 2.0, 10.4 + z), (x, y + 6.4, 11.4 + z), 0.95, "brass_tap", obj=62),
                      cyl((x, y + 6.4, 11.4 + z), (x, y + 7.4, 15.6 + z), 0.95, "brass_tap", obj=63),
                      _ball(P(x, y + 6.4, 11.4 + z), 1.0, "brass_tap", obj=64),
                      cyl((x, y + 7.4, 15.6 + z), (x, y + 7.4, 17.8 + z), 2.0, "dark", obj=65, seg_=24)])

    def screws_at(self, off, n):
        x, y, z = off
        ms = [cyl((x + dx, y + 1.3, 10.4 + z), (x + dx, y + 1.75, 10.4 + z), 0.6, "steel", obj=66) for dx in (-5.6, 5.6)[:n]]
        return merge(ms) if ms else None

    def shade(self, off, on):
        x, y, z = off
        c = P(x, y + 7.4, 17.4 + z)
        return lathe([(0, 2.2), (0.4, 4.0), (5.0, 6.0), (8.4, 6.6)], c, (0, 0, 1), [mat("frost_on" if on else "shade_glass")] * 3, seg=40, obj=67)

    def bulb(self, off, on):
        x, y, z = off
        ms = [cyl((x, y + 7.4, 17.8 + z), (x, y + 7.4, 19.0 + z), 1.1, "steel", obj=68),
              _ball(P(x, y + 7.4, 21.2 + z), 2.5, "bulb_on" if on else "bulb_off", obj=69, seg=24)]
        if on:
            for k in range(11):
                q = math.radians(-18 + 21.6 * k)
                p0 = (x + 8.4 * math.cos(q), y + 7.4, 21.0 + z + 8.4 * math.sin(q))
                p1 = (x + 12.0 * math.cos(q), y + 7.4, 21.0 + z + 12.0 * math.sin(q))
                ms.append(cyl(p0, p1, 0.36, "ray", obj=70, seg_=8))
        return merge(ms)

    def whole(self, off, old, on, screws=2):
        return merge([m for m in (self.base_plate(off, old), self.screws_at(off, screws), self.bulb(off, on), self.shade(off, on)) if m is not None])

    def connector(self, at, lever):
        """A lever connector: `lever` 1 = closed flat, 0 = standing open."""
        x, y, z = at
        side = -1.0 if x < 0 else 1.0
        ms = [B(x - 1.3, x + 1.3, y - 1.1, y + 0.9, z - 1.0, z + 1.0, "connector_clear", bevel=0.25, obj=71)]
        th = math.radians(78) * (1 - lever)
        a = (x - 1.1 * side, y + 0.2, z + 1.15)
        b = (a[0] + 2.4 * side * math.cos(th), a[1], a[2] + 2.4 * math.sin(th))
        ms.append(cyl(a, b, 0.55, "connector_orange", obj=72, seg_=10))
        return merge(ms)

    def old_block(self, y):
        ms = [B(-2.6, 2.6, y, y + 1.8, 7.6, 13.4, "plate_old", bevel=0.3, obj=73)]
        for z in (12.4, 10.5, 8.6):
            ms.append(cyl((-1.2, y + 1.8, z), (-1.2, y + 2.2, z), 0.55, "steel_dark", obj=74))
            ms.append(cyl((1.2, y + 1.8, z), (1.2, y + 2.2, z), 0.55, "steel_dark", obj=74))
        ms.append(cyl((0.4, y + 1.82, 11.4), (0.4, y + 1.95, 11.4), 1.7, "burnt", obj=75, seg_=18))
        return merge(ms)

    def tails(self):
        """Where the bare wires end when they hang free."""
        return [(-3.6, 4.6, 13.4), (-3.2, 4.6, 7.0), (3.8, 4.4, 9.8)]

    def seated(self):
        return [(p[0] + (1.2 if k < 2 else -1.2), p[1] - 0.3, p[2]) for k, p in enumerate(self.PORTS)]

    def draw(self, key, u, s, t):
        ov = []
        say = lambda x, y, z, text, style, a=1.0: ov.append(("pill", P(x, y, z), text, style, a))
        a = pulse(u, 0.04, 0.98, 0.08)
        off = {"intro": 0.0, "s1": seg(u, 0.45, 0.6), "result": 1.0 - seg(u, 0.08, 0.14)}.get(key, 1.0)
        on = key == "result" and u > 0.21
        ms = [self.room(), self.breaker(off)]
        mount = (0.0, 0.0, 0.0)
        top = (0, 3, 33)
        if key == "intro":
            flick = math.sin(t * 17.0) + math.sin(t * 7.3) > 0.35
            ms.append(self.whole(mount, True, flick))
            say(*top, "Flickering light", "red", a)
        elif key == "s1":
            ms.append(self.whole(mount, True, off < 0.5 and math.sin(t * 17.0) > 0))
            if 0.2 < u < 0.8:
                tip = move((-9.0, 14.0, 20.0), (-13.0, 4.1, 30.0 - 3.2 * off), seg(u, 0.22, 0.45))
                ms.append(hand("point", tip, (-0.35, -0.8, 0.45), back=(0, 0.3, 1), obj=900))
            say(-13, 3, 40, "Breaker OFF first", "accent" if u < 0.6 else "green", a)
        elif key == "s2":
            g = seg(u, 0.25, 0.55)
            b = seg(u, 0.6, 0.85)
            ms += [self.base_plate(mount, True), self.screws_at(mount, 2)]
            shade_off = (20.0 * g, 10.0 * g, 4.0 * g - 26.0 * seg(u, 0.55, 0.8))
            if u < 0.8:
                ms.append(self.shade(shade_off, False))
            if u < 0.6:
                ms.append(hand("grab", (6.6 + shade_off[0], 8.4 + shade_off[1], 22.0 + shade_off[2]), (-0.92, -0.25, -0.2), obj=900))
                ms.append(self.bulb(mount, False))
            else:
                pos = (16.0 * b, 8.0 * b, 6.0 * b)
                ms.append(self.bulb(pos, False))
                ms.append(hand("grab", (3.0 + pos[0], 8.0 + pos[1], 21.0 + pos[2]), (-0.92, -0.25, -0.2), obj=900))
            say(*top, "Shade and bulb off", "accent", a)
        elif key == "s3":
            out = seg(u, 0.55, 0.85)
            pos = (13.0 * out, 8.0 * out, -4.0 * out)
            if u > 0.6:
                ms.append(self.wires(self.tails(), (0.5, 0.5, 0.5)))
                ms.append(self.old_block(2.8))
            ms += [self.base_plate(pos, True), self.screws_at(pos, 2 - (1 if u > 0.26 else 0) - (1 if u > 0.46 else 0))]
            if 0.05 < u < 0.48:
                ms.append(screwdriver((-5.6 if u < 0.27 else 5.6, 1.9, 10.4), spin=s * 3, scale=0.85))
            if 0.52 < u < 0.9:
                ms.append(hand("grab", (pos[0] + 5.6, pos[1] + 2.6, 9.0 + pos[2]), (-0.85, -0.45, 0.2), obj=900))
            say(*top, "Unscrew the old base", "accent", a)
        elif key == "s4":
            free = seg(u, 0.5, 0.65)
            drop = seg(u, 0.68, 0.95)
            ms.append(self.wires(self.tails(), (0.5 + 0.5 * free,) * 3))
            if drop < 1.0:
                block = self.old_block(2.8)
                block.P = block.P + np.asarray(_w((-14.0 * drop, 4.0 * drop, -22.0 * drop * drop)), block.P.dtype)
                ms.append(block)
            if 0.08 < u < 0.5:
                k = min(2, int(clamp01((u - 0.1) / 0.38) * 3))
                ms.append(screwdriver((1.2, 5.3, (12.4, 10.5, 8.6)[k]), spin=-s * 3, scale=0.75))
            say(*top, "Burnt connector: replace it" if u > 0.55 else "Release the old connector", "red" if u > 0.55 else "accent", a)
        elif key == "s5":
            come = seg(u, 0.02, 0.14)
            seat = self.seated()
            ends = [move(self.tails()[k], seat[k], seg(u, 0.22 + 0.2 * k, 0.32 + 0.2 * k)) for k in range(3)]
            ms.append(self.wires(ends, (1, 1, 1)))
            for k, port in enumerate(self.PORTS):
                at = (port[0] + (-20.0 if k < 2 else 20.0) * (1 - come), port[1], port[2])
                ms.append(self.connector(at, seg(u, 0.34 + 0.2 * k, 0.39 + 0.2 * k)))
            k = min(2, max(0, int((u - 0.2) / 0.2)))
            if 0.2 + 0.2 * k < u < 0.33 + 0.2 * k:
                e = ends[k]
                ms.append(hand("grab", (e[0] + (1.4 if k < 2 else -1.4), e[1] + 1.2, e[2] - 0.8), (-0.7 if k < 2 else 0.7, -0.6, 0.3), obj=900))
            elif 0.33 + 0.2 * k <= u < 0.4 + 0.2 * k:
                port = self.PORTS[k]
                press = seg(u, 0.34 + 0.2 * k, 0.39 + 0.2 * k)
                ms.append(hand("point", (port[0] + (1.0 if k < 2 else -1.0), port[1] + 0.4, port[2] + 1.6 + 2.0 * (1 - press)),
                               (-0.3 if k < 2 else 0.3, -0.5, -0.8), back=(0, 0.6, 0.8), obj=900))
            for i, (port, name) in enumerate(zip(self.PORTS, ("L", "N", "Earth"))):
                kk = seg(u, 0.39 + 0.2 * i, 0.43 + 0.2 * i)
                if kk > 0:
                    say(port[0] + (-3.6 if i < 2 else 3.6), port[1], port[2] + (3.0 if i == 0 else -2.6), name, "accent" if i < 2 else "green", kk)
            say(0, 3, 21, "Push in, close the lever", "accent", a)
        elif key == "s6":
            come = seg(u, 0.04, 0.3)
            pos = (20.0 * (1 - come), 9.0 * (1 - come), -6.0 * (1 - come))
            if come < 1.0:
                ms.append(self.wires(self.seated(), (1, 1, 1)))
                ms += [self.connector(p, 1.0) for p in self.PORTS]
            ms += [self.base_plate(pos, False), self.screws_at(pos, (1 if u > 0.42 else 0) + (1 if u > 0.54 else 0))]
            if u < 0.32:
                ms.append(hand("grab", (pos[0] + 5.6, pos[1] + 2.6, 9.0 + pos[2]), (-0.85, -0.45, 0.2), obj=900))
            if 0.34 < u < 0.56:
                ms.append(screwdriver((-5.6 if u < 0.44 else 5.6, 1.9, 10.4), spin=s * 3, scale=0.85))
            b = seg(u, 0.6, 0.72)
            if u > 0.6:
                ms.append(self.bulb((14.0 * (1 - b), 6.0 * (1 - b), 4.0 * (1 - b)), False))
                if u < 0.74:
                    ms.append(hand("grab", (3.0 + 14.0 * (1 - b), 8.0 + 6.0 * (1 - b), 21.0 + 4.0 * (1 - b)), (-0.92, -0.25, -0.2), obj=900))
            g = seg(u, 0.76, 0.9)
            if u > 0.76:
                off_ = (18.0 * (1 - g), 8.0 * (1 - g), 3.0 * (1 - g))
                ms.append(self.shade(off_, False))
                if u < 0.93:
                    ms.append(hand("grab", (6.6 + off_[0], 8.4 + off_[1], 22.0 + off_[2]), (-0.92, -0.25, -0.2), obj=900))
            say(*top, "Fit the new light", "accent", a)
        else:
            ms.append(self.whole(mount, False, on))
            if u < 0.2:
                tip = move((-9.0, 14.0, 20.0), (-13.0, 4.1, 26.8 + 3.2 * (1 - off)), seg(u, 0.02, 0.08))
                ms.append(hand("point", tip, (-0.35, -0.8, 0.45), back=(0, 0.3, 1), obj=900))
                say(-13, 3, 40, "Power back on", "accent", pulse(u, 0.02, 0.2, 0.04))
            if u > 0.35:
                say(*top, "Bright and steady!", "green", clamp01((u - 0.35) / 0.05))
            if u > 0.55:
                ov.append(("badge", P(16, 4, 22), "check", clamp01((u - 0.55) / 0.05)))
        return [m for m in ms if m is not None], self.cam(key, u), ov

    def sounds(self, key, b, sfx):
        d = b.t1 - b.t0
        if key == "intro":
            sfx.extend((b.t0 + 0.3 + 0.62 * k, "crack", 0.22) for k in range(int((d - 0.8) / 0.62)))
        elif key == "s1":
            sfx.append((b.t0 + d * 0.52, "snap", 0.9))
        elif key == "s2":
            sfx.append((b.t0 + d * 0.3, "creak", d * 0.2))
            sfx.append((b.t0 + d * 0.66, "creak", d * 0.16))
        elif key == "s3":
            sfx.extend((b.t0 + d * f, "drill", d * 0.14) for f in (0.1, 0.3))
        elif key == "s4":
            sfx.append((b.t0 + d * 0.12, "drill", d * 0.3))
            sfx.append((b.t0 + d * 0.9, "tap", 0.6))
        elif key == "s5":
            sfx.extend((b.t0 + d * (0.37 + 0.2 * k), "snap", 0.8) for k in range(3))
        elif key == "s6":
            sfx.extend((b.t0 + d * f, "drill", d * 0.07) for f in (0.36, 0.47))
            sfx.append((b.t0 + d * 0.72, "creak", d * 0.08))
            sfx.append((b.t0 + d * 0.9, "tap", 0.6))
        else:
            sfx.append((b.t0 + d * 0.11, "snap", 0.9))
            sfx.append((b.t0 + d * 0.21, "snap", 1.0))
            sfx.append((b.t0 + d * 0.4, "ding", 1.0))


CASES = {"socket": Socket, "plug": Plug, "lamp": Sconce}
