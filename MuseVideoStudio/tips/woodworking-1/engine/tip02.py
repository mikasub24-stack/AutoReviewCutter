"""Trick 2: a tight joint at any angle by overlapping two strips."""
import math

import numpy as np

from scene import rod, Camera, Light, merge, mat, prism, ribbon, rot_z
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup, wood, BRASS
from script import TIPS

h = 4.0
T = 1.2
TH = math.radians(35.0)
TAN = math.tan(TH / 2)
P = np.array([0.0, 0.0])                       # block corner
Q = np.array([2 * h * TAN, -2 * h])            # where the lower edges cross
D = np.array([math.cos(TH), math.sin(TH)])     # along the slope
UP = np.array([-math.sin(TH), math.cos(TH)])   # across the sloped strip, toward the block
ORIGIN_B = P - UP * h
# the room corner: a tall painted wall standing on the floor behind the strips
FAR = (60 * math.cos(TH), 60 * math.sin(TH))
WALL = [(-90, 0), (0, 0), FAR, (FAR[0], 110), (-90, 110)]
WALL_H = 46.0
OFF_WALL = np.array([-9.0, -13.5])             # where strip one is taken before sawing: clear of the wall
KERF = 0.25
A_END, B_START = 14.0, -14.0


def b_world(s, v, off=(0.0, 0.0)):
    return ORIGIN_B + D * s + UP * v + np.array(off)


def build():
    setup()
    data = TIPS[1]
    S = Schedule(data, minimum={"intro": 8.5, "lay1": 6.0, "lay2": 6.0, "dots": 8.5, "join": 9.0, "x": 7.0,
                                "cut": 10.0, "fit": 17.0, "result": 11.0})
    sfx = []
    b_in, b_l1, b_l2, b_dot = S["intro"], S["lay1"], S["lay2"], S["dots"]
    b_join, b_x, b_cut, b_fit, b_res = S["join"], S["x"], S["cut"], S["fit"], S["result"]
    wood("t2", (214, 170, 116), (170, 118, 70), seed=2.0, inlay=([-2.1, 2.1], 0.3, 0.35, (0.055, 0.045, 0.04)))

    # strip A in wall coordinates, strip B in its own (s, v) coordinates
    a_full = Piece([(-90, -2 * h), (A_END, -2 * h), (A_END, 0), (-90, 0)], 0, T, "t2", 30, centre=(0, 0))
    a_keep = Piece([(-90, -2 * h), (Q[0], -2 * h), (0, 0), (-90, 0)], 0, T, "t2", 30, centre=(0, 0))
    a_waste = Piece([(Q[0] + KERF * 1.05, -2 * h), (A_END, -2 * h), (A_END, 0), (KERF * 1.05, 0)], 0, T, "t2", 31,
                    centre=(8, -4))
    qs = -2 * h * TAN
    b_full = Piece([(B_START, -h), (75, -h), (75, h), (B_START, h)], 0, T, "t2", 32, centre=(0, 0))
    b_keep = Piece([(qs, -h), (75, -h), (75, h), (0, h)], 0, T, "t2", 32, centre=(0, 0))
    b_waste = Piece([(B_START, -h), (qs - KERF * 1.05, -h), (-KERF * 1.05, h), (B_START, h)], 0, T, "t2", 33,
                    centre=(-8, 0))

    def a_state(dx=0.0, dy=0.0, z=0.0, rz=0.0):
        return (a_full.c[0] + dx, a_full.c[1] + dy, z, rz, 0)

    def b_state(off=(0.0, 0.0), z=0.0):
        o = ORIGIN_B + np.array(off)
        return (o[0], o[1], z, TH, 0)

    ASIDE = np.array([23.0, -16.0])
    ta = Track(a_full.c[0] - 120, a_full.c[1], 0)
    ta.to(b_l1.t0 + 0.4, b_l1.t0 + 2.8, x=a_full.c[0])
    start_b = ORIGIN_B + D * 75
    tb = Track(start_b[0] + 40, start_b[1] + 10, 14, TH)
    tb.to(b_l2.t0 + 0.2, b_l2.t0 + 1.7, x=ORIGIN_B[0] + D[0] * 3, y=ORIGIN_B[1] + D[1] * 3, z=5.0)
    tb.to(b_l2.t0 + 1.9, b_l2.t0 + 3.2, x=ORIGIN_B[0], y=ORIGIN_B[1], z=T)
    t_lift = b_join.t0 + 0.3
    tb.to(t_lift, t_lift + 1.6, x=ORIGIN_B[0] + ASIDE[0], y=ORIGIN_B[1] + ASIDE[1], z=0.0, lift=9.0)
    t_am0 = b_cut.t0 + 0.15                        # strip one comes away from the wall to be sawn
    t_ah0 = b_fit.t0 + 0.1                         # and goes home before strip two is brought over
    ta.to(t_am0, t_am0 + 1.2, x=OFF_WALL[0], y=OFF_WALL[1], lift=5.0)
    ta.to(t_ah0, t_ah0 + 1.1, x=0.0, y=0.0, lift=5.0)
    sfx += [(t_am0, "whoosh", 0.7), (t_am0 + 1.2, "tap", 0.7), (t_ah0, "whoosh", 0.7), (t_ah0 + 1.1, "tap", 0.8)]

    def a_off(t):
        v = ta.at(t)
        return np.array([v[0], v[1], v[2]]) if t >= t_am0 else np.zeros(3)

    t_fit = b_fit.t0 + 1.5
    tb.to(t_fit, t_fit + 1.6, x=ORIGIN_B[0] + D[0] * 1.2, y=ORIGIN_B[1] + D[1] * 1.2, lift=4.0)
    t_snap = t_fit + 2.1
    tb.to(t_snap, t_snap + 0.4, x=ORIGIN_B[0], y=ORIGIN_B[1], how="snap")
    FACE_DOWN = ORIGIN_B + np.array([3.0, -14.0])
    t_off = t_snap + 1.2
    t_glue = t_off + 1.1
    t_back = t_glue + 1.9
    t_home = t_back + 1.2
    tb.to(t_off, t_off + 1.0, x=FACE_DOWN[0], y=FACE_DOWN[1], rx=math.pi, lift=6.0)
    tb.to(t_back, t_back + 1.0, x=ORIGIN_B[0], y=ORIGIN_B[1], rx=2 * math.pi, lift=6.0)
    sfx += [(t_off, "whoosh", 0.7), (t_glue, "squeeze", 1.4), (t_back, "whoosh", 0.7), (t_home, "tap", 1.0)]
    sfx += [(b_l1.t0 + 2.7, "tap", 0.7), (b_l2.t0 + 3.15, "tap", 1.0), (t_lift, "whoosh", 0.9),
            (t_lift + 1.6, "tap", 0.7), (t_fit, "whoosh", 0.8), (t_snap + 0.35, "snap", 1.0), (b_res.t0 + 0.4, "ding", 1.0)]

    z_b = 2 * T + 0.015
    z_1 = T + 0.015
    pen = Pen(sfx)
    # tick the two crossing points on the top strip
    t_p, t_q = b_dot.at(0) + 1.4, b_dot.at(0) + 4.0
    t_join_on = t_lift + 0.05
    for t0, pt in ((t_p, P), (t_q, Q)):
        x, y = pt
        inward = -0.45 if y == 0 else 0.45
        pen.dot(t0, t0 + 1.0, (x, y + inward), z_b, r=0.4, until=t_join_on)
    # join the dots, first on the fixed strip then on the lifted one
    lu = (P - Q) / np.linalg.norm(P - Q)
    l0, l1 = Q - lu * 0.25, P + lu * 0.25
    tj = max(t_lift + 2.4, b_join.at(0) + 2.0)
    pen.draw(tj, tj + 1.1, [tuple(l0), tuple(l1)], z_1, attach="A")
    pen.draw(tj + 2.6, tj + 3.7, [tuple(l0 + ASIDE), tuple(l1 + ASIDE)], z_1)
    # X on both waste ends
    xa = np.array([8.2, -4.0])
    xb = b_world(-8.2, 0.0, ASIDE)
    pen.cross(b_x.t0 + 1.2, b_x.t0 + 2.6, xa, z_1, r=1.9, width=0.3, attach="Aw")     # each X leaves with its offcut
    pen.cross(b_x.t0 + 3.4, b_x.t0 + 4.8, xb, z_1, r=1.9, width=0.3, attach="Bw")

    t_cut_a, t_cut_b = b_cut.t0 + 2.0, b_cut.t0 + 5.8
    saw = Saw(sfx)
    n = np.array([lu[1], -lu[0]])  # toward the waste of strip A
    if n[0] < 0:
        n = -n
    saw.cut(t_cut_a, t_cut_a + 2.6, l0 + OFF_WALL - lu * 0.3 + n * KERF / 2, l1 + OFF_WALL + lu * 0.3 + n * KERF / 2, T, -0.1,
            until=t_cut_a + 2.6, width=KERF)
    saw.cut(t_cut_b, t_cut_b + 2.6, l0 + ASIDE - lu * 0.3 - n * KERF / 2, l1 + ASIDE + lu * 0.3 - n * KERF / 2, T, -0.1,
            until=t_cut_b + 2.6, width=KERF)
    split_a, split_b = t_cut_a + 2.6, t_cut_b + 2.6
    sfx += [(split_a, "crack", 0.3), (split_b, "crack", 0.3)]

    carry = Carry()
    carry.hold(b_l1.t0 + 0.6, b_l1.t0 + 2.8, Track_shift(ta, 9.0, -6.6), dz=T)
    carry.hold(t_am0, t_am0 + 1.2, Track_shift(ta, -3.0, -6.6), dz=T, yaw=1.75)
    carry.hold(t_ah0, t_ah0 + 1.1, Track_shift(ta, -3.0, -6.6), dz=T, yaw=1.75)
    carry.hold(b_l2.t0 + 0.2, b_l2.t0 + 3.2, Track_shift(tb, D[0] * 14, D[1] * 14), dz=T)
    carry.hold(t_lift, t_lift + 1.6, Track_shift(tb, D[0] * 14, D[1] * 14), dz=T)
    carry.hold(t_fit, t_snap + 0.4, Track_shift(tb, D[0] * 14, D[1] * 14), dz=T)
    pins = [(-6.0, -4.0), (-12.0, -4.0), tuple(b_world(5, 0)), tuple(b_world(11, 0))]
    carry.hold(t_off, t_off + 1.0, Track_shift(tb, D[0] * 14, D[1] * 14), dz=T)
    carry.hold(t_back, t_back + 1.0, Track_shift(tb, D[0] * 14, D[1] * 14), dz=T)
    nails = props.Nailing(sfx, pins, t_home + 0.7, T)

    wide = Camera(target=(4, -3, 0), dist=132, tilt=20, fov=24)
    cam = CamTrack(Camera(target=(6, 4, 0), dist=92, tilt=30, azim=16, fov=26))
    cam.to(b_in.t0 + 1.5, b_in.t1 - 1.0, wide)
    cam.to(b_dot.t0, b_dot.t0 + 1.4, Camera(target=(3, -4, 2), dist=60, tilt=20, azim=-6, fov=24))
    cam.to(t_lift - 0.2, t_lift + 1.4, Camera(target=(7, -9, 0), dist=104, tilt=18, fov=24))
    cam.to(tj - 0.8, tj + 0.2, Camera(target=(2, -5, 0), dist=60, tilt=22, azim=-8, fov=24))
    cam.to(tj + 1.5, tj + 2.6, Camera(target=(20, -20, 0), dist=62, tilt=24, azim=8, fov=24))
    cam.to(b_x.t0 + 0.1, b_x.t0 + 1.2, Camera(target=(8, -6, 0), dist=62, tilt=20, fov=24))
    cam.to(b_x.t0 + 2.6, b_x.t0 + 3.4, Camera(target=(14, -19, 0), dist=68, tilt=20, fov=24))
    cam.to(b_cut.t0, t_cut_a - 0.4, Camera(target=(0, -17, 0), dist=68, tilt=34, azim=-12, fov=26))
    cam.to(split_a + 0.5, t_cut_b - 0.2, Camera(target=(22, -19, 0), dist=68, tilt=34, azim=10, fov=26))
    cam.to(b_fit.t0, b_fit.t0 + 1.2, Camera(target=(5, -4, 0), dist=96, tilt=20, fov=24))
    cam.to(t_fit + 1.2, t_snap, Camera(target=(1, -4, 1), dist=62, tilt=28, azim=-10, fov=24))
    cam.to(t_snap + 1.0, t_snap + 1.6, Camera(target=(2, -3, 1), dist=82, tilt=30, azim=8, fov=24))
    cam.to(t_home + 0.1, t_home + 1.0, Camera(target=(-6.5, -5.0, 1.5), dist=56, tilt=40, azim=14, fov=25))
    cam.to(nails.placed[2] - 0.5, nails.placed[2] + 0.5, Camera(target=(9.5, -3.0, 1.5), dist=56, tilt=40, azim=-8, fov=25))
    cam.to(b_res.t0, b_res.t0 + 3.0, Camera(target=(1, -3.5, 1), dist=52, tilt=34, azim=-24, fov=26))
    cam.to(b_res.t0 + 3.4, b_res.at(1) + 1.0, Camera(target=(1, -3.5, 1), dist=60, tilt=30, azim=18, fov=26))
    cam.to(b_res.at(1) + 1.6, b_res.at(1) + 3.6, wide)

    block_mesh = prism(WALL, 0, WALL_H, mat=mat("wall_paint"), bevel=0.25, obj=5, bottom=False, flags=1)

    def a_waste_state(t):
        ao = a_off(t)
        u = seg(t, split_a + 0.4, split_a + 1.6)
        return u, (a_waste.c[0] + ao[0] + (0.3 if t >= split_a else 0.0) + 5 * u,
                   a_waste.c[1] + ao[1] - 40 * u * u, ao[2] + 5 * math.sin(math.pi * u), 0.9 * u, 0)

    o_bw = ORIGIN_B + ASIDE + rot_z(TH)[:2, :2] @ b_waste.c[:2]

    def b_waste_state(t):
        u = seg(t, split_b + 0.4, split_b + 1.6)
        return u, (o_bw[0] + 8 * u, o_bw[1] - 42 * u * u, 5 * math.sin(math.pi * u), TH - 1.0 * u, 0)

    def carried(attach, m, t):
        """Pencil marks travel with the piece they are drawn on."""
        if attach == "A":
            return m.xform(np.eye(3), a_off(t))
        if attach == "Aw":
            u, st = a_waste_state(t)
            return None if u >= 1 else m.xform(*a_waste.matrix(st))
        u, st = b_waste_state(t)
        if u >= 1:
            return None
        if t < split_b:                                   # still on the stock, wherever it lies
            return m
        R1, v1 = b_waste.matrix(st)
        R0, v0 = b_waste.matrix((o_bw[0], o_bw[1], 0, TH, 0))
        R = R1 @ R0.T
        return m.xform(R, v1 - R @ v0)

    def frame(t):
        objs = [ground("floor_grey"), block_mesh]
        ao = a_off(t)
        # strip A
        if t < split_a:
            av = ta.at(t)
            objs.append(a_full.at(a_state(dx=av[0], dy=av[1], z=av[2])))
        else:
            objs.append(a_keep.at((a_keep.c[0] + ao[0], a_keep.c[1] + ao[1], ao[2], 0, 0)))
            u, st_w = a_waste_state(t)
            if u < 1:
                objs.append(a_waste.at(st_w))
        # strip B
        st = tb.at(t)
        if t < split_b:
            objs.append(b_full.at(st))
        else:
            objs.append(b_keep.at(st))
            u, st_w = b_waste_state(t)
            if u < 1:
                objs.append(b_waste.at(st_w))
        # dots left on the strips by the tick marks
        for t0, pt in ((t_p, P), (t_q, Q)):
            if t_join_on <= t < t_fit:
                dy = -0.45 if pt[1] == 0 else 0.45
                if t < split_a:
                    objs.append(props.disc((pt[0] + ao[0], pt[1] + dy + ao[1], z_1 + ao[2]), 0.4, mat("red_ink"), obj=955))
                o = np.array(st[:2]) - ORIGIN_B
                if t < split_b:
                    objs.append(props.disc((pt[0] + o[0], pt[1] + dy + o[1], st[2] + z_1), 0.4, mat("red_ink"), obj=955))
        # glue on the back of strip two
        if t_glue <= t < t_back + 1.05:
            u = seg(t, t_glue, t_glue + 1.4, lambda v: clamp01(v))
            R, off = b_keep.matrix(st)
            x0 = -2 * h * TAN + 2.0
            pts = [np.array([x0 + 30.0 * k / 48, 1.5 * math.sin(k / 48 * math.pi * 9), -0.08]) for k in range(int(48 * u) + 1)]
            world = [R @ p + off for p in pts]
            objs += [rod(a, b, 0.22, mat("glue_wet"), seg=6, obj=960) for a, b in zip(world, world[1:])]
        if t_glue - 0.3 <= t < t_glue + 1.8:
            u = clamp01((t - t_glue) / 1.4)
            R, off = b_keep.matrix(st)
            p = R @ np.array([-2 * h * TAN + 2.0 + 30.0 * u, 1.5 * math.sin(u * math.pi * 9), -0.1]) + off
            lift = 9 * (1 - seg(t, t_glue - 0.3, t_glue)) + 12 * seg(t, t_glue + 1.45, t_glue + 1.8)
            objs.append(props.glue_bottle((p[0], p[1], p[2] + 0.25 + lift)))
        marks = pen.marks(t, xform=lambda a, m: carried(a, m, t))
        if t >= b_fit.t0 + 0.05:
            marks = []
        objs += marks
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        # straightedge for joining the dots
        for t0, off, until in ((tj - 0.7, np.zeros(2), tj + 1.5), (tj + 1.9, ASIDE, tj + 4.1)):
            if t0 <= t < until:
                slide = (1 - seg(t, t0, t0 + 0.4)) * 14 + seg(t, until - 0.25, until) * 14
                corner = Q - lu * 10.2 + off + np.array([-slide, 0])
                objs.append(props.set_square(corner[0] - 0.08, corner[1], T + 0.02, rz=math.atan2(lu[1], lu[0])))
        objs += nails.meshes(t)

        ov = chrome(S, t, 2, data["title"], data["tools"])
        arc = [(10 * math.cos(a), 10 * math.sin(a), 5.1) for a in np.linspace(0, TH, 24)]
        a = max(pulse(t, b_in.t0 + 1.6, b_l1.t0 + 0.2, 0.35), pulse(t, b_res.at(1) + 3.2, b_res.t1 - 0.4, 0.35))
        if a:
            ov.append(("seg", [(0, 0, 5.1), (14, 0, 5.1)], (255, 179, 36), 7, a, 14))
            ov.append(("seg", arc, (255, 179, 36), 8, a, None))
            ov.append(("pill", (15.5 * math.cos(TH / 2), 15.5 * math.sin(TH / 2), 5.1), "? °", "accent", a))
        for t0, pt, label, off in ((t_p, P, "inside point", (-9.0, 4.0)), (t_q, Q, "outside point", (9.0, -4.5))):
            a = pulse(t, t0 + 0.45, t_lift, 0.25)
            if a:
                ov.append(("ring", (pt[0], pt[1] + (-0.45 if pt[1] == 0 else 0.45), 2 * T), 34, a))
                ov.append(("pill", (pt[0] + off[0], pt[1] + off[1], 2 * T), label, "dark", a))
        a = pulse(t, tj + 1.1, b_x.t0 + 0.2, 0.3)
        if a:
            ov.append(("pill", (1150, 1010), "this line = half the angle", "dark", a))
        a = pulse(t, b_x.t0 + 2.6, b_cut.t0 + 0.6, 0.3)
        if a:
            ov.append(("pill", (xa[0] + 7, xa[1] + 2.5, T), "WASTE", "red", a))
            ov.append(("pill", (xb[0] - 7, xb[1] - 2.5, T), "WASTE", "red", a))
        ov += nails.rings(t)
        a = pulse(t, t_cut_a - 0.3, t_cut_a + 1.6, 0.3)
        if a:
            q = l1 + OFF_WALL + n * 5.0
            ov.append(("pill", (q[0] + 3, q[1] + 1.5, T), "saw on the waste side", "dark", a))
        a = pulse(t, b_res.t0 + 0.4, b_res.at(1) - 0.2, 0.3)
        if a:
            ov.append(("badge", (1500, 200), "check", a))
        a = pulse(t, b_res.at(1) + 0.3, b_res.at(1) + 3.0, 0.35)
        if a:
            u = (P - Q) / np.linalg.norm(P - Q)
            ov.append(("seg", [(*(Q - u * 5), T + 0.1), (*(P + u * 6), T + 0.1)], (220, 58, 48), 8, a, 16))
            ov.append(("pill", (-6.0, -10.5, T), "17.5°", "light", a))
            ov.append(("pill", (10.0, -7.0, T), "17.5°", "light", a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(sun=(-0.54, -0.42, 0.73), center=(3, -8, 0), radius=66,
                                     walls=((-90.0, 0.0, 0.0, 0.0), (0.0, 0.0, FAR[0], FAR[1]))))


class Track_shift:
    """A track seen from a point offset from the piece centre (where the hand holds)."""

    def __init__(self, track, dx, dy):
        self.track, self.dx, self.dy = track, dx, dy

    def at(self, t):
        v = self.track.at(t).copy()
        v[0] += self.dx
        v[1] += self.dy
        return v
