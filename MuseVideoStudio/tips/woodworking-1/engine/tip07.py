"""Trick 7: a perfect oval with two nails and a string."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, ribbon, rot_z, disc, rod
import props
from common import Schedule, CamTrack, Pen, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01, polyline_part
from film import Piece, Scene, chrome, ground, setup, wood
from script import TIPS

BX, BY = 30.0, 19.0          # half board
A, B = 28.0, 17.0            # half axes
CF = math.sqrt(A * A - B * B)
T = 2.0


def on_ellipse(th, grow=0.0):
    p = np.array([A * math.cos(th), B * math.sin(th)])
    if grow:
        n = np.array([math.cos(th) / A, math.sin(th) / B])
        p = p + n / np.linalg.norm(n) * grow
    return p


def build():
    setup()
    data = TIPS[6]
    S = Schedule(data, minimum={"intro": 6.0, "axes": 9.5, "foci": 13.0, "string": 7.0, "trace": 13.0, "x": 7.5,
                                "cut": 12.0, "result": 12.0})
    sfx = []
    b_in, b_ax, b_fo, b_st = S["intro"], S["axes"], S["foci"], S["string"]
    b_tr, b_x, b_cut, b_res = S["trace"], S["x"], S["cut"], S["result"]
    wood("oval", (228, 196, 148), (196, 152, 104), seed=11.0, spacing=1.0, fiber=0.42, pore=0.07)
    z = T + 0.016
    F1, F2 = np.array([-CF, 0.0]), np.array([CF, 0.0])

    board = Piece([(-BX, -BY), (BX, -BY), (BX, BY), (-BX, BY)], 0, T, "oval", 90, centre=(0, 0))
    N = 144
    ell = [tuple(on_ellipse(th)) for th in np.linspace(0, 2 * math.pi, N + 1)[:-1]]
    oval = Piece(ell, 0, T, "oval", 90, bevel=0.55, centre=(0, 0))
    # the four offcuts: one per quadrant
    offcuts = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        arc = [on_ellipse(th) for th in np.linspace(q * math.pi / 2, (q + 1) * math.pi / 2, 40)]
        if q % 2 == 0:
            pts = arc + [np.array([0, sy * BY]), np.array([sx * BX, sy * BY]), np.array([sx * BX, 0])]
        else:
            pts = arc + [np.array([sx * BX, 0]), np.array([sx * BX, sy * BY]), np.array([0, sy * BY])]
        offcuts.append(Piece([tuple(p) for p in pts], 0, T, "oval", 91 + q, bevel=0.06, centre=(0, 0)))

    pen = Pen(sfx)
    ta = b_ax.t0 + 1.6
    pen.draw(ta, ta + 1.4, [(-BX + 0.3, 0), (BX - 0.3, 0)], z, width=0.14)
    pen.draw(ta + 2.1, ta + 3.2, [(0, BY - 0.3), (0, -BY + 0.3)], z, width=0.14)
    # tape from the top of the short line down to each focus
    tf = b_fo.t0 + 1.2
    t_m1 = b_fo.at(0, 0.8)
    pen.dot(t_m1 - 0.2, t_m1 + 0.6, (CF, 0.0), z + 0.1, r=0.5)
    t_m2 = b_fo.at(1, 0.6)
    pen.dot(t_m2 - 0.2, t_m2 + 0.6, (-CF, 0.0), z + 0.1, r=0.5)
    t_n1 = b_fo.at(1, 0.05) + 0.4
    t_n2 = t_m2 + 1.3
    nail_a = props.Nailing(sfx, [(F2[0], F2[1])], t_n1 - 0.5, T, strikes=2, gap=0.45, proud=3.6, rest=1.7)
    nail_b = props.Nailing(sfx, [(F1[0], F1[1])], t_n2 - 0.5, T, strikes=2, gap=0.45, proud=3.6, rest=1.7)

    t_s = b_st.t0 + 0.8
    t_top0 = b_tr.t0 + 1.6
    t_top1 = b_tr.at(1) - 0.4
    t_flip = b_tr.at(1)
    t_bot0 = t_flip + 1.3
    t_bot1 = max(t_bot0 + 3.6, b_tr.t1 - 0.5)
    top = [tuple(on_ellipse(th)) for th in np.linspace(math.pi, 0, 90)]
    bot = [tuple(on_ellipse(th)) for th in np.linspace(math.pi, 2 * math.pi, 90)]
    pen.draw(t_top0, t_top1, top, z, width=0.2)
    pen.draw(t_bot0, t_bot1, bot, z, width=0.2)
    sfx.append((t_flip, "whoosh", 0.7))
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        t0 = b_x.t0 + 1.0 + i * 1.25
        pen.cross(t0, t0 + 0.85, (sx * 26.0, sy * 14.5), z, r=1.8, width=0.32)

    t_j0, t_j1 = b_cut.t0 + 0.8, b_cut.t0 + 6.2
    split = t_j1
    t_off = split + 0.2
    t_sa0, t_sa1 = split + 1.8, b_cut.t1 - 0.4
    sfx += [(t_j0, "jigsaw", t_j1 - t_j0), (split, "crack", 0.6), (t_off, "whoosh", 1.0),
            (t_sa0, "sand", t_sa1 - t_sa0), (b_res.t0 + 0.3, "ding", 1.0)]

    wide = Camera(target=(0, 0, 0), dist=124, tilt=22, fov=24)
    cam = CamTrack(Camera(target=(-10, -4, 0), dist=70, tilt=42, azim=-26, fov=28))
    cam.to(b_in.t0 + 1.0, b_in.t1 - 0.5, wide)
    cam.to(b_ax.t0, b_ax.t0 + 1.4, Camera(target=(0, -1, 2), dist=112, tilt=10, fov=24))
    cam.to(b_fo.t0, b_fo.t0 + 1.4, Camera(target=(6, 4, 2), dist=92, tilt=14, fov=24))
    cam.to(t_n1 - 0.8, t_n1, Camera(target=(12, 0, 3), dist=72, tilt=34, azim=12, fov=26))
    cam.to(b_fo.at(1, 0.4), b_fo.at(1, 0.6), Camera(target=(-8, 2, 2), dist=88, tilt=24, fov=24))
    cam.to(t_n2 - 0.8, t_n2 - 0.1, Camera(target=(-12, 0, 3), dist=68, tilt=34, azim=-10, fov=26))
    cam.to(b_st.t0, b_st.t0 + 1.4, Camera(target=(0, 2, 2), dist=108, tilt=20, fov=24))
    cam.to(t_top0 - 0.8, t_top0, Camera(target=(0, 3, 2), dist=116, tilt=26, azim=-10, fov=24))
    cam.to(t_top0 + 0.5, t_top1, Camera(target=(0, 3, 2), dist=110, tilt=24, azim=12, fov=24))
    cam.to(t_flip, t_bot0, Camera(target=(0, -3, 2), dist=116, tilt=28, azim=-8, fov=24))
    cam.to(t_bot0 + 0.5, t_bot1, Camera(target=(0, -3, 2), dist=112, tilt=26, azim=10, fov=24))
    cam.to(b_x.t0, b_x.t0 + 1.0, Camera(target=(0, 0, 2), dist=120, tilt=12, fov=24))
    cam.to(b_cut.t0, t_j0 + 0.5, Camera(target=(2, 1, 4), dist=122, tilt=28, azim=10, fov=26))
    cam.to(t_j0 + 2.0, t_j1 - 1.0, Camera(target=(-2, -1, 4), dist=120, tilt=30, azim=-12, fov=26))
    cam.to(t_off - 0.3, t_off + 0.8, wide)
    cam.to(t_sa0, t_sa0 + 1.0, Camera(target=(12, 8, 2), dist=64, tilt=30, azim=8, fov=26))
    cam.to(b_res.t0 - 0.2, b_res.t0 + 1.8, Camera(target=(0, -1, 2), dist=108, tilt=40, azim=-30, fov=26))
    cam.to(b_res.t0 + 2.0, b_res.at(1), Camera(target=(0, -1, 2), dist=110, tilt=36, azim=26, fov=26))
    cam.to(b_res.at(1) + 0.4, b_res.at(1) + 1.8, Camera(target=(0, 0, 0), dist=112, tilt=8, fov=24))

    def string_mesh(pts, lift=0.0):
        parts = []
        for a, b in zip(pts, pts[1:]):
            parts.append(rod(a, b, 0.11, mat("string"), seg=8, caps=False, obj=965))
        return merge(parts)

    def pencil_at(t):
        p, i = pen.path.state(t)
        return p

    def frame(t):
        objs = [ground("bench")]
        if t < split:
            objs.append(board.at((0, 0, 0, 0, 0)))
        else:
            objs.append(oval.at((0, 0, 0, 0, 0)))
            for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
                u = seg(t, t_off + 0.1 * q, t_off + 1.4 + 0.1 * q)
                if u < 1:
                    objs.append(offcuts[q].at((sx * 34 * u * u, sy * 24 * u * u, 6 * math.sin(math.pi * u), 0.5 * sx * sy * u, 0)))
        marks = pen.marks(t)
        if t >= split:
            fade = seg(t, t_sa0, t_sa1)
            marks = marks if fade < 0.45 else []
        objs += marks
        # kerf made by the jigsaw
        if t_j0 < t < split:
            u = (t - t_j0) / (t_j1 - t_j0)
            pts = np.array([[*on_ellipse(th, 0.3), 0] for th in np.linspace(-0.2, -0.2 + 2 * math.pi, 240)])
            part = polyline_part(pts, u)
            k = ribbon([(p[0], p[1]) for p in part], 0.28, mat("hole"), z=z, obj=951)
            if k is not None:
                objs.append(k)
        if t_j0 - 0.6 <= t < t_j1 + 0.5:
            u = clamp01((t - t_j0) / (t_j1 - t_j0))
            th = -0.2 + 2 * math.pi * u
            pos = on_ellipse(th, 0.3)
            d = on_ellipse(th + 0.05, 0.3) - on_ellipse(th - 0.05, 0.3)
            enter = 1 - seg(t, t_j0 - 0.6, t_j0)
            leave = seg(t, t_j1, t_j1 + 0.5)
            pos = pos + np.array([16.0, -16.0]) * (enter + leave)
            bob = 0.12 * math.sin(t * 55) if t_j0 < t < t_j1 else 0
            objs.append(props.jigsaw(pos, math.atan2(d[1], d[0]), z + 6 * (enter + leave), hand_yaw=2.1, bob=bob))
            dst = props.dust(41, (pos[0] * 0.95, pos[1] * 0.95), 1.0, T, n=40, age=1.0)
            if dst is not None and t_j0 < t < t_j1:
                objs.append(dst)
        if t_sa0 - 0.5 <= t < t_sa1 + 0.5:
            u = clamp01((t - t_sa0) / (t_sa1 - t_sa0))
            th = 0.25 + u * 1.6
            p = on_ellipse(th, -1.6)
            d = on_ellipse(th + 0.05) - on_ellipse(th - 0.05)
            d /= np.linalg.norm(d)
            p = p + d * 2.6 * math.sin((t - t_sa0) * 14)
            enter = 1 - seg(t, t_sa0 - 0.5, t_sa0)
            leave = seg(t, t_sa1, t_sa1 + 0.5)
            p = p + np.array([16.0, -14.0]) * (enter + leave)
            objs.append(props.sander((p[0], p[1], T + 0.02 + 5 * (enter + leave)), rz=math.atan2(d[1], d[0])))
        # nails at the foci
        if t < b_cut.t0 + 0.3:
            objs += nail_a.meshes(t) + nail_b.meshes(t)
        # the string: slack at first, then held tight by the pen
        if t_s <= t < b_x.t0 + 0.3:
            zs = T + 1.1
            ends = (np.array([*F1, zs]), np.array([*F2, zs]))
            pen_pos = pencil_at(t)
            if t_top0 - 0.1 <= t <= t_top1 or t_bot0 - 0.1 <= t <= t_bot1:
                p = np.array([pen_pos[0], pen_pos[1], zs])
                objs.append(string_mesh([ends[0], p, ends[1]]))
            else:
                reach = seg(t, t_s, t_s + 1.6)
                # loop of length 2A lying slack: a smooth sag that flips sides
                side = 1.0
                if t > t_top1:
                    side = 1.0 - 2.0 * seg(t, t_flip, t_flip + 1.0)
                sag = 9.0
                us = np.linspace(0, 1, 40)
                pts = [np.array([lerp(F1[0], F2[0], u), side * sag * math.sin(math.pi * u) + 0.8 * math.sin(3 * math.pi * u),
                                 T + 0.14 + 0.96 * (abs(2 * u - 1) ** 6)]) for u in us]
                k = max(2, int(len(pts) * reach))
                objs.append(string_mesh(pts[:k]))
        objs.append(pen.hand(t))
        # the measuring tape
        if tf <= t < t_n1 - 0.4:
            first = t < b_fo.at(1, 0.25)
            F = F2 if first else F1
            start = tf if first else b_fo.at(1, 0.25)
            reach = seg(t, start, start + 1.0)
            objs.append(props.tape((0.0, B), (F[0], F[1]), z=T + 0.05, reach=reach, case=True))

        ov = chrome(S, t, 7, data["title"], data["tools"])
        ov += nail_a.rings(t) + nail_b.rings(t)
        a = pulse(t, b_ax.at(1) + 0.2, b_fo.t0 + 0.2, 0.3)
        if a:
            ov.append(("dim", (-A, -BY - 0.5, T), (A, -BY - 0.5, T), "56 cm", a, 40))
            ov.append(("dim", (BX + 0.5, -B, T), (BX + 0.5, B, T), "34 cm", a, 40))
        a = pulse(t, tf + 1.0, t_m1 + 2.2, 0.3)
        if a:
            ov.append(("pill", (-15.0, 12.0, T), "28 cm = half of 56", "dark", a))
            ov.append(("ring", (0, B, T), 30, a))
        a = pulse(t, t_n2 + 0.8, b_st.t0 + 0.6, 0.3)
        if a:
            for F in (F1, F2):
                ov.append(("ring", (F[0], F[1], T + 2), 40, a))
        a = pulse(t, t_s + 1.6, t_top0, 0.3)
        if a:
            ov.append(("pill", (0, 12.5, T), "string = 56 cm", "accent", a))
        a = pulse(t, b_x.t0 + 3.6, b_cut.t0 + 0.4, 0.3)
        if a:
            ov.append(("pill", (1100, 1010), "X = waste", "red", a))
        a = pulse(t, b_res.t0 + 0.3, b_res.at(1) - 0.2, 0.3)
        if a:
            ov.append(("badge", (25.0, 19.0, T), "check", a))
        a = pulse(t, b_res.at(1) + 1.8, b_res.t1 - 0.2, 0.4)
        if a:
            u = seg(t, b_res.at(1) + 1.8, b_res.t1 - 0.4, lambda v: clamp01(v))
            P = on_ellipse(math.pi * (0.86 - 0.72 * u))
            d1, d2 = np.linalg.norm(P - F1), np.linalg.norm(P - F2)
            ov.append(("seg", [(*F1, T), (*P, T), (*F2, T)], (196, 40, 40), 8, a, None))
            ov.append(("num", (*F1, T), "A", a))
            ov.append(("num", (*F2, T), "B", a))
            ov.append(("pill", (960, 940), "%.0f  +  %.0f  =  56 cm, everywhere on the line" % (d1, 56 - round(d1)),
                       "dark", a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, 0, 0), radius=60))
