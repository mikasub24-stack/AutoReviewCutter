"""Trick 5: evenly spaced wall slats with an angled tape."""
import math

import numpy as np

from scene import rod, Camera, Light, merge, mat, box, ribbon, rot_z, disc
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup
from script import TIPS

SW = 5.0                     # slat width
SH = 28.0                    # slat length
T = 1.6
X0, X1 = -36.0, 36.0         # the wall section
Y0, Y1 = -7.0, 21.0
N = 6
STEP = (X1 - X0 - SW) / (N - 1)
LEFTS = [X0 + STEP * k for k in range(N)]
ANG = math.acos((X1 - X0 - SW) / 70.0)
YT = -2.0                    # tape starts at this height
KERF = 0.3


def build():
    setup()
    data = TIPS[4]
    S = Schedule(data, minimum={"intro": 8.0, "cut": 10.0, "ends": 6.5, "tape": 11.0, "ticks": 9.0, "plumb": 7.5,
                                "place": 17.5, "result": 9.0})
    sfx = []
    b_in, b_cut, b_en, b_tp = S["intro"], S["cut"], S["ends"], S["tape"]
    b_tk, b_pl, b_pc, b_res = S["ticks"], S["plumb"], S["place"], S["result"]

    # two stock boards, three slats each
    stocks_y = (-14.5, -21.5)
    sx0 = -45.0
    length = 3 * SH + 3 * KERF + 5.0
    slats, stock_pieces = [], []
    for row, y in enumerate(stocks_y):
        for k in range(3):
            u0 = k * (SH + KERF)
            p = Piece([(u0, -SW / 2), (u0 + SH, -SW / 2), (u0 + SH, SW / 2), (u0, SW / 2)], 0, T,
                      "walnut" if True else "oak", 60 + row * 3 + k)
            slats.append(p)
        stock_pieces.append(Piece([(0, -SW / 2), (length, -SW / 2), (length, SW / 2), (0, SW / 2)], 0, T, "walnut",
                                  70 + row, centre=(0, 0)))
    offcut_u = 3 * (SH + KERF)
    offcuts = [Piece([(offcut_u, -SW / 2), (length, -SW / 2), (length, SW / 2), (offcut_u, SW / 2)], 0, T, "walnut",
                     76 + r) for r in range(2)]

    def final_state(k):
        return (LEFTS[k] + SW / 2, (Y0 + Y1) / 2, 0, math.pi / 2, 0)

    by_eye = [X0, X0 + SW + 6.1, X0 + 2 * SW + 17.0, X0 + 3 * SW + 24.4, X0 + 4 * SW + 34.6, X1 - SW]
    # order in which the stock slats are used: first, last, then the rest
    place_of = [0, 5, 1, 2, 3, 4]

    z = T + 0.015
    pen = Pen(sfx)
    t_x = b_cut.t0 + 1.3
    for r, y in enumerate(stocks_y):
        cx = sx0 + offcut_u + 2.6
        pen.cross(t_x + r * 1.3, t_x + r * 1.3 + 0.9, (cx, y), z, r=1.6, width=0.3, until=b_en.t0 + 0.4)
    saw = Saw(sfx)
    t_c = b_cut.t0 + 4.1
    span = (b_cut.t1 - 0.6 - t_c) / 6
    splits = []
    for r, y in enumerate(stocks_y):
        for k in range(3):
            i = r * 3 + k
            x = sx0 + (k + 1) * (SH + KERF) - KERF / 2
            t0 = t_c + i * span
            saw.cut(t0, t0 + span * 0.82, (x, y - SW / 2 - 0.3), (x, y + SW / 2 + 0.3), T, -0.1, until=t0 + span * 0.82,
                    width=KERF)
            splits.append(t0 + span * 0.82)
    sfx += [(t, "crack", 0.25) for t in splits]

    # ---- slat motion
    tracks = []
    for i in range(6):
        r, k = divmod(i, 3)
        x = sx0 + k * (SH + KERF) + SH / 2
        tracks.append(Track(x, stocks_y[r], 0, 0))
    t_end0 = b_en.t0 + 1.0
    carry = Carry(yaw=2.0)
    moves = []

    def move(i, t0, t1, st, lift=8.0, how="ease", rx=0.0):
        tracks[i].to(t0, t1, x=st[0], y=st[1], z=st[2], rz=st[3], rx=rx, lift=lift, how=how)
        sfx.append((t1, "tap", 0.8))

    move(0, t_end0, t_end0 + 1.3, final_state(0))
    move(1, t_end0 + 2.0, t_end0 + 3.3, final_state(5))
    carry.hold(t_end0, t_end0 + 1.3, tracks[0], dz=T)
    carry.hold(t_end0 + 2.0, t_end0 + 3.3, tracks[1], dz=T)
    # the remaining four wait in a tidy pile at the side
    for j, i in enumerate((2, 3, 4, 5)):
        tracks[i].to(t_end0 + 3.4, t_end0 + 4.6, x=-20.0 + j * 0.0, y=-13.0 - j * 6.0, z=0, rz=0, lift=3.0)
    t_gl = b_pc.t0 + 1.0                    # a bead on the back of each slat, then turn it over
    t_pc = t_gl + 3.0
    step_t = (b_pc.t1 - 6.4 - t_pc) / 4
    glue_t = [t_gl + j * 0.55 for j in range(4)]
    sfx += [(a, "squeeze", 0.45) for a in glue_t]
    for j, i in enumerate((2, 3, 4, 5)):
        t0 = t_pc + j * step_t
        move(i, t0, t0 + step_t * 0.8, final_state(j + 1), lift=7.0, rx=math.pi)
        carry.hold(t0, t0 + step_t * 0.8, tracks[i], dz=T)
    pins = [(LEFTS[k] + SW / 2, y) for k in range(6) for y in (Y0 + 3.0, Y1 - 3.0)]
    # the first four are hammered in where you can watch; the rest follow
    shown = [pins[0], pins[2], pins[4], pins[6]]
    nails = props.Nailing(sfx, shown, b_pc.t1 - 5.8, T, strikes=2, gap=0.32, move=0.32)
    unshown = [p for p in pins if p not in shown]
    t_rest = nails.end + 0.1
    sfx += [(t_rest + 0.09 * i, "tap", 0.5) for i in range(0, len(unshown), 2)]

    # the tape and the marks
    def tape_pt(d):
        return (X0 + d * math.cos(ANG), YT + d * math.sin(ANG))

    t_tape = b_tp.t0 + 1.0
    t_tilt = b_tp.at(1)
    marks = [tape_pt(14.0 * k) for k in range(1, 5)]
    t_tk = b_tk.t0 + 2.2
    for k, (x, y) in enumerate(marks):
        t0 = t_tk + k * 1.25
        pen.dot(t0, t0 + 0.8, (x, y), 0.1, r=0.38, ink="graphite")
    t_pl = b_pl.t0 + 1.3
    dur = (b_pl.t1 - 0.5 - t_pl) / 4
    for k, (x, y) in enumerate(marks):
        t0 = t_pl + k * dur
        pen.draw(t0 + 0.35, t0 + dur - 0.15, [(x, Y0), (x, Y1)], 0.012, width=0.14)
    sfx.append((b_res.t0 + 0.4, "ding", 1.0))
    sfx += [(b_in.t0 + 0.4 + 0.16 * k, "tap", 0.6) for k in range(6)]

    wide = Camera(target=(0, 0, 0), dist=138, tilt=20, fov=24)
    cam = CamTrack(Camera(target=(-18, 6, 0), dist=80, tilt=36, azim=-24, fov=28))
    cam.to(b_in.t0 + 1.0, b_in.t0 + 3.5, Camera(target=(0, 5, 0), dist=124, tilt=16, fov=24))
    cam.to(b_cut.t0 - 0.2, b_cut.t0 + 1.0, Camera(target=(30, -17, 0), dist=72, tilt=24, azim=6, fov=24))
    cam.to(t_c - 1.0, t_c, Camera(target=(-6, -17, 0), dist=94, tilt=30, azim=-6, fov=26))
    cam.to(t_c + 2.0, b_cut.t1 - 0.8, Camera(target=(16, -18, 0), dist=94, tilt=30, azim=10, fov=26))
    cam.to(b_en.t0, b_en.t0 + 1.2, wide)
    cam.to(t_tape - 0.6, t_tape + 0.8, Camera(target=(-2, 6, 0), dist=124, tilt=10, fov=24))
    cam.to(t_tilt + 1.6, t_tilt + 2.8, Camera(target=(18, 12, 0), dist=72, tilt=18, azim=8, fov=24))
    cam.to(b_tk.t0, b_tk.t0 + 1.2, Camera(target=(-11, 6, 0), dist=80, tilt=16, fov=24))
    cam.to(t_tk + 1.0, t_tk + 4.6, Camera(target=(8, 10, 0), dist=80, tilt=16, fov=24))
    cam.to(b_pl.t0, b_pl.t0 + 1.4, Camera(target=(0, 5, 0), dist=108, tilt=24, azim=-10, fov=24))
    cam.to(b_pc.t0, t_gl + 0.2, Camera(target=(-16, -21, 0), dist=80, tilt=30, azim=-6, fov=26))
    cam.to(t_pc - 0.3, t_pc + 1.0, Camera(target=(0, -1, 0), dist=136, tilt=24, azim=8, fov=24))
    cam.to(nails.placed[0] - 0.8, nails.placed[0], Camera(target=((shown[0][0] + shown[1][0]) / 2, Y0 + 4, 1), dist=60, tilt=36, azim=10, fov=25))
    cam.to(nails.placed[2] - 0.4, nails.placed[2] + 0.4, Camera(target=((shown[2][0] + shown[3][0]) / 2, Y0 + 4, 1), dist=60, tilt=36, azim=-8, fov=25))
    cam.to(b_res.t0 - 0.2, b_res.t0 + 1.6, Camera(target=(0, 6, 0), dist=112, tilt=8, fov=24))
    cam.to(b_res.at(1) - 0.3, b_res.at(1) + 2.0, Camera(target=(-10, 6, 1), dist=68, tilt=44, azim=-32, fov=28))

    jambs = merge([box(X0 - 4.5, Y0, X0 - 0.05, Y1, 0, 2.8, mat=mat("box_paint"), bevel=0.4, obj=6, bottom=False),
                   box(X1 + 0.05, Y0, X1 + 4.5, Y1, 0, 2.8, mat=mat("box_paint"), bevel=0.4, obj=7, bottom=False),
                   box(X0 - 4.5, Y1 + 0.05, X1 + 4.5, Y1 + 3.0, 0, 2.8, mat=mat("box_paint"), bevel=0.4, obj=8,
                       bottom=False)])

    def frame(t):
        objs = [ground("wall_cool"), jambs,
                # the slats are sawn and glued on a workbench below the wall section
                box(-95, -75, 95, Y0 - 2.6, -0.5, 0.03, mat=mat("bench"), bevel=0.3, obj=2, bottom=False, flags=1)]
        if t < b_cut.t0 - 0.05:
            for k in range(6):
                u = seg(t, b_in.t0 + 0.1 + 0.16 * k, b_in.t0 + 0.55 + 0.16 * k, ease_out)
                leave = seg(t, b_cut.t0 - 0.9 + 0.05 * k, b_cut.t0 - 0.2 + 0.05 * k)
                p = slats[k]
                objs.append(p.at((by_eye[k] + SW / 2 + 0.0, (Y0 + Y1) / 2 - 50 * (1 - u) - 70 * leave, 0, math.pi / 2, 0)))
        else:
            for i in range(6):
                r, k = divmod(i, 3)
                if t < splits[i]:
                    continue
                objs.append(slats[i].at(tracks[i].at(t)))
            for r, y in enumerate(stocks_y):
                slide = (1 - seg(t, b_cut.t0, b_cut.t0 + 0.9, ease_out)) * -100
                done = sum(1 for k in range(3) if t >= splits[r * 3 + k])
                if done < 3:
                    u0 = done * (SH + KERF)
                    rest = Piece([(u0, -SW / 2), (length, -SW / 2), (length, SW / 2), (u0, SW / 2)], 0, T, "walnut", 70 + r,
                                 centre=((u0 + length) / 2, 0))
                    objs.append(rest.at((sx0 + (u0 + length) / 2 + slide, y, 0, 0, 0)))
                else:
                    away = seg(t, b_en.t0 + 0.1, b_en.t0 + 1.0)
                    if away < 1:
                        objs.append(offcuts[r].at((sx0 + (offcut_u + length) / 2 + 30 * away, y, 0, 0, 0)))
        # glue: a zigzag on each waiting slat, carried round to its hidden face
        for j, i in enumerate((2, 3, 4, 5)):
            u = seg(t, glue_t[j], glue_t[j] + 0.45, lambda v: clamp01(v))
            if u <= 0:
                continue
            R, off = slats[i].matrix(tracks[i].at(t))
            c = slats[i].c
            pts = [c + np.array([-11.5 + 23.0 * k / 36, 1.3 * math.sin(k / 36 * math.pi * 9), T / 2 + 0.06])
                   for k in range(int(36 * u) + 1)]
            world = [R @ p + off for p in pts]
            objs += [rod(a, b, 0.2, mat("glue_wet"), seg=6, obj=960) for a, b in zip(world, world[1:])]
            if u < 1:
                tip = world[-1]
                objs.append(props.glue_bottle(tuple(tip + np.array([0, 0, 0.2]))))
        objs += pen.marks(t)
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        # tape: first along the bottom, then tilted until it reads 70
        if t_tape <= t < b_pl.t0 + 0.3:
            reach = seg(t, t_tape, t_tape + 1.2)
            tilt = ANG * seg(t, t_tilt + 0.2, t_tilt + 2.2)
            ln = 67.0 / math.cos(tilt)
            end = (X0 + ln * math.cos(tilt), YT + ln * math.sin(tilt))
            lift = T + 0.04
            out = seg(t, b_pl.t0 - 0.1, b_pl.t0 + 0.3) * 40
            objs.append(props.tape((X0, YT - out), (end[0], end[1] - out), z=lift if tilt < 0.01 else T + 0.04,
                                   reach=reach, case=True))
        # straightedge for the plumb lines
        if t_pl <= t < t_pl + 4 * dur:
            k = min(int((t - t_pl) / dur), 3)
            x = marks[k][0]
            prev = marks[max(k - 1, 0)][0] if k else x - 14
            u = seg(t, t_pl + k * dur, t_pl + k * dur + 0.3)
            xx = float(lerp(prev, x, u))
            objs.append(props.set_square(xx - 0.1, Y0 - 0.5, 0.05, rz=math.pi / 2, obj=802))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        objs += nails.meshes(t)
        for i, (px, py) in enumerate(unshown):
            if t >= t_rest + 0.09 * i:
                objs.append(disc((px, py, T + 0.02), 0.40, mat("tool_black"), obj=971))
                objs.append(disc((px, py, T + 0.04), 0.29, mat("nail_steel"), obj=970))

        ov = chrome(S, t, 5, data["title"], data["tools"])
        ov += nails.rings(t)
        a = pulse(t, b_in.t0 + 2.2, b_cut.t0 - 0.8, 0.3)
        if a:
            gaps = ["6.1", "10.9", "7.4", "10.2", "7.4"]
            for k in range(5):
                xa, xb = by_eye[k] + SW, by_eye[k + 1]
                ov.append(("dim", (xa, Y0 + 9, T), (xb, Y0 + 9, T), gaps[k], a, 0))
            ov.append(("badge", (0, Y1 + 5.0, 3), "cross", a))
        a = pulse(t, b_cut.t0 + 1.8, t_c + 0.6, 0.3)
        if a:
            ov.append(("pill", (sx0 + offcut_u - 8.0, -10.0, T), "WASTE", "red", a))
        a = pulse(t, t_end0 + 3.4, b_tp.t0 + 0.6, 0.3)
        if a:
            for x in (X0 + SW / 2, X1 - SW / 2):
                ov.append(("ring", (x, (Y0 + Y1) / 2, T), 70, a))
        a = pulse(t, t_tilt + 2.3, b_tk.t0 + 1.2, 0.3)
        if a:
            e = tape_pt(70.0)
            ov.append(("ring", (e[0], e[1], T), 40, a))
            ov.append(("pill", (e[0] - 6, e[1] + 6.5, T), "reads 70", "accent", a))
        a = pulse(t, b_tk.at(0) + 1.0, t_tk + 0.6, 0.3)
        if a:
            ov.append(("pill", (1250, 1010), "6 slats = 5 spaces      70 ÷ 5 = 14", "dark", a))
        for k in range(5):
            a = pulse(t, t_tk + k * 1.25 + 0.3, b_pl.t0, 0.25)
            if a:
                e = tape_pt(14.0 * (k + 1))
                ov.append(("num", (e[0], e[1] + 4.6, T), str(14 * (k + 1)), a))
        a = pulse(t, b_res.t0 + 0.6, b_res.at(1) - 0.2, 0.3)
        if a:
            for k in range(5):
                ov.append(("dim", (LEFTS[k] + SW, Y0 + 8 + 3.0, T), (LEFTS[k + 1], Y0 + 8 + 3.0, T), "8.4", a, 0))
            ov.append(("badge", (0, Y1 + 5.0, 3), "check", a))
        a = pulse(t, b_res.at(1) + 1.8, b_res.t1 - 0.2, 0.3)
        if a:
            ov.append(("dim", (LEFTS[1], Y0 - 0.5, T), (LEFTS[2], Y0 - 0.5, T), "one step", a, 30))
            ov.append(("dim", (LEFTS[2], Y0 - 0.5, T), (LEFTS[3], Y0 - 0.5, T), "one step", a, 30))
        return objs, cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, 0, 0), radius=66))
