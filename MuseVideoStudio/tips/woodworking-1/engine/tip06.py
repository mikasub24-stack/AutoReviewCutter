"""Trick 6: square a frame corner with 3-4-5."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, ribbon, rot_z, disc, rod, VERT
import props
from common import Schedule, CamTrack, Pen, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup, wood
from script import TIPS

BW = 6.0                     # board width
T = 2.2
C = np.array([-20.0, -15.0])  # the inside corner
LA, LB = 50.0, 40.0
A0 = math.radians(97.0)


def build():
    setup()
    data = TIPS[5]
    S = Schedule(data, minimum={"intro": 9.5, "glue": 7.5, "m30": 7.5, "m40": 7.0, "diag": 12.0, "adjust": 8.0, "clamp": 8.0,
                                "result": 11.0})
    sfx = []
    b_in, b_30, b_40, b_dg = S["intro"], S["m30"], S["m40"], S["diag"]
    b_ad, b_cl, b_res = S["adjust"], S["clamp"], S["result"]
    b_gl = S["glue"]
    wood("frame", (196, 140, 88), (142, 92, 52), seed=9.0)
    along = Piece([(-BW, -BW), (LA, -BW), (LA, 0), (0, 0), (-BW, 0)], 0, T, "frame", 80, centre=(0, 0))
    side = Piece([(0, 0), (LB, 0), (LB, BW), (0, BW)], 0, T, "frame", 81, centre=(0, 0))

    # board B swings about the inside corner
    ang = Track(0, 0, 0, A0)
    ta0 = b_ad.t0 + 1.4
    for k, a in enumerate((94.6, 92.2, 91.0, 90.0)):
        ang.to(ta0 + k * 1.1, ta0 + k * 1.1 + 0.45, rz=math.radians(a), how="snap")
    sfx += [(ta0 + k * 1.1 + 0.05, "tap", 1.0) for k in range(4)]

    def angle(t):
        return float(ang.at(t)[3])

    def bdir(t):
        a = angle(t)
        return np.array([math.cos(a), math.sin(a)])

    def m30(t):
        return C + bdir(t) * 30.0

    m40 = C + np.array([40.0, 0.0])
    z = T + 0.016

    t_out, t_bead, t_back = b_gl.t0 + 0.5, b_gl.t0 + 1.9, b_gl.t0 + 4.2

    def slide(t):
        return 9.0 * (seg(t, t_out, t_out + 0.8) - seg(t, t_back, t_back + 0.8))

    def side_mesh(t):
        a = angle(t)
        o = C + bdir(t) * slide(t)
        return side.at((o[0], o[1], 0, a, 0))

    def bead(t):
        """Glue on the end grain of the side board."""
        u = seg(t, t_bead, t_bead + 1.4, lambda v: clamp01(v))
        if u <= 0 or t >= t_back + 0.75:
            return [], None
        d = bdir(t)
        across = np.array([-d[1], d[0]])
        o = C + d * (slide(t) - 0.12)
        pts = []
        for k in range(int(44 * u) + 1):
            f = min(k / 44, 1.0)
            q = o + across * (BW - 0.6 - (BW - 1.2) * f)
            pts.append(np.array([q[0], q[1], T * 0.5 + 0.55 * math.sin(f * math.pi * 6)]))
        tubes = [rod(pts[i], pts[i + 1], 0.2, mat("glue_wet"), seg=8, obj=960) for i in range(len(pts) - 1)]
        return tubes, pts[-1]

    pen = Pen(sfx)
    pts30 = []
    t1 = b_30.t0 + 3.3
    t2 = b_40.t0 + 3.3
    u = bdir(0)
    n = np.array([u[1], -u[0]])
    pen.dot(t1, t1 + 0.9, tuple(C + u * 30 - n * 1.1), z, r=0.5, ink="graphite", attach="side")
    pen.dot(t2, t2 + 0.9, tuple(C + (40, -1.1)), z, r=0.5, ink="graphite")

    def carry_marks(attach, mesh, t):
        R = rot_z(angle(t) - A0)
        return mesh.xform(R, np.array([C[0], C[1], 0]) - R @ np.array([C[0], C[1], 0]))

    t_tape = b_dg.t0 + 0.8
    t_clamp = b_cl.t0 + 0.9
    sfx += [(t_clamp, "clamp", 0.8), (t_clamp + 1.4, "clamp", 0.8), (b_res.t0 + 0.3, "ding", 1.0),
            (t_tape, "zip", 0.9), (ta0 + 3.9, "ding", 1.0)]

    carry = Carry(yaw=2.5, away=(24.0, 12.0, 14.0))

    class Push:
        def at(self, t):
            p = C + bdir(t) * 22.0
            d = bdir(t)
            out = np.array([d[1], -d[0]])     # outer side of board B is opposite the frame
            q = p - out * (BW + 0.6)
            return np.array([q[0], q[1], 0, 0, 0])

    carry.hold(ta0 - 0.4, ta0 + 4.0, Push(), dz=1.6, pose="flat", yaw=0.35)

    class Hold:
        def at(self, t):
            d = bdir(t)
            across = np.array([-d[1], d[0]])
            q = C + d * (slide(t) + 24.0) + across * (BW * 0.5)
            return np.array([q[0], q[1], 0, 0, 0])

    carry.hold(t_out, t_out + 0.8, Hold(), dz=T, yaw=0.5)
    carry.hold(t_back, t_back + 0.8, Hold(), dz=T, yaw=0.5)
    sfx += [(t_out, "slide", 0.8), (t_bead, "squeeze", 1.4), (t_back, "slide", 0.8), (t_back + 0.8, "tap", 1.0)]

    wide = Camera(target=(2, 0, 0), dist=132, tilt=18, fov=24)
    cam = CamTrack(Camera(target=(-14, -6, 0), dist=70, tilt=40, azim=-30, fov=28))
    cam.to(b_in.t0 + 1.0, b_in.t1 - 0.8, wide)
    cam.to(b_gl.t0, b_gl.t0 + 1.4, Camera(target=(C[0] - 2, C[1] + 6, 1), dist=60, tilt=44, azim=16, fov=26))
    cam.to(b_30.t0, b_30.t0 + 1.4, Camera(target=(-19, 2, 1), dist=92, tilt=16, fov=24))
    cam.to(t1 - 0.8, t1 + 0.2, Camera(target=(-22, 13, 1), dist=62, tilt=20, azim=-8, fov=24))
    cam.to(b_40.t0, b_40.t0 + 1.4, Camera(target=(0, -10, 1), dist=104, tilt=16, fov=24))
    cam.to(t2 - 0.8, t2 + 0.2, Camera(target=(18, -14, 1), dist=64, tilt=22, azim=8, fov=24))
    cam.to(b_dg.t0, b_dg.t0 + 1.4, Camera(target=(0, 0, 0), dist=120, tilt=14, fov=24))
    cam.to(b_dg.at(1) - 0.3, b_dg.at(1) + 1.0, Camera(target=(0, -1, 0), dist=104, tilt=18, azim=-6, fov=24))
    cam.to(b_ad.t0, b_ad.t0 + 1.0, Camera(target=(-4, -1, 0), dist=116, tilt=14, fov=24))
    cam.to(b_cl.t0, b_cl.t0 + 1.0, Camera(target=(-17, -12, 1), dist=62, tilt=36, azim=-20, fov=26))
    cam.to(t_clamp + 3.0, t_clamp + 4.4, Camera(target=(-2, -2, 0), dist=112, tilt=20, fov=24))
    cam.to(b_res.t0, b_res.t0 + 1.4, Camera(target=(2, 0, 0), dist=136, tilt=6, fov=24))

    corner_block = prism([(C[0] - BW, C[1] - BW), (C[0], C[1] - BW), (C[0], C[1]), (C[0] - BW, C[1])], 0, T - 0.02,
                         mat=mat("frame"), bevel=0.05, obj=82)

    def frame(t):
        objs = [ground("bench")]
        objs.append(along.at((C[0], C[1], 0, 0, 0)))
        objs.append(side_mesh(t))
        tubes, tip = bead(t)
        objs += tubes
        if t_bead - 0.5 <= t < t_bead + 1.9:
            end = tip
            if end is None:
                d = bdir(t)
                q = C + d * (slide(t) - 0.12) + np.array([-d[1], d[0]]) * (BW - 0.6)
                end = np.array([q[0], q[1], T * 0.5])
            away = 12 * (1 - seg(t, t_bead - 0.5, t_bead)) + 14 * seg(t, t_bead + 1.45, t_bead + 1.9)
            tilt = (0.35, -0.5, 0.79)
            objs.append(props.glue_bottle(tuple(end + np.array(tilt) * (0.15 + away)), tilt_dir=tilt))
        objs += pen.marks(t, xform=lambda a, m: carry_marks(a, m, t))
        # the tape that measures each mark from the corner
        d30 = bdir(t)
        for start, length, origin, direction in ((b_30.t0 + 1.1, 30.0, C + np.array([-d30[1], d30[0]]) * 3.3, d30),
                                                 (b_40.t0 + 1.1, 40.0, C + np.array([0.0, -3.3]), np.array([1.0, 0.0]))):
            t_done = start + 4.0
            if start <= t < t_done + 0.4:
                back = 1 - seg(t, t_done, t_done + 0.4)
                end = origin + direction * length
                tm = props.tape(tuple(origin), tuple(end), z=T + 0.03, reach=seg(t, start, start + 1.1) * back, obj=830)
                if tm is not None:
                    objs.append(tm)
        p3, p4 = m30(t), m40
        if t >= t_tape and t < b_cl.t0 + 0.2:
            reach = seg(t, t_tape, t_tape + 1.3)
            out = seg(t, b_cl.t0 - 0.1, b_cl.t0 + 0.2) * 40
            d = p4 - p3
            objs.append(props.tape((p3[0] + out, p3[1] + out), (p4[0] + out, p4[1] + out), z=T + 0.04, reach=reach,
                                   case=True))
        if t >= t_clamp - 0.5:
            u1 = seg(t, t_clamp - 0.5, t_clamp)
            u2 = seg(t, t_clamp + 0.9, t_clamp + 1.4)
            corner = C + np.array([-BW, -BW])
            off = (1 - u1) * 14
            objs.append(props.clamp((C[0] + 6.0, C[1] - BW - 0.4 - off), (C[0] + 6.0, C[1] + 0.4 - off), 0.8))
            if t >= t_clamp + 0.4:
                off2 = (1 - u2) * 14
                objs.append(props.clamp((C[0] - BW - 0.4 - off2, C[1] + 7.0), (C[0] + 0.4 - off2, C[1] + 7.0), 0.8,
                                        obj=791))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))

        ov = chrome(S, t, 6, data["title"], data["tools"])
        a = pulse(t, b_in.at(1) + 0.3, b_gl.t0 + 0.3, 0.35)
        if a:
            ov.append(("pill", (C[0] + 9, C[1] + 8, T), "square?", "accent", a))
        u = bdir(t)
        nn = np.array([u[1], -u[0]])
        a = pulse(t, b_30.t0 + 1.0, b_dg.t0 + 0.6, 0.3)
        if a:
            q0, q1 = C, C + u * 30
            ov.append(("dim", (q0[0], q0[1], T), (q1[0], q1[1], T), "30 cm", a, 58))
        a = pulse(t, b_40.t0 + 1.0, b_dg.t0 + 0.6, 0.3)
        if a:
            ov.append(("dim", (C[0], C[1], T), (m40[0], m40[1], T), "40 cm", a, -58))
        reading = float(np.linalg.norm(m40 - p3))
        a = pulse(t, t_tape + 1.3, b_cl.t0, 0.3)
        if a:
            mid = (p3 + p4) / 2
            good = abs(reading - 50.0) < 0.05
            ov.append(("pill", (mid[0] + 9, mid[1] + 7, T), "%.1f cm" % reading, "green" if good else "red", a))
        a = pulse(t, b_dg.at(1) + 0.6, b_ad.t0 + 0.2, 0.3)
        if a:
            ov.append(("pill", (1300, 1010), "more than 50 = too open      less than 50 = too tight", "dark", a))
        a = pulse(t, ta0 + 3.9, b_cl.t0, 0.25)
        if a:
            ov.append(("badge", (C[0] + 12, C[1] + 12, T), "check", a))
        a = pulse(t, b_cl.t0 + 4.6, b_res.t0 + 0.1, 0.3)
        if a:
            d = m40 - (C + np.array([0, 30.0]))
            mid = (C + np.array([0, 30.0]) + m40) / 2
            ov.append(("seg", [(C[0], C[1] + 30, z), (m40[0], m40[1], z)], (38, 168, 86), 8, a, 18))
            ov.append(("pill", (mid[0] + 5, mid[1] + 4, T), "still 50.0 cm", "green", a))
        a = pulse(t, b_res.t0 + 0.5, b_res.t1 - 0.2, 0.4)
        if a:
            pA, pB = C + np.array([40.0, 0]), C + np.array([0, 30.0])
            tri = [(C[0], C[1], z), (pA[0], pA[1], z), (pB[0], pB[1], z), (C[0], C[1], z)]
            ov.append(("seg", tri, (255, 179, 36), 9, a, None))
            ov.append(("seg", [(C[0] + 3.4, C[1], z), (C[0] + 3.4, C[1] + 3.4, z), (C[0], C[1] + 3.4, z)],
                       (255, 179, 36), 7, a, None))
            aa = a * seg(t, b_res.at(0) + 0.1, b_res.at(0) + 0.5)
            ov.append(("num", (C[0] + 4.5, C[1] + 16, T), "3", aa))
            ov.append(("num", (C[0] + 21, C[1] + 4.5, T), "4", a * seg(t, b_res.at(0) + 0.5, b_res.at(0) + 0.9)))
            ov.append(("num", (C[0] + 23, C[1] + 17.5, T), "5", a * seg(t, b_res.at(0) + 0.9, b_res.at(0) + 1.3)))
            aa = a * seg(t, b_res.at(0, 0.55), b_res.at(0, 0.55) + 0.5)
            if aa:
                ov.append(("pill", (1380, 540) if VERT else (960, 930), "30 - 40 - 50      or      60 - 80 - 100", "accent", aa))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(2, 0, 0), radius=62))
