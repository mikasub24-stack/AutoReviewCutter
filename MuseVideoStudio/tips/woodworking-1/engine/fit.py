"""Mẹo mộc kiểu clip mẫu: một chỗ vướng thật (hốc tường, cột hộp, góc, bậc, khe sàn), thanh gỗ được
đo, kẻ ê ke, cắt, rồi từng miếng xoay / lật vào đúng chỗ đó cho khít.

Muse chỉ chọn mẫu chỗ vướng và số đo; mọi đường cắt và chỗ đặt từng miếng do hình học ở đây tính ra,
nên miếng cắt luôn khớp đúng chỗ vướng.

spec["fit"] = {"shape": niche|box|corner_in|corner_out|angle|step|gap, "width": 8, "a": 30, "b": 12,
               "angle": 120, "wood": "cherry"}
Bước (theo "op" của bước đầu tiên trong "do"): measure, mark, cut, fit, fix (tùy chọn).
"""
import math

import numpy as np

from scene import Camera, Light, merge, mat, prism, box, ribbon
import props
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease_out, clamp01
from film import Piece, Scene, chrome, ground, setup

SHAPES = ("niche", "box", "corner_in", "corner_out", "angle", "step", "gap")
FAR = 150.0          # thanh dài chạy ra ngoài khung hình hai đầu
WALL_H = 14.0
WALL_T = 60.0


def _num(x, d):
    try:
        v = float(x)
        return v if math.isfinite(v) else d
    except (TypeError, ValueError):
        return d


def _clamp(v, a, b):
    return max(a, min(b, v))


# ---------------------------------------------------------------- hình học
def path_of(shape, a, b, angle):
    """Đường mặt tường (đi từ trái sang phải, phòng ở bên phải chiều đi) và các khối tường."""
    blocks = []
    if shape == "niche":                     # hốc lõm vào tường: rộng a, sâu b
        P = [(-FAR, 0), (-a / 2, 0), (-a / 2, b), (a / 2, b), (a / 2, 0), (FAR, 0)]
        blocks = [[(-FAR - 40, 0), (-a / 2, 0), (-a / 2, WALL_T), (-FAR - 40, WALL_T)],
                  [(a / 2, 0), (FAR + 40, 0), (FAR + 40, WALL_T), (a / 2, WALL_T)],
                  [(-a / 2, b), (a / 2, b), (a / 2, WALL_T), (-a / 2, WALL_T)]]
    elif shape == "box":                     # hộp ốp ống / cột lồi ra phòng: rộng a, nhô b
        P = [(-FAR, 0), (-a / 2, 0), (-a / 2, -b), (a / 2, -b), (a / 2, 0), (FAR, 0)]
        blocks = [[(-FAR - 40, 0), (FAR + 40, 0), (FAR + 40, WALL_T), (-FAR - 40, WALL_T)],
                  [(-a / 2, -b), (a / 2, -b), (a / 2, 0.5), (-a / 2, 0.5)]]
    elif shape == "step":                    # tường lùi một bậc sâu b
        P = [(-FAR, 0), (0, 0), (0, -b), (FAR, -b)]
        blocks = [[(-FAR - 40, 0), (0.5, 0), (0.5, WALL_T), (-FAR - 40, WALL_T)],
                  [(0, -b), (FAR + 40, -b), (FAR + 40, WALL_T), (0, WALL_T)]]
    elif shape == "corner_out":              # góc lồi: tường rẽ lên
        P = [(-FAR, 0), (0, 0), (0, FAR)]
        blocks = [[(-FAR - 40, 0), (0, 0), (0, FAR + 40), (-FAR - 40, FAR + 40)]]
    else:                                    # corner_in / angle: góc trong, góc trong phòng là `angle`
        th = math.radians(_clamp(angle if shape == "angle" else 90.0, 60.0, 160.0))
        turn = math.pi - th                  # rẽ phải bao nhiêu
        d = (math.cos(-turn), math.sin(-turn))
        P = [(-FAR, 0), (0, 0), (FAR * d[0], FAR * d[1])]
        n2 = (-d[1], d[0])                   # bên trái chiều đi = phía tường
        blocks = [[(-FAR - 40, 0), (WALL_T, 0), (WALL_T, WALL_T), (-FAR - 40, WALL_T)],
                  [(0, 0), (FAR * d[0], FAR * d[1]), (FAR * d[0] + n2[0] * WALL_T, FAR * d[1] + n2[1] * WALL_T),
                   (n2[0] * WALL_T, n2[1] * WALL_T)]]
    return [np.array(p, float) for p in P], blocks


def _line_x(p, d, q, e):
    """Giao điểm hai đường p + s d và q + t e."""
    A = np.array([[d[0], -e[0]], [d[1], -e[1]]])
    if abs(np.linalg.det(A)) < 1e-9:
        return np.array(q, float)
    s, _ = np.linalg.solve(A, np.array(q) - np.array(p))
    return np.array(p) + s * np.array(d)


def trim_pieces(P, w):
    """Miếng nẹp cuối cùng dọc đường P (phía phòng, rộng w) với mối vát ở mỗi chỗ rẽ."""
    n = len(P) - 1
    D = [(P[i + 1] - P[i]) / np.linalg.norm(P[i + 1] - P[i]) for i in range(n)]
    N = [np.array((d[1], -d[0])) for d in D]                 # bên phải chiều đi = phía phòng
    Q = [P[0] + N[0] * w]
    for i in range(1, n):
        Q.append(_line_x(P[i - 1] + N[i - 1] * w, D[i - 1], P[i] + N[i] * w, D[i]))
    Q.append(P[n] + N[n - 1] * w)
    return [np.array([P[i], P[i + 1], Q[i + 1], Q[i]]) for i in range(n)], D, P, Q


def _refl(a, b):
    """Phép đối xứng qua đường thẳng qua a, b: (A, t) với x -> A x + t."""
    d = (np.array(b) - np.array(a)) / np.linalg.norm(np.array(b) - np.array(a))
    A = 2 * np.outer(d, d) - np.eye(2)
    return A, np.array(a) - A @ np.array(a)


def unfold(F, D, P, Q, h):
    """Trải các miếng về một thanh thẳng (rộng 2h, mép tường ở y = +h). G_i: thanh -> chỗ đặt."""
    ang = math.atan2(D[0][1], D[0][0])
    R0 = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    # mép tường y = +h, phòng y = -h
    A0 = R0
    t0 = P[0] - A0 @ np.array([0.0, h])
    G = [(A0, t0)]
    for i in range(len(F) - 1):
        # đối xứng qua trung trực của mối vát: giữ mối chung, lật miếng sau thành phần nối thẳng của thanh
        m_ = (np.array(P[i + 1]) + np.array(Q[i + 1])) / 2
        e_ = np.array(Q[i + 1]) - np.array(P[i + 1])
        Ar, tr = _refl(m_, m_ + np.array((-e_[1], e_[0])))
        A, t = G[-1]
        G.append((Ar @ A, Ar @ t + tr))
    S = []
    for (A, t), f in zip(G, F):
        Ai = np.linalg.inv(A)
        S.append(np.array([Ai @ (p - t) for p in f]))
    return S, G


def pose_of(A, t, c):
    """Tư thế (x, y, rz, rx) để Piece có tâm c (tọa độ thanh) nằm đúng chỗ G = (A, t)."""
    pos = A @ np.array(c) + t
    rz = math.atan2(A[1, 0], A[0, 0])
    rx = 0.0 if np.linalg.det(A) > 0 else math.pi
    return float(pos[0]), float(pos[1]), rz, rx


def gap_geometry(a, b, angle, w):
    """Khe sàn ở góc tường: ván lát chéo `angle` độ, hàng cuối chạm góc để lại khe; miếng điền = khe."""
    th = math.radians(_clamp(angle, 25.0, 65.0))
    d = np.array((math.cos(-th), math.sin(-th)))          # chiều ván: cắt chéo qua góc tường, khe là tam giác ở góc
    n = np.array((-d[1], d[0]))
    # tường trên y = 0 (khối y > 0) và tường phải x = 0 (khối x > 0); phòng ở x < 0, y < 0
    off = -_clamp(a, 2.0, 30.0)                             # mép dưới hàng cuối cách góc
    c0 = n * off                                             # đường mép dưới hàng: c0 + s d
    poly = []
    for p in (c0 - d * 300, c0 + d * 300, c0 + d * 300 + n * w * 2, c0 - d * 300 + n * w * 2):
        poly.append(p)
    band = np.array(poly)

    def clip(poly, k, sgn):                                 # giữ phần coord[k] * sgn <= 0
        out = []
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            fp, fq = p[k] * sgn, q[k] * sgn
            if fp <= 0:
                out.append(p)
            if (fp < 0) != (fq < 0) and abs(fq - fp) > 1e-9:
                u = fp / (fp - fq)
                out.append(p + (q - p) * u)
        return np.array(out)
    gap = clip(clip(band, 0, 1), 1, 1)
    blocks = [[(-FAR - 40, 0), (WALL_T, 0), (WALL_T, WALL_T), (-FAR - 40, WALL_T)],
              [(0, -FAR - 40), (WALL_T, -FAR - 40), (WALL_T, 0), (0, 0)]]
    return d, n, c0, gap, blocks


# ---------------------------------------------------------------- dựng mẹo
def build(tip):
    setup()
    spec = tip["spec"]
    fs = spec.get("fit") or {}
    shape = str(fs.get("shape") or "niche")
    shape = shape if shape in SHAPES else "niche"
    w = _clamp(_num(fs.get("width"), 8.0), 4.0, 14.0)
    h = w / 2
    T = 1.3
    a = _clamp(_num(fs.get("a"), 30.0), 8.0, 60.0)
    b = _clamp(_num(fs.get("b"), 12.0), 3.0, 30.0)
    angle = _num(fs.get("angle"), 120.0 if shape == "angle" else 45.0)
    wood = str(fs.get("wood") or "cherry")
    if wood not in ("cherry", "pine", "oak", "walnut", "maple", "teak"):
        wood = "cherry"
    steps = spec["steps"]
    keys = [k for k, _, _ in tip["beats"]]
    phase = {}
    for st in steps:
        ops = st.get("do") or []
        op = str(ops[0].get("op")) if ops else ""
        if op in ("measure", "mark", "cut", "fit", "fix") and op not in phase:
            phase[op] = st["key"]
    for need, alt in (("measure", 1), ("mark", 2), ("cut", 3), ("fit", 4)):
        if need not in phase and len(keys) > alt:
            phase[need] = keys[alt]
    minimum = {"intro": 9.0, phase["measure"]: 8.0, phase["mark"]: 12.0, phase["cut"]: 9.0, phase["fit"]: 12.0,
               "result": 9.0}
    if "fix" in phase:
        minimum[phase["fix"]] = 7.0
    S = Schedule(tip, minimum=minimum)
    sfx = []
    b_in, b_me, b_ma, b_cu, b_fi = S["intro"], S[phase["measure"]], S[phase["mark"]], S[phase["cut"]], S[phase["fit"]]
    b_fx = S[phase["fix"]] if "fix" in phase else None
    b_re = S["result"]

    if shape == "gap":
        if wood == "cherry":
            wood = "maple"
        return _build_gap(tip, S, sfx, a, b, angle, w, T, wood, b_in, b_me, b_ma, b_cu, b_fi, b_fx, b_re)

    P, blocks = path_of(shape, a, b, angle)
    F, D, P, Q = trim_pieces(P, w)
    S_, G = unfold(F, D, P, Q, h)
    n = len(F)
    # thanh gỗ nằm trên sàn phía trước, giữa các đường cắt ở x ~ 0
    cuts = []                                                  # (điểm mép phòng, điểm mép tường) trên thanh
    for i in range(n - 1):
        e = S_[i][1:3]                                          # cạnh P_{i+1}, Q_{i+1} của miếng i
        top, bot = (e[0], e[1]) if e[0][1] > e[1][1] else (e[1], e[0])
        cuts.append((bot, top))
    turns = []                                                 # góc giữa đường cắt và mép thanh, theo từng chỗ rẽ
    for i in range(n - 1):
        cr = D[i][0] * D[i + 1][1] - D[i][1] * D[i + 1][0]
        tr_ = math.degrees(math.atan2(abs(cr), D[i] @ D[i + 1]))
        turns.append(90.0 - tr_ / 2)
    xs = [c[0][0] for c in cuts] + [c[1][0] for c in cuts]
    mid = (min(xs) + max(xs)) / 2
    ext_y = max([abs(p[1]) for f in F[1:-1] for p in f] + [b, 10.0]) if n > 2 else max(b, 20.0)
    YB = -ext_y - 26.0                                          # thanh nằm trên sàn phía trước
    off = np.array((-mid, YB))
    Sw = [s + off for s in S_]
    Gw = [(A, t - A @ off) for A, t in G]                       # thanh đã dời -> chỗ đặt
    cuts_w = [(bt + off, tp + off) for bt, tp in cuts]
    cen = [tuple(s.mean(axis=0)) for s in Sw]
    pieces = [Piece(s, 0.0, T, wood, 20 + i, centre=c) for i, (s, c) in enumerate(zip(Sw, cen))]
    sx0, sx1 = min(s[:, 0].min() for s in Sw), max(s[:, 0].max() for s in Sw)
    stock = Piece([(sx0, YB - h), (sx1, YB - h), (sx1, YB + h), (sx0, YB + h)], 0.0, T, wood, 19, centre=(0.0, YB))
    home = [pose_of(A, t, c) for (A, t), c in zip(Gw, cen)]

    # ---- giới thiệu: thanh thẳng trượt dọc tường, vướng ở chỗ rẽ đầu tiên
    ti = b_in.at(0)
    slide_end = ti + 3.0
    lift_t0, lift_t1 = b_in.t1 - 2.2, b_in.t1 - 0.4
    d0 = D[0]
    seg0_end = P[1]
    # thanh đặt dọc đoạn đầu: tâm thanh ở P1 - d0 * (dài/2) dịch về phía phòng h
    stock_len = sx1 - sx0
    ang0 = math.atan2(d0[1], d0[0])
    nroom = np.array((d0[1], -d0[0]))

    def stock_on_wall(u):
        c = seg0_end - d0 * (stock_len / 2 + 0.05) + nroom * h - d0 * (1 - u) * 160
        return (float(c[0]), float(c[1]), 0.0, ang0, 0.0)

    # ---- tách và đặt từng miếng
    t_split = b_cu.t1 - 0.3
    tracks = [Track(c[0], c[1], 0, 0) for c in cen]
    spread = np.linspace(-1.5, 1.5, n)
    for i, tr in enumerate(tracks):
        tr.to(t_split, t_split + 0.5, x=cen[i][0] + spread[i] * 1.2)
    order = list(range(1, n - 1)) + [0, n - 1]                  # miếng giữa trước, hai đầu dài sau
    f0 = b_fi.t0 + 0.6
    room = max(0.9, (b_fi.t1 - 1.6 - f0) / max(1, len(order)))
    carry = Carry(yaw=2.35)
    move_t = []
    for k, i in enumerate(order):
        m0 = f0 + k * room
        m1 = m0 + room * 0.85
        x, y, rz, rx = home[i]
        near = np.array((x, y)) - np.array(cen[i]) * 0.0
        tracks[i].to(m0, m1, x=x, y=y, rz=rz, rx=rx, lift=6.0 if rx else 3.0)
        if 0 < i < n - 1:
            carry.hold(m0, m1, tracks[i], dz=T)
        move_t.append((i, m0, m1))
        sfx.append((m0, "whoosh", 0.6))
        sfx.append((m1, "tap", 0.8))
    t_close = b_fi.t1 - 1.0
    sfx.append((t_close, "snap", 1.0))

    # ---- đo, kẻ, cưa
    pen = Pen(sfx)
    inner = [(P[i], P[i + 1]) for i in range(1, n - 1)]          # các đoạn tường của chỗ vướng
    me0 = b_me.at(0) + 0.6
    mstep = max(1.2, (b_me.t1 - 0.6 - me0) / max(1, len(inner)))
    if inner:
        for k, (p0, p1) in enumerate(inner):
            pen.point(me0 + k * mstep, me0 + k * mstep + mstep * 0.8, [tuple(p0 + nroom * 0.0), tuple(p1)], WALL_H * 0.0 + 0.6,
                      hover=0.3)
    else:
        pen.point(me0, me0 + 2.0, [tuple(P[1] + (np.array(P[1]) - P[0]) * 0.0), tuple(P[1] + D[1] * 20)], 0.6, hover=0.3)
    z_top = T + 0.015
    tm = b_ma.at(0) + 0.8
    dstep = max(0.35, min(0.5, (b_ma.t1 - tm) * 0.3 / max(1, 2 * len(cuts_w))))
    k = 0
    for bt, tp in cuts_w:
        for p in (bt, tp):
            pen.dot(tm + k * dstep, tm + k * dstep + dstep * 0.95, (float(p[0]), float(p[1])), z_top, r=0.32,
                    ink="graphite", until=t_split)
            k += 1
    tl = tm + k * dstep + 0.3
    lstep = max(1.1, (b_ma.t1 - 0.3 - tl) / max(1, len(cuts_w)))
    line_t = []
    for j, (bt, tp) in enumerate(cuts_w):
        l0 = tl + j * lstep + 0.4
        line_t.append((l0, l0 + min(0.8, lstep - 0.5)))
        pen.draw(l0, l0 + min(0.8, lstep - 0.5), [tuple(bt), tuple(tp)], z_top, until=t_split)
    saw = Saw(sfx)
    sp = (b_cu.t1 - 0.5 - (b_cu.t0 + 0.6)) / max(1, len(cuts_w))
    for j, (bt, tp) in enumerate(cuts_w):
        c0 = b_cu.t0 + 0.6 + j * sp
        dd = (tp - bt) / np.linalg.norm(tp - bt)
        saw.cut(c0, c0 + sp - 0.3, tuple(bt - dd * 0.3), tuple(tp + dd * 0.3), T, -0.1, until=t_split, width=0.25)

    # ---- dán / ghim
    if b_fx is not None:
        joints = [tuple((P[i] + Q[i]) / 2) for i in range(1, n)]
        carry.press(b_fx.t0 + 0.6, b_fx.t0 + 0.6 + 0.7 * len(joints), [(x, y, T + 0.1) for x, y in joints])
        for k2 in range(len(joints)):
            sfx.append((b_fx.t0 + 0.9 + 0.7 * k2, "tap", 0.8))

    # ---- máy quay: nhìn từ trên xuống như clip mẫu
    span = max(a, b, 30.0)
    wide = Camera(target=(0, YB / 2 + 2, 0), dist=95 + span * 1.4, tilt=8, fov=24)
    cam = CamTrack(Camera(target=(-20, -6, 0), dist=80 + span, tilt=10, azim=-6, fov=24))
    cam.to(ti + 3.4, ti + 4.6, Camera(target=(float(P[1][0]), float(P[1][1]) - 4, 0), dist=70 + span * 0.8, tilt=10, fov=24))
    cam.to(lift_t0, lift_t1, wide)
    cam.to(b_ma.t0 - 0.2, b_ma.t0 + 1.0, Camera(target=(0, YB, 0), dist=70 + span * 0.9, tilt=8, fov=24))
    cam.to(b_cu.t0 - 0.2, b_cu.t0 + 0.8, Camera(target=(0, YB, 0), dist=72 + span * 0.9, tilt=12, azim=-4, fov=24))
    cam.to(b_fi.t0 - 0.2, b_fi.t0 + 1.0, wide)
    tgt = np.mean(np.array([p for f in F[1:-1] for p in f]), axis=0) if n > 2 else np.array(P[1])
    cam.to(t_close - 1.2, t_close, Camera(target=(float(tgt[0]), float(tgt[1]), 0), dist=70 + span * 0.9, tilt=10, fov=24))
    cam.to(b_re.t0 + 0.5, b_re.t0 + 2.5, Camera(target=(float(tgt[0]), float(tgt[1]), 0), dist=75 + span, tilt=26, azim=-16, fov=26))
    cam.to(b_re.at(1) - 0.2, b_re.t1 - 0.5, Camera(target=(float(tgt[0]), float(tgt[1]), 0), dist=80 + span, tilt=24, azim=14, fov=26))

    walls = [prism(blk, 0.0, WALL_H, mat=mat("wall"), bevel=0.3, obj=5 + k3) for k3, blk in enumerate(blocks)]
    tools = tip["tools"]

    def set_sq(t, objs):
        for j, (bt, tp) in enumerate(cuts_w):
            l0, l1 = line_t[j]
            s0, s1 = l0 - 0.45, l1 + 0.15
            if not (s0 <= t < s1):
                continue
            slide = (1 - seg(t, s0, s0 + 0.35)) * 12 + seg(t, s1 - 0.15, s1) * 12
            dx = tp[0] - bt[0]
            s = dx / (2 * h)
            Y = YB - h - 4.0
            if abs(abs(s) - 1) < 0.05:
                if s < 0:                                    # đường dốc xuống phải
                    c_ = (bt[0] + tp[0]) / 2
                    X = c_ - 0.42 - 18 - (Y - YB)
                    objs.append(props.set_square(X - slide, Y, T + 0.02))
                else:
                    c_ = (bt[0] + tp[0]) / 2
                    X = c_ + 0.42 + 18 + (Y - YB)
                    objs.append(props.set_square(X + slide, Y, T + 0.02, rz=math.pi / 2))
            else:                                            # góc khác 45: thước thép áp theo đường
                d_ = (tp - bt) / np.linalg.norm(tp - bt)
                nn = np.array((d_[1], -d_[0])) * 0.9
                p0, p1 = bt - d_ * 6 + nn + (slide, 0), tp + d_ * 6 + nn + (slide, 0)
                objs.append(ribbon([tuple(p0), tuple(p1)], 1.6, mat("steel"), z=T + 0.06, obj=801))

    def frame(t):
        objs = [ground("floor_oak")] + walls
        if t < t_split:
            if t < lift_t0:
                st = stock_on_wall(seg(t, ti + 0.3, slide_end, ease_out))
            else:
                u = seg(t, lift_t0, lift_t1)
                s0 = stock_on_wall(1.0)
                st = (lerp(s0[0], 0.0, u), lerp(s0[1], YB, u), math.sin(math.pi * u) * 10, lerp(s0[3], 0.0, u), 0.0)
            objs.append(stock.at(st))
        else:
            for i, p in enumerate(pieces):
                objs.append(p.at(tracks[i].at(t)))
        objs += pen.marks(t)
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        set_sq(t, objs)
        if b_me.at(0) + 0.3 <= t < b_me.t1:
            for k4, (p0, p1) in enumerate(inner[:3]):
                r_ = seg(t, me0 + k4 * mstep, me0 + k4 * mstep + 0.8)
                if r_ > 0:
                    objs.append(props.tape(tuple(p0 + nroom * 0.0 + (0, 0)), tuple(p1), z=0.6, reach=r_, case=False))
        ov = chrome(S, t, 1, tip["title"], tools)
        al = pulse(t, slide_end - 0.2, lift_t0, 0.25)
        if al:
            ov.append(("badge", (float(P[1][0]) - 2, float(P[1][1]) - h - 2, 1.0), "cross", al))
        for k4, (p0, p1) in enumerate(inner):
            al = pulse(t, me0 + k4 * mstep + 0.6, b_ma.t0 + 0.2, 0.3)
            if al:
                ln = np.linalg.norm(p1 - p0)
                ov.append(("dim", (float(p0[0]), float(p0[1]), 0.6), (float(p1[0]), float(p1[1]), 0.6), "%d cm" % round(ln), al, -46))
        al = pulse(t, tl + 0.2, b_cu.t0, 0.3)
        if al:
            for j, (bt, tp) in enumerate(cuts_w):
                if t >= line_t[j][0]:
                    ov.append(("pill", (float(bt[0]), YB - h - 3.0, T), "%d°" % round(turns[j]), "accent", al))
        if shape in ("angle", "corner_in", "corner_out"):
            al = pulse(t, me0 + 0.5, b_ma.t0 + 0.2, 0.3)
            if al:
                inside = 180.0 - (180.0 - 2 * turns[0])
                ov.append(("pill", (float(P[1][0]) - 6, float(P[1][1]) - 6, 0.6), "%d°" % round(180 - 2 * (90 - turns[0])), "dark", al))
        al = pulse(t, tm + 0.4, b_cu.t0, 0.3)
        if al and len(cuts_w) >= 2:
            for j in range(len(cuts_w) - 1):
                x0_, x1_ = cuts_w[j][1], cuts_w[j + 1][1]
                ln = abs(x1_[0] - x0_[0])
                ov.append(("dim", (float(x0_[0]), YB + h + 1.4, T), (float(x1_[0]), YB + h + 1.4, T), "%d" % round(ln), al, 40))
        al = pulse(t, t_split + 0.3, move_t[0][1] + 0.4 if move_t else t_split + 2, 0.3)
        if al:
            for i in range(1, n - 1):
                st = tracks[i].at(t)
                ov.append(("num", (st[0], st[1], T + 0.3), str(i), al))
        for i, m0, m1 in move_t:
            if home[i][3] and m0 <= t < m1 + 0.3:
                st = tracks[i].at(t)
                ov.append(("pill", (st[0], st[1] + h + 3, T + 4), "flip it over", "dark", pulse(t, m0, m1 + 0.3, 0.2)))
        al = pulse(t, b_re.t0 + 0.4, b_re.at(1), 0.3)
        if al:
            ov.append(("badge", (float(tgt[0]) - 14, float(tgt[1]) + 6, 0), "check", al))
        al = pulse(t, b_re.at(1) + 0.4, b_re.t1 - 0.4, 0.4)
        if al:
            for i in range(1, n):
                q = (P[i] + Q[i]) / 2
                ov.append(("ring", (float(q[0]), float(q[1]), T), 50, al))
        return [o for o in objs if o is not None], cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(0, YB / 2, 0), radius=70 + span))


class Plank:
    """Miếng ván có vân chạy dọc chiều ván (xoay theo góc lát), đặt bằng tọa độ thế giới."""

    def __init__(self, poly, th, T, wood, obj):
        self.th = th
        Ri = np.array([[math.cos(-th), -math.sin(-th)], [math.sin(-th), math.cos(-th)]])
        self.c = np.array(poly, float).mean(axis=0)
        loc = np.array([Ri @ (p - self.c) for p in poly])
        self.piece = Piece(loc, 0.0, T, wood, obj, centre=(0.0, 0.0))

    def pose(self, x=None, y=None, z=0.0):
        return (float(self.c[0] if x is None else x), float(self.c[1] if y is None else y), z, self.th, 0.0)

    def at(self, st):
        return self.piece.at(st)


def _build_gap(tip, S, sfx, a, b, angle, w, T, wood, b_in, b_me, b_ma, b_cu, b_fi, b_fx, b_re):
    """Clip mẫu 2: ván sàn lát chéo, khe ở góc tường; đặt ván lên, kẻ theo mép tường, cắt, thả vào khe."""
    d, nrm, c0, gap, blocks = gap_geometry(a, b, angle, w)
    th = math.atan2(d[1], d[0])
    # các hàng ván đã lát: các dải song song dưới hàng cuối
    rows = []
    for k in range(1, 9):
        o = c0 - nrm * w * 2 * k
        band = np.array([o - d * 300, o + d * 300, o + d * 300 + nrm * w * 2, o - d * 300 + nrm * w * 2])
        rows.append(band)

    def clip_room(poly):
        out = poly
        for kk in (0, 1):
            res = []
            for i in range(len(out)):
                p, q = out[i], out[(i + 1) % len(out)]
                if p[kk] <= 0:
                    res.append(p)
                if (p[kk] < 0) != (q[kk] < 0) and abs(q[kk] - p[kk]) > 1e-9:
                    u = p[kk] / (p[kk] - q[kk])
                    res.append(p + (q - p) * u)
            out = np.array(res) if res else np.zeros((0, 2))
            if len(out) < 3:
                return None
        # giới hạn trong khung nhìn
        return out
    def half(poly, nx, ny, c):                          # giữ phần nx*x + ny*y <= c
        res = []
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            fp, fq = nx * p[0] + ny * p[1] - c, nx * q[0] + ny * q[1] - c
            if fp <= 0:
                res.append(p)
            if (fp < 0) != (fq < 0) and abs(fq - fp) > 1e-9:
                res.append(p + (q - p) * (fp / (fp - fq)))
        return np.array(res) if len(res) >= 3 else None
    floor_pieces = []
    for k, r in enumerate(rows):
        pr = clip_room(r)
        for nx, ny in ((-1, 0), (0, -1)):
            if pr is not None:
                pr = half(pr, nx, ny, 110.0)
        if pr is not None and len(pr) >= 3:
            floor_pieces.append(Plank(pr, th, T, wood, 40 + k))
    # ván mới: dải hàng cuối, đặt chồng lên (z = T) dọc hàng, cắt theo hai mép tường
    L = 0.0
    gc = gap.mean(axis=0)
    s_vals = [(p - c0) @ d for p in gap]
    s0, s1 = min(s_vals) - 14.0, max(s_vals) + 14.0
    plank = np.array([c0 + d * s0, c0 + d * s1, c0 + d * s1 + nrm * w * 2, c0 + d * s0 + nrm * w * 2])
    # đường cắt: mép tường x = 0 và y = 0 cắt ngang dải
    lines = []
    for kk in (0, 1):
        pts = []
        for i in range(4):
            p, q = plank[i], plank[(i + 1) % 4]
            if (p[kk] < 0) != (q[kk] < 0):
                u = p[kk] / (p[kk] - q[kk])
                pts.append(p + (q - p) * u)
        if len(pts) == 2:
            lines.append(pts)
    # các miếng của ván sau khi cắt: khe (giữ) và phần thừa
    def side_clip(poly, kk, keep_neg):
        res = []
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            fp, fq = (p[kk], q[kk]) if keep_neg else (-p[kk], -q[kk])
            if fp <= 0:
                res.append(p)
            if (fp < 0) != (fq < 0) and abs(fq - fp) > 1e-9:
                u = fp / (fp - fq)
                res.append(p + (q - p) * u)
        return np.array(res) if len(res) >= 3 else None
    keep = side_clip(side_clip(plank, 0, True), 1, True)
    wastes = [x for x in (side_clip(plank, 0, False), side_clip(side_clip(plank, 0, True), 1, False)) if x is not None]
    keep_piece = Plank(keep, th, T, wood, 30)
    waste_pieces = [Plank(x, th, T, wood, 31 + i) for i, x in enumerate(wastes)]
    plank_piece = Plank(plank, th, T, wood, 29)
    pc = plank.mean(axis=0)
    t_on0, t_on1 = b_me.t0 + 0.4, b_me.t0 + 2.0
    t_split = b_cu.t1 - 0.3
    kt = Track(float(keep.mean(axis=0)[0]), float(keep.mean(axis=0)[1]), T, 0)
    wt = [Track(float(x.mean(axis=0)[0]), float(x.mean(axis=0)[1]), T, 0) for x in wastes]
    for i, tr in enumerate(wt):
        aw = np.array(tr.at(t_split)[:2]) - gc
        aw = aw / (np.linalg.norm(aw) + 1e-9)
        tr.to(t_split + 0.2, t_split + 1.4, x=tr.at(t_split)[0] + aw[0] * 70, y=tr.at(t_split)[1] + aw[1] * 70, lift=2.0)
    f0 = b_fi.t0 + 0.6
    kt.to(f0, f0 + 1.0, lift=5.0, z=T + 4.0)
    kt.to(f0 + 1.2, f0 + 2.4, z=0.0)
    carry = Carry(yaw=2.35)
    carry.hold(f0, f0 + 2.4, kt, dz=T)
    sfx += [(t_split + 0.2, "slide", 0.8), (f0, "whoosh", 0.6), (f0 + 2.4, "tap", 1.0), (f0 + 2.6, "snap", 0.8)]
    pen = Pen(sfx)
    z_top = 2 * T + 0.015
    tm = b_ma.at(0) + 0.6
    lstep = max(1.4, (b_ma.t1 - 0.5 - tm) / max(1, len(lines)))
    line_t = []
    for j, (p, q) in enumerate(lines):
        l0 = tm + j * lstep + 0.4
        line_t.append((l0, l0 + 0.9))
        pen.dot(l0 - 0.35, l0, (float(p[0]), float(p[1])), z_top, r=0.32, ink="graphite", until=t_split)
        pen.draw(l0, l0 + 0.9, [tuple(p), tuple(q)], z_top, until=t_split)
    saw = Saw(sfx)
    sp = (b_cu.t1 - 0.5 - (b_cu.t0 + 0.6)) / max(1, len(lines))
    for j, (p, q) in enumerate(lines):
        c_ = b_cu.t0 + 0.6 + j * sp
        dd = (q - p) / np.linalg.norm(q - p)
        saw.cut(c_, c_ + sp - 0.3, tuple(p - dd * 0.3), tuple(q + dd * 0.3), 2 * T, T - 0.1, until=t_split, width=0.25)
    ti = b_in.at(0)
    cam = CamTrack(Camera(target=(float(gc[0]) - 10, float(gc[1]) - 10, 0), dist=84, tilt=8, fov=24))
    cam.to(ti + 2.0, ti + 3.5, Camera(target=(float(gc[0]) - 3, float(gc[1]) - 5, 0), dist=58, tilt=8, fov=24))
    cam.to(b_ma.t0, b_ma.t0 + 1.0, Camera(target=(float(gc[0]) - 2, float(gc[1]) - 4, 0), dist=52, tilt=10, fov=24))
    cam.to(b_re.t0 + 0.4, b_re.t0 + 2.4, Camera(target=(float(gc[0]) - 6, float(gc[1]) - 6, 0), dist=70, tilt=22, azim=-14, fov=26))
    walls = [prism(blk, 0.0, WALL_H, mat=mat("wall"), bevel=0.3, obj=5 + k3) for k3, blk in enumerate(blocks)]
    tools = tip["tools"]

    def frame(t):
        objs = [ground("floor_dark")] + walls + [fp.at(fp.pose()) for fp in floor_pieces]
        if t_on0 - 0.01 <= t < t_split:
            u = seg(t, t_on0, t_on1, ease_out)
            st = (float(pc[0] - d[0] * 60 * (1 - u)), float(pc[1] - d[1] * 60 * (1 - u)), T + 3 * math.sin(math.pi * u) * (1 - u), 0, 0)
            objs.append(plank_piece.at((st[0], st[1], st[2], th, 0.0)))
        elif t >= t_split:
            s_ = kt.at(t)
            objs.append(keep_piece.at((s_[0], s_[1], s_[2], th, 0.0)))
            for i, x in enumerate(waste_pieces):
                s_ = wt[i].at(t)
                objs.append(x.at((s_[0], s_[1], s_[2], th, 0.0)))
        objs += pen.marks(t)
        objs += saw.kerfs(t)
        objs.append(saw.mesh(t))
        objs.append(pen.hand(t))
        objs.append(carry.mesh(t))
        for j, (p, q) in enumerate(lines):
            l0, l1 = line_t[j]
            if l0 - 0.4 <= t < l1 + 0.2:
                dd = (q - p) / np.linalg.norm(q - p)
                nn = np.array((-dd[1], dd[0]))
                if (gc - p) @ nn > 0:
                    nn = -nn
                objs.append(ribbon([tuple(p - dd * 8 + nn * 0.9), tuple(q + dd * 8 + nn * 0.9)], 1.6, mat("steel"), z=z_top + 0.05, obj=801))
        ov = chrome(S, t, 1, tip["title"], tools)
        al = pulse(t, ti + 2.6, t_on0, 0.3)
        if al:
            ov.append(("badge", (float(gc[0]), float(gc[1]), T), "cross", al))
        al = pulse(t, b_re.t0 + 0.4, b_re.at(1), 0.3)
        if al:
            ov.append(("badge", (float(gc[0]) - 10, float(gc[1]) - 10, 0), "check", al))
        al = pulse(t, b_re.at(1) + 0.4, b_re.t1 - 0.4, 0.4)
        if al:
            ov.append(("ring", (float(gc[0]), float(gc[1]), T), 60, al))
        return [o for o in objs if o is not None], cam.at(t), ov

    return Scene(S, frame, sfx, Light(center=(-20, -20, 0), radius=80))
