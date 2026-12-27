"""Trick 1: take trim around a boxed pipe with four cuts and no offcuts."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, box, ribbon
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup
from script import TIPS

h = 4.0                      # half width of the trim
T = 1.2                      # trim thickness
BOX_X, BOX_Y, BOX_H = 10.0, 2.0, 4.6
YC = -10.0                   # centre line of the trim on the wall
YW = 20.0                    # where the stock lies while it is marked and cut
XP = BOX_X + h               # corner x
YT = BOX_Y + h               # centre line above the box
KERF = 0.25
KU = KERF * math.sqrt(2)


def build():
    setup()
    data = TIPS[0]
    S = Schedule(data, minimum={"intro": 9.5, "measure": 10.0, "mark": 17.0, "cut": 10.5, "swap": 13.0, "fix": 15.0,
                                "result": 12.0})
    sfx = []
    b_intro, b_meas, b_math, b_mark = S["intro"], S["measure"], S["math"], S["mark"]
    b_cut, b_swap, b_fix, b_res = S["cut"], S["swap"], S["fix"], S["result"]

    # ---- the stock and the five pieces (stock order 1, 2, 3, 4, 5)
    a1 = -XP
    s4, e4 = a1 + KU, a1 + KU + 16
    s3, e3 = e4 + KU, e4 + KU + 28
    s2, e2 = e3 + KU, e3 + KU + 16
    s5, far = e2 + KU, 140.0
    cuts = [(a1 + KU / 2, -1), (e4 + KU / 2, -1), (e3 + KU / 2, 1), (e2 + KU / 2, 1)]  # centre u, slope

    def quad(u0, s0, u1, s1):
        """Piece between end lines x = u + slope * v."""
        return [(u0 - s0 * h, -h), (u1 - s1 * h, -h), (u1 + s1 * h, h), (u0 + s0 * h, h)]

    left = [(-150, -h), (a1 + h, -h), (a1 - h, h), (-150, h)]
    polys = [left, quad(s4, -1, e4, -1), quad(s3, -1, e3, 1), quad(s2, 1, e2, 1),
             [(s5 - h, -h), (far, -h), (far, h), (s5 + h, h)]]
    centres = [((-150 + a1) / 2, 0), ((s4 + e4) / 2, 0), ((s3 + e3) / 2, 0), ((s2 + e2) / 2, 0), ((s5 + far) / 2, 0)]
    pieces = [Piece(p, 0.0, T, "cherry", 20 + i, centre=c) for i, (p, c) in enumerate(zip(polys, centres))]
    stock = Piece([(-150, -h), (far, -h), (far, h), (-150, h)], 0.0, T, "cherry", 19, centre=(0, 0))

    # final poses (x, y, z, rz, rx) on the wall, by stock index
    home = [
        ((-150 + a1) / 2, YC, 0, 0, 0),
        (XP, (YT + YC) / 2, 0, -math.pi / 2, 0),        # stock piece 2 goes to the right side
        (0.0, YT, 0, 0, 0),
        (-XP, (YT + YC) / 2, 0, math.pi / 2, 0),        # stock piece 4 goes to the left side
        (XP + (far - s5) / 2, YC, 0, 0, 0),
    ]
    on_bench = [(c[0], YW, 0, 0, 0) for c in centres]
    spread = [-1.6, -0.8, 0.0, 0.8, 1.6]

    # ---- timing of the swap
    t_split = b_cut.t1 - 0.25
    sw = b_swap.t0
    t_move = sw + 2.3
    tracks = [Track(*on_bench[i]) for i in range(5)]
    for i, tr in enumerate(tracks):
        tr.to(t_split, t_split + 0.5, x=on_bench[i][0] + spread[i])
    # two hands exchange pieces 2 and 4, crossing at different heights
    tracks[1].to(t_move, t_move + 2.0, x=home[1][0] + 2.0, y=home[1][1], rz=home[1][3], lift=13.0)
    tracks[3].to(t_move, t_move + 2.0, x=home[3][0] - 2.0, y=home[3][1], rz=home[3][3], lift=8.0)
    tracks[2].to(t_move + 2.4, t_move + 3.5, x=home[2][0], y=home[2][1] + 1.4, lift=3.0)
    tracks[0].to(t_move + 3.5, t_move + 4.4, x=home[0][0] - 1.4, y=home[0][1], lift=2.0)
    tracks[4].to(t_move + 3.9, t_move + 4.8, x=home[4][0] + 1.4, y=home[4][1], lift=2.0)
    # dry fit: everything closes up
    t_close = max(b_swap.at(1) + 1.6, t_move + 5.1)
    for i, tr in enumerate(tracks):
        tr.to(t_close, t_close + 0.45, x=home[i][0], y=home[i][1], how="snap")
    sfx += [(t_split, "crack", 0.3), (t_move, "whoosh", 1.0), (t_move + 2.0, "tap", 0.8), (t_move + 3.5, "tap", 1.0),
            (t_move + 4.4, "tap", 0.7), (t_move + 4.8, "tap", 0.6), (t_close + 0.4, "snap", 1.0),
            (b_res.t0 + 0.5, "ding", 1.0)]

    # ---- glue: the middle piece is turned over
    fx = b_fix.t0
    t_up, t_glue0, t_glue1, t_down = fx + 0.2, fx + 1.2, fx + 3.2, fx + 3.4
    tracks[2].to(t_up, t_up + 0.9, y=YT + 9.5, z=7.0, rx=math.pi)
    tracks[2].to(t_down, t_down + 0.9, y=YT, z=0.0, rx=2 * math.pi)
    sfx += [(t_up, "whoosh", 0.8), (t_glue0, "squeeze", t_glue1 - t_glue0), (t_down + 0.9, "tap", 1.0)]

    def bead(u):
        x0, x1 = s3 + 3.5, e3 - 3.5
        pts = [(x0 + (x1 - x0) * k / 40, 1.6 * math.sin(k / 40 * math.pi * 6)) for k in range(int(40 * u) + 1)]
        if len(pts) < 2:
            return None
        return ribbon(pts, 0.55, mat("glue_wet"), z=-0.06, obj=960)

    # ---- hands
    pen = Pen(sfx)
    carry_r = Carry(yaw=2.35)
    carry_l = Carry(yaw=0.80, away=(-24.0, -20.0, 14.0))
    carry_r.hold(t_move, t_move + 2.0, tracks[3], dz=T, yaw=1.15)
    carry_l.hold(t_move, t_move + 2.0, tracks[1], dz=T)
    carry_r.hold(t_move + 2.4, t_move + 3.5, tracks[2], dz=T, yaw=3.5)
    carry_r.press(t_close, t_close + 0.6, [(1.0, YT + 1.0, T + 0.1)], yaw=3.5)
    carry_r.press(t_down + 1.1, t_down + 1.7, [(2.0, YT + 1.0, T)], yaw=3.5)

    # pins
    pins = [(-XP, -4.0), (-XP, 3.0), (-6.0, YT), (6.0, YT), (XP, 3.0), (XP, -4.0)]
    # each blow comes from the open side, so the hand and handle stay clear of the box
    nails = props.Nailing(sfx, pins, t_down + 2.3, T, strikes=2, gap=0.32, move=0.34,
                          yaws=[-1.85, -1.85, 3.14, 3.14, 1.4, 1.4])

    # measuring: the hand points out the box
    pen.point(b_meas.at(0) + 0.9, b_meas.at(0) + 2.6, [(-BOX_X, BOX_Y - 0.5), (BOX_X, BOX_Y - 0.5)], BOX_H + 0.4,
              hover=0.3)
    pen.point(b_meas.at(0) + 3.0, b_meas.at(0) + 4.4, [(-BOX_X + 0.5, -6.0), (-BOX_X + 0.5, BOX_Y - 0.5)], BOX_H + 0.5)

    # marking on the stock: ticks then lines
    z_top = T + 0.015
    bottom_x = [c + s * (-h) for c, s in cuts]     # where each line meets the near edge
    tm = b_mark.at(0) + 1.4
    ends = [p for c, s in cuts for p in ((c - s * h * 0.86, YW - h * 0.86), (c + s * h * 0.86, YW + h * 0.86))]
    for k, p in enumerate(ends):                      # a dot at each end of every cut, then the lines join them
        pen.dot(tm + k * 0.48, tm + k * 0.48 + 0.46, p, z_top, r=0.34, ink="graphite", until=t_split)
    tl = b_mark.at(2) + 0.1
    step = max(1.15, (b_mark.t1 - tl - 0.3) / 4)
    line_t = []
    for k, (c, s) in enumerate(cuts):
        t0 = tl + k * step + 0.45
        line_t.append((t0, t0 + min(0.8, step - 0.5)))
        pen.draw(line_t[-1][0], line_t[-1][1], [(c - s * h, YW - h), (c + s * h, YW + h)], z_top, until=t_split)

    saw = Saw(sfx)
    span = (b_cut.t1 - 0.45 - (b_cut.t0 + 0.6)) / 4
    for k, (c, s) in enumerate(cuts):
        t0 = b_cut.t0 + 0.6 + k * span
        saw.cut(t0, t0 + span - 0.3, (c - s * (h + 0.3), YW - h - 0.3), (c + s * (h + 0.3), YW + h + 0.3), T, -0.1,
                until=t_split, width=KERF)

    # ---- camera
    wide = Camera(target=(0, 1.0, 0), dist=140, tilt=20, fov=24)
    cam = CamTrack(Camera(target=(-10, -7, 0), dist=92, tilt=26, azim=-12, fov=24))
    cam.to(b_intro.at(1) - 0.6, b_intro.at(1) + 1.4, wide)
    cam.to(b_meas.t0 - 0.2, b_meas.t0 + 1.4, Camera(target=(-1, -2, 3), dist=88, tilt=26, azim=-8, fov=24))
    cam.to(b_math.t0 - 0.2, b_math.t0 + 1.2, Camera(target=(0, -3, 0), dist=100, tilt=10, fov=24))
    cam.to(b_mark.t0 - 0.1, b_mark.t0 + 1.3, Camera(target=(5, 16.5, 0), dist=84, tilt=16, fov=24))
    for k, (c, s_) in enumerate(cuts):
        t0 = line_t[k][0]
        cam.to(t0 - 0.75, t0 - 0.05, Camera(target=(min(c + 4.0, 38.0), 17.0, 0), dist=68, tilt=18, azim=-6 + 4 * k, fov=24))
    cam.to(b_cut.t0 - 0.1, b_cut.t0 + 0.9, Camera(target=(2, 17, 0), dist=70, tilt=24, azim=-8, fov=26))
    cam.to(b_cut.t0 + 2.0, b_cut.t1 - 1.2, Camera(target=(36, 17, 0), dist=70, tilt=24, azim=10, fov=26))
    cam.to(b_swap.t0 - 0.2, b_swap.t0 + 1.2, Camera(target=(8, 8, 0), dist=128, tilt=18, fov=24))
    cam.to(t_move + 2.0, t_move + 3.4, wide)
    cam.to(t_close - 0.6, t_close + 0.6, Camera(target=(0, -2, 1), dist=96, tilt=24, azim=10, fov=24))
    cam.to(fx - 0.1, fx + 1.0, Camera(target=(0, 7, 3), dist=74, tilt=32, fov=26))
    cam.to(t_down + 0.8, t_down + 1.5, Camera(target=(0, -2, 1), dist=100, tilt=24, azim=-8, fov=24))
    cam.to(nails.placed[0] - 0.7, nails.placed[0] + 0.1, Camera(target=(-XP + 3, -0.5, 1), dist=70, tilt=38, azim=10, fov=25))
    cam.to(nails.placed[2] - 0.5, nails.placed[2] + 0.4, Camera(target=(-5, YT - 1.5, 1), dist=74, tilt=38, azim=-4, fov=25))
    cam.to(nails.placed[4] - 0.5, nails.placed[4] + 0.4, Camera(target=(XP - 1, -0.5, 1), dist=70, tilt=38, azim=-12, fov=25))
    cam.to(b_res.t0, b_res.t0 + 2.5, Camera(target=(-6, -2, 1), dist=72, tilt=36, azim=-22, fov=26))
    cam.to(b_res.t0 + 3.0, b_res.at(1) + 0.2, Camera(target=(8, -1, 1), dist=74, tilt=34, azim=20, fov=26))
    cam.to(b_res.at(1) + 1.0, b_res.at(1) + 3.6, Camera(target=(0, -3, 0), dist=106, tilt=14, fov=24))

    tool_list = data["tools"]
    final_states = [np.array(p, float) for p in home]

    def frame(t):
        objs = [ground("wall"),
                # the stock is marked and sawn on a workbench, not on the wall
                box(-95, 12.6, 95, 75, -0.5, 0.03, mat=mat("bench"), bevel=0.3, obj=2, bottom=False, flags=1)]
        objs.append(box(-BOX_X, -90, BOX_X, BOX_Y, 0, BOX_H, mat=mat("boxing"), bevel=0.45, obj=5, bottom=False))
        # the old trim height, pencilled on the wall
        if t < b_swap.t0 + 4.0:
            for x0, x1 in ((-60, -BOX_X - 0.6), (BOX_X + 0.6, 60)):
                x = x0
                while x < x1:
                    objs.append(ribbon([(x, -6.0), (min(x + 1.4, x1), -6.0)], 0.12, mat("line_faint"), z=0.012, obj=940))
                    x += 2.4
        # ---- trim
        if t < t_split:
            ti = b_intro.at(0)
            if t < b_intro.at(1) - 0.2:
                u = seg(t, ti + 0.3, ti + 2.6, ease_out)
                hit = max(0.0, t - (ti + 2.6))
                bounce = -0.9 * math.sin(min(hit, 0.3) / 0.3 * math.pi) if hit < 0.3 else 0.0
                x_off = lerp(-215.0, -BOX_X - far - 0.05, u) + bounce
                st = (float(x_off), YC, 0, 0, 0)
            else:
                u = seg(t, b_intro.at(1) - 0.2, b_intro.at(1) + 1.8)
                x0 = -BOX_X - far - 0.05
                st = (float(lerp(x0, 0.0, u)), float(lerp(YC, YW, u)), float(math.sin(math.pi * u) * 11), 0, 0)
            objs.append(stock.at(st))
        else:
            for i, p in enumerate(pieces):
                stp = tracks[i].at(t)
                m = p.at(stp)
                if i == 2 and t_glue0 <= t < t_down + 0.9:
                    g = bead(clamp01((t - t_glue0) / (t_glue1 - t_glue0)))
                    if g is not None:
                        R, tr = p.matrix(stp)
                        m = merge([m, g.xform(R, tr)])
                objs.append(m)
        # ---- marks, cuts, tools
        objs += pen.marks(t)
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry_r.mesh(t))
        lp, _ = carry_l.path.state(t)
        if lp is not None:
            objs.append(props.hand_on("grab", tuple(lp), props.rot_z(0.80), obj=920, mirror=True))
        objs += nails.meshes(t)
        if t_glue0 - 0.4 <= t < t_glue1 + 0.5:
            u = clamp01((t - t_glue0) / (t_glue1 - t_glue0))
            x = -10.5 + 21.0 * u
            y = YT + 9.5 + 1.4 * math.sin(u * math.pi * 6)
            lift = 9 * (1 - seg(t, t_glue0 - 0.4, t_glue0)) + 9 * seg(t, t_glue1, t_glue1 + 0.5)
            objs.append(props.glue_bottle((x, y, 7.0 + T + 0.15 + lift), tilt_dir=(0.5, -0.45, 0.74)))
        # set square for each line
        for k, (c, s) in enumerate(cuts):
            t0, t1 = line_t[k]
            a, bb = t0 - 0.45, t1 + 0.15
            if a <= t < bb:
                slide = (1 - seg(t, a, a + 0.35)) * 12 + seg(t, bb - 0.15, bb) * 12
                if s < 0:
                    objs.append(props.set_square(c - 13.0 - slide, YW - 5.0, T + 0.02))
                else:
                    objs.append(props.set_square(c + 13.0 + slide, YW - 5.0, T + 0.02, rz=math.pi / 2))
        if b_mark.at(0) + 0.2 <= t < b_mark.at(2) + 0.2:
            reach = seg(t, b_mark.at(0) + 0.3, b_mark.at(0) + 1.3)
            off = seg(t, b_mark.at(2) - 0.2, b_mark.at(2) + 0.2) * 40
            objs.append(props.tape((bottom_x[0], YW - h - 0.6 - off), (bottom_x[0] + 66, YW - h - 0.6 - off), z=T + 0.02,
                                   reach=reach))
        if b_meas.at(0) + 0.4 <= t < b_math.t0 + 0.3:
            out = seg(t, b_math.t0, b_math.t0 + 0.3) * 30
            r1 = seg(t, b_meas.at(0) + 0.5, b_meas.at(0) + 1.4)
            objs.append(props.tape((-BOX_X, BOX_Y - 3.4 - out), (BOX_X, BOX_Y - 3.4 - out), z=BOX_H + 0.01, reach=r1,
                                   case=False))

        # ---- graphics
        ov = chrome(S, t, 1, data["title"], tool_list)
        ov += nails.rings(t)
        a = pulse(t, b_intro.at(0) + 2.7, b_intro.at(0) + 4.4, 0.25)
        if a:
            ov.append(("badge", (-BOX_X - 1.0, YC + 1, 3.0), "cross", a))
        a = pulse(t, b_meas.at(0) + 1.3, b_math.t0, 0.35)
        if a:
            ov.append(("dim", (-BOX_X, BOX_Y, BOX_H), (BOX_X, BOX_Y, BOX_H), "20 cm", a, -52))
        a = pulse(t, b_meas.at(0) + 3.4, b_math.t0, 0.35)
        if a:
            ov.append(("dim", (-BOX_X - 1.0, -6.0, 0.1), (-BOX_X - 1.0, BOX_Y, 0.1), "8 cm", a, -62))
        a = pulse(t, b_math.t0 + 0.4, b_mark.t0 + 0.1, 0.4)
        if a:
            for i in range(5):
                q = pieces[i].outline(final_states[i], z=0.1)
                ov.append(("seg", list(q) + [q[0]], (40, 44, 56), 4, a, 12))
            a1_ = a * seg(t, b_math.at(0) + 0.4, b_math.at(0) + 0.9)
            if a1_:
                ov.append(("dim", (-XP - h, -10.0, 0.1), (-XP - h, 6.0, 0.1), "16", a1_, 34))
                ov.append(("dim", (XP + h, 6.0, 0.1), (XP + h, -10.0, 0.1), "16", a1_, 34))
            a2_ = a * seg(t, b_math.at(0) + 2.6, b_math.at(0) + 3.1)
            if a2_:
                ov.append(("pill", (-XP - 16, -1.0, 0.1), "8 + 8 = 16 cm", "dark", a2_))
            a3_ = a * seg(t, b_math.at(1) + 0.3, b_math.at(1) + 0.8)
            if a3_:
                ov.append(("dim", (-BOX_X, BOX_Y, 0.1), (BOX_X, BOX_Y, 0.1), "20", a3_, 38))
        a = pulse(t, b_mark.at(0) + 4.4, b_mark.at(2), 0.3)
        if a:
            for x0, x1, label in ((bottom_x[0], bottom_x[1], "16"), (bottom_x[1], bottom_x[2], "20"),
                                  (bottom_x[2], bottom_x[3], "16")):
                ov.append(("dim", (x0, YW - h - 1.6, T), (x1, YW - h - 1.6, T), label, a, 46))
        a = pulse(t, b_mark.at(1), b_mark.at(2), 0.3)
        if a:
            for k in (1, 2, 3):
                ov.append(("pill", (bottom_x[k], YW + h + 2.2, T), "+ saw width", "dark", a))
        a = pulse(t, b_swap.t0 + 0.5, t_move + 2.6, 0.3)
        if a:
            for i in range(5):
                stp = tracks[i].at(t)
                p = (stp[0], stp[1], T + stp[2] + 0.2)
                if i == 0:
                    p = (-25.0 + spread[0], p[1], p[2])
                if i == 4:
                    p = (min(stp[0], 50.0) if t < t_move else stp[0] - (far - s5) / 2 + 9, p[1], p[2])
                ov.append(("num", p, str(i + 1), a))
        a = pulse(t, b_swap.at(0) + 1.0, t_move + 0.6, 0.25)
        if a:
            x2, x4 = centres[1][0] + spread[1], centres[3][0] + spread[3]
            ov.append(("arrow", (x2, YW + h + 1.0, T), (x4, YW + h + 1.0, T), -0.30, a))
            ov.append(("arrow", (x4, YW - h - 1.0, T), (x2, YW - h - 1.0, T), -0.30, a))
        a = pulse(t, b_res.t0 + 0.5, b_res.at(1) - 0.2, 0.3)
        if a:
            ov.append(("badge", (-24.0, 9.0, 0), "check", a))
        a = pulse(t, b_res.at(1) + 1.2, b_res.t1 - 0.4, 0.4)
        if a:
            for px, py in ((-XP, YC), (-XP, YT), (XP, YT), (XP, YC)):
                ov.append(("ring", (px, py, T), 62, a))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, 0, 0), radius=66))
