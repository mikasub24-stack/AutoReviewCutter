"""Trick 10: bend solid wood around a corner with saw kerfs."""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, box, ribbon, rot_x, rot_z, disc, rod
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out, clamp01
from film import Scene, chrome, ground, setup, wood
from script import TIPS

TK = 2.0                      # board thickness
WD = 7.0                      # board width
SKIN = 0.3
KERF = 0.3
STEP = math.radians(10.0)     # each slot closes by this much
NS = 9
SP = 2.07                     # slot spacing
U0 = 30.0
US = [U0 + SP * i for i in range(NS)]
LN = US[-1] + 15.0
X0, Y0 = -34.0, 9.0           # standing: inner face of the straight part
FY = -15.0                    # lying flat on the bench
RAD = 10.0                    # radius of the corner
PIVOT_V = TK - SKIN / 2
CX = X0 + U0 - SP / 2


def rotz4(ang, pivot):
    R = rot_z(ang)
    M = np.eye(4)
    M[:3, :3] = R
    p = np.array(pivot, float)
    M[:3, 3] = p - R @ p
    return M


def build():
    setup()
    data = TIPS[9]
    S = Schedule(data, minimum={"intro": 9.0, "test": 12.0, "radius": 8.0, "bend": 11.0, "slots": 10.0, "wrap": 17.0,
                                "result": 12.0})
    sfx = []
    b_in, b_te, b_ra, b_be = S["intro"], S["test"], S["radius"], S["bend"]
    b_sl, b_wr, b_res = S["slots"], S["wrap"], S["result"]
    wood("bend", (206, 156, 102), (146, 94, 54), seed=16.0, spacing=0.6)

    cuts_u = US
    saw = Saw(sfx)
    cut_done = {}
    t_c0 = b_te.t0 + 1.2
    t_c1 = max(t_c0 + 3.0, b_te.at(1) + 2.0)      # one test cut, down to the depth stop
    saw.stop = TK - SKIN

    def flat_pt(u, w=0.0):
        return (X0 + u, FY - WD / 2 + w)

    saw.cut(t_c0, t_c1, (X0 + US[0], FY - WD / 2 - 0.4), (X0 + US[0], FY + WD / 2 + 0.4), TK, SKIN,
            until=t_c1, width=KERF)
    cut_done[0] = t_c1
    t_s = b_sl.t0 + 0.8
    span = (b_sl.t1 - 0.5 - t_s) / 8
    for i in range(1, NS):
        t0 = t_s + (i - 1) * span
        saw.cut(t0, t0 + span * 0.85, (X0 + US[i], FY - WD / 2 - 0.4), (X0 + US[i], FY + WD / 2 + 0.4), TK, SKIN,
                until=t0 + span * 0.85, width=KERF)
        cut_done[i] = t0 + span * 0.85

    # alpha: -pi/2 lying flat (slots up), 0 standing on edge
    alpha = Track(0, 0, 0, -math.pi / 2)
    t_up = b_ra.t0 + 0.4
    alpha.to(t_up, t_up + 1.3, rz=0.0, y=1.0)
    t_down = b_sl.t0 - 0.9
    alpha.to(t_down, t_down + 0.9, rz=-math.pi / 2, y=0.0)
    t_up2 = b_wr.t0 + 3.6
    alpha.to(t_up2, t_up2 + 1.3, rz=0.0, y=1.0)
    sfx += [(t_up, "whoosh", 0.8), (t_down, "whoosh", 0.8), (t_up2, "whoosh", 0.8)]

    pen = Pen(sfx)
    mark_u = US[0] + 12.0
    t_mark = b_ra.t0 + 4.2
    pen.dot(t_mark, t_mark + 0.9, (X0 + mark_u, Y0 - 0.7), 0.012, r=0.45, until=b_sl.t0 - 0.5)

    t_b0 = b_be.t0 + 1.8
    t_b1 = t_b0 + 2.2
    t_unbend = b_be.t1 - 1.4
    t_w0 = t_up2 + 2.0
    t_w1 = b_wr.t1 - 6.4
    sfx += [(t_b0, "creak", 2.0), (t_w0, "creak", t_w1 - t_w0), (t_w1, "snap", 0.8), (b_res.t0 + 0.3, "ding", 1.0),
            (b_wr.t0 + 0.8, "squeeze", 2.2)]
    pins_u = [6.0, 14.0, 22.0, LN - 9.0, LN - 3.0]

    def progress(i, t):
        """How far slot i has closed (0..1)."""
        if t >= t_w0:
            x = (t - t_w0) / (t_w1 - t_w0) * (NS + 1.0)
            return ease((x - i) / 2.0)
        if i == 0:
            return ease((t - t_b0) / (t_b1 - t_b0)) * (1 - ease((t - t_unbend) / 1.0))
        return 0.0

    def chain(t):
        """4x4 transform (standing frame) of every solid segment and web."""
        T = np.eye(4)
        segs, webs = [T], []
        for i in range(NS):
            phi = -STEP * progress(i, t)
            piv = (X0 + US[i], Y0 + PIVOT_V, 0)
            webs.append(T @ rotz4(phi / 2, piv))
            T = T @ rotz4(phi, piv)
            segs.append(T)
        return segs, webs

    def pose(t):
        """Flat (slots up) <-> standing: rotation about the long axis."""
        a = float(alpha.at(t)[3])
        u = float(alpha.at(t)[1])              # 0 flat, 1 standing
        R = rot_x(a)
        flat_t = np.array([X0, FY - WD / 2, TK])
        stand_t = np.array([X0, Y0, 0.0])
        c = np.array([0, TK / 2, WD / 2])
        cf = rot_x(-math.pi / 2) @ c + flat_t
        cs = c + stand_t
        centre = cf + (cs - cf) * u + np.array([0, 0, math.sin(math.pi * clamp01(u)) * 6])
        return R, centre - R @ c, u

    def board(t):
        cut = [i for i, td in cut_done.items() if t >= td]
        segs_tf, webs_tf = chain(t)
        R, off, u = pose(t)
        standing = u > 0.999
        solids = []
        x = 0.0
        for i in range(NS):
            if i in cut:
                solids.append((x, US[i] - KERF / 2, i))
                x = US[i] + KERF / 2
        solids.append((x, LN, None))
        out = []

        def add(mesh, M):
            if standing:
                return mesh.xform(M[:3, :3], M[:3, 3])
            return mesh.xform(R, off)

        for a, b, nxt in solids:
            m = prism([(a, 0), (b, 0), (b, TK), (a, TK)], 0.0, WD, mat=mat("bend"), bevel=0.07, obj=150)
            if standing:
                k = sum(1 for i in range(NS) if US[i] < (a + b) / 2)
                m = m.xform(None, (X0, Y0, 0))
                out.append(add(m, segs_tf[k]))
            else:
                out.append(add(m, None))
        for i in cut:
            a, b = US[i] - KERF / 2 - 0.02, US[i] + KERF / 2 + 0.02
            m = prism([(a, TK - SKIN), (b, TK - SKIN), (b, TK), (a, TK)], 0.0, WD, mat=mat("bend"), bevel=0.0, obj=150)
            if standing:
                out.append(add(m.xform(None, (X0, Y0, 0)), webs_tf[i]))
            else:
                out.append(add(m, None))
        return out, segs_tf

    def std_point(segs_tf, u, v, w):
        k = sum(1 for i in range(NS) if US[i] < u)
        p = np.array([X0 + u, Y0 + v, w, 1.0])
        return (segs_tf[k] @ p)[:3]

    # the pins: three are hammered in where you can watch, then the rest follow
    tf_end, _ = chain(t_w1 + 0.3)
    faces = [(pu, w) for pu in pins_u for w in (WD - 1.8, 1.8)]
    shown = [(pu, WD - 1.8) for pu in pins_u[:3]]
    spots = [std_point(tf_end, pu, TK, w) for pu, w in shown]
    outward = [std_point(tf_end, pu, TK + 1.0, w) - std_point(tf_end, pu, TK, w) for pu, w in shown]
    nails = props.Nailing(sfx, spots, t_w1 + 1.2, strikes=2, gap=0.32, move=0.34, axes=outward, grip=(1.0, 0.0, 0.55),
                          proud=2.8)
    unshown = [f for f in faces if f not in shown]
    t_rest = nails.end + 0.1
    sfx += [(t_rest + 0.1 * i, "tap", 0.5) for i in range(0, len(unshown), 2)]

    # the corner the board wraps around
    arc = [(CX + (RAD - 0.06) * math.cos(a), Y0 - RAD + (RAD - 0.06) * math.sin(a))
           for a in np.linspace(math.pi / 2, 0, 40)]
    form = [(-90, Y0 - 0.06)] + arc + [(CX + RAD - 0.06, -70), (-90, -70)]
    form_mesh = prism(form, 0, 7.6, mat=mat("box_paint"), bevel=0.3, obj=9, bottom=False, smooth_deg=40)

    carry = Carry(yaw=2.0, away=(18.0, -18.0, 16.0))

    class Tail:
        def __init__(self, u_at):
            self.u = u_at

        def at(self, t):
            segs_tf, _ = chain(t)
            p = std_point(segs_tf, self.u, TK + 0.2, WD)
            return np.array([p[0], p[1], 0, 0, 0])

    carry.hold(t_b0 - 0.2, t_unbend + 1.0, Tail(US[0] + 17.0), dz=WD - 0.1, pose="flat", yaw=3.6)
    carry.hold(t_w0 - 0.2, t_w1 + 0.2, Tail(LN - 4.0), dz=WD - 0.1, pose="flat", yaw=2.7)

    wide = Camera(target=(0, -2, 2), dist=134, tilt=26, fov=24)
    cam = CamTrack(Camera(target=(CX + 8, 4, 4), dist=58, tilt=40, azim=28, fov=28))
    cam.to(b_in.t0 + 1.2, b_in.t1 - 0.8, Camera(target=(0, -6, 2), dist=130, tilt=30, azim=-10, fov=24))
    cam.to(b_te.t0, b_te.t0 + 1.2, Camera(target=(X0 + US[0] + 1, FY, 2), dist=58, tilt=38, azim=-16, fov=26))
    cam.to(t_c1 + 0.2, t_c1 + 1.4, Camera(target=(X0 + US[0] + 1, FY, 2), dist=44, tilt=52, azim=4, fov=26))
    cam.to(t_up - 0.1, t_up + 1.6, Camera(target=(X0 + US[0] + 6, Y0 - 2, 2), dist=70, tilt=12, fov=24))
    cam.to(t_b0 - 1.0, t_b0, Camera(target=(X0 + US[0] + 9, Y0 - 1, 4), dist=68, tilt=14, azim=4, fov=24))
    cam.to(b_sl.t0 - 0.9, b_sl.t0 + 0.6, Camera(target=(X0 + US[1], FY + 1, 2), dist=60, tilt=40, azim=-14, fov=26))
    cam.to(t_s + 1.2, b_sl.t1 - 0.6, Camera(target=(X0 + US[-1] - 3, FY + 1, 2), dist=56, tilt=42, azim=12, fov=26))
    cam.to(b_wr.t0, b_wr.t0 + 1.0, Camera(target=(X0 + US[4], FY, 2), dist=62, tilt=30, fov=26))
    cam.to(t_up2 - 0.2, t_up2 + 1.6, Camera(target=(CX + 2, -2, 3), dist=110, tilt=26, fov=24))
    cam.to(t_w0, t_w1 - 0.6, Camera(target=(CX + 7, 1, 5), dist=78, tilt=32, azim=18, fov=26))
    cam.to(t_w1 + 0.1, t_w1 + 1.3, Camera(target=(float(spots[0][0] + spots[1][0]) / 2, float(spots[0][1]), 4), dist=74, tilt=52, azim=162, fov=26))
    cam.to(nails.placed[2] - 0.5, nails.placed[2] + 0.3, Camera(target=(float(spots[2][0]), float(spots[2][1]), 4), dist=74, tilt=52, azim=188, fov=26))
    cam.to(t_rest, t_rest + 1.4, Camera(target=(CX + 2, -3, 3), dist=108, tilt=24, fov=24))
    cam.to(b_res.t0, b_res.t0 + 2.6, Camera(target=(CX + 8, 3, 5), dist=54, tilt=46, azim=34, fov=28))
    cam.to(b_res.t0 + 3.0, b_res.at(1) + 0.6, Camera(target=(CX + 7, 4, 7), dist=44, tilt=14, fov=28))
    cam.to(b_res.at(1) + 1.4, b_res.at(1) + 4.2, Camera(target=(-2, -6, 3), dist=132, tilt=36, azim=-22, fov=24))

    def frame(t):
        objs = [ground("bench")]
        R, off, u = pose(t)
        show_form = seg(t, t_up2 - 0.3, t_up2 + 0.4)
        intro_show = t < b_te.t0 - 0.2
        if show_form > 0:
            objs.append(form_mesh.xform(None, (-(1 - show_form) * 90, 0, 0)))
        if intro_show:
            # a finished curve as the promise, then back to the straight board
            objs = [ground("bench"), form_mesh]
            parts, _ = board_done()
            objs += parts
        else:
            parts, segs_tf = board(t)
            objs += parts
        objs += pen.marks(t)
        # the tape that sets out the radius from the test slot
        t_tp = b_ra.t0 + 2.3
        if t_tp <= t < t_mark + 1.8:
            reach = seg(t, t_tp, t_tp + 1.1) * (1 - seg(t, t_mark + 1.4, t_mark + 1.8))
            tm = props.tape((X0 + US[0], Y0 - 3.7), (X0 + mark_u, Y0 - 3.7), z=0.03, reach=reach, obj=830)
            if tm is not None:
                objs.append(tm)
        objs += saw.kerfs(t) if False else []
        objs.append(saw.mesh(t))
        # depth stop on the saw
        if b_te.at(1) <= t < t_c1 + 0.3:
            pass
        if b_wr.t0 + 0.8 <= t < b_wr.t0 + 3.2:
            k = clamp01((t - b_wr.t0 - 0.8) / 2.2) * (NS - 0.001)
            i = int(k)
            f = k - i
            for j in range(i + 1):
                v0, v1 = -WD / 2 + 0.6, -WD / 2 + 0.6 + (WD - 1.2) * (f if j == i else 1.0)
                objs.append(ribbon([(X0 + US[j], FY + v0), (X0 + US[j], FY + v1)], 0.24, mat("glue_wet"), z=TK + 0.02,
                                   obj=960))
            lift = 8 * (1 - seg(t, b_wr.t0 + 0.8, b_wr.t0 + 1.0)) + 12 * seg(t, b_wr.t0 + 3.0, b_wr.t0 + 3.2)
            objs.append(props.glue_bottle((X0 + US[i], FY - WD / 2 + 0.6 + (WD - 1.2) * f, TK + 0.1 + lift)))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        if not intro_show and t >= nails.placed[0] - 0.5:
            objs += nails.meshes(t)
            segs_tf, _ = chain(t)
            for i, (pu, w) in enumerate(unshown):
                if t >= t_rest + 0.1 * i:
                    a = std_point(segs_tf, pu, TK - 0.02, w)
                    b = std_point(segs_tf, pu, TK + 0.14, w)
                    objs.append(rod(a, b, 0.34, mat("nail_steel"), seg=12, obj=970))

        ov = chrome(S, t, 10, data["title"], data["tools"])
        if not intro_show:
            ov += nails.rings(t)
        a = pulse(t, t_c1 + 0.4, t_up, 0.3)
        if a:
            x = X0 + US[0]
            ov.append(("dim", (x + 1.2, FY - WD / 2, 0), (x + 1.2, FY - WD / 2, SKIN), " skin 3 mm", a, -90))
        a = pulse(t, b_te.at(1), t_c1 + 0.2, 0.3)
        if a:
            ov.append(("pill", (1300, 1010), "depth stop: every slot the same depth", "accent", a))
        a = pulse(t, b_ra.t0 + 2.0, b_sl.t0 - 1.0, 0.3)
        if a:
            ov.append(("dim", (X0 + US[0], Y0 + TK, WD), (X0 + mark_u, Y0 + TK, WD), "radius 12 cm", a, -54))
        a = pulse(t, t_mark + 0.6, t_b0, 0.25)
        if a:
            ov.append(("pill", (X0 + mark_u - 3.0, Y0 - 7.6, 0), "mark at 12 cm", "red", a))
        a = pulse(t, t_b1, t_unbend, 0.3)
        if a:
            segs_tf, _ = chain(t)
            p = std_point(segs_tf, mark_u, 0, 0)
            ov.append(("dim", (X0 + mark_u + 0.6, Y0, 0), (X0 + mark_u + 0.6, p[1], 0), "2.1 cm", a, -46))
        a = pulse(t, b_be.at(1) + 0.3, t_unbend + 0.4, 0.3)
        if a:
            ov.append(("pill", (1300, 1010), "that distance = your slot spacing", "accent", a))
        a = pulse(t, b_sl.t1 - 2.4, b_wr.t0 + 0.6, 0.3)
        if a:
            x = X0
            ov.append(("dim", (x + US[5], FY + WD / 2, TK), (x + US[6], FY + WD / 2, TK), "2.1", a, -44))
        a = pulse(t, b_res.t0 + 0.4, b_res.at(1), 0.3)
        if a:
            ov.append(("badge", (CX + 20.0, 14.0, 6), "check", a))
        return objs, cam.at(t), ov

    done_cache = {}

    def board_done():
        """The finished, fully bent board (shown in the introduction)."""
        if "m" not in done_cache:
            t = b_res.t0
            done_cache["m"] = board(t)
        return done_cache["m"]

    return Scene(S, frame, sfx, Light(center=(-2, -6, 0), radius=62))
