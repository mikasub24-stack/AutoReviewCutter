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

from look import LOOK
from scene import Camera, Light, mat, material, prism, box, ribbon, srgb, PLASTER, MATTE
import props
from common import Schedule, CamTrack, Path, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, ease_out
from film import Piece, Scene, chrome, setup, wood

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


# ---------------------------------------------------------------- mặt vật liệu của cảnh mẹo mộc
# Thớ thưa, vân lượn, tâm gỗ nằm ngay dưới ván: ra vân hình vòm như ván xẻ thật (không ra sọc đều như tấm nhựa gân).
TONES = {"cherry": ((180, 108, 70), (146, 82, 51)), "pine": ((218, 172, 110), (188, 138, 82)),
         "oak": ((194, 146, 90), (162, 116, 70)), "walnut": ((112, 74, 52), (82, 53, 37)),
         "maple": ((224, 190, 140), (202, 162, 112)), "teak": ((164, 108, 62), (130, 84, 48))}
PALE_TRIM = ("pine", "maple", "oak")                # các loại gỗ sáng màu
WALLS = ("wall", "wall_warm", "wall_cool")
WALLS_PAINT = ("wall_sage",)                        # nẹp rất sáng (thông, thích) thì tường sơn màu cho nổi
ROOM_AWAY = (-6.0, -38.0, 13.0)                        # tay đi vào khung từ phía người xem
_mats_ready = False


def fit_materials():
    global _mats_ready
    if _mats_ready:
        return
    _mats_ready = True
    for k, (name, (a, b)) in enumerate(sorted(TONES.items())):
        wood("fit_" + name, a, b, seed=2.0 + k, spacing=0.42, warp=2.1, fiber=0.38, pore=0.08, detail_k=0.55)
    for k in range(3):
        d = (-6, 0, 5)[k]
        # sàn gạch đá, KHÔNG phải gỗ: nhìn là tách được ngay thanh gỗ đang làm khỏi nền
        material("tile_dark%d" % k, PLASTER, srgb(72 + d, 79 + d, 88 + d), fiber=0.02, pore=0.2, rough=0.8, f0=0.02)
        material("tile_light%d" % k, PLASTER, srgb(186 + d, 189 + d, 192 + d), fiber=0.02, pore=0.2, rough=0.8, f0=0.02)
        # sàn cũ của mẹo lấp khe: ván sơn xám, tấm mới là gỗ mộc vàng
        wood("floor_old%d" % k, (108 + d, 111 + d, 118 + d), (88 + d, 91 + d, 98 + d), seed=15.0 + k,
             spacing=0.6, warp=2.1, fiber=0.22, pore=0.05, detail_k=0.3, rough=0.6)
    material("tile_dark_grout", MATTE, srgb(136, 141, 148), rough=0.95, f0=0.0)
    material("tile_light_grout", MATTE, srgb(128, 130, 134), rough=0.95, f0=0.0)
    material("fit_sub", PLASTER, srgb(198, 190, 172), fiber=0.05, pore=0.5, rough=0.95, f0=0.0)
    material("wall_sage", PLASTER, srgb(158, 176, 156), fiber=0.05, pore=0.045, rough=0.95, f0=0.0)
    material("bench_mat", PLASTER, srgb(*LOOK["fit"]), fiber=0.02, pore=0.12, rough=0.92, f0=0.0)
    material("bench_line", MATTE, srgb(*LOOK["line"]), rough=0.92, f0=0.0)


def tile_floor(tone):
    """Sàn gạch đá 45 cm, mạch vữa rõ: khác hẳn chất và màu gỗ nên thanh nẹp nổi bật."""
    size, gap = 45.0, 0.45
    out = [box(-380, -215, 380, 275, -3.0, -0.25, mat=mat(tone + "_grout"), bevel=0, obj=1, bottom=False, flags=1 | 32)]
    for j in range(11):
        y = -225.0 + j * size
        for i in range(17):
            x = -400.0 + i * size
            out.append(box(x + gap / 2, y + gap / 2, x + size - gap / 2, y + size - gap / 2, -2.0, 0.0,
                           mat=mat("%s%d" % (tone, (i * 2 + j) % 3)), bevel=0.12, obj=1, bottom=False, flags=1 | 32))
    return out


def cutting_mat(cx, cy):
    """Bàn cắt: tấm lót xanh có ô 10 cm, để thấy rõ từng đường cưa và khoảng hở giữa các miếng."""
    out = [box(cx - 260, cy - 190, cx + 260, cy + 190, -2.0, 0.0, mat=mat("bench_mat"), bevel=0, obj=1, bottom=False,
               flags=1 | 32)]
    for x in range(-200, 201, 10):
        out.append(ribbon([(cx + x, cy - 150), (cx + x, cy + 150)], 0.16, mat("bench_line"), z=0.01, obj=2))
    for y in range(-90, 91, 10):
        out.append(ribbon([(cx - 210, cy + y), (cx + 210, cy + y)], 0.16, mat("bench_line"), z=0.012, obj=2))
    return out


class Guard:
    """Giữ tay ở ngoài khối tường: xoay bàn tay quanh đúng điểm chạm (và nâng khuỷu) vừa đủ. Góc được tính trước
    cho cả cảnh và chỉ đổi dần từng ít, nên tay né tường mà không giật."""
    DT = 0.1
    YAWS = (0, 20, -20, 40, -40, 60, -60, 80, -80, 100, -100, 125, -125, 150, -150, 180)
    RISES = (0.0, 0.6, 1.3)

    def __init__(self, mesh, path, blocks, total, walled, pulls=(0.0,), fresh=False):
        self.mesh, self.path, self.total = mesh, path, total    # mesh(t): tay (kèm đồ cầm) hoặc None
        self.fresh = fresh                                       # dáng tay đổi liên tục: lấy lại ở mọi nhịp
        self.blocks = [np.array(b, float) for b in blocks]
        self.walled = walled                                     # lúc t cảnh có tường không
        # góc xoay, độ nâng khuỷu, và (tay không cầm dụng cụ) độ lùi bàn tay dọc theo cẳng tay
        self.cands = np.array([(y, r, b) for y in self.YAWS for r in self.RISES for b in pulls], float)
        self.plan = None

    @staticmethod
    def _arm(rel):
        """Hướng cẳng tay (trên mặt bằng) tính từ điểm chạm."""
        far = rel[np.hypot(rel[:, 0], rel[:, 1]) > 14.0]
        if not len(far):
            return np.zeros(2)
        d = far[:, :2].mean(axis=0)
        return d / (np.linalg.norm(d) + 1e-9)

    def _cost(self, pts, pos, cands):
        """Phần tay chui vào tường (nặng) và phần vắt ngang trên đầu tường (nhẹ) của từng cách đặt tay."""
        a = np.radians(cands[:, 0])[:, None]
        far = np.hypot(pts[:, 0], pts[:, 1])
        d, back = self._arm(pts), cands[:, 2][:, None]
        dx = d[0] * np.cos(a) - d[1] * np.sin(a)
        dy = d[0] * np.sin(a) + d[1] * np.cos(a)
        x = pts[None, :, 0] * np.cos(a) - pts[None, :, 1] * np.sin(a) + pos[0] + back * dx
        y = pts[None, :, 0] * np.sin(a) + pts[None, :, 1] * np.cos(a) + pos[1] + back * dy
        z = pts[None, :, 2] + pos[2] + cands[:, 1][:, None] * np.clip(far - 11.0, 0.0, None)[None, :]
        inside = np.zeros(x.shape, bool)
        for poly in self.blocks:
            hit = np.zeros(x.shape, bool)
            for i in range(len(poly)):
                (xi, yi), (xj, yj) = poly[i], poly[i - 1]
                if yi == yj:
                    continue
                hit ^= ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi) + xi)
            inside |= hit
        inside &= far[None, :] > 1.2                              # điểm chạm được phép áp sát mặt tường
        deep = (inside & (z < WALL_H - 0.3)).mean(axis=1)
        over = (inside & (z >= WALL_H - 0.3)).mean(axis=1)
        return 100.0 * deep + 4.0 * (deep > 0) + 6.0 * over

    def _buried(self, pos):
        """Điểm chạm nằm hẳn trong lòng khối tường (đang đi tắt qua tường)."""
        if pos[2] >= WALL_H:
            return False
        for poly in self.blocks:
            ok = True
            for dx, dy in ((0.8, 0.8), (0.8, -0.8), (-0.8, 0.8), (-0.8, -0.8)):
                x, y, hit = pos[0] + dx, pos[1] + dy, False
                for i in range(len(poly)):
                    (xi, yi), (xj, yj) = poly[i], poly[i - 1]
                    if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                        hit = not hit
                ok = ok and hit
            if ok:
                return True
        return False

    def _build(self):
        skin, dt = mat("skin"), self.DT
        ts = np.arange(0.0, self.total + 2 * dt, dt)
        data, shapes, moving = [None] * len(ts), {}, [False] * len(ts)
        for i, t in enumerate(ts):
            pos, seg_i = self.path.state(float(t))
            if pos is None or not self.walled(float(t)):
                continue
            # trong một đoạn, dáng tay (so với điểm chạm) hầu như không đổi; lúc chuyển chỗ thì đổi nhanh
            key = i if seg_i is None or self.fresh else (seg_i, int(t / 0.2))
            if key not in shapes:
                m = self.mesh(float(t))
                if m is None:
                    continue
                v = m.P[m.M == skin].reshape(-1, 3)
                tool = m.P[m.M != skin].reshape(-1, 3)          # bút, lọ keo cũng không được cắm vào tường
                many, some = (800, 240) if seg_i is None else (240, 80)      # lúc đang đi thì soi kỹ hơn
                parts = [v[::max(1, len(v) // many)]] + ([tool[::max(1, len(tool) // some)]] if len(tool) else [])
                shapes[key] = np.concatenate(parts) - pos
            data[i] = (shapes[key], np.array(pos, float))
            moving[i] = seg_i is None                           # đang đi giữa hai việc
        trouble = [d is not None and self._cost(d[0], d[1], self.cands[:1])[0] > 0 for d in data]
        base = np.abs(self.cands[:, 0]) / 180.0 + 0.5 * self.cands[:, 1] + 0.15 * self.cands[:, 2]
        dy = np.abs((self.cands[:, 0][None, :] - self.cands[:, 0][:, None] + 180.0) % 360.0 - 180.0)
        dr = np.abs(self.cands[:, 1][None, :] - self.cands[:, 1][:, None])
        db = np.abs(self.cands[:, 2][None, :] - self.cands[:, 2][:, None])
        step = np.where((dy > 35.0) | (dr > 0.75) | (db > 2.5), 1e9, 0.02 * dy + 0.4 * dr + 0.2 * db)   # [trước, sau]
        need = np.zeros(len(ts))
        for i, d in enumerate(data):
            # đang chuyển chỗ mà tay hay cẳng tay quẹt tường thì nhấc hẳn lên trên đầu tường rồi mới đi qua
            if d is not None and (self._buried(d[1]) or (moving[i] and self._cost(d[0], d[1], self.cands[:1])[0] >= 4.0)):
                need[i] = max(0.0, WALL_H + 1.0 - d[1][2])
        wide = np.array([need[max(0, i - 4):i + 5].max() for i in range(len(ts))])
        self.lift = np.array([wide[max(0, i - 3):i + 4].mean() for i in range(len(ts))])
        plan = [None] * len(ts)
        i = 0
        while i < len(ts):
            if data[i] is None:
                i += 1
                continue
            j = i
            while j < len(ts) and data[j] is not None:
                j += 1
            total, back = None, []
            for k in range(i, j):
                cost = base.copy()
                if any(trouble[max(i, k - 14):min(j, k + 15)]):
                    cost += self._cost(data[k][0], data[k][1], self.cands)
                if total is None:
                    total = cost
                    continue
                via = total[:, None] + step
                back.append(np.argmin(via, axis=0))
                total = via.min(axis=0) + cost
            c = int(np.argmin(total))
            for k in range(j - 1, i - 1, -1):
                plan[k] = self.cands[c]
                if k > i:
                    c = int(back[k - i - 1][c])
            i = j
        self.plan = plan

    def angles(self, t):
        """(góc xoay, độ nâng, độ lùi) tại giờ t."""
        if self.plan is None:
            self._build()
        i = int(t / self.DT)
        f = t / self.DT - i
        a = self.plan[i] if 0 <= i < len(self.plan) else None
        b = self.plan[i + 1] if 0 <= i + 1 < len(self.plan) else None
        if a is None and b is None:
            return 0.0, 0.0, 0.0
        a, b = (b if a is None else a), (a if b is None else b)
        turn = (b[0] - a[0] + 180.0) % 360.0 - 180.0
        return float(a[0] + turn * f), float(a[1] + (b[1] - a[1]) * f), float(a[2] + (b[2] - a[2]) * f)

    def __call__(self, t):
        m = self.mesh(t)
        pos, _ = self.path.state(t)
        if m is None or pos is None or not self.walled(t):
            return m
        yaw, rise, back = self.angles(t)
        lift = float(np.interp(t / self.DT, np.arange(len(self.lift)), self.lift))
        if abs(yaw) < 0.5 and rise < 0.02 and back < 0.05 and lift < 0.05:
            return m
        a = math.radians(yaw)
        R = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)), np.float32)
        rel = (m.P - np.array(pos, np.float32)) @ R.T
        arm = m.M == mat("skin")
        far = np.clip(np.hypot(rel[..., 0], rel[..., 1]) - 11.0, 0.0, None)
        rel[..., 2] += rise * far * arm[:, None]
        rel[..., 2] += lift
        if back >= 0.05:
            rel[..., :2] += (back * self._arm(rel[arm].reshape(-1, 3))).astype(np.float32)
        m.P = (rel + np.array(pos, np.float32)).astype(np.float32)
        m.N = m.N @ R.T
        return m


class Glue:
    """Lọ keo đi dọc từng mối, để lại đường keo; tay ép tới đâu keo gọn tới đó."""

    def __init__(self, sfx, carry, beat, joints, z, room=None):
        self.z = z
        self.room = room                                  # hướng phòng cố định (khi mối không chạy từ tường ra)
        n = max(1, len(joints))
        step = min(1.7, max(0.8, (beat.t1 - beat.t0 - 2.8) / n))
        self.path = Path(away=(20.0, -18.0, 12.0), hop=3.0, enter=0.5)
        self.beads = []
        for k, (p, q) in enumerate(joints):               # p: mép tường, q: mép phòng
            g0 = beat.t0 + 0.7 + k * step
            g1 = g0 + step * 0.7
            p, q = np.array(p, float), np.array(q, float)
            a, b = lerp(p, q, 0.2), lerp(p, q, 0.95)             # bôi từ tường ra: đường keo nằm sau tay; chừa chỗ cho thân lọ
            self.path.add(g0, g1, lambda u, a=a, b=b: (*lerp(a, b, ease(u)), z + 0.25))
            self.beads.append([g0, g1, a, b, 1e9])
            sfx.append((g0, "squeeze", g1 - g0))
        press0 = (self.beads[-1][1] + 0.6) if self.beads else beat.t0 + 1.0
        mids = [(float((a[0] + b[0]) / 2), float((a[1] + b[1]) / 2), z + 0.1) for _, _, a, b, _ in self.beads]
        if mids:
            carry.press(press0, press0 + 0.55 * len(mids), mids)
        for k, bead in enumerate(self.beads):
            bead[4] = press0 + 0.55 * (k + 0.6)
            sfx.append((bead[4], "tap", 0.8))
        self.first = self.beads[0] if self.beads else None

    def meshes(self, t):
        out = []
        for g0, g1, a, b, gone in self.beads:
            u = seg(t, g0, g1, lambda x: max(0.0, min(1.0, x)))
            width = 0.45 * (1.0 - seg(t, gone, gone + 0.3))
            if u <= 0.02 or width <= 0.04:
                continue
            e = lerp(a, b, ease(u))
            out.append(ribbon([(float(a[0]), float(a[1])), (float(e[0]), float(e[1]))], width, mat("glue_wet"),
                              z=self.z + 0.05, obj=960))
        return out

    def hand(self, t):
        pos, _ = self.path.state(t)
        if pos is None:
            return None
        tilt, arm = self.pose(t)
        return props.glue_bottle(tuple(pos), tilt_dir=tilt, arm=arm, turn=False)

    def pose(self, t):
        """Lọ keo và cẳng tay luôn ngả về phía phòng (không chọc vào tường); đổi dáng mượt khi sang mối kế."""
        def of(k):
            _, _, a, b, _ = self.beads[k]
            u = np.array(b, float) - np.array(a, float) if self.room is None else np.array(self.room, float)
            u /= np.linalg.norm(u) + 1e-9
            side = np.array((-u[1], u[0]))
            if side @ np.array((0.35, -0.94)) < 0:           # cẳng tay đi về phía người xem, tránh tường
                side = -side
            arm = u * 0.75 + side * 0.65
            return np.array((u[0] * 0.8 + 0.05, u[1] * 0.8, 0.62)), np.array((arm[0], arm[1], 0.55))
        k = 0
        while k + 1 < len(self.beads) and t > self.beads[k][1]:
            k += 1
        tilt, arm = of(k)
        if k:
            w = seg(t, self.beads[k - 1][1], self.beads[k][0])
            t0_, a0 = of(k - 1)
            tilt, arm = lerp(t0_, tilt, w), lerp(a0, arm, w)
        return tuple(tilt), tuple(arm)

    def label(self, t):
        if not self.first:
            return None
        g0, g1, a, b, _ = self.first
        al = pulse(t, g0 - 0.1, g1 + 0.9, 0.25)
        if not al:
            return None
        mid = np.mean([(x[2] + x[3]) / 2 for x in self.beads], axis=0)          # nhãn giữa chỗ làm, không chạm mép khung
        return ("pill", (float(mid[0]), float(mid[1]) + 1.0, self.z), "wood glue", "accent", al)


# ---------------------------------------------------------------- dựng mẹo
def build(tip):
    setup()
    fit_materials()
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
    species = str(fs.get("wood") or "cherry")
    if species not in TONES:
        species = "cherry"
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
    minimum = {"intro": 9.0, phase["measure"]: 8.0, phase["mark"]: 12.0, phase["cut"]: 11.0, phase["fit"]: 12.0,
               "result": 9.0}
    if "fix" in phase:
        minimum[phase["fix"]] = 8.0
    S = Schedule(tip, minimum=minimum)
    sfx = []
    b_in, b_me, b_ma, b_cu, b_fi = S["intro"], S[phase["measure"]], S[phase["mark"]], S[phase["cut"]], S[phase["fit"]]
    b_fx = S[phase["fix"]] if "fix" in phase else None
    b_re = S["result"]
    paint = WALLS_PAINT if species in ("pine", "maple") else WALLS
    wall_name = paint[(tip["n"] - 1) % len(paint)]

    if shape == "gap":
        if species not in PALE_TRIM:
            species = "maple"
        return _build_gap(tip, S, sfx, a, angle, w, T, species, wall_name, b_in, b_me, b_ma, b_cu, b_fi, b_fx, b_re)

    matname = "fit_" + species
    tone = "tile_light" if species == "walnut" else "tile_dark"
    P, blocks = path_of(shape, a, b, angle)
    F, D, P, Q = trim_pieces(P, w)
    S_, G = unfold(F, D, P, Q, h)
    n = len(F)
    N = [np.array((d[1], -d[0])) for d in D]                   # phía phòng của từng đoạn tường
    # thanh gỗ trên bàn cắt, giữa các đường cắt ở x ~ 0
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
    YB = -ext_y - 26.0
    off = np.array((-mid, YB))
    Sw = [s + off for s in S_]
    Gw = [(A, t - A @ off) for A, t in G]                       # thanh đã dời -> chỗ đặt
    cuts_w = [(bt + off, tp + off) for bt, tp in cuts]
    cen = [tuple(s.mean(axis=0)) for s in Sw]
    local = np.array((0.0, YB))                                  # vân gỗ tính quanh trục thanh, không theo tọa độ sàn
    pieces = [Piece(s - local, 0.0, T, matname, 20 + i, bevel=0.0, centre=tuple(np.array(c) - local))
              for i, (s, c) in enumerate(zip(Sw, cen))]
    sx0, sx1 = min(s[:, 0].min() for s in Sw), max(s[:, 0].max() for s in Sw)
    stock = Piece([(sx0, -h), (sx1, -h), (sx1, h), (sx0, h)], 0.0, T, matname, 19, centre=((sx0 + sx1) / 2, 0.0))
    home = [pose_of(A, t, c) for (A, t), c in zip(Gw, cen)]

    # ---- giới thiệu: thanh thẳng trượt dọc tường, vướng ở chỗ rẽ đầu tiên, rồi được nhấc ra
    ti = b_in.at(0)
    slide_end = ti + 3.0
    lift_t0, lift_t1 = b_in.t1 - 2.2, b_in.t1 - 0.4
    d0 = D[0]
    seg0_end = P[1]
    stock_len = sx1 - sx0
    ang0 = math.atan2(d0[1], d0[0])
    nroom = N[0]

    def stock_on_wall(u):
        c = seg0_end - d0 * (stock_len / 2 + 0.05) + nroom * h - d0 * (1 - u) * 160
        return (float(c[0]), float(c[1]), 0.0, ang0, 0.0)

    # ---- đo, kẻ, cưa: mốc thời gian
    ncut = max(1, len(cuts_w))
    sp = max(0.9, (b_cu.t1 - 2.2 - (b_cu.t0 + 0.6)) / ncut)
    cut_t = [b_cu.t0 + 0.6 + j * sp for j in range(len(cuts_w))]
    done = [c + sp - 0.3 for c in cut_t]
    t_split = done[-1] if done else b_cu.t1 - 0.5
    GAP = 2.8                                                    # khe hở mở ra ngay sau mỗi nhát cưa

    def bench_x(i, t):
        shift = -GAP * sum(seg(t, done[j], done[j] + 0.35) for j in range(i, len(done)))
        return cen[i][0] + shift + GAP * len(done) / 2 * seg(t, t_split + 0.45, t_split + 1.15)

    pen = Pen(sfx)
    inner = [(P[i], P[i + 1]) for i in range(1, n - 1)]          # các đoạn tường của chỗ vướng
    me0 = b_me.at(0) + 0.6
    mstep = max(1.2, (b_me.t1 - 0.6 - me0) / max(1, len(inner)))
    if inner:
        for k, (p0, p1) in enumerate(inner):
            pen.point(me0 + k * mstep, me0 + k * mstep + mstep * 0.8, [tuple(p0), tuple(p1)], 0.6, hover=0.3)
    else:
        pen.point(me0, me0 + 2.0, [tuple(P[1]), tuple(P[1] + D[1] * 20)], 0.6, hover=0.3)
    z_top = T + 0.015
    tm = b_ma.at(0) + 0.8
    dstep = max(0.35, min(0.5, (b_ma.t1 - tm) * 0.3 / max(1, 2 * len(cuts_w))))
    k = 0
    for j, (bt, tp) in enumerate(cuts_w):
        for p in (bt, tp):
            pen.dot(tm + k * dstep, tm + k * dstep + dstep * 0.95, (float(p[0]), float(p[1])), z_top, r=0.32,
                    ink="graphite", until=done[j])
            k += 1
    tl = tm + k * dstep + 0.3
    lstep = max(1.1, (b_ma.t1 - 0.3 - tl) / max(1, len(cuts_w)))
    line_t = []
    for j, (bt, tp) in enumerate(cuts_w):
        l0 = tl + j * lstep + 0.4
        line_t.append((l0, l0 + min(0.8, lstep - 0.5)))
        pen.draw(l0, l0 + min(0.8, lstep - 0.5), [tuple(bt), tuple(tp)], z_top, until=done[j])
    saw = Saw(sfx)
    for j, (bt, tp) in enumerate(cuts_w):
        dd = (tp - bt) / np.linalg.norm(tp - bt)
        saw.cut(cut_t[j], done[j], tuple(bt - dd * 0.3), tuple(tp + dd * 0.3), T, -0.1, until=done[j], width=0.25)

    # ---- đưa từng miếng vào chỗ: vào từ ngoài khung, tay đặt, xoay / lật cho khít
    order = list(range(1, n - 1)) + [0, n - 1]                  # miếng giữa trước, hai đầu dài sau
    f0 = b_fi.t0 + 0.3
    room = max(1.0, (b_fi.t1 - 1.4 - f0) / max(1, len(order)))
    carry = Carry(yaw=2.35)
    tracks, move_t = {}, []
    for k, i in enumerate(order):
        m0 = f0 + k * room
        ma, m1 = m0 + room * 0.42, m0 + room * 0.9
        x, y, rz, rx = home[i]
        end = i in (0, n - 1)
        if end:                                                  # miếng dài: trượt vào từ phía phòng, đã đúng hướng
            far, near, rz0 = np.array((x, y)) + N[i] * 75, np.array((x, y)) + N[i] * 11, rz
        else:                                                    # miếng ngắn: đưa vào rồi mới xoay
            far, near, rz0 = np.array((x, y - 62.0)), np.array((x, y - 15.0)), 0.0
        tr = Track(float(far[0]), float(far[1]), 4.0, rz0, 0.0)
        tr.to(m0, ma, x=float(near[0]), y=float(near[1]))
        tr.to(ma + 0.05, m1, x=x, y=y, z=0.0, rz=rz, rx=rx, lift=6.0 if rx else 2.0)
        tracks[i] = tr
        if end:
            grip = h + min(1.8, h * 0.8)                         # cầm ở nửa phía phòng để ngón tay không lấn vào tường
            at = P[1] - D[0] * 13 + N[0] * grip if i == 0 else P[n - 1] + D[n - 1] * 13 + N[n - 1] * grip
            carry.hold(m0, m1, tr, dz=T, offset=(float(at[0] - x), float(at[1] - y)))
        else:
            aside = N[i] * min(2.2, h * 0.8)
            carry.hold(m0, m1, tr, dz=T, offset=(float(aside[0]), float(aside[1])))
        move_t.append((i, m0, ma, m1))
        sfx.append((m0, "whoosh", 0.6))
        sfx.append((m1, "tap", 0.8))
    starts = {i: m0 for i, m0, _, _ in move_t}
    t_close = b_fi.t1 - 1.0
    sfx.append((t_close, "snap", 1.0))

    # ---- dán
    glue = Glue(sfx, carry, b_fx, [(P[i], Q[i]) for i in range(1, n)], T) if b_fx is not None else None

    # ---- máy quay
    span = max(a, b, 30.0)
    around = np.mean(np.array([P[i] for i in range(1, n)] + [Q[i] for i in range(1, n)]), axis=0)
    reach = max(a if shape in ("niche", "box") else 34.0, 30.0)
    view = 66 + reach * 0.9
    corner = Camera(target=(float(around[0]), float(around[1]) - 5, 0), dist=view, tilt=14, fov=24)
    bench_wide = Camera(target=(0, YB, 0), dist=66 + span * 0.9, tilt=10, fov=24)
    cam = CamTrack(Camera(target=(float(around[0]) - 12, float(around[1]) - 6, 0), dist=view + 14, tilt=12, azim=-7, fov=24))
    cam.to(ti + 3.0, ti + 4.4, Camera(target=(float(P[1][0]), float(P[1][1]) - 4, 0), dist=view * 0.78, tilt=16, fov=24))
    cam.to(lift_t0, lift_t1, corner)
    cam.cut(b_ma.t0, bench_wide)
    for j, (bt, tp) in enumerate(cuts_w):                       # sát từng nhát cưa, nghiêng máy để thấy lưỡi cưa
        x = float((bt[0] + tp[0]) / 2)
        cam.to(cut_t[j] - 0.35, cut_t[j] + 0.2,
               Camera(target=(x + 3.0, YB - 1.0, 1.5), dist=64, tilt=38, azim=-14 if j % 2 == 0 else 10, fov=24))
    cam.to(t_split + 0.25, t_split + 1.0, Camera(target=(0, YB, 0), dist=68 + span * 0.9, tilt=24, fov=24))
    cam.cut(b_fi.t0, corner)
    tgt = np.mean(np.array([p for f in F[1:-1] for p in f]), axis=0) if n > 2 else np.array(P[1])
    cam.to(t_close - 1.2, t_close, Camera(target=(float(tgt[0]), float(tgt[1]) - 3, 0), dist=view * 0.92, tilt=14, fov=24))
    if b_fx is not None:
        cam.to(b_fx.t0, b_fx.t0 + 0.8,
               Camera(target=(float(around[0]), float(around[1]) - 2, 0), dist=view * 0.86, tilt=24, azim=-8, fov=24))
    cam.to(b_re.t0 + 0.3, b_re.t0 + 2.3, Camera(target=(float(tgt[0]), float(tgt[1]), 0), dist=view, tilt=28, azim=-18, fov=26))
    cam.to(b_re.at(1) - 0.2, b_re.t1 - 0.5,
           Camera(target=(float(tgt[0]), float(tgt[1]), 0), dist=view * 1.04, tilt=26, azim=16, fov=26))

    walls = [prism(blk, 0.0, WALL_H, mat=mat(wall_name), bevel=0.3, obj=5 + k3) for k3, blk in enumerate(blocks)]
    floor = tile_floor(tone)
    bench = cutting_mat(0.0, YB)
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

    in_room = lambda t: not (b_ma.t0 <= t < b_fi.t0)
    for path in [pen.path, carry.path] + ([glue.path] if glue is not None else []):
        path.away = np.array(ROOM_AWAY, float)
    carry.path.hop = WALL_H + 3.0                                # sang miếng khác thì nhấc tay cao qua đầu tường
    hands = [Guard(pen.hand, pen.path, blocks, S.total, in_room),
             Guard(carry.mesh, carry.path, blocks, S.total, in_room, pulls=(0.0, 2.0, 4.0))]
    if glue is not None:
        hands.append(Guard(glue.hand, glue.path, blocks, S.total, lambda t: b_fx.t0 <= t < b_re.t0 + 0.2, fresh=True))

    def frame(t):
        on_bench = b_ma.t0 <= t < b_fi.t0
        objs = list(bench) if on_bench else floor + walls
        if on_bench:
            for i, p in enumerate(pieces):
                objs.append(p.at((bench_x(i, t), cen[i][1], 0.0, 0.0, 0.0)))
            objs += saw.kerfs(t)
            if t < t_split + 0.5:
                objs.append(saw.mesh(t))
        elif t < b_ma.t0:
            if t < lift_t0:
                objs.append(stock.at(stock_on_wall(seg(t, ti + 0.3, slide_end, ease_out))))
            elif t < lift_t1:
                u = seg(t, lift_t0, lift_t1)
                s0 = stock_on_wall(1.0)
                objs.append(stock.at((s0[0] - 20 * u, s0[1] - 110 * u * u, 9 * u, s0[3], 0.0)))
        else:
            for i, p in enumerate(pieces):
                if t >= starts[i]:
                    objs.append(p.at(tracks[i].at(t)))
        objs += pen.marks(t)
        objs.append(hands[0](t))
        objs.append(hands[1](t))
        if glue is not None and b_fx.t0 <= t < b_re.t0 + 0.2:
            objs += glue.meshes(t)
            objs.append(hands[2](t))
        set_sq(t, objs)
        if b_me.at(0) + 0.3 <= t < min(b_me.t1, b_ma.t0):
            for k4, (p0, p1) in enumerate(inner[:3]):
                r_ = seg(t, me0 + k4 * mstep, me0 + k4 * mstep + 0.8)
                if r_ > 0:
                    objs.append(props.tape(tuple(p0), tuple(p1), z=0.6, reach=r_, case=False))
        ov = chrome(S, t, tip["n"], tip["title"], tools)
        al = pulse(t, slide_end - 0.2, lift_t0, 0.25)
        if al:
            ov.append(("badge", (float(P[1][0]) - 2, float(P[1][1]) - h - 2, 1.0), "cross", al))
        for k4, (p0, p1) in enumerate(inner):
            al = pulse(t, me0 + k4 * mstep + 0.6, b_ma.t0, 0.25)
            if al:
                ln = np.linalg.norm(p1 - p0)
                ov.append(("dim", (float(p0[0]), float(p0[1]), 0.6), (float(p1[0]), float(p1[1]), 0.6), "%d cm" % round(ln), al, -46))
        al = pulse(t, tl + 0.2, b_cu.t0, 0.3)
        if al:
            for j, (bt, tp) in enumerate(cuts_w):
                if t >= line_t[j][0]:
                    ov.append(("pill", (float(bt[0]), YB - h - 3.0, T), "%d°" % round(turns[j]), "accent", al))
        if shape in ("angle", "corner_in", "corner_out"):
            al = pulse(t, me0 + 0.5, b_ma.t0, 0.25)
            if al:
                ov.append(("pill", (float(P[1][0]) - 6, float(P[1][1]) - 6, 0.6), "%d°" % round(180 - 2 * (90 - turns[0])), "dark", al))
        al = pulse(t, tm + 0.4, b_cu.t0, 0.3)
        if al and len(cuts_w) >= 2:
            for j in range(len(cuts_w) - 1):
                x0_, x1_ = cuts_w[j][1], cuts_w[j + 1][1]
                ln = abs(x1_[0] - x0_[0])
                ov.append(("dim", (float(x0_[0]), YB + h + 1.4, T), (float(x1_[0]), YB + h + 1.4, T), "%d" % round(ln), al, 40))
        al = pulse(t, t_split + 0.9, b_fi.t0, 0.25)
        if al:
            for i in range(1, n - 1):
                ov.append(("num", (bench_x(i, t), cen[i][1], T + 0.3), str(i), al))
        for i, m0, ma, m1 in move_t:
            if home[i][3] and ma <= t < m1 + 0.2:
                st = tracks[i].at(t)
                ov.append(("pill", (st[0], st[1] + h + 3, T + 4), "flip it over", "dark", pulse(t, ma, m1 + 0.2, 0.2)))
        if glue is not None:
            lab = glue.label(t)
            if lab:
                ov.append(lab)
        al = pulse(t, b_re.t0 + 0.4, b_re.at(1), 0.3)
        if al:
            ov.append(("badge", (float(tgt[0]) - 14, float(tgt[1]) + 6, 0), "check", al))
        al = pulse(t, b_re.at(1) + 0.4, b_re.t1 - 0.4, 0.4)
        if al:
            for i in range(1, n):
                q = (P[i] + Q[i]) / 2
                ov.append(("ring", (float(q[0]), float(q[1]), T), 50, al))
        return [o for o in objs if o is not None], cam.at(t), ov

    sc = Scene(S, frame, sfx, Light(center=(0, YB / 2, 0), radius=70 + span))
    first = move_t[0]
    m_ = line_t[len(line_t) // 2][0] if line_t else tm            # đường kẻ giữa thanh: nằm giữa khung
    sc.moments = {"measure": me0 + 0.9, "mark": m_ + 0.45, "square": m_ + 0.1,
                  "cut": (cut_t[0] + sp * 0.45) if cut_t else b_cu.t0 + 1.0, "fit": first[2] + 0.2,
                  "fix": (glue.first[0] + 0.3) if glue is not None and glue.first else b_re.t0, "result": b_re.t0 + 2.2}
    return sc


class Plank:
    """Miếng ván có vân chạy dọc chiều ván (xoay theo góc lát), đặt bằng tọa độ thế giới.
    Các miếng cắt ra từ cùng một tấm dùng chung `origin` nên vân liền nhau trước khi tách."""

    def __init__(self, poly, th, T, matname, obj, origin=None, bevel=0.09, grain=0.0):
        self.th = th
        Ri = np.array([[math.cos(-th), -math.sin(-th)], [math.sin(-th), math.cos(-th)]])
        self.c = np.array(poly, float).mean(axis=0)
        o = self.c if origin is None else np.array(origin, float)
        loc = np.array([Ri @ (p - o) for p in poly]) + (grain, 0.0)
        mid = Ri @ (self.c - o) + (grain, 0.0)
        self.piece = Piece(loc, 0.0, T, matname, obj, bevel=bevel, centre=(float(mid[0]), float(mid[1])))

    def pose(self, x=None, y=None, z=0.0):
        return (float(self.c[0] if x is None else x), float(self.c[1] if y is None else y), z, self.th, 0.0)

    def at(self, st):
        return self.piece.at(st)


def _build_gap(tip, S, sfx, a, angle, w, T, species, wall_name, b_in, b_me, b_ma, b_cu, b_fi, b_fx, b_re):
    """Clip mẫu 2: ván sàn lát chéo, khe ở góc tường; đặt ván lên, kẻ theo mép tường, cắt, thả vào khe."""
    a = _clamp(a, 6.0, max(8.0, min(16.0, w * 1.4)))            # khe phải hẹp hơn tấm ván (rộng 2w) thì mới lấp được
    d, nrm, c0, gap, blocks = gap_geometry(a, 12.0, angle, w)
    th = math.atan2(d[1], d[0])
    gc = gap.mean(axis=0)
    rows = []
    for k in range(1, 9):
        o = c0 - nrm * w * 2 * k
        rows.append(np.array([o - d * 300, o + d * 300, o + d * 300 + nrm * w * 2, o - d * 300 + nrm * w * 2]))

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
        pr = r
        for nx, ny, c in ((1, 0, 0.0), (0, 1, 0.0), (-1, 0, 130.0), (0, -1, 110.0)):
            if pr is not None:
                pr = half(pr, nx, ny, c)
        if pr is not None:
            floor_pieces.append(Plank(pr, th, T, "floor_old%d" % (k % 3), 40 + k, grain=k * 17.0))
    s_vals = [(p - c0) @ d for p in gap]
    s0, s1 = min(s_vals) - 9.0, max(s_vals) + 9.0
    plank = np.array([c0 + d * s0, c0 + d * s1, c0 + d * s1 + nrm * w * 2, c0 + d * s0 + nrm * w * 2])
    lines = []                                                  # đường cắt: mép tường x = 0 và y = 0 cắt ngang dải
    for kk in (0, 1):
        pts = []
        for i in range(4):
            p, q = plank[i], plank[(i + 1) % 4]
            if (p[kk] < 0) != (q[kk] < 0):
                pts.append(p + (q - p) * (p[kk] / (p[kk] - q[kk])))
        if len(pts) == 2:
            lines.append(pts)

    def side_clip(poly, kk, keep_neg):
        n_ = (1, 0) if kk == 0 else (0, 1)
        return half(poly, n_[0], n_[1], 0.0) if keep_neg else half(poly, -n_[0], -n_[1], 0.0)

    matname = "fit_" + species                                   # tấm ván mới: gỗ mộc vàng, sàn cũ xám
    pc = plank.mean(axis=0)
    keep = side_clip(side_clip(plank, 0, True), 1, True)
    wastes = [x for x in (side_clip(plank, 0, False), side_clip(side_clip(plank, 0, True), 1, False)) if x is not None]
    keep_piece = Plank(keep, th, T, matname, 30, origin=pc, bevel=0.0)
    waste_pieces = [Plank(x, th, T, matname, 31 + i, origin=pc, bevel=0.0) for i, x in enumerate(wastes)]
    plank_piece = Plank(plank, th, T, matname, 29, origin=pc)

    # tấm ván nguyên đặt áp xuống hàng ván cũ, không chọc vào tường (dài tới sát hai mép tường)
    low = -nrm * w * 2.0
    edge = [c0 + low, c0 + low + nrm * w * 2.0]
    smax = min(min((-0.6 - p[0]) / d[0] for p in edge), min((-0.6 - p[1]) / d[1] for p in edge) if d[1] > 0 else 1e9)
    smin = max((-0.6 - p[1]) / d[1] for p in edge) if d[1] < 0 else s0 - 30
    smin = max(smin, smax - 70.0)
    loose = np.array([c0 + low + d * smin, c0 + low + d * smax, c0 + low + d * smax + nrm * w * 2,
                      c0 + low + d * smin + nrm * w * 2])
    loose_piece = Plank(loose, th, T, matname, 28, origin=pc)
    lc = loose.mean(axis=0)
    t_on0, t_on1 = b_me.t0 + 2.6, b_me.t0 + 4.4
    ncut = max(1, len(lines))
    sp = max(0.9, (b_cu.t1 - 2.2 - (b_cu.t0 + 0.6)) / ncut)
    cut_t = [b_cu.t0 + 0.6 + j * sp for j in range(len(lines))]
    done = [c + sp - 0.3 for c in cut_t]
    t_split = done[-1] if done else b_cu.t1 - 0.5
    kc = keep.mean(axis=0)
    kt = Track(float(kc[0]), float(kc[1]), T, 0)
    wt = []
    for i, x in enumerate(waste_pieces):
        aw = np.array((1.0, 0.0)) if i == 0 else np.array((0.0, 1.0))        # đẩy khỏi đường cưa
        tr = Track(float(x.c[0]), float(x.c[1]), T, 0)
        t_done = done[min(i, len(done) - 1)] if done else t_split
        step = x.c + aw * 3.2
        tr.to(t_done, t_done + 0.35, x=float(step[0]), y=float(step[1]))
        wt.append(tr)
    f0 = b_fi.t0 + 0.5
    ft = Track(float(kc[0] - 34), float(kc[1] - 30), 6.0, 0)      # miếng đã cắt đưa từ ngoài khung vào
    ft.to(f0, f0 + 1.6, x=float(kc[0] - 7), y=float(kc[1] - 7), z=5.0)
    ft.to(f0 + 2.0, f0 + 3.0, x=float(kc[0]), y=float(kc[1]), z=0.0)
    carry = Carry(yaw=2.35)
    carry.hold(f0, f0 + 3.0, ft, dz=T)
    sfx += [(f0, "whoosh", 0.6), (f0 + 3.0, "tap", 1.0), (f0 + 3.2, "snap", 0.8)]
    pen = Pen(sfx)
    pm = b_me.at(0) + 0.5                                         # chỉ dọc hai mép khe để thấy chỗ cần đo
    right = gap[np.argmax(gap[:, 0] + gap[:, 1])]
    for k_, far_ in enumerate(sorted((p for p in gap if np.linalg.norm(p - right) > 1.0), key=lambda p: p[1], reverse=True)[:2]):
        pen.point(pm + k_ * 1.1, pm + k_ * 1.1 + 0.9, [tuple(right), tuple(far_)], T + 0.3, hover=0.3)
    z_top = T + 0.015
    tm = b_ma.at(0) + 0.6
    lstep = max(1.4, (b_ma.t1 - 0.5 - tm) / max(1, len(lines)))
    line_t = []
    for j, (p, q) in enumerate(lines):
        l0 = tm + j * lstep + 0.4
        line_t.append((l0, l0 + 0.9))
        pen.dot(l0 - 0.35, l0, (float(p[0]), float(p[1])), z_top, r=0.32, ink="graphite", until=done[j])
        pen.draw(l0, l0 + 0.9, [tuple(p), tuple(q)], z_top, until=done[j])
    saw = Saw(sfx)
    for j, (p, q) in enumerate(lines):
        dd = (q - p) / np.linalg.norm(q - p)
        saw.cut(cut_t[j], done[j], tuple(p - dd * 0.3), tuple(q + dd * 0.3), T, -0.1, until=done[j], width=0.25)
    glue = None
    if b_fx is not None:                                        # keo dọc hai mối giáp ván cũ
        along = [(gap[i], gap[(i + 1) % len(gap)]) for i in range(len(gap))]
        joints = [e for e in along if not (abs(e[0][0]) < 1e-6 and abs(e[1][0]) < 1e-6)
                  and not (abs(e[0][1]) < 1e-6 and abs(e[1][1]) < 1e-6)]
        glue = Glue(sfx, carry, b_fx, joints, T, room=(-0.45, -0.9))

    ext = max(float(gap[:, 0].max() - gap[:, 0].min()), 26.0)
    view = 58 + ext * 1.1
    mid = (float(gc[0]) - 2, float(gc[1]) - 5, 0)
    ti = b_in.at(0)
    cam = CamTrack(Camera(target=(mid[0] - 8, mid[1] - 6, 0), dist=view * 1.25, tilt=16, azim=-8, fov=24))
    cam.to(ti + 2.0, ti + 3.6, Camera(target=mid, dist=view, tilt=12, fov=24))
    cam.cut(b_ma.t0, Camera(target=mid, dist=view * 0.94, tilt=10, fov=24))
    for j, (p, q) in enumerate(lines):
        c = (p + q) / 2
        cam.to(cut_t[j] - 0.35, cut_t[j] + 0.2,
               Camera(target=(float(c[0]), float(c[1]), 2.0), dist=view * 0.72, tilt=36, azim=-14 if j % 2 == 0 else 12, fov=24))
    cam.to(t_split + 0.3, t_split + 1.2, Camera(target=mid, dist=view, tilt=18, fov=24))
    cam.cut(b_fi.t0, Camera(target=mid, dist=view, tilt=18, azim=-6, fov=24))
    cam.to(b_re.t0 + 0.4, b_re.t0 + 2.4, Camera(target=mid, dist=view * 1.1, tilt=28, azim=-18, fov=26))
    cam.to(b_re.at(1) - 0.2, b_re.t1 - 0.5, Camera(target=mid, dist=view * 1.15, tilt=26, azim=14, fov=26))
    walls = [prism(blk, 0.0, WALL_H, mat=mat(wall_name), bevel=0.3, obj=5 + k3) for k3, blk in enumerate(blocks)]
    under = [box(-260, -200, 0.5, 0.5, -2.0, -0.05, mat=mat("fit_sub"), bevel=0, obj=1, bottom=False, flags=1 | 32)]
    tools = tip["tools"]

    bench = cutting_mat(float(gc[0]), float(gc[1]))

    in_room = lambda t: not (b_ma.t0 <= t < b_fi.t0)
    for path in [pen.path, carry.path] + ([glue.path] if glue is not None else []):
        path.away = np.array(ROOM_AWAY, float)
    carry.path.hop = WALL_H + 3.0                                # sang miếng khác thì nhấc tay cao qua đầu tường
    hands = [Guard(pen.hand, pen.path, blocks, S.total, in_room),
             Guard(carry.mesh, carry.path, blocks, S.total, in_room, pulls=(0.0, 2.0, 4.0))]
    if glue is not None:
        hands.append(Guard(glue.hand, glue.path, blocks, S.total, lambda t: b_fx.t0 <= t < b_re.t0 + 0.2, fresh=True))

    def frame(t):
        on_bench = b_ma.t0 <= t < b_fi.t0
        objs = list(bench) if on_bench else under + walls + [fp.at(fp.pose()) for fp in floor_pieces]
        if on_bench:
            if t < b_cu.t0:
                objs.append(plank_piece.at((float(pc[0]), float(pc[1]), 0.0, th, 0.0)))
            else:
                objs.append(keep_piece.at((float(kc[0]), float(kc[1]), 0.0, th, 0.0)))
                for i, x in enumerate(waste_pieces):
                    s_ = wt[i].at(t)
                    objs.append(x.at((s_[0], s_[1], 0.0, th, 0.0)))
            objs += saw.kerfs(t)
            if t < t_split + 0.5:
                objs.append(saw.mesh(t))
        elif t < b_ma.t0:
            if t >= t_on0:
                u = seg(t, t_on0, t_on1, ease_out)
                objs.append(loose_piece.at((float(lc[0] - d[0] * 90 * (1 - u)), float(lc[1] - d[1] * 90 * (1 - u)),
                                            T * u + 2 * (1 - u), th, 0.0)))
        elif t >= f0:
            s_ = ft.at(t)
            objs.append(keep_piece.at((s_[0], s_[1], s_[2], th, 0.0)))
        objs += pen.marks(t)
        objs.append(hands[0](t))
        objs.append(hands[1](t))
        if glue is not None and b_fx.t0 <= t < b_re.t0 + 0.2:
            objs += glue.meshes(t)
            objs.append(hands[2](t))
        for j, (p, q) in enumerate(lines):
            l0, l1 = line_t[j]
            if l0 - 0.4 <= t < l1 + 0.2:
                dd = (q - p) / np.linalg.norm(q - p)
                nn = np.array((-dd[1], dd[0]))
                if (gc - p) @ nn > 0:
                    nn = -nn
                objs.append(ribbon([tuple(p - dd * 8 + nn * 0.9), tuple(q + dd * 8 + nn * 0.9)], 1.6, mat("steel"),
                                   z=z_top + 0.05, obj=801))
        ov = chrome(S, t, tip["n"], tip["title"], tools)
        al = pulse(t, ti + 2.6, t_on0, 0.3)
        if al:
            ov.append(("badge", (float(gc[0]), float(gc[1]), T), "cross", al))
        al = pulse(t, b_ma.at(0) + 0.5, b_cu.t0, 0.3)
        if al:
            for p_, q_ in lines:
                m_ = (p_ + q_) / 2
                ov.append(("pill", (float(m_[0]), float(m_[1]), T + 0.1), "wall line", "dark", al))
        if glue is not None:
            lab = glue.label(t)
            if lab:
                ov.append(lab)
        al = pulse(t, b_re.t0 + 0.4, b_re.at(1), 0.3)
        if al:
            ov.append(("badge", (float(gc[0]) - 10, float(gc[1]) - 10, 0), "check", al))
        al = pulse(t, b_re.at(1) + 0.4, b_re.t1 - 0.4, 0.4)
        if al:
            ov.append(("ring", (float(gc[0]), float(gc[1]), T), 60, al))
        return [o for o in objs if o is not None], cam.at(t), ov

    sc = Scene(S, frame, sfx, Light(center=(-20, -20, 0), radius=90))
    sc.moments = {"measure": t_on1, "mark": (line_t[0][0] + 0.5) if line_t else tm, "square": (line_t[0][0] + 0.2) if line_t else tm,
                  "cut": (cut_t[0] + sp * 0.45) if cut_t else b_cu.t0 + 1.0, "fit": f0 + 1.3,
                  "fix": (glue.first[0] + 0.3) if glue is not None and glue.first else b_re.t0, "result": b_re.t0 + 2.2}
    return sc
