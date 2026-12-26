"""Trick 9: hold a crack with a butterfly (bow-tie) key."""
import math

import numpy as np

from scene import Camera, Light, Mesh, merge, mat, prism, ribbon, rot_z, disc, VERT
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup, wood
from script import TIPS

SL = 4.0                      # slab thickness
FLOOR = 2.0                   # recess depth leaves this much
KX, KY = 10.0, 1.0
KL, KE, KW = 4.0, 2.1, 1.0    # half length, half end width, half waist
STOCK_Y = -20.0


MALLET_YAW = 3.7 + (math.pi if VERT else 0)      # in the Short the striking arm leaves by the top corner


def bowtie(cx, cy, rz=0.0, grow=0.0):
    pts = [(-KL - grow, -KE - grow), (0.0, -KW - grow), (KL + grow, -KE - grow), (KL + grow, KE + grow),
           (0.0, KW + grow), (-KL - grow, KE + grow)]
    c, s = math.cos(rz), math.sin(rz)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def top_edge(x):
    return 12.0 + 1.0 * math.sin(x / 7.0 + 1.0) + 0.45 * math.sin(x / 2.9)


def bot_edge(x):
    return -12.0 + 0.9 * math.sin(x / 6.0) - 0.4 * math.sin(x / 2.3 + 2.0)


CRACK = [(30.0, 0.2), (26.5, 0.9), (23.0, 0.35), (20.0, 1.25), (16.0, 0.8), (13.0, 1.35), (10.0, 0.85), (7.0, 1.5),
         (4.0, 1.1), (1.0, 1.55), (-1.5, 1.4)]


def crack_mesh(z, skip_key=False):
    out = []
    pts = []
    for (x0, y0), (x1, y1) in zip(CRACK, CRACK[1:]):
        for k in range(12):
            u = k / 12
            pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + 0.09 * math.sin((x0 + u * 40) * 7)))
    pts.append(CRACK[-1])
    for a, b in zip(pts, pts[1:]):
        x = (a[0] + b[0]) / 2
        if skip_key:
            y = (a[1] + b[1]) / 2
            half = KE - (KE - KW) * max(0.0, 1 - abs(y - KY) / KL)
            if abs(x - KX) < half + 0.05 and abs(y - KY) < KL:
                continue
        w = 0.05 + 0.55 * max(0.0, (x + 1.5) / 31.5) ** 1.3
        m = ribbon([a, b], w, mat("hole"), z=z, obj=952)
        if m is not None:
            out.append(m)
    return out


def build():
    setup()
    data = TIPS[8]
    S = Schedule(data, minimum={"intro": 7.0, "key": 12.0, "place": 6.0, "trace": 9.0, "chisel": 9.0, "glue": 9.0,
                                "sand": 6.0, "result": 11.0})
    sfx = []
    b_in, b_key, b_pl, b_tr = S["intro"], S["key"], S["place"], S["trace"]
    b_ch, b_gl, b_sd, b_res = S["chisel"], S["glue"], S["sand"], S["result"]
    wood("slab", (208, 160, 102), (150, 100, 58), seed=14.0, spacing=0.9, warp=2.6, pore=0.18)
    wood("keyw", (108, 68, 46), (62, 38, 26), seed=15.0, pore=0.18, rough=0.34)

    xs = np.linspace(-30, 30, 90)
    outline = [(float(x), bot_edge(x)) for x in xs] + [(float(x), top_edge(x)) for x in xs[::-1]]
    base = prism(outline, 0.0, FLOOR, mat=mat("slab"), bevel=0.15, obj=130)
    left_x = xs[xs < KX - 0.6]
    right_x = xs[xs > KX + 0.6]
    bt = bowtie(KX, KY, math.pi / 2)
    # outline indices after turning: (+KE,-KL) (+KW,0) (+KE,+KL) (-KE,+KL) (-KW,0) (-KE,-KL)
    lpoly = [(float(x), bot_edge(x)) for x in left_x] + [(KX, bot_edge(KX)), (KX, KY - KL), (KX - KE, KY - KL),
                                                         (KX - KW, KY), (KX - KE, KY + KL), (KX, KY + KL),
                                                         (KX, top_edge(KX))] + [(float(x), top_edge(x)) for x in left_x[::-1]]
    rpoly = [(KX, bot_edge(KX))] + [(float(x), bot_edge(x)) for x in right_x] + [
        (float(x), top_edge(x)) for x in right_x[::-1]] + [(KX, top_edge(KX)), (KX, KY + KL), (KX + KE, KY + KL),
                                                          (KX + KW, KY), (KX + KE, KY - KL), (KX, KY - KL)]
    upper = [prism(lpoly, FLOOR, SL, mat=mat("slab"), bevel=0.0, obj=130),
             prism(rpoly, FLOOR, SL, mat=mat("slab"), bevel=0.0, obj=130)]
    whole = prism(outline, FLOOR, SL, mat=mat("slab"), bevel=0.15, obj=130)     # before the first cut
    # the plug that gets chiselled out, in three chips
    chips = [[(KX - KE, KY - KL), (KX + KE, KY - KL), (KX + 1.37, KY - 1.33), (KX - 1.37, KY - 1.33)],
             [(KX - 1.37, KY - 1.33), (KX + 1.37, KY - 1.33), (KX + KW, KY), (KX + 1.37, KY + 1.33),
              (KX - 1.37, KY + 1.33), (KX - KW, KY)],
             [(KX - 1.37, KY + 1.33), (KX + 1.37, KY + 1.33), (KX + KE, KY + KL), (KX - KE, KY + KL)]]
    chip_mesh = [prism(c, FLOOR, SL, mat=mat("slab"), bevel=0.0, obj=132 + i) for i, c in enumerate(chips)]

    # ---- the key and its stock
    key_thick = 2.5
    key_local = bowtie(0, 0)
    stock_poly = [(-8, -3.0), (14, -3.0), (14, 3.0), (-8, 3.0)]
    stock = Piece(stock_poly, 0, key_thick, "keyw", 140, centre=(0, 0))
    z_st = key_thick + 0.016
    pen = Pen(sfx)
    ta = b_key.t0 + 1.0
    outline_st = [(x, y + STOCK_Y) for x, y in key_local + [key_local[0]]]
    pen.draw(ta, ta + 2.6, outline_st, z_st, width=0.14, until=b_pl.t0 + 0.3)
    t_cut0 = b_key.t0 + 4.4
    saw = Saw(sfx)
    saw.cut(t_cut0, t_cut0 + 1.7, (-KL - 0.13, STOCK_Y - 3.3), (-KL - 0.13, STOCK_Y + 3.3), key_thick, -0.1,
            until=t_cut0 + 1.7, width=0.24)
    saw.cut(t_cut0 + 2.3, t_cut0 + 4.0, (KL + 0.13, STOCK_Y - 3.3), (KL + 0.13, STOCK_Y + 3.3), key_thick, -0.1,
            until=t_cut0 + 4.0, width=0.24)
    t_free = t_cut0 + 4.2
    sfx += [(t_free, "crack", 0.8)]
    pen.cross(b_key.at(1) - 0.2, b_key.at(1) + 0.9, (9.5, STOCK_Y), z_st, r=2.0, width=0.3, until=b_pl.t0 + 0.6)

    z_top = SL + 0.016
    kt = Track(0.0, STOCK_Y, 0.0, 0.0)
    kt.to(b_pl.t0 + 0.6, b_pl.t0 + 2.4, x=KX, y=KY, z=SL, rz=math.pi / 2, lift=9.0)
    t_tr = b_tr.t0 + 0.8
    trace = bowtie(KX, KY, math.pi / 2, grow=0.07)
    pen.draw(t_tr, t_tr + 3.0, trace + [trace[0]], z_top, width=0.15, until=b_ch.t0 + 2.0)
    t_off = t_tr + 3.5
    kt.to(t_off, t_off + 1.2, x=-20.0, y=-17.0, z=0.0, rz=0.0, lift=8.0)
    pen.cross(t_off + 1.5, t_off + 2.7, (KX, KY), z_top, r=1.3, width=0.28, until=b_ch.t0 + 1.0)
    t_ch = [b_ch.t0 + 1.4, b_ch.t0 + 3.4, b_ch.t0 + 5.4]
    sfx += [(t, "tap", 1.0) for t in t_ch] + [(t + 0.35, "chisel", 1.0) for t in t_ch]
    t_glue = b_gl.t0 + 1.0
    t_in = b_gl.t0 + 2.9
    kt.to(t_in, t_in + 1.5, x=KX, y=KY, z=SL + 2.2, rz=math.pi / 2, lift=6.0)
    taps = [t_in + 2.2, t_in + 3.1, t_in + 4.0]
    kt.to(taps[0] - 0.05, taps[0] + 0.05, z=SL + 0.1)
    kt.to(taps[1] - 0.05, taps[1] + 0.05, z=FLOOR + 0.8)
    kt.to(taps[2] - 0.05, taps[2] + 0.05, z=FLOOR + 0.02)
    sfx += [(t_glue, "squeeze", 1.4)] + [(t, "mallet", 1.0) for t in taps]
    t_sa0, t_sa1 = b_sd.t0 + 0.8, b_sd.t1 - 0.3
    sfx += [(t_sa0, "sand", t_sa1 - t_sa0), (b_res.t0 + 0.3, "ding", 1.0), (b_pl.t0 + 0.6, "whoosh", 1.0),
            (b_pl.t0 + 2.4, "tap", 1.0)]

    carry = Carry(yaw=2.2)

    class At:
        def __init__(self, tr, dx=0.0, dy=0.0):
            self.tr, self.dx, self.dy = tr, dx, dy

        def at(self, t):
            v = self.tr.at(t).copy()
            v[0] += self.dx
            v[1] += self.dy
            return v

    carry.hold(b_pl.t0 + 0.6, b_pl.t0 + 2.4, At(kt), dz=key_thick)
    carry.hold(t_off, t_off + 1.2, At(kt), dz=key_thick)
    carry.hold(t_in, t_in + 1.5, At(kt), dz=key_thick)

    wide = Camera(target=(0, -4, 0), dist=138, tilt=24, fov=24)
    cam = CamTrack(Camera(target=(20, 1, 3), dist=48, tilt=38, azim=28, fov=28))
    cam.to(b_in.t0 + 0.8, b_in.t1 - 0.6, Camera(target=(0, 0, 0), dist=128, tilt=20, fov=24))
    cam.to(b_key.t0, b_key.t0 + 1.0, Camera(target=(2, STOCK_Y + 1, 2), dist=60, tilt=26, fov=24))
    cam.to(t_cut0 - 0.6, t_cut0 + 0.4, Camera(target=(1, STOCK_Y, 2), dist=62, tilt=36, azim=-14, fov=26))
    cam.to(b_key.at(1) - 0.8, b_key.at(1), Camera(target=(4, STOCK_Y + 1, 2), dist=62, tilt=22, azim=6, fov=24))
    cam.to(b_pl.t0, b_pl.t0 + 1.6, Camera(target=(6, -4, 3), dist=96, tilt=30, azim=-14, fov=26))
    cam.to(t_tr - 0.4, t_tr + 0.6, Camera(target=(KX, KY, SL), dist=52, tilt=24, fov=24))
    cam.to(t_off, t_off + 1.2, Camera(target=(4, -3, 2), dist=80, tilt=22, fov=24))
    cam.to(t_off + 1.6, t_off + 2.6, Camera(target=(KX, KY, SL), dist=46, tilt=30, azim=10, fov=24))
    cam.to(b_ch.t0, b_ch.t0 + 1.2, Camera(target=(KX, KY, SL), dist=56, tilt=42, azim=-22, fov=26))
    cam.to(b_ch.t0 + 6.2, b_ch.t1 - 0.6, Camera(target=(KX, KY, 2), dist=42, tilt=36, azim=14, fov=26))
    cam.to(b_gl.t0 + 2.6, t_in + 1.0, Camera(target=(KX - 2, KY - 2, 4), dist=78, tilt=38, azim=-20, fov=26))
    cam.to(taps[0] - 0.8, taps[0], Camera(target=(KX, KY, 4), dist=62, tilt=44, azim=20, fov=26))
    cam.to(b_sd.t0, b_sd.t0 + 1.0, Camera(target=(KX, KY, 4), dist=58, tilt=28, azim=-8, fov=26))
    cam.to(b_res.t0 - 0.2, b_res.t0 + 1.8, Camera(target=(KX - 1, KY, 4), dist=44, tilt=40, azim=-32, fov=28))
    cam.to(b_res.t0 + 2.4, b_res.at(1) - 0.3, Camera(target=(6, 0, 4), dist=66, tilt=30, azim=20, fov=26))
    cam.to(b_res.at(1), b_res.at(1) + 1.8, Camera(target=(2, 0, 2), dist=124, tilt=16, fov=24))

    def key_mesh(st, thick):
        m = prism(key_local, 0.0, thick, mat=mat("keyw"), bevel=0.1, obj=141)
        return m.moved(dx=st[0], dy=st[1], dz=st[2], rz=st[3])

    def frame(t):
        objs = [ground("bench"), base]
        removed = [t >= tt + 0.4 for tt in t_ch]
        opened_any = t >= t_ch[0]
        objs += upper if opened_any else [whole]
        for i in range(3 if opened_any else 0):
            if not removed[i]:
                objs.append(chip_mesh[i])
            else:
                u = seg(t, t_ch[i] + 0.4, t_ch[i] + 1.2, lambda v: clamp01(v))
                if u < 1:
                    cy = sum(p[1] for p in chips[i]) / len(chips[i])
                    m = chip_mesh[i].moved(dx=-9 * u, dy=(cy - KY) * u * 2 - 7 * u, dz=8 * u - 9 * u * u, rx=2.0 * u,
                                           pivot=(KX, cy, SL - 1))
                    objs.append(m)
        opened = removed[0]
        objs += crack_mesh(SL + 0.012, skip_key=opened)
        if opened and t < t_in + 1.5:
            objs.append(ribbon([(KX - 1.4, 0.95), (KX, 0.85), (KX + 1.3, 1.05)], 0.3, mat("hole"), z=FLOOR + 0.012, obj=952))
        if t_glue <= t < taps[2]:
            u = seg(t, t_glue, t_glue + 1.4, lambda v: clamp01(v))
            pts = [(KX + 0.75 * math.sin(k / 40 * math.pi * 7), KY - 3.2 + 6.4 * k / 40) for k in range(int(40 * u) + 1)]
            if len(pts) > 1:
                objs.append(ribbon(pts, 0.55, mat("glue_wet"), z=FLOOR + 0.03, obj=960))
        # pencil marks
        marks = pen.marks(t)
        objs += marks
        # ---- key stock and key
        if t < t_free:
            slide = (1 - seg(t, b_key.t0 - 0.2, b_key.t0 + 0.8, ease_out)) * -60
            objs.append(stock.at((3.0 + slide, STOCK_Y, 0, 0, 0)))
            if t >= t_cut0 + 4.0 or t < t_cut0:
                pass
        else:
            u = seg(t, t_free, t_free + 1.6)
            if u < 1:
                for side, (a, b) in enumerate(((-8, -KL - 0.25), (KL + 0.25, 14))):
                    s = -1 if side == 0 else 1
                    fade = seg(t, b_pl.t0, b_pl.t0 + 1.0)
                    if fade < 1:
                        m = prism([(a, -3), (b, -3), (b, 3), (a, 3)], 0, key_thick, mat=mat("keyw"), bevel=0.09, obj=142)
                        objs.append(m.moved(dx=s * (2.5 * u + 45 * fade), dy=STOCK_Y))
            st = kt.at(t)
            thick = key_thick - 0.5 * seg(t, t_sa0 + 0.4, t_sa1)
            objs.append(key_mesh(st, thick))
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        # chisel struck with the mallet
        for i, tt in enumerate(t_ch):
            if tt - 0.7 <= t < tt + 0.9:
                cy = [KY - 2.7, KY, KY + 2.7][i]
                pry = seg(t, tt + 0.3, tt + 0.6)
                down = seg(t, tt, tt + 0.08)
                tip = (KX - 0.4, cy, SL + 0.05 - 1.2 * down - 0.6 * pry)
                lean = (-0.42, -0.12, 0.9 - 0.22 * pry)         # held near upright, as when chopping
                objs.append(props.chisel(tip, lean, width=1.6, arm=(-0.75, -0.65, 0.4), left=True))
                d = np.array(lean)
                d /= np.linalg.norm(d)
                top = np.array(tip) + d * 17.2
                if t < tt + 0.3:
                    ang = 0.7 * (1 - seg(t, tt - 0.25, tt, lambda v: v * v)) if t < tt else 0.3 * seg(t, tt, tt + 0.3)
                    objs.append(props.mallet((top[0], top[1], top[2]), ang, yaw=MALLET_YAW))
                break
        for i, tt in enumerate(taps):
            if tt - 0.5 <= t < tt + 0.3:
                st = kt.at(t)
                ang = 0.75 * (1 - seg(t, tt - 0.25, tt, lambda v: v * v)) if t < tt else 0.35 * seg(t, tt, tt + 0.3)
                objs.append(props.mallet((KX, KY, st[2] + key_thick), ang, yaw=MALLET_YAW))
                break
        if t_glue - 0.3 <= t < t_glue + 1.9:
            u = clamp01((t - t_glue) / 1.4)
            lift = 10 * (1 - seg(t, t_glue - 0.3, t_glue)) + 14 * seg(t, t_glue + 1.5, t_glue + 1.9)
            objs.append(props.glue_bottle((KX + 0.75 * math.sin(u * math.pi * 7), KY - 3.2 + 6.4 * u, FLOOR + 0.1 + lift + 2.2)))
        if t_sa0 - 0.4 <= t < t_sa1 + 0.4:
            enter = 1 - seg(t, t_sa0 - 0.4, t_sa0)
            leave = seg(t, t_sa1, t_sa1 + 0.4)
            k = (t - t_sa0) * 13
            thick = key_thick - 0.5 * seg(t, t_sa0 + 0.4, t_sa1)
            p = (KX + 0.6 * math.sin(k * 0.37), KY + 2.6 * math.sin(k) + 18 * (enter + leave) * -1,
                 FLOOR + thick + 0.02 + 5 * (enter + leave))
            objs.append(props.sander(p, rz=math.pi / 2))
            d = props.dust(55, (KX, KY), 1.7, SL, n=90, age=(t - t_sa0) / (t_sa1 - t_sa0))
            if d is not None:
                objs.append(d)

        ov = chrome(S, t, 9, data["title"], data["tools"])
        a = pulse(t, b_in.t0 + 3.0, b_key.t0 + 0.2, 0.3)
        if a:
            ov.append(("ring", (27.0, 0.6, SL), 60, a))
            if not VERT:                                 # in the Short it would sit behind the tool list
                ov.append(("pill", (25.0, 5.5, SL), "crack", "red", a))
        a = pulse(t, ta + 1.2, t_cut0, 0.3)
        if a:
            ov.append(("dim", (-KL, STOCK_Y - 3.6, key_thick), (KL, STOCK_Y - 3.6, key_thick), "8 cm", a, 34))
            ov.append(("pill", (-11.0, STOCK_Y + 3.0, key_thick), "grain runs this way", "dark", a))
            ov.append(("arrow", (-7.0, STOCK_Y + 4.6, key_thick), (7.0, STOCK_Y + 4.6, key_thick), -0.02, a))
        a = pulse(t, b_key.at(1) + 0.9, b_pl.t0 + 0.4, 0.3)
        if a:
            ov.append(("pill", (10.0, STOCK_Y + 5.4, key_thick), "WASTE", "red", a))
        a = pulse(t, b_pl.t0 + 2.5, t_tr + 0.2, 0.3)
        if a:
            ov.append(("arrow", (KX, KY - 3.4, SL + 2.6), (KX, KY + 3.4, SL + 2.6), 0.0001, a))
            ov.append(("pill", (KX + 7.5, KY + 4.0, SL + 2.6), "grain across the crack", "dark", a))
        a = pulse(t, t_ch[2] + 0.9, b_gl.t0 + 0.6, 0.3)
        if a:
            ov.append(("dim", (KX + KE + 0.6, KY + KL, FLOOR), (KX + KE + 0.6, KY + KL, SL), "2 cm deep", a, 60))
        a = pulse(t, b_res.t0 + 0.4, b_res.at(1) - 0.2, 0.3)
        if a:
            ov.append(("badge", (KX - 9.0, KY + 7.0, SL), "check", a))
        a = pulse(t, b_res.at(1) + 0.8, b_res.t1 - 0.2, 0.4)
        if a:
            q = bowtie(22.0, 0.65, math.pi / 2)
            ov.append(("seg", [(x, y, SL + 0.05) for x, y in q + [q[0]]], (255, 179, 36), 6, a, 14))
            ov.append(("pill", (22.0, -6.5, SL), "second key", "accent", a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, -4, 0), radius=56))
