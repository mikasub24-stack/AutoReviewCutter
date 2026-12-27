"""Trick 3: scribe a board to a wavy wall with a washer."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, material, prism, ribbon, PLASTER, srgb, VERT
import props
from common import Schedule, CamTrack, Pen, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01, polyline_part
from film import Piece, Scene, chrome, ground, setup
from script import TIPS

T = 1.8
D_OFF = 2.2                 # washer centre to edge
BY0, BY1 = -30.0, 0.0
BX0, BX1 = -31.0, 31.0


def wall_y(x):
    return 6.0 + 0.56 * np.sin(x / 6.0 + 0.4) + 0.27 * np.sin(x / 2.7 + 1.9)


XS = np.linspace(BX0, BX1, 250)
EDGE = float(wall_y(XS).min())          # the board edge once it touches the biggest bump


def build():
    setup()
    data = TIPS[2]
    S = Schedule(data, minimum={"intro": 9.0, "touch": 7.0, "gap": 6.5, "washer": 7.0, "trace": 11.0, "x": 7.0,
                                "cut": 10.0, "push": 6.0, "result": 10.0})
    sfx = []
    b_in, b_to, b_gap, b_wa = S["intro"], S["touch"], S["gap"], S["washer"]
    b_tr, b_x, b_cut, b_push, b_res = S["trace"], S["x"], S["cut"], S["push"], S["result"]
    material("old_wall", PLASTER, srgb(226, 216, 198), fiber=0.07, pore=0.10, rough=0.95, f0=0.0)   # old painted plaster

    e = EDGE
    line = [(float(x), float(wall_y(x) - D_OFF)) for x in XS]
    board = Piece([(BX0, e - 22), (BX1, e - 22), (BX1, e), (BX0, e)], 0, T, "maple", 40, centre=(0, 0))
    keep = Piece([(BX0, e - 22), (BX1, e - 22)] + [p for p in line[::-1]], 0, T, "maple", 40, centre=(0, 0))
    wtop = [(float(x), float(wall_y(x) - D_OFF + 0.22)) for x in XS]
    waste = Piece(wtop + [(BX1, e), (BX0, e)], 0, T, "maple", 41, centre=(0, e - 1.0))

    t_in = b_in.t0 + 2.6
    tr = Track(0.0, -48.0, 0.0)
    tr.to(t_in, t_in + 2.0, y=-3.4)
    tr.to(b_to.t0 + 0.5, b_to.t0 + 2.6, y=0.0, how="ease")
    sfx += [(t_in, "slide", 1.8), (b_to.t0 + 0.5, "slide", 1.8), (b_to.t0 + 2.6, "tap", 1.0)]

    z_top = T + 0.015
    pen = Pen(sfx, yaw=2.2 - (math.pi / 2 if VERT else 0))    # in the Short too, the arm keeps clear of the wall
    t_tr0 = b_tr.at(0) + 2.0
    t_tr1 = max(t_tr0 + 6.0, b_tr.end(-1) - 0.2)
    pen.draw(t_tr0, t_tr1, line, z_top, width=0.16, until=b_push.t0)
    sfx.append((t_tr0, "roll", t_tr1 - t_tr0))
    x_marks = []
    for x in (-20.0, -2.0, 17.0):
        xs = np.linspace(x - 3, x + 3, 80)
        x_best = float(xs[np.argmin(wall_y(xs))])
        x_best = max(x - 2.5, min(x + 2.5, x_best))
        lo, hi = float(wall_y(x_best) - D_OFF), e
        x_marks.append((x_best, (lo + hi) / 2, min(0.85, (hi - lo) / 2 - 0.08)))
    for i, (x, y, r) in enumerate(x_marks):
        t0 = b_x.t0 + 1.0 + i * 1.4
        pen.cross(t0, t0 + 0.9, (x, y), z_top, r=max(r, 0.55), width=0.24, until=b_cut.t1 - 1.85)

    D_CUT = 13.0                              # pull the board clear of the wall before sawing it
    tr.to(b_cut.t0 + 0.05, b_cut.t0 + 0.95, y=-D_CUT)
    sfx.append((b_cut.t0 + 0.05, "slide", 0.9))
    t_j0, t_j1 = b_cut.t0 + 1.5, b_cut.t1 - 2.0
    sfx.append((t_j0, "jigsaw", t_j1 - t_j0))
    split = t_j1
    sfx.append((split, "crack", 0.5))
    tk = Track(0.0, -D_CUT, 0.0)
    tk.to(b_push.t0 + 0.8, b_push.t0 + 2.6, y=D_OFF, how="ease")
    sfx += [(b_push.t0 + 0.8, "slide", 1.7), (b_push.t0 + 2.6, "snap", 1.0), (b_res.t0 + 0.4, "ding", 1.0)]

    carry = Carry(yaw=1.75, away=(10.0, -26.0, 12.0))
    carry.hold(t_in, t_in + 2.0, ShiftTrack(tr, 14.0, -13.0), dz=T + 0.1, pose="flat")
    carry.hold(b_to.t0 + 0.5, b_to.t0 + 2.7, ShiftTrack(tr, 14.0, -13.0), dz=T + 0.1, pose="flat")
    carry.hold(b_cut.t0 + 0.05, b_cut.t0 + 0.95, ShiftTrack(tr, 14.0, -13.0), dz=T + 0.1, pose="flat")
    carry.hold(b_push.t0 + 0.8, b_push.t0 + 2.7, ShiftTrack(tk, 14.0, -13.0), dz=T + 0.1, pose="flat")

    wide = Camera(target=(0, -4, 0), dist=136, tilt=22, fov=24)
    cam = CamTrack(Camera(target=(-14, 4, 0), dist=60, tilt=38, azim=-30, fov=28))
    cam.to(b_in.t0 + 0.8, b_in.t0 + 3.0, wide)
    xt = np.linspace(-26, 26, 500)
    x_touch = float(xt[np.argmin(wall_y(xt))])          # where the board first meets the wall: keep it in shot
    cam.to(b_to.t0 + 2.2, b_to.t0 + 4.0, Camera(target=(x_touch - 11, 3, 0), dist=72, tilt=14, fov=24))
    cam.to(b_gap.t0, b_gap.t0 + 1.4, Camera(target=(6, 4, 0), dist=56, tilt=16, azim=8, fov=24))
    cam.to(b_wa.t0, b_wa.t0 + 1.6, Camera(target=(-24, 2, 1), dist=54, tilt=34, azim=-18, fov=26))
    cam.to(t_tr0 - 0.6, t_tr0 + 0.4, Camera(target=(-19, 2, 1), dist=62, tilt=32, azim=-12, fov=26))
    cam.to(t_tr0 + 0.8, t_tr1, Camera(target=(21, 2, 1), dist=62, tilt=32, azim=12, fov=26))
    cam.to(t_tr1 + 0.3, b_x.t0 + 0.8, Camera(target=(0, -1, 0), dist=104, tilt=14, fov=24))
    cam.to(b_x.t0 + 0.8, b_x.t1 - 0.5, Camera(target=(3, 2, 0), dist=80, tilt=16, fov=24))
    cam.to(b_cut.t0 - 0.2, b_cut.t0 + 1.2, Camera(target=(-20, -14, 1), dist=72, tilt=38, azim=-16, fov=26))
    cam.to(t_j0 + 0.6, t_j1, Camera(target=(20, -14, 1), dist=72, tilt=38, azim=16, fov=26))
    cam.to(b_push.t0, b_push.t0 + 1.0, wide)
    cam.to(b_res.t0, b_res.t0 + 2.4, Camera(target=(-22, 6, 1), dist=48, tilt=36, azim=-28, fov=26))
    cam.to(b_res.t0 + 2.6, b_res.t0 + 7.0, Camera(target=(22, 6, 1), dist=48, tilt=36, azim=24, fov=26))
    cam.to(b_res.t0 + 7.2, b_res.t0 + 8.8, wide)

    wall_poly = [(float(x), float(wall_y(x))) for x in np.linspace(-70, 70, 560)] + [(70, 60), (-70, 60)]
    wall_mesh = prism(wall_poly, 0, 46.0, mat=mat("old_wall"), bevel=0.25, obj=5, bottom=False, smooth_deg=50, flags=1)

    def washer_x(t):
        u = clamp01((t - t_tr0) / (t_tr1 - t_tr0))
        u = ease(u) * 0.3 + u * 0.7
        pts = np.array(line)
        d = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        acc = np.concatenate([[0], np.cumsum(d)])
        return float(np.interp(u * acc[-1], acc, pts[:, 0]))

    def frame(t):
        objs = [ground("bench"), wall_mesh]
        if t < split:
            objs.append(board.at((0, tr.at(t)[1], 0, 0, 0)))
        else:
            objs.append(keep.at((0, tk.at(t)[1], 0, 0, 0)))
            u = seg(t, split + 0.15, split + 1.5)
            if u < 1:
                objs.append(waste.at((0, e - 1.0 - D_CUT - 9 * u, 0.3 + 9 * math.sin(math.pi * u * 0.8), -0.25 * u, 0)))
        # pencil work moves with the board it is drawn on
        slid = float(tr.at(t)[1]) if t >= b_cut.t0 else 0.0
        marks = pen.marks(t)
        if slid:
            marks = [m.xform(np.eye(3), (0, slid, 0)) for m in marks]
        objs += marks
        # washer
        if b_wa.t0 + 0.6 <= t < t_tr1 + 0.9:
            x = washer_x(t)
            drop = (1 - seg(t, b_wa.t0 + 0.8, b_wa.t0 + 1.8)) * 8
            move = seg(t, t_tr0 - 1.6, t_tr0 - 0.6)
            cx = float(lerp(-26.0, BX0, move)) if t < t_tr0 else x
            cy = float(wall_y(cx)) - D_OFF - (1 - move) * 5.0 if t < t_tr0 else float(wall_y(cx)) - D_OFF
            up = seg(t, t_tr1 + 0.2, t_tr1 + 0.9) * 10
            objs.append(props.washer((cx, cy, T + 0.02 + drop + up), outer=D_OFF, inner=0.72, t=0.35))
        # jigsaw along the line
        if t_j0 - 0.6 <= t < t_j1 + 0.6:
            u = clamp01((t - t_j0) / (t_j1 - t_j0))
            pts = np.array(line)
            i = min(int(u * (len(pts) - 1)), len(pts) - 2)
            f = u * (len(pts) - 1) - i
            pos = pts[i] * (1 - f) + pts[i + 1] * f
            d = pts[min(i + 6, len(pts) - 1)] - pts[max(i - 6, 0)]
            heading = math.atan2(d[1], d[0])
            enter = (1 - seg(t, t_j0 - 0.6, t_j0))
            leave = seg(t, t_j1, t_j1 + 0.6)
            pos = pos + np.array([-14.0 * enter + 14.0 * leave, -10.0 * (enter + leave) - D_CUT])
            if t_j0 < t < t_j1:
                cut_part = polyline_part(np.concatenate([pts, np.zeros((len(pts), 1))], axis=1), u)[:, :2]
                k = ribbon([(x, y + 0.11 - D_CUT) for x, y in cut_part], 0.22, mat("hole"), z=T + 0.02, obj=951)
                if k is not None:
                    objs.append(k)
                dst = props.dust(33, (pos[0] - 1.0, pos[1] - 1.0), 1.2, T, n=40, age=u * 3)
                if dst is not None:
                    objs.append(dst)
            bob = 0.12 * math.sin(t * 55) if t_j0 < t < t_j1 else 0
            objs.append(props.jigsaw(pos, heading, T + 0.05 + 6 * (enter + leave), hand_yaw=2.0, bob=bob))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))

        ov = chrome(S, t, 3, data["title"], data["tools"])
        a = pulse(t, b_in.at(1) + 0.4, b_to.t0 + 0.3, 0.3)
        if a:
            ov.append(("badge", (-27.0, 9.0, 5.5), "cross", a))
            for gx in (-14.0, 3.0, 23.0):
                y0 = tr.at(t)[1] + e
                ov.append(("seg", [(gx, y0, T), (gx, float(wall_y(gx)), T)], (220, 58, 48), 9, a, None))
        a = pulse(t, b_to.t0 + 2.6, b_gap.t0 + 0.2, 0.3)
        if a:
            xs = np.linspace(-26, 26, 500)
            xm = float(xs[np.argmin(wall_y(xs))])
            ov.append(("ring", (xm, e, T), 44, a))
            ov.append(("pill", (xm + 1, e - 6, T), "touches here", "dark", a))
        xs = np.linspace(-10, 22, 500)
        xg = float(xs[np.argmax(wall_y(xs))])
        a = pulse(t, b_gap.at(0) + 0.8, b_wa.t0 + 0.2, 0.3)
        if a:
            ov.append(("dim", (xg, e, T), (xg, float(wall_y(xg)), T), "gap 1.5 cm", a, 74))
        a = pulse(t, b_wa.t0 + 2.2, t_tr0 - 1.6, 0.3)
        if a:
            cx, cy = -26.0, float(wall_y(-26.0)) - D_OFF - 5.0
            ov.append(("dim", (cx, cy, T + 0.4), (cx + D_OFF, cy, T + 0.4), "2.2 cm", a, 92))
            ov.append(("pill", (cx + 2, cy - 7.5, T), "2.2 cm  >  1.5 cm gap", "dark", a))
        a = pulse(t, b_x.t0 + 3.6, b_cut.t0 + 0.4, 0.3)
        if a:
            ov.append(("pill", (-10.0, e + 5.0, T + 3), "WASTE", "red", a))
            ov.append(("arrow", (-10.0, e + 4.0, T + 3), (-4.0, e - 0.6, T), 0.25, a))
        a = pulse(t, b_res.t0 + 0.4, b_res.t0 + 5.5, 0.3)
        if a:
            ov.append(("badge", (0.0, 11.0, 5.5), "check", a))
        return objs, cam.at(t), ov

    corners = [(float(x), float(wall_y(x))) for x in np.linspace(-48, 48, 9)]
    walls = [(*a, *b) for a, b in zip(corners, corners[1:])]
    return Scene(S, frame, sfx, Light(sun=(-0.54, -0.42, 0.73), center=(0, -2, 0), radius=62, walls=walls))


class ShiftTrack:
    def __init__(self, track, dx, dy):
        self.track, self.dx, self.dy = track, dx, dy

    def at(self, t):
        v = self.track.at(t).copy()
        v[0] += self.dx
        v[1] += self.dy
        return v
