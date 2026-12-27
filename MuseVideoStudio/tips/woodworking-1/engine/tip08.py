"""Trick 8: a flush cross joint (half-lap)."""
import math

import numpy as np

from scene import Camera, Light, Mesh, merge, mat, prism, box, ribbon, rot_x, rot_y, rot_z, disc
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Scene, chrome, ground, setup, wood
from script import TIPS

HW = 3.5                      # half width of both boards
TH = 3.2                      # thickness
HALF = TH / 2
LEN = 23.0                    # half length
KERF = 0.24
KERFS = [-3.38, -2.25, -1.12, 0.0, 1.12, 2.25, 3.38]


def vquad(p0, p1, width, matid, ny=-1.0, obj=958):
    """A drawn line on a vertical face that looks toward -y (or +y)."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    d /= np.linalg.norm(d)
    n = np.array([0, ny, 0.0])
    side = np.cross(n, d) * width / 2
    a, b, c, e = p0 - side, p1 - side, p1 + side, p0 + side
    P = [[a, b, c], [a, c, e]] if ny < 0 else [[a, c, b], [a, e, c]]
    N = np.tile(n, (2, 3, 1))
    return Mesh(P, N=N, mat=matid, obj=obj, flags=1 | 4)


def parts_of(matname, cut, removed, obj):
    """Board in its own frame (u along, v across, w up) with the notch in the top."""
    m = mat(matname)
    if not cut and not removed:
        return [box(-LEN, -HW, LEN, HW, 0, TH, mat=m, bevel=0.12, obj=obj)], []
    out = [box(-LEN, -HW, -HW, HW, 0, TH, mat=m, bevel=0.12, obj=obj),
           box(HW, -HW, LEN, HW, 0, TH, mat=m, bevel=0.12, obj=obj + 1),
           box(-HW, -HW, HW, HW, 0, HALF, mat=m, bevel=0.0, obj=obj + 2)]
    solids = []
    x = -HW
    for k in sorted(cut):
        c = KERFS[k]
        lo, hi = c - KERF / 2, c + KERF / 2
        if lo - x > 0.02:
            solids.append((x, lo))
        x = max(x, hi)
    if HW - x > 0.02:
        solids.append((x, HW))
    for i, (a, b) in enumerate(solids):
        if i not in removed:
            out.append(box(a, -HW, b, HW, HALF, TH, mat=m, bevel=0.0, obj=obj + 3 + i))
    return out, solids


def build():
    setup()
    data = TIPS[7]
    S = Schedule(data, minimum={"intro": 6.5, "trace": 9.0, "depth": 7.5, "x": 6.0, "saw": 11.0, "chisel": 9.0,
                                "second": 10.0, "join": 8.0, "result": 7.0})
    sfx = []
    b_in, b_tr, b_dp, b_x = S["intro"], S["trace"], S["depth"], S["x"]
    b_saw, b_ch, b_2, b_jn, b_res = S["saw"], S["chisel"], S["second"], S["join"], S["result"]
    wood("lapA", (208, 162, 106), (160, 110, 66), seed=12.0)
    wood("lapB", (150, 98, 62), (96, 58, 36), seed=13.0, pore=0.16)

    z = TH + 0.016
    pen = Pen(sfx)
    t_b_down = b_tr.t0 + 0.6
    t_l1, t_l2 = b_tr.t0 + 2.6, b_tr.t0 + 4.6
    pen.draw(t_l1, t_l1 + 1.1, [(-HW - 0.07, -HW), (-HW - 0.07, HW)], z, width=0.16)
    pen.draw(t_l2, t_l2 + 1.1, [(HW + 0.07, -HW), (HW + 0.07, HW)], z, width=0.16)
    t_b_up = b_tr.t0 + 6.2
    t_dp = b_dp.t0 + 1.4
    t_dp_line = t_dp + 1.4
    pen.point(t_dp_line, t_dp_line + 0.9, [(-HW, -HW - 0.06), (HW, -HW - 0.06)], HALF)     # the hand draws it
    pen.cross(b_x.t0 + 1.4, b_x.t0 + 2.8, (0.0, 0.0), z, r=2.3, width=0.34, until=b_saw.t0 + 2.0)

    # saw: outer lines first, then the slots between
    order = [0, 6, 1, 2, 3, 4, 5]
    saw = Saw(sfx)
    t_s = b_saw.t0 + 0.8
    span = (b_saw.t1 - 0.5 - t_s) / 7
    cut_done = {}
    for i, k in enumerate(order):
        t0 = t_s + i * span
        saw.cut(t0, t0 + span * 0.82, (KERFS[k], -HW - 0.4), (KERFS[k], HW + 0.4), TH, HALF, until=t0 + span * 0.82,
                width=KERF)
        cut_done[k] = t0 + span * 0.82

    # chisel out the six slivers
    t_c = b_ch.t0 + 1.2
    step = 0.85
    chip_t = [t_c + i * step for i in range(6)]
    sfx += [(t, "chisel", 1.0) for t in chip_t]

    # second board (worked upside down, in front), same steps at speed
    T2Y = -14.0
    t2 = b_2.t0
    cut2 = {k: t2 + 2.6 + i * 0.36 for i, k in enumerate(order)}
    chip2 = [t2 + 5.6 + i * 0.38 for i in range(6)]
    sfx += [(t2 + 2.6, "saw", 2.6, 3.4)] + [(t, "chisel", 0.8) for t in chip2]
    t_g0 = b_jn.t0 + 0.4                  # glue first, then turn board 2 over and lower it in
    t_flip = t_g0 + 1.9
    t_low = t_flip + 2.2
    t_h1, t_h2 = t_low + 1.6, t_low + 2.4
    sfx += [(t_flip, "whoosh", 1.0), (t_g0, "squeeze", 1.2), (t_h1, "tap", 1.0),
            (t_h2, "tap", 1.0), (b_res.t0 + 0.3, "ding", 1.0), (t_b_down + 1.2, "tap", 1.0)]

    # B during tracing: across A, then carried aside
    bt = Track(0, 34.0, 10.0, math.pi / 2)
    bt.to(t_b_down, t_b_down + 1.2, y=0.0, z=TH, lift=4.0)
    bt.to(t_b_up, t_b_up + 1.2, x=-34.0, y=8.0, z=0.0, lift=9.0)
    carry = Carry(yaw=2.2)

    class Grip:
        def __init__(self, track, dx, dy):
            self.t, self.d = track, (dx, dy)

        def at(self, t):
            v = self.t.at(t).copy()
            v[0] += self.d[0]
            v[1] += self.d[1]
            return v

    carry.hold(t_b_down, t_b_down + 1.2, Grip(bt, 0, -12), dz=TH)
    carry.hold(t_b_up, t_b_up + 1.2, Grip(bt, 0, -12), dz=TH)
    bj = Track(0, T2Y, 0, 0, 0)
    bj.to(t_flip, t_flip + 1.5, x=0.0, y=0.0, z=9.0, rz=math.pi / 2, rx=math.pi, lift=5.0)
    bj.to(t_low, t_low + 1.3, z=0.35)
    bj.to(t_h2 - 0.15, t_h2, z=0.0, how="snap")
    carry.hold(t_flip, t_low + 1.3, Grip(bj, 0, -11), dz=TH)

    wide = Camera(target=(0, -1, 0), dist=124, tilt=28, azim=-8, fov=24)
    cam = CamTrack(Camera(target=(0, 0, 2), dist=60, tilt=50, azim=-36, fov=30))
    cam.to(b_in.t0 + 0.6, b_in.t1 - 0.4, Camera(target=(0, 0, 0), dist=124, tilt=20, fov=24))
    cam.to(t_b_down + 1.2, t_l1, Camera(target=(0, 0, 3), dist=64, tilt=26, azim=-10, fov=24))
    cam.to(t_l2 - 0.2, t_l2 + 1.0, Camera(target=(1, 0, 3), dist=62, tilt=26, azim=10, fov=24))
    cam.to(t_b_up - 0.1, t_b_up + 1.0, wide)
    cam.to(b_dp.t0, b_dp.t0 + 1.4, Camera(target=(0, -3, 1.6), dist=52, tilt=58, azim=-8, fov=26))
    cam.to(b_x.t0, b_x.t0 + 1.2, Camera(target=(0, 0, 2), dist=64, tilt=28, fov=24))
    cam.to(b_saw.t0, b_saw.t0 + 1.2, Camera(target=(1, 0, 2), dist=72, tilt=38, azim=-18, fov=26))
    cam.to(t_s + 2.5, b_saw.t1 - 0.6, Camera(target=(1, 0, 2), dist=60, tilt=42, azim=-6, fov=26))
    cam.to(b_ch.t0, b_ch.t0 + 1.0, Camera(target=(0, -1, 2), dist=58, tilt=46, azim=20, fov=26))
    cam.to(chip_t[-1] + 0.6, chip_t[-1] + 1.8, Camera(target=(0, -1, 1), dist=56, tilt=44, azim=-8, fov=26))
    cam.to(b_2.t0 - 0.1, b_2.t0 + 1.2, Camera(target=(0, -8, 2), dist=94, tilt=34, fov=26))
    cam.to(t2 + 2.0, t2 + 5.4, Camera(target=(0, -13, 2), dist=68, tilt=42, azim=30, fov=26))
    cam.to(b_jn.t0 - 0.4, t_g0, Camera(target=(0, -3, 3), dist=70, tilt=36, azim=-18, fov=26))
    cam.to(t_flip, t_flip + 1.2, Camera(target=(0, -2, 3), dist=96, tilt=38, azim=-24, fov=26))
    cam.to(t_low, t_low + 1.3, Camera(target=(0, 0, 2), dist=62, tilt=40, azim=-30, fov=26))
    cam.to(b_res.t0, b_res.t0 + 2.2, Camera(target=(0, 0, 2), dist=66, tilt=46, azim=34, fov=28))
    cam.to(b_res.t0 + 2.4, b_res.t1 - 1.0, Camera(target=(0, 0, 0), dist=118, tilt=10, fov=24))

    def place(meshes, x, y, z, rz=0.0, rx=0.0):
        R = rot_z(rz) @ rot_x(rx)
        c = np.array([0, 0, HALF])
        t = np.array([x, y, z + HALF]) - R @ c
        return [m.xform(R, t) for m in meshes]

    def flying(chips, x0, y0, t0, t, sign):
        u = seg(t, t0, t0 + 0.7, lambda v: clamp01(v))
        if u >= 1:
            return []
        a, b = chips
        cx = (a + b) / 2
        m = box(a, -HW, b, HW, HALF, TH, mat=mat("lapA" if sign > 0 else "lapB"), bevel=0.0, obj=975)
        R = rot_y(sign * 2.4 * u) @ rot_x(1.3 * u)
        c = np.array([cx, 0, HALF])
        pos = np.array([x0 + cx + sign * (6 + abs(cx) * 2) * u, y0 - 11 * u, HALF + 9 * u - 10 * u * u])
        return [m.xform(R, pos - R @ c)]

    def frame(t):
        objs = [ground("bench")]
        # ---- board A
        cut = [k for k, td in cut_done.items() if t >= td]
        removed = {i for i in range(6) if len(cut) == 7 and t >= chip_t[i] + 0.06}
        parts, solids = parts_of("lapA", cut, removed, 100)
        objs += parts
        if len(cut) == 7:
            for i in range(6):
                if t >= chip_t[i] + 0.06:
                    objs += flying(solids[i], 0, 0, chip_t[i] + 0.06, t, 1)
        # depth mark on the front face
        if t >= t_dp_line:
            u = seg(t, t_dp_line, t_dp_line + 0.9)
            objs.append(vquad((-HW, -HW - 0.02, HALF), (-HW + 2 * HW * u + 0.01, -HW - 0.02, HALF), 0.14, mat("graphite")))
            for sx in (-HW, HW):
                if u > (0 if sx < 0 else 0.95):
                    objs.append(vquad((sx, -HW - 0.02, HALF), (sx, -HW - 0.02, TH), 0.14, mat("graphite")))
        marks = pen.marks(t)
        if t >= b_saw.t0 + 2.0:
            marks = []
        objs += marks
        # ---- board B
        if t < b_2.t0:
            st = bt.at(t)
            objs.append(box(-LEN, -HW, LEN, HW, 0, TH, mat=mat("lapB"), bevel=0.12, obj=83).moved(
                dx=st[0], dy=st[1], dz=st[2], rz=st[3]))
        elif t < t_flip:
            enter = (1 - seg(t, b_2.t0, b_2.t0 + 1.0, ease_out)) * -70
            c2 = [k for k, td in cut2.items() if t >= td]
            rem2 = {i for i in range(6) if len(c2) == 7 and t >= chip2[i] + 0.04}
            parts2, solids2 = parts_of("lapB", c2, rem2, 120)
            objs += place(parts2, enter, T2Y, 0)
            if len(c2) == 7:
                for i in range(6):
                    if t >= chip2[i] + 0.04:
                        objs += flying(solids2[i], 0, T2Y, chip2[i] + 0.04, t, -1)
            # its two lines and the X
            if t >= t2 + 1.1:
                for sx in (-HW, HW):
                    u = seg(t, t2 + 1.1, t2 + 1.5)
                    if not (7 == len(c2)):
                        objs.append(ribbon([(enter + sx, T2Y - HW), (enter + sx, T2Y - HW + 2 * HW * u)], 0.18,
                                           mat("graphite"), z=z, obj=950))
            if t2 + 1.7 <= t < cut2[3]:
                for s in (-1, 1):
                    objs.append(ribbon([(enter - 2.2, T2Y - 2.2 * s), (enter + 2.2, T2Y + 2.2 * s)], 0.34,
                                       mat("red_ink"), z=z + 0.002, obj=950))
            if t2 + 2.4 <= t < t2 + 5.2:
                k = max(0, min(6, int((t - t2 - 2.6) / 0.36)))
                x = enter + KERFS[order[k]]
                u = (t - t2 - 2.6) % 0.36 / 0.36
                objs.append(props.saw((x, T2Y + 3.2 * math.sin(t * 19)), (0.45, -0.9) if False else (0.0, -1.0),
                                      TH - 1.6 * min(1, u * 1.4)))
        else:
            c2 = list(range(7))
            parts2, _ = parts_of("lapB", c2, set(range(6)), 120)
            st = bj.at(t)
            R = rot_z(st[3]) @ rot_x(st[4])
            c = np.array([0, 0, HALF])
            pos = np.array([st[0], st[1], st[2] + HALF])
            objs += [m.xform(R, pos - R @ c) for m in parts2]
        # glue in the notch
        if t_g0 <= t < t_low + 1.2:
            u = seg(t, t_g0, t_g0 + 1.2, lambda v: clamp01(v))
            pts = [(-2.6 + 5.2 * (k / 30), 2.4 * math.sin(k / 30 * math.pi * 5)) for k in range(int(30 * u) + 1)]
            if len(pts) > 1:
                objs.append(ribbon(pts, 0.5, mat("glue_wet"), z=HALF + 0.03, obj=960))
        objs += saw.kerfs(t) if False else []
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        # chisel and mallet
        for ti, (a, b) in enumerate(zip(chip_t, [None] * 6)):
            if a - 0.45 <= t < a + 0.3:
                cx = (KERFS[ti] + KERFS[ti + 1]) / 2
                push = seg(t, a - 0.02, a + 0.14)
                tip = (cx, -HW + 0.2 + 1.6 * push, HALF + 0.05)
                objs.append(props.chisel(tip, (0.0, -0.94, 0.34), width=1.1, hand=True, arm=(0.75, -0.6, 0.12)))
                break
        if t2 + 5.4 <= t < chip2[-1] + 0.3:
            i = max(0, min(5, int((t - chip2[0]) / 0.38)))
            cx = (KERFS[i] + KERFS[i + 1]) / 2
            objs.append(props.chisel((cx, T2Y - HW + 0.8, HALF + 0.05), (0.0, -0.94, 0.34), width=1.1, arm=(0.75, -0.6, 0.12)))
        for tt in (t_h1, t_h2):
            if tt - 0.45 <= t < tt + 0.2:
                ang = 0.75 * (1 - seg(t, tt - 0.25, tt, lambda v: v * v)) if t < tt else 0.3 * seg(t, tt, tt + 0.2)
                objs.append(props.mallet((0, 0.0, TH + 0.45 * (1 - seg(t, tt, tt + 0.05))), ang, yaw=3.6))
                break
        if t_g0 - 0.3 <= t < t_g0 + 1.7:
            u = clamp01((t - t_g0) / 1.2)
            lift = 9 * (1 - seg(t, t_g0 - 0.3, t_g0)) + 12 * seg(t, t_g0 + 1.3, t_g0 + 1.7)
            objs.append(props.glue_bottle((-2.6 + 5.2 * u, 2.4 * math.sin(u * math.pi * 5), HALF + 0.1 + lift)))

        ov = chrome(S, t, 8, data["title"], data["tools"])
        a = pulse(t, t_l2 + 1.2, t_b_up + 0.4, 0.3)
        if a:
            ov.append(("pill", (1300, 1010), "trace both sides of the second board", "dark", a))
        a = pulse(t, t_dp + 0.3, b_x.t0 + 0.3, 0.3)
        if a:
            ov.append(("dim", (HW + 2.2, -HW, 0), (HW + 2.2, -HW, HALF), "cut 1.6 cm", a, 0))
            ov.append(("dim", (-HW - 2.2, -HW, 0), (-HW - 2.2, -HW, TH), "3.2 cm thick", a, 0))
        a = pulse(t, b_x.t0 + 2.8, b_saw.t0 + 0.4, 0.3)
        if a:
            ov.append(("pill", (0, HW + 2.8, TH), "WASTE", "red", a))
        a = pulse(t, b_2.t0 + 1.2, b_jn.t0, 0.3)
        if a:
            ov.append(("pill", (-15.0, T2Y, TH + 1), "underside of board 2", "accent", a))
        a = pulse(t, b_res.t0 + 0.3, b_res.t1 - 0.2, 0.3)
        if a:
            ov.append(("badge", (-14.0, 12.0, 0), "check", a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, -3, 0), radius=56))
