"""Trick 4: find the centre of a round top with any square corner."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, ribbon, rot_z, disc
import props
from common import Schedule, CamTrack, Pen, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup, wood
from script import TIPS

R = 11.0
T = 2.4


def on_rim(deg, r=R):
    a = math.radians(deg)
    return np.array([r * math.cos(a), r * math.sin(a)])


def build():
    setup()
    data = TIPS[3]
    S = Schedule(data, minimum={"intro": 9.5, "corner": 8.0, "marks": 6.5, "join": 7.0, "again": 10.0, "cross": 4.5,
                                "spin": 12.0})
    sfx = []
    b_in, b_co, b_ma, b_jo = S["intro"], S["corner"], S["marks"], S["join"]
    b_ag, b_cr, b_sp = S["again"], S["cross"], S["spin"]
    wood("disc", (206, 150, 96), (150, 96, 54), seed=8.0, spacing=0.7, warp=1.8)
    circle = [tuple(on_rim(d)) for d in np.linspace(0, 360, 181)[:-1]]
    top = Piece(circle, 0, T, "disc", 50, bevel=0.45, centre=(0, 0))

    # two inscribed right angles: corner A on the rim, legs through B and -B
    sets = []
    for a_deg, b_deg in ((250.0, 20.0), (190.0, 100.0)):
        A, B = on_rim(a_deg), on_rim(b_deg)
        C = -B
        u, v = B - A, C - A
        if u[0] * v[1] - u[1] * v[0] < 0:
            B, C = C, B
            u, v = v, u
        sets.append((A, B, C, math.atan2(u[1], u[0])))

    z = T + 0.016
    pen = Pen(sfx)

    def ticks(t0, A, B, C):
        for k, P in enumerate((B, C)):
            d = (P - A) / np.linalg.norm(P - A)
            pen.dot(t0 + 1.5 * k, t0 + 1.5 * k + 0.9, P - d * 0.35, z, r=0.45, ink="graphite")

    A1, B1, C1, r1 = sets[0]
    A2, B2, C2, r2 = sets[1]
    t_sq1 = b_co.t0 + 1.0
    ticks(b_ma.t0 + 1.4, A1, B1, C1)
    tj1 = b_jo.t0 + 2.2
    pen.draw(tj1, tj1 + 1.5, [tuple(B1), tuple(C1)], z)
    t_sq2 = b_ag.t0 + 0.8
    ticks(b_ag.t0 + 3.0, A2, B2, C2)
    tj2 = b_ag.t0 + 7.0
    pen.draw(tj2, tj2 + 1.5, [tuple(B2), tuple(C2)], z)
    pen.dot(b_cr.t0 + 0.5, b_cr.t0 + 1.6, (0.0, 0.0), z, r=0.62)

    t_drill = b_sp.t0 + 1.4
    t_screw = t_drill + 2.8
    t_spin = max(b_sp.at(1) - 0.2, t_screw + 2.0)
    sfx += [(t_drill, "drill", 1.3), (t_screw, "drill", 1.2), (t_spin, "whoosh", 1.0), (b_cr.t0 + 1.7, "ding", 1.0), (t_spin + 1.6, "ding", 1.0),
            (t_sq1 + 0.5, "tap", 0.5), (t_sq2 + 0.5, "tap", 0.5)]

    def spin_angle(t):
        u = clamp01((t - t_spin) / (b_sp.t1 - t_spin - 0.4))
        return 2 * math.pi * 3 * ease(u)

    carry = Carry(yaw=2.1)

    wide = Camera(target=(0, -0.5, 0), dist=96, tilt=24, fov=24)
    cam = CamTrack(Camera(target=(0, 0, 0), dist=56, tilt=44, azim=-28, fov=28))
    cam.to(b_in.t0 + 1.0, b_in.t1 - 1.0, wide)
    cam.to(t_sq1 - 0.4, t_sq1 + 1.0, Camera(target=(1, -2, 1), dist=82, tilt=14, fov=24))
    cam.to(b_ma.t0, b_ma.t0 + 1.4, Camera(target=(2, -1, 1), dist=72, tilt=20, azim=6, fov=24))
    cam.to(b_jo.t0, b_jo.t0 + 1.4, Camera(target=(0, -1, 1), dist=74, tilt=20, azim=-8, fov=24))
    cam.to(b_ag.t0, b_ag.t0 + 1.2, Camera(target=(-1, 0, 1), dist=82, tilt=16, fov=24))
    cam.to(tj2 - 0.6, tj2 + 0.6, Camera(target=(0, 0, 1), dist=70, tilt=20, azim=10, fov=24))
    cam.to(b_cr.t0 - 0.2, b_cr.t0 + 1.4, Camera(target=(0, 0, T), dist=40, tilt=24, fov=24))
    cam.to(b_sp.t0, b_sp.t0 + 1.2, Camera(target=(1, -1, 5), dist=78, tilt=46, azim=-18, fov=26))
    cam.to(t_spin - 0.8, t_spin + 0.6, Camera(target=(0, 0, 1), dist=84, tilt=12, fov=24))

    def frame(t):
        objs = [ground("mat_green")]
        # cutting-mat grid
        for k in range(-8, 9):
            objs.append(ribbon([(k * 8.0, -60), (k * 8.0, 60)], 0.07, mat("line_faint"), z=0.01, obj=941))
            objs.append(ribbon([(-70, k * 8.0), (70, k * 8.0)], 0.07, mat("line_faint"), z=0.01, obj=941))
        ang = spin_angle(t)
        Rz = rot_z(ang)
        objs.append(top.at((0, 0, 0, ang, 0)))
        for m in pen.marks(t):
            objs.append(m.xform(Rz))
        for t0, A, rz, until in ((t_sq1, A1, r1, tj1 - 0.3), (t_sq2, A2, r2, tj2 - 0.3)):
            if t0 <= t < until:
                out = (1 - seg(t, t0, t0 + 0.8)) * 16 + seg(t, until - 0.35, until) * 16
                d = A / np.linalg.norm(A)
                pos = A + d * out
                objs.append(props.set_square(pos[0], pos[1], T + 0.02, rz=rz))
        for t0, B, C, until in ((tj1 - 0.3, B1, C1, tj1 + 1.9), (tj2 - 0.3, B2, C2, tj2 + 1.9)):
            if t0 <= t < until:
                d = (C - B) / np.linalg.norm(C - B)
                out = (1 - seg(t, t0, t0 + 0.3)) * 16 + seg(t, until - 0.25, until) * 16
                n = np.array([-d[1], d[0]])
                corner = B - d * 3.0 - n * (0.1 + out)
                objs.append(props.set_square(corner[0], corner[1], T + 0.03, rz=math.atan2(d[1], d[0]) - math.pi / 2,
                                             obj=801))
        objs.append(pen.hand(t))
        if t_drill - 0.6 <= t < t_drill + 2.0:
            down = seg(t, t_drill - 0.6, t_drill + 0.2)
            up = seg(t, t_drill + 1.3, t_drill + 2.0)
            zt = T + 8.0 * (1 - down) + 12.0 * up - 1.4 * seg(t, t_drill + 0.2, t_drill + 1.1) * (1 - up)
            objs.append(props.drill((0, 0, zt), spin=t * 60))
            dst = props.dust(9, (0, 0), 0.9, T, n=50, age=(t - t_drill) / 1.0)
            if dst is not None:
                objs.append(dst)
        if t >= t_drill + 1.2:
            objs.append(disc((0, 0, T + 0.02), 0.34, mat("hole"), obj=961))
        if t >= t_screw - 0.7:
            down = seg(t, t_screw - 0.7, t_screw)
            drive = seg(t, t_screw, t_screw + 1.2)
            # stays a little proud so the top can turn on it
            objs.append(props.screw((0, 0, T + 9.0 * (1 - down)), depth=2.6 * drive, turn=ang + drive * 18))
        if t_screw - 0.7 <= t < t_screw + 2.0:
            down = seg(t, t_screw - 0.7, t_screw)
            drive = seg(t, t_screw, t_screw + 1.2)
            up = seg(t, t_screw + 1.3, t_screw + 2.0)
            objs.append(props.drill((0, 0, T + 9.0 * (1 - down) + 3.6 - 2.6 * drive + 14 * up), spin=t * 45))

        ov = chrome(S, t, 4, data["title"], data["tools"])
        a = pulse(t, b_in.at(1) + 0.3, b_co.t0 + 0.4, 0.35)
        if a:
            ov.append(("pill", (0, 0, T), "?", "accent", a))
        a = pulse(t, t_sq1 + 1.2, b_ma.t0 + 0.4, 0.3)
        if a:
            ov.append(("ring", (A1[0], A1[1], T), 34, a))
            ov.append(("pill", (A1[0] + 1, A1[1] - 3.6, T), "90° corner on the rim", "dark", a))
        a = pulse(t, b_ma.t0 + 3.6, b_jo.t0 + 0.8, 0.3)
        if a:
            for P in (B1, C1):
                ov.append(("ring", (P[0], P[1], T), 30, a))
        a = pulse(t, tj1 + 1.6, b_ag.t0 + 0.2, 0.3)
        if a:
            ov.append(("pill", (1330, 1010), "this line goes straight through the center", "dark", a))
        a = pulse(t, b_cr.t0 + 1.7, b_sp.t0 + 0.6, 0.3)
        if a:
            ov.append(("pill", (0, 3.4, T), "center", "green", a))
            ov.append(("ring", (0, 0, T), 52, a))
        a = pulse(t, t_spin + 0.2, b_sp.t1 - 0.1, 0.4)
        if a:
            pts = [(*on_rim(d, R + 0.55), T) for d in np.linspace(0, 360, 90)]
            ov.append(("seg", pts, (255, 179, 36), 5, a, 14))
        a = pulse(t, t_spin + 1.6, b_sp.t1 - 0.2, 0.3)
        if a:
            ov.append(("badge", (-18.0, 8.0, 0), "check", a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, 0, 0), radius=48))
