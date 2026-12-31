"""A tip written by Muse: boards on a cutting mat and a short list of bench actions.

The app turns Muse's tip into a spec (script.json, see tips-plan.js). Each step names actions from a
fixed kit (measure, line, x, cut, dot, drill, screw, nail, glue, join, clamp, sand, note, check) on
the boards it lists. Every action is timed inside its narrated step, the camera moves to it, and the
pen hand, saw, drill, hammer, glue and clamp come in to do it, the same way the hand-built tricks do.

Coordinates in a spec are board-local: u along the board from its left end, v across from its front
edge (the edge nearest the viewer), in the same units the narration speaks (inches or centimeters).
"""
import math

import numpy as np

from scene import Camera, Light, Mesh, mat, ribbon, disc, lathe, merge, rot_z, rod, box
import props
import tricks
from common import Schedule, CamTrack, Pen, Saw, Carry, Track, seg, pulse, lerp, ease, clamp01, vo_duration
from film import Piece, PipePiece, CablePiece, Scene, chrome, ground, setup
import script

WOODS = ("pine", "oak", "walnut", "maple", "teak", "cherry", "mdf")
SURFACES = ("soil", "counter_white", "stove_glass", "stainless", "tile_white", "granite_grey")
STAINS = {"grease": "stain_grease", "coffee": "stain_coffee", "rust": "stain_rust", "limescale": "stain_lime", "dirt": "stain_dirt"}
PAINTS = ("paint_white", "paint_navy", "paint_sage", "paint_terracotta", "paint_yellow", "paint_black")
PIPES = ("pvc", "pvc_grey", "pvc_blue")       # ống nước: «board» kind "pipe", tròn, dài theo u
WIRES = ("wire_red", "wire_blue", "wire_black", "wire_brown", "wire_green", "wire_grey")   # dây điện: kind "cable"
GAP = 7.0                                  # between boards laid side by side
DUR = {"tighten": 4.2, "gauge": 4.4, "dig": 4.6, "seed": 3.6, "plant": 4.8, "water": 4.6, "mulch": 4.4, "cover": 3.4, "spray": 3.8, "sprinkle": 3.8, "scrub": 6.2, "wipe": 5.6, "fitting": 4.6, "strip": 6.2, "tape": 4.4, "paint": 7.0, "peel": 4.2, "measure": 5.0, "line": 4.2, "x": 2.6, "cut": 6.4, "dot": 1.8, "drill": 3.8, "screw": 3.8, "nail": 3.6,
       "glue": 3.8, "join": 4.4, "clamp": 3.2, "sand": 4.2, "note": 3.0, "check": 2.8}
FACTOR = 1.15                              # working steps play a little slower (warp.py)


def _num(x, d=0.0):
    try:
        v = float(x)
        return v if math.isfinite(v) else d
    except (TypeError, ValueError):
        return d


def _side(p, a, d):
    return (p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0]


def split(poly, a, d):
    """Cut a convex polygon by the line through a along d: (left part, right part)."""
    L, R = [], []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp, sq = _side(p, a, d), _side(q, a, d)
        (L if sp > 0 else R).append(p)
        if (sp > 0) != (sq > 0) and abs(sp - sq) > 1e-9:
            u = sp / (sp - sq)
            x = (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)
            L.append(x)
            R.append(x)
    return L, R


def inside(poly, p, eps=0.05):
    n = len(poly)
    sign = 0
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        c = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        if abs(c) < eps * math.hypot(b[0] - a[0], b[1] - a[1]):
            continue
        s = 1 if c > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def area(poly):
    P = np.array(poly, float)
    return abs(float(np.dot(P[:, 0], np.roll(P[:, 1], -1)) - np.dot(P[:, 1], np.roll(P[:, 0], -1)))) / 2


def centroid(poly):
    P = np.array(poly, float)
    return (P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2


def make_piece(board, poly, thick, matname, obj, centre, jacket=False):
    kind = getattr(board, "kind", "board")
    if kind == "pipe" or jacket:                 # jacket: đoạn vỏ dây vừa tuốt ra (ống rỗng)
        return PipePiece(poly, 0.0, thick, matname, obj, centre=centre, wall=0.5 if jacket else 0.12)
    if kind == "cable":
        return CablePiece(poly, 0.0, thick, matname, obj, centre=centre)
    return Piece(poly, 0.0, thick, matname, obj, bevel=0.09, centre=centre)


class Part:
    """One piece of a board between two events (a cut makes new parts)."""

    def __init__(self, board, poly, t0, track, obj, matname, thick, jacket=False):
        self.board, self.poly, self.t0, self.t1 = board, [tuple(map(float, p)) for p in poly], t0, 1e9
        self.c = centroid(self.poly)
        self.piece = make_piece(board, self.poly, thick, matname, obj, self.c, jacket=jacket)
        self.track = track

    def pose(self, t):
        return self.track.at(t)

    def world(self, p, t, z=None):
        """A rest-frame point (x, y[, z]) where it is now."""
        R, tr = self.piece.matrix(self.pose(t))
        q = np.array([p[0], p[1], self.piece.z1 if z is None else z], float)
        return R @ q + tr


class Board:
    def __init__(self, spec, x0, y0, obj):
        self.id = str(spec.get("id") or "A")
        self.L = max(4.0, _num(spec.get("length"), 40.0))
        self.W = max(1.5, _num(spec.get("width"), 8.0))
        self.T = min(8.0, max(0.6, _num(spec.get("thick"), 2.0)))
        w = str(spec.get("wood") or "pine").lower()
        self.mat = w if (w in WOODS or w in SURFACES) else "pine"
        if not spec.get("kind") and self.mat in ("walnut", "cherry", "teak"):
            self.mat = "sawn_" + self.mat            # vân vòm như ván xẻ thật, không sọc đều như nhựa gân
        k = str(spec.get("kind") or "")
        self.kind = k if k in ("pipe", "cable", "part") else "board"
        self.part = None
        if self.kind == "part":                      # xe máy: chi tiết nằm trên thảm cao su
            pk = str(spec.get("part") or "chain")
            self.part = pk if pk in ("chain", "disc", "plug") else "chain"
            self.T = 0.4
            self.mat = "shop_mat"
        if self.kind == "pipe":                      # đường kính ngoài = bề rộng = bề dày
            d = min(11.0, max(1.2, _num(spec.get("diameter"), _num(spec.get("width"), 3.2))))
            self.W = self.T = d
            self.mat = w if w in PIPES else "pvc"
        elif self.kind == "cable":                   # dây điện: vẽ to hơn thật cho dễ nhìn (1.0–2.6)
            d = min(2.6, max(1.0, _num(spec.get("diameter"), _num(spec.get("width"), 1.6))))
            self.W = self.T = d
            self.mat = w if w in WIRES else "wire_red"
        self.x0, self.y0 = x0, y0
        self.obj = obj
        poly = [(x0, y0), (x0 + self.L, y0), (x0 + self.L, y0 + self.W), (x0, y0 + self.W)]
        c = centroid(poly)
        self.parts = [Part(self, poly, -1.0, Track(c[0], c[1], 0, 0), obj, self.mat, self.T)]
        self.nobj = obj + 1

    def p(self, u, v):
        return (self.x0 + _num(u), self.y0 + _num(v))

    def alive(self, t):
        return [q for q in self.parts if q.t0 <= t < q.t1]

    def main(self, t):
        """The part that the steps keep working on: the biggest one still alive."""
        al = self.alive(t) or self.parts[-1:]
        return max(al, key=lambda q: area(q.poly))

    def part_at(self, p, t):
        al = self.alive(t)
        for q in al:
            if inside(q.poly, p):
                return q
        if not al:
            return self.parts[-1]
        return min(al, key=lambda q: math.hypot(q.c[0] - p[0], q.c[1] - p[1]))


def build_n(n):
    setup()
    tricks._materials()                                # đăng ký vật liệu trước: tiến trình con vẽ đoạn nào cũng đủ
    tip = script.TIPS[n - 1]
    spec = tip["spec"]
    if spec.get("fit"):                                # mộc kiểu clip mẫu: chỗ vướng thật, miếng ráp vào đó
        import fit
        return fit.build(tip)
    if spec.get("repair"):                             # sửa nhà từ hỏng đến xong: lát gạch, vòi rò, công tắc đèn
        import repairs
        return repairs.build(tip)
    steps = spec["steps"]
    minimum = {}
    for key, _, _ in tip["beats"]:
        st = next((s for s in steps if s["key"] == key), None)
        ops = st["do"] if st else []
        minimum[key] = 1.4 + sum(DUR.get(o.get("op"), 2.5) for o in ops) + (4.5 if key == "intro" else 0.0) + \
                       (4.0 if key == "result" else 0.0)
    place = str(spec.get("place") or "")             # ống nước: chỗ lắp thật (nhà vệ sinh, gầm bồn rửa, vòi vườn)
    if place:
        import places
        place = place if place in places.PLACES else "bathroom"
        said = next((texts for key, _, texts in tip["beats"] if key == "intro"), [])
        # the water is shut when the last intro sentence starts; then the bad piece is sawn out
        off = 0.15 + sum(vo_duration(x) + 0.28 for x in said[:-1]) if len(said) > 1 else 3.5
        off = max(3.0, off)
        minimum["intro"] = max(minimum.get("intro", 0.0), off + 6.0)
        minimum["result"] = max(minimum.get("result", 0.0), 10.5)
    S = Schedule(tip, minimum=minimum)
    sfx = []

    # ---- lay the boards out: one under another, centred on the mat
    boards, order = {}, []
    y = 0.0
    specs = spec.get("boards") or [{"id": "A", "length": 40, "width": 8, "thick": 2}]
    for k, bs in enumerate(specs[:4]):
        L = max(4.0, _num(bs.get("length"), 40.0))
        W = max(1.5, _num(bs.get("width"), 8.0))
        b = Board(bs, -L / 2, y, 100 + 20 * k)
        boards[b.id] = b
        order.append(b)
        gap = 15.0 if b.kind == "pipe" else GAP          # ống: lưỡi cưa dài, để xa kẻo xuyên ống bên
        y += b.W + gap
    span_y = y - gap
    for b in order:                                   # centre the stack on y = 0
        dy = -span_y / 2
        b.y0 += dy
        for q in b.parts:
            q.poly = [(px, py + dy) for px, py in q.poly]
            q.c = centroid(q.poly)
            q.piece = make_piece(b, q.poly, b.T, b.mat, b.obj, q.c)
            q.track = Track(q.c[0], q.c[1], 0, 0)
    extent = max(max(b.L for b in order), span_y)
    first = order[0]

    def board(name):
        return boards.get(str(name or "")) or first

    # ---- dọn dẹp: vết bẩn có sẵn từ đầu (thấy vấn đề trước), nước xịt, bột, bọt
    dirt = []                                         # {b, x, y, r, mat, on, off, kind}
    rng = np.random.default_rng(1000 + n)
    for k, bs in enumerate(specs[:4]):
        b = order[k]
        for stn in (bs.get("stains") or [])[:8]:
            at = stn.get("at") or [b.L / 2, b.W / 2]
            cx, cy = b.p(_num(at[0], b.L / 2), _num(at[1] if len(at) > 1 else b.W / 2, b.W / 2))
            size = min(12.0, max(1.0, _num(stn.get("size"), 4.0)))
            m_ = STAINS.get(str(stn.get("type") or "grease"), "stain_grease")
            for _ in range(int(10 + size * 2)):
                a_, d_ = rng.uniform(0, 2 * math.pi), size * 0.5 * math.sqrt(rng.uniform(0, 1))
                dirt.append({"b": b, "x": cx + d_ * math.cos(a_), "y": cy + d_ * math.sin(a_) * 0.8,
                             "r": size * rng.uniform(0.12, 0.24), "mat": m_, "on": -1.0, "off": 1e9, "kind": "stain"})

    def sweep(b, pos, g0, g1, hx, hy, kinds=None):
        """Đồ bẩn nằm dưới miếng bọt biển / khăn lúc nó đi qua thì biến mất."""
        fit_all()
        ts = np.arange(g0, g1, 0.04)
        P = np.array([pos(tt) for tt in ts]) if len(ts) else np.zeros((0, 2))
        for d in dirt:
            if d["b"] is not b or d["off"] < g0 or (kinds and d["kind"] not in kinds):
                continue
            hit = (np.abs(P[:, 0] - d["x"]) < hx + d["r"] * 0.5) & (np.abs(P[:, 1] - d["y"]) < hy + d["r"] * 0.5) & (ts > d["on"])
            if hit.any():
                d["off"] = min(d["off"], float(ts[np.argmax(hit)]))

    pen = Pen(sfx)
    saw = Saw(sfx)
    carry = Carry()
    stickers = []          # (t_from, t_until, board, rest point, fn(t) -> mesh in rest frame)
    tapes = []             # sơn: băng dính đã dán {b, a, c, w, p0, p1} (p0..p1: lúc bóc)
    pegs = []              # làm vườn: que đánh dấu, nhổ đi khi đào lỗ ở đó
    events = []            # (t0, t1, fn(t, objs, ov)) props and labels, world frame
    joins = []             # (t, board a, board b, seam points (rest frame of a))
    beads = []             # vị trí các vệt keo gỗ trong «stickers», để tắt khi hai tấm đã ép vào nhau
    clamp_ends = []        # giờ tháo kẹp (lúc bắt đầu chà nhám)
    focus = []             # (t0, t1, world point, dist, tilt)

    def world_of(b, p, t, z=None):
        return b.part_at(p, t).world(p, t, z)

    def top(b):
        return b.T + 0.016 + (props.part_top(b.part) if b.kind == "part" else 0.0)

    def part_geo(b):
        cx, cy = b.x0 + b.L / 2, b.y0 + b.W / 2
        if b.part == "disc":
            return {"c": (cx, cy), "R": min(b.L, b.W) * 0.42}
        if b.part == "plug":
            return {"x0": cx - 6.8, "y": cy}
        return {"x0": b.x0 + 2.0, "x1": b.x0 + b.L - 2.0, "y": cy}
    marks = {}                                        # bảng: board id -> [(t, bolt index)]
    fitted = {}                                       # ống: (board id, đầu) -> cút đang lắp ở đó
    cut_at = {}                                       # ống: board id -> chỗ đã cưa (đầu mới)
    shown = set()                                     # mẹo đã minh họa rồi (độ sâu ổ nối…)
    held = []                                         # (t0, t1) đang đếm giữ: khỏi hiện thêm chữ «HOLD…»
    unit_cm = str((script.GEN or {}).get("units") or "cm").startswith("c")

    def bench_hand(pose, at, fingers, back=(0.0, 0.0, 1.0), obj=798):
        x = np.array(fingers, float)
        x /= np.linalg.norm(x)
        z = np.array(back, float)
        z -= x * float(x @ z)
        z /= np.linalg.norm(z)
        return props.hand_on(pose, np.array(at, float), np.stack([x, np.cross(z, x), z], axis=1), obj=obj)

    def pipe_end(b, u, t):
        """World point at the middle of the pipe, u along it."""
        p = b.p(u, b.W / 2)
        return np.array(b.part_at((min(max(p[0], b.x0 + 0.05), b.x0 + b.L - 0.05), p[1]), t).world(p, t, b.T / 2.0))

    def depth_demo(b, beat):
        """A clear coupling goes on the end, the pipe is marked at its mouth, and the hidden length is measured."""
        g0, g1 = beat.t0 + 0.9, beat.t1 - 0.3
        right = b.id in cut_at
        u, sg = (cut_at[b.id], 1.0) if right else (0.0, -1.0)
        r = b.T / 2.0
        deep = r * 1.9
        e = pipe_end(b, u, g0)
        m0 = e[0] - sg * deep
        t_on, t_off = g0 + (g1 - g0) * 0.3, g0 + (g1 - g0) * 0.5

        def ev(tt, objs, ov):
            off = sg * 8.0 * (1.0 - seg(tt, g0, t_on)) + sg * (deep + 2.6) * seg(tt, t_off, t_off + 0.9)
            objs.append(tricks.see_through_socket(m0 + off, m0 + off + sg * (deep + 3.6), e[1], e[2], r))
            a = pulse(tt, t_off + 0.9, g1, 0.3)
            if a:
                ov.append(("dim", (m0, e[1] - r - 0.4, e[2]), (e[0], e[1] - r - 0.4, e[2]),
                           ("%.0f cm goes inside" % deep) if unit_cm else "this much goes inside", a, 170))
            a = pulse(tt, t_on - 0.2, t_off + 0.9, 0.25)
            if a:
                ov.append(("pill", (e[0], e[1] + 1.0, e[2] + 4.6), "Socket depth", "accent", a))

        events.append((g0, g1, ev))
        pen.draw(t_on, t_on + 0.7, [b.p(u - sg * deep, b.W * 0.1), b.p(u - sg * deep, b.W * 0.9)], top(b), width=0.3,
                 attach=(b, b.p(u - sg * deep, b.W / 2)), surface=surface(b))
        focus.append((g0, g1, np.array((e[0] - sg * 0.5, e[1], e[2])), 0.2, 40, -8.0 * sg, 34.0))
        sfx.append((t_on - 0.1, "tap", 1.0))
        sfx.append((g0 + 0.1, "slide", 0.7))

    def inside_sand(b, g0, g1):
        """Sandpaper rolled up and turned inside the bore, seen end on."""
        r = b.T / 2.0
        u = cut_at.get(b.id, b.L)
        e = pipe_end(b, u, g0)

        def ev(tt, objs, ov):
            k = math.sin((tt - g0) * 2 * math.pi * 1.7)
            out = 7.0 * (1.0 - seg(tt, g0, g0 + 0.6)) + 7.0 * seg(tt, g1 - 0.5, g1)
            tip_ = np.array((e[0] - 1.6 + 1.1 * k + out, e[1], e[2]))
            objs.append(tricks.roll(tip_, (1.0, -0.06, 0.05), tt))
            objs.append(bench_hand("grab", tip_ + (12.6, -1.2, 1.6), (-0.85, 0.2, -0.45)))
            a = pulse(tt, g0 + 0.5, g1 - 0.2, 0.3)
            if a:
                ov.append(("pill", (e[0], e[1] + 1.5, e[2] + 4.4), "Inside too: no burrs in the bore", "accent", a))
            dst = props.dust(int(g0 * 7) % 991, (e[0] + 0.6, e[1]), 1.4, 0.0, n=26, age=(tt - g0) / (g1 - g0))
            if dst is not None:
                objs.append(dst)

        events.append((g0, g1, ev))
        sfx.append((g0 + 0.5, "sand", g1 - g0 - 0.9))
        focus.append((g0, g1, np.array((e[0] + 1.5, e[1], e[2])), 0.2, 60, 50.0, 40.0))

    def socket_coat(b, g0, g1, shape, what):
        """The fitting stood up with its mouth to the camera, the brush going round inside it."""
        r = b.T / 2.0
        u = cut_at.get(b.id, b.L)
        e = pipe_end(b, u, g0)
        d = np.array((-0.18, -0.55, 0.82))
        d /= np.linalg.norm(d)
        base = np.array((e[0] + 8.5, e[1] - 1.0, 1.6))
        side = np.cross(d, (0.0, 0.0, 1.0))
        side /= np.linalg.norm(side)
        lift_ = np.cross(side, d)

        def ev(tt, objs, ov):
            coat = seg(tt, g0 + 1.1, g1 - 0.7)
            slide = 7.0 * (1.0 - seg(tt, g0, g0 + 0.6))
            m, mouth, ri = tricks.socket_standing(base + (slide, 0.0, 0.0), d, r, shape, coat)
            objs.append(m)
            if g0 + 0.7 <= tt < g1 - 0.2:
                a_ = coat * 2 * math.pi * 1.5 + 0.6
                ring_ = side * math.cos(a_) * ri * 0.62 + lift_ * math.sin(a_) * ri * 0.62
                into = seg(tt, g0 + 0.7, g0 + 1.1) * (1.0 - seg(tt, g1 - 0.7, g1 - 0.2))
                tip_ = np.array(mouth) + ring_ + d * (3.0 - 3.9 * into)
                objs.append(props.dauber(tuple(tip_), tilt_dir=props.view((0.82, -0.12, 0.56)), arm=(1.0, 0.1, 0.35)))
            off = props.view((11.0, 4.5, 0.0))
            objs.append(props.cement_tin((e[0] + 8.5 + off[0], e[1] + off[1])))
            a = pulse(tt, g0 + 0.5, g1 - 0.15, 0.3)
            if a:
                ov.append(("pill", tuple(np.array(mouth) + (0.0, 1.0, 3.2)), "%s inside the socket too" % what, "accent", a))

        events.append((g0, g1, ev))
        sfx.append((g0 + 1.1, "squeeze", g1 - g0 - 1.8))
        focus.append((g0, g1, base + d * r * 2.6, 0.2, 40, 4.0, 36.0))
    def fit_all():
        """Xe máy: vết bẩn / giọt dầu nằm trên chi tiết, không lơ lửng trên thảm (mỗi thứ chỉnh một lần)."""
        for d in dirt:
            if d.get("fit"):
                continue
            d["fit"] = True
            b = d["b"]
            if b.kind != "part" or d["kind"] == "foam":
                continue
            g = part_geo(b)
            if b.part == "chain":
                d["x"] = min(max(d["x"], g["x0"]), g["x1"] - 1.0)
                d["y"] = g["y"] + max(-0.85, min(0.85, (d["y"] - g["y"]) * 0.25))
                d["r"] = min(d["r"], 0.45)
            elif b.part == "plug":
                d["x"] = min(max(d["x"], g["x0"]), g["x0"] + 13.0)
                d["y"] = g["y"] + max(-0.6, min(0.6, (d["y"] - g["y"]) * 0.3))
                d["r"] = min(d["r"], 0.4)
            else:
                cx_, cy_ = g["c"]
                dx, dy = d["x"] - cx_, d["y"] - cy_
                rr = math.hypot(dx, dy)
                if rr > g["R"] * 0.95:
                    d["x"], d["y"] = cx_ + dx / rr * g["R"] * 0.9, cy_ + dy / rr * g["R"] * 0.9

    def surface(b):
        """Ống / dây tròn: độ cao mặt ống tại (x, y) của khung gốc, để nét bút ôm theo ống. Tấm gỗ: None."""
        if b.kind not in ("pipe", "cable"):
            return None
        r, cy = b.T / 2.0, b.y0 + b.W / 2.0
        return lambda x, y: r + math.sqrt(max(0.0, r * r - (y - cy) ** 2)) + 0.03

    # ---- turn each action into timed motion
    for key, _, _ in tip["beats"]:
        st = next((s for s in steps if s["key"] == key), None)
        if not st or not st["do"]:
            continue
        beat = S[key]
        ops = st["do"]
        stp = st                                      # («st» bên dưới còn dùng cho tư thế của phôi)
        lead = 0.9 if key != "intro" else 4.4
        room = max(0.5, beat.t1 - beat.t0 - lead - 0.4)
        want = sum(DUR.get(o.get("op"), 2.5) for o in ops)
        scale = room / want if want else 1.0
        t = beat.t0 + lead
        for o in ops:
            kind = o.get("op")
            dur = DUR.get(kind, 2.5) * min(1.6, max(0.75, scale))
            t0, t1 = t, t + dur
            t = t1
            b = board(o.get("board"))
            z = top(b)
            sf = surface(b)
            if kind == "measure":
                u0, u1 = _num(o.get("from"), 0.0), _num(o.get("to"), b.L / 2)
                back = str(o.get("edge") or "front") == "back"
                v = b.W + 0.7 if back else -0.7
                if sf:                                   # ống: thước dây nằm dọc đỉnh ống
                    v = b.W / 2
                p0, p1 = b.p(u0, v), b.p(u1, v)
                label = str(o.get("label") or "")[:18]
                tick = b.p(u1, b.W / 2 if sf else (b.W - 0.8 if back else 0.8))
                pen.dot(t0 + dur * 0.45, t0 + dur * 0.45 + 1.0, tick, sf(*tick) if sf else z, r=0.36, ink="graphite",
                        attach=(b, (tick[0] + (0.5 if u1 < u0 else -0.5), tick[1])))   # stays on the measured piece

                short = None
                if abs(u1 - u0) < 8.0 <= b.L:            # đoạn đo ngắn: hộp thước dây che mất, nên đặt một đoạn thước không hộp
                    e = u0 if min(u0, b.L - u0) < min(u1, b.L - u1) else u1
                    short = tuple(b.p(x, v) for x in sorted((e, e + (8.0 if e < b.L / 2 else -8.0))))

                zt = b.T + 0.37 if b.mat == "soil" else z

                def tape_ev(tt, objs, ov, b=b, p0=p0, p1=p1, t0=t0, t1=t1, label=label, z=zt, short=short):
                    out = seg(tt, t0, t0 + 1.2) * (1 - seg(tt, t1 - 0.8, t1))
                    if out <= 0:
                        return
                    w0, w1 = world_of(b, p0, tt), world_of(b, p1, tt)
                    if short:
                        r0, r1 = world_of(b, short[0], tt), world_of(b, short[1], tt)
                        objs.append(props.tape(tuple(r0[:2]), tuple(r1[:2]), z=z + 0.02, reach=out, case=False))
                    else:
                        objs.append(props.tape(tuple(w0[:2]), tuple(w1[:2]), z=z + 0.02, reach=out))
                    a = pulse(tt, t0 + 1.0, t1 - 0.4, 0.3)
                    if a and label:
                        ov.append(("dim", tuple(w0[:2]) + (z,), tuple(w1[:2]) + (z,), label, a, 46))

                events.append((t0, t1, tape_ev))
                sfx.append((t0 + 0.1, "zip", 0.9))
                sfx.append((t1 - 0.7, "zip", 0.6))
                focus.append((t0, t1, world_of(b, lerp(np.array(p0), np.array(p1), 0.6), t0), 0.55, 30))
            elif kind == "line":
                if o.get("from") is not None and o.get("to") is not None:
                    a = b.p(*(list(o["from"]) + [0, 0])[:2])
                    c = b.p(*(list(o["to"]) + [0, 0])[:2])
                    pts = [a, c]
                    square = None
                else:
                    u = _num(o.get("at"), b.L / 2)
                    ang = math.radians(min(150.0, max(30.0, _num(o.get("angle"), 90.0))))
                    if sf:
                        ang = math.pi / 2
                    a = b.p(u, 0.0)
                    c = (a[0] + math.cos(ang) / math.sin(ang) * b.W, a[1] + b.W)
                    if sf:                               # ống: vạch quanh nửa trên của ống
                        a, c = b.p(u, b.W * 0.1), b.p(u, b.W * 0.9)
                    pts = [a, c]
                    square = None if sf else (a, ang)
                mid = tuple((np.array(pts[0]) + np.array(pts[1])) / 2)
                draw0, draw1 = t0 + 1.4, t1 - 0.6
                if b.kind == "pipe" and o.get("from") is None and tricks.wants_paper(stp):     # quấn giấy rồi mới kẻ theo mép
                    u_ = _num(o.get("at"), b.L / 2)
                    e_ = pipe_end(b, u_, t0)
                    r_ = b.T / 2.0
                    p0_, p1_ = t0 + 0.2, max(t1, beat.t1 - 0.35)

                    def pw_ev(tt, objs, ov, e_=e_, r_=r_, p0_=p0_, p1_=p1_):
                        out = seg(tt, p1_ - 0.4, p1_) * 9.0 + (1.0 - seg(tt, p0_, p0_ + 0.5)) * 11.0
                        k_ = 0.36 + 0.64 * seg(tt, p0_ + 0.4, p0_ + 2.4)      # tờ giấy trượt vào rồi quấn quanh ống
                        objs.append(tricks.paper_wrap(e_[0] - 0.16 - out, e_[1], e_[2], r_, k_, width=9.0))
                        a = pulse(tt, p0_ + 2.4, p1_ - 0.3, 0.25)
                        if a:
                            ov.append(("pill", (e_[0] - 3.0, e_[1] + 1.0, e_[2] + 4.4), "Edges meet = square line", "accent", a))

                    events.append((p0_, p1_, pw_ev))
                    sfx.append((p0_ + 0.2, "slide", 1.6))
                    draw0, draw1 = t0 + 2.8, max(t0 + 3.8, t1 - 0.4)
                    focus.append((t0, p1_, np.array((e_[0] - 3.0, e_[1], e_[2])), 0.3, 38, -6.0, 34.0))
                joint_ = fitted.get((b.id, "right"))
                across = sf and o.get("from") is not None and joint_ is not None and tricks.wants_across(stp)
                if across:                                                     # vạch đi tiếp sang cút
                    draw1 = draw0 + (t1 - 0.6 - draw0) * 0.55
                    r_ = b.T / 2.0
                    u_ = joint_["u"]
                    q0, q1 = b.p(u_ - r_ * 1.4, b.W / 2), b.p(u_ + r_ * 1.35, b.W / 2)
                    joint_["line"] = (draw1, t1 - 0.6, q0[0], q1[0])
                    # tay đi tiếp theo vạch trên cút; chính vạch đó nằm trên cút (xem fit_mesh)
                    pen.path.add(draw1, t1 - 0.6, lambda u, q0=q0, q1=q1, h=r_ * 2.2 + 0.08: (q0[0] + (q1[0] - q0[0]) * u, q0[1], h))
                    sfx.append((draw1, "scratch", max(0.2, t1 - 0.6 - draw1), 0.6))
                pen.draw(draw0, draw1, pts, z, width=0.22 if sf else 0.15, attach=(b, mid), surface=sf)
                if square:
                    def sq_ev(tt, objs, ov, b=b, square=square, t0=t0, t1=t1, z=z):
                        if not (t0 <= tt < t1):
                            return
                        out = (1 - seg(tt, t0, t0 + 1.0)) * 14 + seg(tt, t1 - 0.5, t1) * 14
                        (ax, ay), ang = square
                        w = world_of(b, (ax, ay), tt)
                        rz = b.part_at((ax, ay), tt).pose(tt)[3]
                        if abs(ang - math.pi / 2) < 0.02:
                            objs.append(props.set_square(w[0] + 0.05, w[1] - 0.1 - out, z + 0.01, rz=rz))
                        else:
                            ov.append(("pill", (w[0], w[1] - 2.6, z), "%d°" % round(math.degrees(ang)), "accent",
                                       pulse(tt, t0 + 0.4, t1, 0.3)))

                    events.append((t0, t1, sq_ev))
                    sfx.append((t0 + 0.9, "tap", 0.6))
                focus.append((t0, t1, world_of(b, mid, t0), 0.42, 40))
            elif kind == "x":
                at = o.get("at")
                if isinstance(at, (list, tuple)) and len(at) >= 2:
                    p = b.p(at[0], at[1])
                else:
                    u = _num(at, b.L * 0.85)
                    p = b.p(u, b.W / 2)
                r = min(1.6, b.W * 0.22)
                pen.cross(t0 + 0.4, t1 - 0.3, p, z, r=r, attach=(b, p), surface=sf)
                focus.append((t0, t1, world_of(b, p, t0), 0.38, 40))
            elif kind == "cut":
                u = _num(o.get("at"), b.L / 2)
                ang = math.radians(min(150.0, max(30.0, _num(o.get("angle"), 90.0))))
                if sf:                                   # ống cắt vuông
                    ang = math.pi / 2
                a = b.p(u, 0.0)
                d = (math.cos(ang), math.sin(ang))
                c = (a[0] + d[0] / d[1] * b.W, a[1] + b.W)
                part = b.part_at(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), t0)
                wa, wc = part.world(a, t0)[:2], part.world(c, t0)[:2]
                dd = (wc - wa) / (np.linalg.norm(wc - wa) + 1e-9)
                t_saw = t1 - 1.5
                if b.kind == "cable":                         # dây điện: cắt bằng kìm cắt, không cưa
                    jp_ = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                    r_ = b.T / 2.0

                    def ct_ev(tt, objs, ov, b=b, jp_=jp_, t0=t0, t_saw=t_saw, r_=r_, part=part):
                        if not (t0 + 0.2 <= tt < t_saw + 0.9):
                            return
                        w = part.world(jp_, min(tt, t_saw - 0.01), r_)
                        lift = 7 * (1 - seg(tt, t0 + 0.2, t0 + 0.9)) + 7 * seg(tt, t_saw + 0.3, t_saw + 0.9)
                        op = 1.0 - seg(tt, t_saw - 0.9, t_saw)
                        objs.append(props.pliers((w[0], w[1], w[2] + lift), back=(0.7, -0.35, 0.62), open_=op, kind="cutter", arm=(0.9, -0.2, 0.4)))
                    events.append((t0 + 0.2, t_saw + 0.9, ct_ev))
                    sfx.append((t_saw - 0.05, "snap", 0.6))
                else:
                    if b.kind == "pipe":
                        saw.style = "hack"
                        cut_at[b.id] = u
                    saw.cut(t0 + 0.2, t_saw, tuple(wa - dd * 0.4), tuple(wc + dd * 0.4), b.T, -0.1, until=t_saw + 0.25)
                plus, minus = split(part.poly, a, d)          # plus: the side toward +x (d points to the back)
                waste_left = str(o.get("waste") or "right") == "left"
                if len(plus) >= 3 and len(minus) >= 3:
                    part.t1 = t_saw
                    keep, waste = (plus, minus) if waste_left else (minus, plus)
                    st0 = part.pose(t_saw)
                    R = np.array([[math.cos(st0[3]), -math.sin(st0[3])], [math.sin(st0[3]), math.cos(st0[3])]])

                    def track_for(poly, st0=st0, R=R, part=part):
                        cc = np.array(centroid(poly))
                        pos = np.array(st0[:2]) + R @ (cc - np.array(part.c))
                        return Track(pos[0], pos[1], st0[2], st0[3])

                    kt = track_for(keep)
                    kp = Part(b, keep, t_saw, kt, b.nobj, b.mat, b.T)
                    wt = track_for(waste)
                    wc_ = np.array(centroid(waste)) - np.array(centroid(keep))
                    away = R @ (wc_ / (np.linalg.norm(wc_) + 1e-9))
                    st = wt.at(t_saw)
                    wt.to(t_saw + 0.2, t_saw + 1.3, x=st[0] + away[0] * (extent * 0.8 + 20), y=st[1] + away[1] * (extent * 0.8 + 20),
                          lift=1.5)
                    wp = Part(b, waste, t_saw, wt, b.nobj + 1, b.mat, b.T)
                    b.nobj += 2
                    b.parts += [kp, wp]
                    sfx.append((t_saw + 0.15, "crack", 0.5))
                    sfx.append((t_saw + 0.3, "slide", 0.9))
                mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                focus.append((t0, t1, part.world(mid, t0), 0.55, 36))
            elif kind in ("dot", "note") and b.kind == "pipe" and "depth" not in shown and tricks.wants_depth(stp) \
                    and not any(o2.get("op") in ("glue", "fitting", "sand", "cut") for o2 in ops) \
                    and (b.id, "right" if b.id in cut_at else "left") not in fitted:      # đầu đó đã lắp cút thì thôi
                shown.add("depth")
                depth_demo(b, beat)
                if kind == "note":
                    text_ = str(o.get("text") or "")[:40]
                    if "=" in text_:
                        def mn_ev(tt, objs, ov, text_=text_, t0=beat.t0 + 1.0, t1=beat.t1 - 0.2):
                            a = pulse(tt, t0, t1, 0.3)
                            if a:
                                ov.append(("pill", (780, 150), text_, "dark", a))
                        events.append((beat.t0, beat.t1, mn_ev))
            elif kind in ("dot", "drill", "screw", "nail"):
                at = o.get("at") if isinstance(o.get("at"), (list, tuple)) and len(o.get("at")) >= 2 else (b.L / 2, b.W / 2)
                p = b.p(at[0], at[1])
                w = world_of(b, p, t0)
                if kind == "dot":
                    pen.dot(t0 + 0.2, t1 - 0.2, p, sf(*p) if sf else z, attach=(b, p))
                    if b.mat == "soil":                       # trên đất chấm bút không thấy: cắm thêm que đánh dấu trắng
                        peg = merge([box(p[0] - 0.25, p[1] - 0.12, p[0] + 0.25, p[1] + 0.12, z - 0.5, z + 3.2, mat=mat("plug_ceramic"), bevel=0.05),
                                     box(p[0] - 0.7, p[1] - 0.13, p[0] + 0.7, p[1] + 0.13, z + 2.0, z + 3.4, mat=mat("plug_ceramic"), bevel=0.08)])
                        rec = {"b": b, "x": p[0], "y": p[1], "off": 1e9}
                        pegs.append(rec)
                        stickers.append((t1 - 0.3, 1e9, b, p, lambda tt, peg=peg, rec=rec: peg if tt < rec["off"] else None))

                elif kind == "drill":
                    td = t0 + 0.8

                    def dr_ev(tt, objs, ov, b=b, p=p, td=td, z=z, t1=t1):
                        if not (td - 0.7 <= tt < t1):
                            return
                        w = world_of(b, p, tt)
                        down = seg(tt, td - 0.7, td + 0.1)
                        up = seg(tt, t1 - 0.8, t1)
                        zt = z + 8.0 * (1 - down) + 12.0 * up - 1.4 * seg(tt, td + 0.1, td + 1.4) * (1 - up)
                        objs.append(props.drill((w[0], w[1], zt), spin=tt * 60))
                        dst = props.dust(int(td * 13) % 997, (w[0], w[1]), 0.9, z, n=50, age=(tt - td) / 1.2)
                        if dst is not None:
                            objs.append(dst)

                    events.append((td - 0.7, t1, dr_ev))
                    stickers.append((td + 1.1, 1e9, b, p, lambda tt, p=p, z=z: disc((p[0], p[1], z + 0.004), 0.34, mat("hole"),
                                                                                       obj=961)))
                    sfx.append((td, "drill", 1.4))
                elif kind == "screw":
                    ts = t0 + 0.9
                    deep = 1.3 if o.get("proud") else 2.6    # vít làm móc treo thì để nhô ra

                    def sc_ev(tt, objs, ov, b=b, p=p, ts=ts, z=z, t1=t1, deep=deep):
                        if tt < ts - 0.7:
                            return
                        w = world_of(b, p, tt)
                        down = seg(tt, ts - 0.7, ts)
                        drive = seg(tt, ts, ts + 1.4)
                        objs.append(props.screw((w[0], w[1], z + 9.0 * (1 - down)), depth=deep * drive, turn=drive * 18))
                        if tt < t1:
                            up = seg(tt, t1 - 0.6, t1)
                            objs.append(props.drill((w[0], w[1], z + 9.0 * (1 - down) + 3.6 - deep * drive + 14 * up), spin=tt * 45))

                    events.append((ts - 0.7, 1e9, sc_ev))
                    sfx.append((ts, "drill", 1.3))
                else:
                    nails = props.Nailing(sfx, [tuple(w[:2])], t0 + 0.6, z=z - 0.016)
                    events.append((t0 + 0.3, 1e9, lambda tt, objs, ov, nails=nails: objs.extend(nails.meshes(tt))))
                    events.append((t0 + 0.3, t1, lambda tt, objs, ov, nails=nails: ov.extend(nails.rings(tt))))
                focus.append((t0, t1, w, 0.4, 42))
            elif kind == "glue":
                coat = tricks.wants_socket_coat(stp) if b.kind == "pipe" else None
                joint_ = fitted.get((b.id, "right"))
                if sf and joint_ is not None and joint_["off"] > 1e8:          # tháo cút ướm thử ra rồi mới bôi keo
                    joint_["off"] = t0
                    sfx.append((t0 + 0.05, "slide", 0.6))
                if coat:
                    shape = next((str(x.get("type") or "coupling").lower() for s_ in steps for x in s_["do"] if x.get("op") == "fitting"), "coupling")
                    what = "Primer" if "primer" in tricks.words(stp) else "Cement"
                    if coat == "only":
                        socket_coat(b, t0, t1, shape, what)
                        continue
                    half = t0 + (t1 - t0) * 0.45
                    socket_coat(b, half, t1, shape, what)
                    t1 = half
                edge = str(o.get("edge") or "right")
                if edge == "left":
                    pts = [b.p(0.6, 0.6), b.p(0.6, b.W - 0.6)]
                elif edge in ("top", "face"):
                    pts = [b.p(b.L * 0.2, b.W / 2), b.p(b.L * 0.8, b.W / 2)]
                elif edge == "back":
                    pts = [b.p(b.L * 0.1, b.W - 0.6), b.p(b.L * 0.9, b.W - 0.6)]
                else:
                    pts = [b.p(b.L - 0.6, 0.6), b.p(b.L - 0.6, b.W - 0.6)]
                if sf:                                   # ống: vòng keo quanh đầu ống («at»: đầu ống sau khi cắt)
                    ue = _num(o.get("at"), 0.0 if edge == "left" else b.L) + (0.9 if edge == "left" else -0.9)
                    pts = [b.p(ue, b.W * 0.1), b.p(ue, b.W * 0.9)]
                g0, g1 = t0 + 0.6, t1 - 0.6
                mid = tuple((np.array(pts[0]) + np.array(pts[1])) / 2)

                def bead(tt, pts=pts, g0=g0, g1=g1, z=z, sf=sf):
                    u = clamp01((tt - g0) / (g1 - g0))
                    if u <= 0.02:
                        return None
                    p0, p1 = np.array(pts[0]), np.array(pts[0]) + (np.array(pts[1]) - np.array(pts[0])) * u
                    q = [tuple(p0 + (p1 - p0) * k / 12.0) for k in range(13)] if sf else [tuple(p0), tuple(p1)]
                    return ribbon([(x, yy, (sf(x, yy) if sf else z) + 0.02) for x, yy in q], 1.4 if sf else 0.5,
                                  mat("pvc_primer" if sf else "glue_wet"), z=None, obj=960)

                if not sf:
                    beads.append(len(stickers))
                stickers.append((g0, 1e9, b, mid, bead))

                def gl_ev(tt, objs, ov, b=b, pts=pts, g0=g0, g1=g1, z=z, sf=sf):
                    if not (g0 - 0.5 <= tt < g1 + 0.5):
                        return
                    u = clamp01((tt - g0) / (g1 - g0))
                    p = np.array(pts[0]) + (np.array(pts[1]) - np.array(pts[0])) * u
                    w = world_of(b, tuple(p), tt)
                    lift = 9 * (1 - seg(tt, g0 - 0.5, g0)) + 9 * seg(tt, g1, g1 + 0.5)
                    h = sf(p[0], p[1]) if sf else z
                    if sf:                               # ống nước: lon keo trên bàn, tay cầm cọ bông chấm quanh đầu ống
                        dab = 0.25 * math.sin(tt * 11.0)
                        objs.append(props.dauber((w[0], w[1] + dab, h + 0.1 + lift), tilt_dir=props.view((0.62, -0.02, 0.78))))
                        off = props.view((5.0, -7.5, 0.0))
                        end = world_of(b, pts[0], g0)
                        objs.append(props.cement_tin((end[0] + off[0], end[1] + off[1])))
                    else:
                        objs.append(props.glue_bottle((w[0], w[1], h + 0.1 + lift), tilt_dir=props.view((0.78, -0.02, 0.62))))

                events.append((g0 - 0.5, g1 + 0.5, gl_ev))
                sfx.append((g0, "squeeze", g1 - g0))
                focus.append((t0, t1, world_of(b, mid, t0), 0.45, 40))
            elif kind == "strip" and b.kind == "cable":
                end = str(o.get("end") or "right")
                sgn = -1.0 if end == "left" else 1.0
                lnum = min(b.L * 0.4, max(0.4, _num(o.get("length"), 1.2)))
                ue = _num(o.get("at"), 0.0 if end == "left" else b.L)
                uc = ue - sgn * lnum                      # chỗ dao khía vòng
                a, c = b.p(uc, 0.0), b.p(uc, b.W)
                part = b.part_at(b.p(uc - sgn * 0.3, b.W / 2), t0)
                t_cut = t0 + dur * 0.55
                kp = b.p(uc, b.W / 2)

                t_pull = t_cut + 1.4                      # kìm kẹp ở vạch, bóp, rồi kéo vỏ tuột ra đầu dây

                def knife_ev(tt, objs, ov, b=b, kp=kp, t0=t0, t_cut=t_cut, part=part, sgn=sgn, lnum=lnum, t_pull=t_pull):
                    if not (t0 + 0.3 <= tt < t_pull + 0.7):
                        return
                    w = np.array(part.world(kp, min(tt, t_cut - 0.01), b.T / 2.0))
                    lift = 7 * (1 - seg(tt, t0 + 0.3, t0 + 1.0)) + 7 * seg(tt, t_pull + 0.1, t_pull + 0.7)
                    op = 1.0 - seg(tt, t0 + 1.0, t_cut - 0.3) + seg(tt, t_pull, t_pull + 0.3)
                    slide = seg(tt, t_cut + 0.1, t_pull) * (lnum + 3.0) * sgn
                    objs.append(props.pliers((w[0] + slide, w[1], w[2] + lift), back=(0.7, -0.35, 0.62), open_=min(1.0, op), kind="stripper", arm=(0.9, -0.2, 0.4)))

                events.append((t0 + 0.3, t_pull + 0.7, knife_ev))
                sfx.append((t_cut - 0.4, "snap", 0.4))
                sfx.append((t_cut + 0.2, "slide", 1.0))
                plus, minus = split(part.poly, a, (0.0, 1.0))
                if len(plus) >= 3 and len(minus) >= 3:
                    part.t1 = t_cut
                    keep, jacket = (minus, plus) if sgn > 0 else (plus, minus)
                    st0 = part.pose(t_cut)
                    R = np.array([[math.cos(st0[3]), -math.sin(st0[3])], [math.sin(st0[3]), math.cos(st0[3])]])

                    def track_for(poly, st0=st0, R=R, part=part):
                        cc = np.array(centroid(poly))
                        pos = np.array(st0[:2]) + R @ (cc - np.array(part.c))
                        return Track(pos[0], pos[1], st0[2], st0[3])

                    kt = track_for(keep)
                    kp_ = Part(b, keep, t_cut, kt, b.nobj, b.mat, b.T)
                    jt = track_for(jacket)
                    stj = jt.at(t_cut)
                    off = R @ np.array([sgn * (lnum + 3.0), 0.0])
                    jt.to(t_cut + 0.1, t_cut + 1.4, x=stj[0] + off[0], y=stj[1] + off[1])
                    off2 = R @ np.array([sgn * (lnum + 6.0), -4.0])
                    jt.to(t_cut + 1.6, t_cut + 2.3, x=stj[0] + off2[0], y=stj[1] + off2[1], lift=1.5)
                    jp = Part(b, jacket, t_cut, jt, b.nobj + 1, b.mat, b.T, jacket=True)
                    b.nobj += 2
                    b.parts += [kp_, jp]
                    r = b.T / 2.0

                    def core(tt, uc=uc, ue=ue, r=r, b=b):         # lõi đồng lộ ra, nằm trong khung của phần giữ lại
                        p0 = b.p(uc, b.W / 2)
                        return rod((p0[0], p0[1], r), (p0[0] + (ue - uc), p0[1], r), r * 0.4, mat("copper"), seg=14, obj=966)

                    stickers.append((t_cut, 1e9, b, b.p(uc - sgn * 0.5, b.W / 2), core))
                    sfx.append((t_cut + 0.3, "slide", 0.6))
                focus.append((t0, t1, world_of(b, b.p(uc, b.W / 2), t0), 0.3, 40))
            elif kind in ("tighten", "gauge") and b.kind == "part":
                g0, g1 = t0 + 0.6, t1 - 0.6
                geo = part_geo(b)
                if kind == "tighten":
                    if b.part == "disc":
                        pts = props.bolt_points(geo["c"][0], geo["c"][1], geo["R"])
                        k = int(_num(o.get("bolt"), 1)) - 1
                        k = max(0, min(len(pts) - 1, k))
                        bx, by = pts[k]
                        marks.setdefault(b.id, []).append((g1, k))
                        bz = b.T + 1.15
                    else:
                        at = o.get("at") or [b.L / 2, b.W / 2]
                        bx, by = b.p(_num(at[0], b.L / 2), _num(at[1] if len(at) > 1 else b.W / 2, b.W / 2))
                        bz = z

                    def tg_ev(tt, objs, ov, b=b, bx=bx, by=by, bz=bz, g0=g0, g1=g1):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        lift = 5 * (1 - seg(tt, g0 - 0.5, g0)) + 5 * seg(tt, g1, g1 + 0.5)
                        q = clamp01((tt - g0) / (g1 - g0)) * 2.0
                        turn = -0.9 * (q - int(q)) if q < 2 else -0.9
                        objs.append(props.wrench((bx, by, bz - 0.55 + lift), turn=turn))
                    events.append((g0 - 0.5, g1 + 0.5, tg_ev))
                    sfx.append((g0 + 0.3, "creak", g1 - g0 - 0.6))
                    sfx.append((g1 - 0.1, "snap", 0.3))
                    focus.append((t0, t1, world_of(b, (bx, by), t0), 0.45, 40))
                else:
                    gx, gy, gz = props.plug_gap_point(geo["x0"], geo["y"], b.T) if b.part == "plug" else (b.x0 + b.L / 2, b.y0 + b.W / 2, z)

                    def ga_ev(tt, objs, ov, gx=gx, gy=gy, gz=gz, g0=g0, g1=g1):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        ins = seg(tt, g0, g0 + 1.0) * (1 - seg(tt, g1 - 0.6, g1))
                        objs.append(props.feeler((gx, gy - 6.0 * (1 - ins), gz)))
                    events.append((g0 - 0.5, g1 + 0.5, ga_ev))
                    sfx.append((g0 + 0.9, "tap", 0.3))
                    focus.append((t0, t1, (gx, gy, gz), 0.35, 34))
            elif kind in ("dig", "seed", "plant", "water", "cover"):
                at = o.get("at") or [b.L / 2, b.W / 2]
                cx, cy = b.p(_num(at[0], b.L / 2), _num(at[1] if len(at) > 1 else b.W / 2, b.W / 2))
                g0, g1 = t0 + 0.6, t1 - 0.6
                if kind == "dig":
                    rad = min(5.0, max(1.0, _num(o.get("r"), 2.2)))
                    for pg in pegs:
                        if pg["b"] is b and math.hypot(pg["x"] - cx, pg["y"] - cy) < rad + 2.0:
                            pg["off"] = min(pg["off"], g0 + 0.1)
                    dirt.append({"b": b, "x": cx, "y": cy, "r": rad, "mat": "soil_dark", "on": g0 + (g1 - g0) * 0.35, "off": 1e9, "kind": "hole"})
                    for _ in range(26):                       # đất đào lên đổ bên cạnh
                        a_, d_ = rng.uniform(-1.2, 0.4), rad * rng.uniform(1.2, 2.2)
                        dirt.append({"b": b, "x": cx + d_ * math.cos(a_), "y": cy + d_ * math.sin(a_), "r": rng.uniform(0.35, 0.8),
                                     "mat": "soil", "on": g0 + (g1 - g0) * rng.uniform(0.3, 0.9), "off": 1e9, "kind": "mound", "z": 0.12 + rng.uniform(0, 0.3)})

                    def dg_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        dip = 0.6 + 0.6 * math.sin((tt - g0) * 6.0)
                        lift = 7 * (1 - seg(tt, g0 - 0.5, g0)) + 7 * seg(tt, g1, g1 + 0.5)
                        w = world_of(b, (cx, cy), tt, z + 0.6 + dip + lift)
                        objs.append(props.trowel(tuple(w)))
                    events.append((g0 - 0.5, g1 + 0.5, dg_ev))
                    sfx.append((g0 + 0.4, "sand", g1 - g0 - 0.6))
                elif kind == "seed":
                    for i in range(int(max(1, min(6, _num(o.get("count"), 3))))):
                        dirt.append({"b": b, "x": cx + rng.uniform(-0.9, 0.9), "y": cy + rng.uniform(-0.9, 0.9), "r": 0.28,
                                     "mat": "seed", "on": g0 + 0.6 + i * 0.35, "off": 1e9, "kind": "seed", "z": 0.16})

                    def sd2_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                        w = world_of(b, (cx, cy), tt, z + 4.5 + lift)
                        objs.append(props.press_hand(tuple(w), rz=2.4))
                    events.append((g0 - 0.5, g1 + 0.5, sd2_ev))
                    sfx.append((g0 + 0.6, "tap", 0.3))
                elif kind == "cover":
                    for d in dirt:
                        if d["b"] is b and d["kind"] in ("hole", "seed", "mound") and math.hypot(d["x"] - cx, d["y"] - cy) < 6 and d["on"] < g0:
                            d["off"] = min(d["off"], g0 + (g1 - g0) * rng.uniform(0.2, 0.8))

                    def cv_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        k = math.sin((tt - g0) * 5.0) * 1.5
                        lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                        w = world_of(b, (cx + k, cy), tt, z + 0.3 + lift)
                        objs.append(props.press_hand(tuple(w), rz=2.2))
                    events.append((g0 - 0.5, g1 + 0.5, cv_ev))
                    sfx.append((g0, "sand", g1 - g0))
                elif kind == "plant":
                    pk = str(o.get("type") or "seedling")
                    pk = pk if pk in ("seedling", "tomato", "flower", "herb", "bulb") else "seedling"
                    tp = g0 + (g1 - g0) * 0.55
                    for d in dirt:                         # cây vào lỗ: lấp đất quanh gốc
                        if d["b"] is b and d["kind"] in ("hole", "mound") and math.hypot(d["x"] - cx, d["y"] - cy) < 6 and d["on"] < tp:
                            d["off"] = min(d["off"], tp + 0.2 + rng.uniform(0, 0.9))
                    sd_ = int(cx * 13 + cy * 7) % 997

                    def pl_mesh(tt, cx=cx, cy=cy, z=z, pk=pk, sd_=sd_):
                        return props.plant((cx, cy, z - 0.2), pk, seed=sd_)
                    stickers.append((tp, 1e9, b, (cx, cy), pl_mesh))
                    dirt.append({"b": b, "x": cx, "y": cy, "r": 0.01, "mat": "soil", "on": 1e9, "off": 1e9, "kind": "plantbase"})

                    def pl_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, tp=tp, z=z, pk=pk, sd_=sd_):
                        if not (g0 - 0.5 <= tt < tp + 0.6):
                            return
                        drop = 10.0 * (1 - seg(tt, g0, tp))
                        w = world_of(b, (cx, cy), tt, z - 0.2 + drop)
                        if tt < tp:
                            objs.append(props.plant(tuple(w), pk, seed=sd_))
                        hz = {"tomato": 7.0, "flower": 5.0}.get(pk, 2.6)
                        objs.append(props.hand_on("grab", np.array(w) + (0.6, -0.3, hz + 6 * seg(tt, tp, tp + 0.6)), rot_z(2.3), obj=799))
                    events.append((g0 - 0.5, tp + 0.6, pl_ev))
                    sfx.append((tp, "tap", 0.3))
                else:                                       # water: tưới quanh gốc, đất sẫm lại
                    rad = min(8.0, max(1.5, _num(o.get("r"), 3.0)))
                    for _ in range(30):
                        a_, d_ = rng.uniform(0, 2 * math.pi), rad * math.sqrt(rng.uniform(0, 1))
                        dirt.append({"b": b, "x": cx + d_ * math.cos(a_), "y": cy + d_ * math.sin(a_), "r": rng.uniform(0.6, 1.3),
                                     "mat": "soil_wet", "on": g0 + 0.4 + (g1 - g0 - 0.6) * (d_ / rad) * rng.uniform(0.4, 1.0), "off": 1e9, "kind": "wetsoil", "z": 0.02})

                    def wt_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z):
                        if not (g0 - 0.6 <= tt < g1 + 0.6):
                            return
                        pour = seg(tt, g0, g0 + 0.4) * (1 - seg(tt, g1 - 0.3, g1))
                        lift = 5 * (1 - seg(tt, g0 - 0.6, g0)) + 5 * seg(tt, g1, g1 + 0.6)
                        w = world_of(b, (cx + 2.6, cy - 0.4), tt, z + 6.0 + lift)
                        objs.append(props.watering_can(tuple(w), pour=pour, drop=6.0 + lift))
                    events.append((g0 - 0.6, g1 + 0.6, wt_ev))
                    sfx.append((g0 + 0.3, "water", g1 - g0 - 0.6, 0.8))
                focus.append((t0, t1, world_of(b, (cx, cy), t0), 0.5, 36))
            elif kind == "mulch":
                ar = o.get("area") or [0, 0, b.L, b.W]
                u0, v0, u1, v1 = [_num(x) for x in (list(ar) + [0, 0, b.L, b.W])[:4]]
                g0, g1 = t0 + 0.6, t1 - 0.6
                k_n = int(min(400, max(40, (u1 - u0) * (v1 - v0) * 0.6)))
                for _ in range(k_n):
                    x, y = b.p(rng.uniform(min(u0, u1), max(u0, u1)), rng.uniform(min(v0, v1), max(v0, v1)))
                    if any(d["kind"] == "plantbase" and math.hypot(d["x"] - x, d["y"] - y) < 1.4 for d in dirt):
                        continue
                    dirt.append({"b": b, "x": x, "y": y, "r": rng.uniform(0.25, 0.5), "mat": "mulch", "on": g0 + (g1 - g0) * rng.uniform(0, 1),
                                 "off": 1e9, "kind": "mulch", "z": 0.06 + rng.uniform(0, 0.12)})
                mid = b.p((u0 + u1) / 2, (v0 + v1) / 2)

                def ml_ev(tt, objs, ov, b=b, mid=mid, g0=g0, g1=g1, z=z, u0=u0, u1=u1):
                    if not (g0 - 0.5 <= tt < g1 + 0.5):
                        return
                    k = math.sin((tt - g0) * 2.2) * (abs(u1 - u0) * 0.35)
                    lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                    w = world_of(b, (mid[0] + k, mid[1]), tt, z + 3.5 + lift)
                    objs.append(props.press_hand(tuple(w), rz=2.3))
                events.append((g0 - 0.5, g1 + 0.5, ml_ev))
                sfx.append((g0, "sand", g1 - g0))
                focus.append((t0, t1, world_of(b, mid, t0), 0.6, 36))
            elif kind in ("spray", "sprinkle"):
                at = o.get("at") or [b.L / 2, b.W / 2]
                cx, cy = b.p(_num(at[0], b.L / 2), _num(at[1] if len(at) > 1 else b.W / 2, b.W / 2))
                rad = min(10.0, max(1.5, _num(o.get("r"), 4.0)))
                g0, g1 = t0 + 0.6, t1 - 0.7
                if kind == "spray":
                    puffs = [g0 + (g1 - g0) * q for q in (0.1, 0.45, 0.8)]
                    for pf in puffs:
                        for _ in range(26):
                            a_, d_ = rng.uniform(0, 2 * math.pi), rad * math.sqrt(rng.uniform(0, 1))
                            dirt.append({"b": b, "x": cx + d_ * math.cos(a_), "y": cy + d_ * math.sin(a_), "r": rng.uniform(0.12, 0.34),
                                         "mat": "oil" if str(o.get("with") or "") == "lube" else "water_drop", "on": pf + 0.05 + d_ * 0.01, "off": 1e9, "kind": "wet"})
                        sfx.append((pf, "zip", 0.35))

                    lube = str(o.get("with") or "") == "lube"

                    def sp_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z, puffs=puffs, rad=rad, lube=lube):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                        w = np.array(world_of(b, (cx, cy), tt, z))
                        noz = w + (6.0, -5.0, 8.0 + lift)
                        objs.append(props.aerosol(tuple(noz)) if (b.kind == "part" and lube) else props.spray_bottle(tuple(noz)))
                        for pf in puffs:                      # màn sương xịt bay từ vòi xuống vết bẩn
                            q = (tt - pf) / 0.45
                            if 0 <= q < 1:
                                r_ = np.random.default_rng(int(pf * 100))
                                ms = []
                                for _ in range(40):
                                    a_, d_ = r_.uniform(0, 2 * math.pi), rad * math.sqrt(r_.uniform(0, 1))
                                    end = w + (d_ * math.cos(a_), d_ * math.sin(a_), 0.1)
                                    f_ = min(1.0, q * r_.uniform(1.0, 1.8))
                                    p_ = noz + (end - noz) * f_
                                    ms.append(box(p_[0] - 0.09, p_[1] - 0.09, p_[0] + 0.09, p_[1] + 0.09, p_[2] - 0.09, p_[2] + 0.09, mat=mat("oil" if lube else "water_blue"), bevel=0.04))
                                objs.append(merge(ms))
                    events.append((g0 - 0.5, g1 + 0.5, sp_ev))
                else:
                    for _ in range(160):
                        a_, d_ = rng.uniform(0, 2 * math.pi), rad * math.sqrt(rng.uniform(0, 1))
                        dirt.append({"b": b, "x": cx + d_ * math.cos(a_), "y": cy + d_ * math.sin(a_), "r": rng.uniform(0.1, 0.24),
                                     "mat": "powder", "on": g0 + (g1 - g0) * rng.uniform(0, 0.95), "off": 1e9, "kind": "powder"})
                    sfx.append((g0, "sand", (g1 - g0) * 0.6))

                    def sh_ev(tt, objs, ov, b=b, cx=cx, cy=cy, g0=g0, g1=g1, z=z, rad=rad):
                        if not (g0 - 0.5 <= tt < g1 + 0.5):
                            return
                        lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                        q = (tt - g0) * 2.4
                        w = world_of(b, (cx + rad * 0.5 * math.sin(q), cy + rad * 0.4 * math.cos(q)), tt, z)
                        objs.append(props.shaker(tuple(np.array(w) + (1.5, -1.0, 6.0 + lift))))
                    events.append((g0 - 0.5, g1 + 0.5, sh_ev))
                focus.append((t0, t1, world_of(b, (cx, cy), t0), 0.5, 40))
            elif kind in ("scrub", "wipe"):
                g0, g1 = t0 + 0.6, t1 - 0.6
                if kind == "scrub":
                    at = o.get("at") or [b.L / 2, b.W / 2]
                    cx, cy = b.p(_num(at[0], b.L / 2), _num(at[1] if len(at) > 1 else b.W / 2, b.W / 2))
                    rad = min(10.0, max(1.5, _num(o.get("r"), 4.0)))

                    def pos(tt, cx=cx, cy=cy, rad=rad, g0=g0):
                        q = max(0.0, tt - g0)
                        return (cx + rad * 0.8 * math.sin(q * 5.2), cy + rad * 0.75 * math.sin(q * 3.1 + 0.7))
                    hx, hy, prop = (3.0, 0.9, props.wire_brush) if b.kind == "part" else (3.6, 2.2, props.sponge)
                    for k_ in range(int((g1 - g0) / 0.12)):          # bọt theo đường cọ
                        tt = g0 + k_ * 0.12
                        px, py = pos(tt)
                        dirt.append({"b": b, "x": px + rng.uniform(-2.6, 2.6), "y": py + rng.uniform(-1.8, 1.8), "r": rng.uniform(0.25, 0.6),
                                     "mat": "foam", "on": tt + 0.1, "off": 1e9, "kind": "foam", "end": g1})
                    sweep(b, pos, g0, g1, hx, hy, kinds=("stain", "wet", "powder"))
                    sfx.append((g0, "sand", g1 - g0))
                    mid = (cx, cy)
                else:
                    ar = o.get("area") or [0, 0, b.L, b.W]
                    u0, v0, u1, v1 = [_num(x) for x in (list(ar) + [0, 0, b.L, b.W])[:4]]
                    u0, u1 = sorted((max(0.0, u0), min(b.L, u1)))
                    v0, v1 = sorted((max(0.0, v0), min(b.W, v1)))
                    rows = max(1, int(math.ceil((v1 - v0) / 6.0)))
                    rh = (v1 - v0) / rows

                    def pos(tt, g0=g0, g1=g1, rows=rows, u0=u0, u1=u1, v0=v0, rh=rh, b=b):
                        q = clamp01((tt - g0) / (g1 - g0)) * rows
                        i = min(rows - 1, int(q))
                        f = q - i
                        x = u0 + (u1 - u0) * (f if i % 2 == 0 else 1 - f)
                        return (b.x0 + x, b.y0 + v0 + rh * (i + 0.5))
                    hx, hy, prop = 5.0, max(3.6, rh * 0.55), props.cloth
                    sweep(b, pos, g0, g1, hx, hy)
                    sfx.append((g0, "slide", g1 - g0))
                    mid = (b.x0 + (u0 + u1) / 2, b.y0 + (v0 + v1) / 2)

                def sc_ev(tt, objs, ov, b=b, pos=pos, g0=g0, g1=g1, z=z, prop=prop):
                    if not (g0 - 0.5 <= tt < g1 + 0.5):
                        return
                    lift = 7 * (1 - seg(tt, g0 - 0.5, g0)) + 7 * seg(tt, g1, g1 + 0.5)
                    px, py = pos(min(max(tt, g0), g1))
                    over = 0.6 if (b.kind == "part" and b.part == "disc") else 0.0      # khăn đi trên đầu bulông, không xuyên qua
                    w = world_of(b, (px, py), tt, z + 0.02 + lift + over)
                    objs.append(prop(tuple(w)))
                events.append((g0 - 0.5, g1 + 0.5, sc_ev))
                focus.append((t0, t1, world_of(b, mid, t0), 0.55, 38))
            elif kind == "tape":
                # băng dính giấy dán thẳng từ «from» tới «to», tay miết theo
                f_, e_ = o.get("from") or [0, b.W / 2], o.get("to") or [b.L, b.W / 2]
                a = np.array(b.p(*(list(f_) + [0, 0])[:2]), float)
                c = np.array(b.p(*(list(e_) + [0, 0])[:2]), float)
                g0, g1 = t0 + 0.5, t1 - 0.6
                rec = {"b": b, "a": a, "c": c, "w": 1.6, "p0": 1e9, "p1": 1e9}
                tapes.append(rec)
                mid = tuple((a + c) / 2)

                def tape_mesh(tt, a=a, c=c, g0=g0, g1=g1, rec=rec, z=z):
                    u = clamp01((tt - g0) / (g1 - g0))
                    s0 = clamp01((tt - rec["p0"]) / max(0.1, rec["p1"] - rec["p0"])) if tt >= rec["p0"] else 0.0
                    if u <= 0.01 or s0 >= u - 0.01:
                        return None
                    pa, pb = a + (c - a) * s0, a + (c - a) * u
                    return ribbon([(pa[0], pa[1], z + 0.03), (pb[0], pb[1], z + 0.03)], rec["w"], mat("tape_blue"), z=None, obj=961)

                stickers.append((g0, 1e9, b, mid, tape_mesh))

                def tape_hand(tt, objs, ov, b=b, a=a, c=c, g0=g0, g1=g1, z=z):
                    if not (g0 - 0.3 <= tt < g1 + 0.4):
                        return
                    u = clamp01((tt - g0) / (g1 - g0))
                    w = world_of(b, tuple(a + (c - a) * u), tt, z)
                    objs.append(props.press_hand(tuple(w)))

                events.append((g0 - 0.3, g1 + 0.4, tape_hand))
                sfx.append((g0, "zip", g1 - g0))
                focus.append((t0, t1, world_of(b, mid, t0), 0.5, 40))
            elif kind == "paint":
                # cọ quét từng hàng trên vùng «area» [u0, v0, u1, v1]; sơn đè lên băng dính, bóc băng thì chỗ đó sạch
                ar = o.get("area") or [0, 0, b.L, b.W]
                u0, v0, u1, v1 = [_num(x) for x in (list(ar) + [0, 0, b.L, b.W])[:4]]
                u0, u1 = sorted((max(0.0, u0), min(b.L, u1)))
                v0, v1 = sorted((max(0.0, v0), min(b.W, v1)))
                color = str(o.get("color") or "paint_white")
                color = color if color in PAINTS else "paint_white"
                rows = max(2, int(math.ceil((v1 - v0) / 1.5)))
                rh = (v1 - v0) / rows
                pieces = []                               # (x0, x1, y, tape rec or None)
                for i in range(rows):
                    y = b.y0 + v0 + rh * (i + 0.5)
                    xa, xb = b.x0 + u0, b.x0 + u1
                    cuts = [(xa, xb, None)]
                    for rec in tapes:
                        if rec["b"] is not b:
                            continue
                        lo, hi = np.minimum(rec["a"], rec["c"]) - rec["w"] / 2, np.maximum(rec["a"], rec["c"]) + rec["w"] / 2
                        if not (lo[1] <= y <= hi[1]):
                            continue
                        nxt = []
                        for x0_, x1_, r_ in cuts:
                            if r_ is not None or x1_ <= lo[0] or x0_ >= hi[0]:
                                nxt.append((x0_, x1_, r_))
                                continue
                            if x0_ < lo[0]:
                                nxt.append((x0_, lo[0], None))
                            nxt.append((max(x0_, lo[0]), min(x1_, hi[0]), rec))
                            if x1_ > hi[0]:
                                nxt.append((hi[0], x1_, None))
                        cuts = nxt
                    pieces.append((i, cuts, y))
                g0, g1 = t0 + 0.6, t1 - 0.6
                span = (u1 - u0) * rows
                mid = (b.x0 + (u0 + u1) / 2, b.y0 + (v0 + v1) / 2)

                def where(tt, g0=g0, g1=g1, rows=rows, u0=u0, u1=u1, v0=v0, rh=rh, b=b):
                    q = clamp01((tt - g0) / (g1 - g0)) * rows
                    i = min(rows - 1, int(q))
                    f = q - i
                    x = u0 + (u1 - u0) * (f if i % 2 == 0 else 1 - f)   # đi rồi về như quét cọ thật
                    return i, f, b.x0 + x, b.y0 + v0 + rh * (i + 0.5)

                def paint_mesh(tt, pieces=pieces, rh=rh, z=z, color=color, where=where, rows=rows, g1=g1):
                    i, f, xc, _ = where(tt)
                    done = rows if tt >= g1 else i
                    ms = []
                    for k, cuts, y in pieces:
                        if k > done:
                            break
                        for x0_, x1_, rec in cuts:
                            if rec is not None and tt >= rec["p0"]:
                                if tt >= rec["p1"]:
                                    continue              # bóc băng xong: chỗ dưới băng sạch
                                q = rec["a"][0] + (rec["c"][0] - rec["a"][0]) * (tt - rec["p0"]) / (rec["p1"] - rec["p0"])
                                if rec["c"][0] >= rec["a"][0]:
                                    x0_ = max(x0_, q)     # bóc tới đâu lộ mép sạch tới đó
                                else:
                                    x1_ = min(x1_, q)
                                if x1_ - x0_ < 0.05:
                                    continue
                            if k == done:                 # hàng đang quét: phần cọ đã qua
                                if k % 2 == 0:
                                    x1_ = min(x1_, xc)
                                else:
                                    x0_ = max(x0_, xc)
                                if x1_ - x0_ < 0.05:
                                    continue
                            ext = rh * 1.04 * 0.5 * 0.55       # ribbon kéo dài hai đầu: bù lại để sơn không tràn ra ngoài tấm
                            if x1_ - x0_ <= 2 * ext + 0.02:
                                continue
                            m = ribbon([(x0_ + ext, y, z + 0.045), (x1_ - ext, y, z + 0.045)], rh * 1.04, mat(color), z=None, obj=962)
                            if m is not None:
                                ms.append(m)
                    return merge(ms) if ms else None

                stickers.append((g0, 1e9, b, mid, paint_mesh))

                def brush_ev(tt, objs, ov, b=b, g0=g0, g1=g1, z=z, color=color, where=where):
                    if not (g0 - 0.5 <= tt < g1 + 0.5):
                        return
                    i, f, xc, yc = where(min(max(tt, g0), g1))
                    lift = 6 * (1 - seg(tt, g0 - 0.5, g0)) + 6 * seg(tt, g1, g1 + 0.5)
                    w = world_of(b, (xc, yc), tt, z + 0.25 + lift)
                    sway = 0.35 if i % 2 == 0 else -0.35
                    objs.append(props.brush(tuple(w), props.view((0.55 + sway * 0.25, -0.1, 0.83)), paint=color, arm=props.view((0.3, -0.9, 0.2))))

                events.append((g0 - 0.5, g1 + 0.5, brush_ev))
                sfx.append((g0, "squeeze", (g1 - g0) * 0.5))
                sfx.append((g0 + (g1 - g0) * 0.5, "squeeze", (g1 - g0) * 0.5))
                focus.append((t0, t1, world_of(b, mid, t0), 0.6, 38))
            elif kind == "peel":
                k = int(_num(o.get("tape"), len(tapes))) - 1
                if not tapes:
                    continue
                rec = tapes[max(0, min(len(tapes) - 1, k))]
                rec["p0"], rec["p1"] = t0 + 0.5, t1 - 0.6

                def peel_hand(tt, objs, ov, rec=rec):
                    if not (rec["p0"] - 0.3 <= tt < rec["p1"] + 0.5):
                        return
                    u = clamp01((tt - rec["p0"]) / (rec["p1"] - rec["p0"]))
                    pt = rec["a"] + (rec["c"] - rec["a"]) * u
                    z0 = top(rec["b"])
                    w = np.array(world_of(rec["b"], tuple(pt), tt, z0))
                    along = rec["c"] - rec["a"]
                    along = along / (np.linalg.norm(along) + 1e-9)
                    free = min(13.0, 3.0 + float(np.linalg.norm(pt - rec["a"])))       # dải đủ dài, không bị tay che hết
                    lift = 6 * (1 - seg(tt, rec["p0"] - 0.3, rec["p0"])) + 6 * seg(tt, rec["p1"], rec["p1"] + 0.5)
                    end = w + np.array((-along[0] * free * 0.8, -along[1] * free * 0.8, free * 0.55 + lift)) + np.array(props.view((0.0, -free * 0.2, 0.0)))
                    if tt >= rec["p0"] and u < 1.0:           # dải băng đã bóc: từ chỗ đang bóc lên tới tay
                        side = np.array((-along[1], along[0], 0.0)) * rec["w"] * 0.5
                        a0, a1, b0, b1 = w - side, w + side, end - side, end + side
                        a0[2] += 0.05
                        a1[2] += 0.05
                        strip = Mesh(np.array([[a0, a1, b1], [a0, b1, b0]]), mat=mat("tape_blue"))
                        strip.O[:] = 961
                        objs.append(strip)
                    objs.append(props.hand_on("grab", end + np.array(props.view((0.0, -0.4, 0.2))), rot_z(1.7 + math.pi / 2 if props.VERT else 1.45), obj=799))

                events.append((rec["p0"] - 0.3, rec["p1"] + 0.5, peel_hand))
                sfx.append((rec["p0"], "zip", rec["p1"] - rec["p0"]))
                focus.append((t0, t1, world_of(rec["b"], tuple((rec["a"] + rec["c"]) / 2), t0), 0.5, 40))
            elif kind == "fitting":
                # ống nước: cút nối / co / tê lồng vào đầu ống rồi đi theo ống
                end = str(o.get("end") or "right")
                shape = str(o.get("type") or "coupling").lower()
                r = b.T / 2.0
                R_ = r * 1.2
                ue = _num(o.get("at"), 0.0 if end == "left" else b.L)
                sgn = -1.0 if end == "left" else 1.0
                p_end = b.p(ue, b.W / 2)
                f0, f1 = t0 + 0.5, t1 - 0.8
                colr = "pvc_grey" if str(o.get("color") or "") != "white" else "pvc"
                depth = r * 1.4                           # đoạn ống lồng vào trong cút
                pipe_fit = b.kind == "pipe" and shape not in ("wago", "cap", "sleeve")
                before = fitted.get((b.id, end))
                joint = {"off": 1e9, "line": None, "u": ue, "angle": lambda tt: 0.0}
                hold_to = f1 + 0.6
                if pipe_fit:
                    fitted[(b.id, end)] = joint
                    turn0 = 0.0
                    if before is not None and before["line"] is not None:       # xoay tới khi hai nửa vạch khớp
                        turn0 = 0.75
                        joint["line"] = (-1.0, -0.5) + before["line"][2:]
                    elif tricks.wants_twist(stp) and before is None:
                        turn0 = math.pi / 2                                      # một phần tư vòng
                    if turn0:
                        f1 = min(f1, f0 + 1.3)
                        r0_, r1_ = f1 + 0.35, f1 + 1.75
                        joint["angle"] = lambda tt, turn0=turn0, r0_=r0_, r1_=r1_: turn0 * (1.0 - seg(tt, r0_, r1_))
                        hold_to = r1_ + 0.3
                        x_ = p_end[0] + sgn * r * 1.1
                        quarter = turn0 > 1.0

                        def tw_ev(tt, objs, ov, x_=x_, y_=p_end[1], r=r, r0_=r0_, r1_=r1_, quarter=quarter, b=b, t0=t0):
                            a = pulse(tt, r0_ - 0.25, r1_ + 0.5, 0.25)
                            if a:
                                dx = b.main(t0).world((x_, y_), tt, r)[0]
                                ov.append(("arrow", (dx, y_ - 1.0, r + 4.6), (dx, y_ + 4.6, r + 1.0), -0.45, max(0.05, seg(tt, r0_, r1_))))
                                ov.append(("pill", (dx + 1.0, y_ + 2.0, r + 7.0), "Twist 1/4 turn" if quarter else "Twist until the lines meet",
                                           "accent", a))

                        events.append((r0_ - 0.25, r1_ + 0.5, tw_ev))
                        sfx.append((r0_, "creak", 1.2))
                    if tricks.wants_hold(stp):
                        h0 = max(hold_to, f1 + 0.6)
                        h1 = max(h0 + 2.5, beat.t1 - 0.25)
                        hold_to = h1
                        held.append((h0, h1))

                        def hd_ev(tt, objs, ov, p_end=p_end, r=r, h0=h0, h1=h1, b=b, t0=t0):
                            a = pulse(tt, h0, h1, 0.25)
                            if a:
                                w = b.main(t0).world(p_end, tt, r)
                                ov.append(("pill", (w[0] - 4.0, w[1] + 2.0, r + 6.0),
                                           "Hold still: %d s" % max(0, int(math.ceil(30 * (1.0 - seg(tt, h0, h1 - 0.6))))), "green", a))

                        events.append((h0, h1, hd_ev))

                def fit_mesh(tt, p_end=p_end, sgn=sgn, r=r, R_=R_, f0=f0, f1=f1, shape=shape, depth=depth, colr=colr, joint=joint):
                    if tt >= joint["off"] + 0.7:
                        return None
                    u = seg(tt, f0, f1)
                    slide = (1.0 - u) * 6.0 * sgn         # trượt từ ngoài vào
                    slide += seg(tt, joint["off"], joint["off"] + 0.7) * 9.0 * sgn
                    x0 = p_end[0] - sgn * depth + slide
                    cz = r
                    prof = [(0, R_ * 0.8), (0, R_), (depth * 2.0, R_), (depth * 2.0, R_ * 0.8)]
                    m = [lathe(prof, (x0, p_end[1], cz), (sgn, 0.0, 0.0), [mat(colr)] * 3, seg=36, obj=965)]
                    if shape in ("wago", "cap", "sleeve"):   # cút nối dây điện
                        xe = p_end[0] + slide
                        if shape == "wago":               # cút bấm: hộp trong, cần gạt cam
                            box_ = props.box(xe - sgn * r * 3.0, p_end[1] - r * 2.2, xe + sgn * r * 2.6, p_end[1] + r * 2.2, 0.0, r * 3.0,
                                             mat=mat("connector_clear"), bevel=0.25)
                            lever = props.box(xe - sgn * r * 2.6, p_end[1] - r * 1.6, xe - sgn * r * 0.6, p_end[1] + r * 1.6, r * 3.0, r * 3.6,
                                              mat=mat("connector_orange"), bevel=0.15)
                            return merge([box_, lever])
                        if shape == "cap":                # chụp xoắn hình nón
                            return lathe([(0, r * 1.9), (r * 2.6, r * 1.7), (r * 4.2, r * 0.9), (r * 4.4, 0.001)],
                                         (xe - sgn * r * 1.2, p_end[1], r), (sgn, 0.0, 0.0), [mat("connector_orange")] * 3, seg=24, obj=965)
                        return lathe([(0, r * 1.15), (r * 5.0, r * 1.15)], (xe - sgn * r * 4.0, p_end[1], r), (sgn, 0.0, 0.0),
                                     [mat("wire_black")], seg=24, obj=965)   # ống co nhiệt
                    if shape in ("elbow", "tee"):         # nhánh quay sang sau (+y)
                        m.append(lathe([(0, R_ * 0.8), (0, R_), (depth * 1.6, R_), (depth * 1.6, R_ * 0.8)],
                                       (x0 + sgn * (depth + R_ * 0.9), p_end[1] + R_ * 0.2, cz), (0.0, 1.0, 0.0),
                                       [mat(colr)] * 3, seg=36, obj=965))
                    line = joint["line"]
                    if line is not None and tt >= line[0]:
                        lx0, lx1 = line[2] + slide, line[2] + slide + (line[3] - line[2]) * max(0.02, seg(tt, line[0], line[1]))
                        m.append(rod((lx0, p_end[1], cz + R_ + 0.03), (lx1, p_end[1], cz + R_ + 0.03), 0.15, mat("steel_dark"), seg=8, obj=966))
                    out = merge(m)
                    turn = joint["angle"](tt)
                    if turn:
                        out = out.moved(rx=turn, pivot=(x0, p_end[1], cz))
                    return out

                stickers.append((f0 - 0.01, 1e9, b, tuple(b.main(f0).c), fit_mesh))   # đi theo phần ống / dây chính
                if True:                                  # tay cầm cút đẩy vào đầu ống / dây (chụp xoắn thì vặn)

                    def fh_ev(tt, objs, ov, b=b, p_end=p_end, sgn=sgn, r=r, f0=f0, f1=f1, shape=shape, hold_to=hold_to):
                        if not (f0 - 0.4 <= tt < hold_to):
                            return
                        u = seg(tt, f0, f1)
                        slide = (1.0 - u) * 6.0 * sgn
                        lift = 6 * (1 - seg(tt, f0 - 0.4, f0)) + 6 * seg(tt, hold_to - 0.5, hold_to)
                        w = np.array(b.main(tt).world((p_end[0] + slide + sgn * r * 1.5, p_end[1]), tt, r * 3.2 + lift))
                        yaw = 2.3 + (math.sin(tt * 7.0) * 0.5 if shape == "cap" and u > 0.6 else 0.0)
                        if sgn < 0:                                   # cút ở đầu trái: tay vào từ bên trái
                            yaw = math.pi - yaw
                        objs.append(props.hand_on("grab", w + (0.4 * sgn, -0.3, 0.6), rot_z(yaw), obj=799))
                    events.append((f0 - 0.4, hold_to, fh_ev))
                sfx.append((f1 - 0.1, "tap", 1.0))
                sfx.append((f0, "slide", 0.7))
                focus.append((t0, t1, b.main(t0).world(p_end, t0), 0.42, 38))
            elif kind == "join":
                other = boards.get(str(o.get("to") or ""))
                if other is None or other is b:
                    other = next((x for x in order if x is not b), None)
                if other is None:
                    continue
                how = str(o.get("how") or "end")
                part = b.main(t0)
                tgt = other.main(t0)
                st_o = tgt.pose(t0)
                Ro = np.array([[math.cos(st_o[3]), -math.sin(st_o[3])], [math.sin(st_o[3]), math.cos(st_o[3])]])

                def wo(p):                                      # other's rest point to world (xy)
                    return np.array(st_o[:2]) + Ro @ (np.array(p) - np.array(tgt.c))

                P = np.array(tgt.poly)
                ox0, ox1, oy0, oy1 = P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max()
                Q = np.array(part.poly)
                bx0, bx1, by0, by1 = Q[:, 0].min(), Q[:, 0].max(), Q[:, 1].min(), Q[:, 1].max()
                bw, bh = bx1 - bx0, by1 - by0
                rz = st_o[3]
                zz = 0.0
                if how == "corner":                          # stands up the far end, at a right angle
                    rz += math.pi / 2
                    cen = wo((ox1 - bh / 2, oy1 + bw / 2))
                    seam = [(ox1 - bh, oy1 - 0.02), (ox1, oy1 - 0.02)]
                elif how == "side":
                    cen = wo((ox0 + bw / 2, oy1 + bh / 2))
                    seam = [(ox0, oy1), (min(ox1, ox0 + bw), oy1)]
                elif how == "stack":
                    cen = wo(((ox0 + ox1) / 2, (oy0 + oy1) / 2))
                    zz = other.T
                    seam = [((ox0 + ox1) / 2 - bw / 2, oy0), ((ox0 + ox1) / 2 + bw / 2, oy0)]
                else:                                        # end to end
                    cen = wo((ox1 + bw / 2, (oy0 + oy1) / 2))
                    seam = [(ox1, oy0), (ox1, oy1)]
                tj0, tj1 = t0 + 0.7, t1 - 0.9
                st = part.pose(tj0)
                part.track.to(tj0, tj1, x=cen[0], y=cen[1], z=zz, rz=rz, lift=3.0)
                carry.hold(tj0 - 0.3, tj1 + 0.3, part.track, dz=b.T + 0.6)
                sfx.append((tj0, "whoosh", 0.6))
                sfx.append((tj1, "tap", 1.0))
                joins.append((tj1, other, b, seam))
                for i in beads:                              # keo bị ép vào khe, không còn nằm trên mặt
                    st_ = stickers[i]
                    if st_[2] is b or st_[2] is other:
                        stickers[i] = (st_[0], min(st_[1], tj1)) + st_[2:]
                focus.append((t0, t1, np.array([(st[0] + cen[0]) / 2, (st[1] + cen[1]) / 2, 0.0]), 0.75, 34))
            elif kind == "clamp":
                if joins:
                    _, ja, jb, seam = joins[-1]
                else:
                    ja, seam = b, [b.p(b.L / 2, 0), b.p(b.L / 2, b.W)]
                s0, s1 = np.array(seam[0]), np.array(seam[1])
                along = (s1 - s0) / (np.linalg.norm(s1 - s0) + 1e-9)
                nrm = np.array([-along[1], along[0]])
                mid = (s0 + s1) / 2

                def cl_ev(tt, objs, ov, ja=ja, mid=mid, nrm=nrm, t0=t0, b=b):
                    if tt < t0 + 0.3:
                        return
                    part = ja.main(tt)
                    st = part.pose(tt)
                    Rr = np.array([[math.cos(st[3]), -math.sin(st[3])], [math.sin(st[3]), math.cos(st[3])]])
                    w = np.array(st[:2]) + Rr @ (mid - np.array(part.c))
                    n = Rr @ nrm
                    off = 10 * (1 - seg(tt, t0 + 0.3, t0 + 1.2))
                    objs.append(props.clamp(tuple(w - n * 9 + n * 0), tuple(w + n * 9), 0.8 + off))

                clamp_ends.append((len(events), t0))
                events.append((t0 + 0.3, 1e9, cl_ev))
                sfx.append((t0 + 1.2, "clamp", 1.0))
                part = ja.main(t0)
                focus.append((t0, t1, part.world(tuple(mid), t0), 0.6, 38))
            elif kind == "sand" and b.kind == "pipe":
                # chà bavia ở ĐẦU ống vừa cắt bằng giấy nhám quấn tay, không chà giữa thân ống
                bore = tricks.wants_inside(stp)
                if bore == "only":
                    inside_sand(b, t0, t1)
                    continue
                if bore == "both":
                    half = t0 + (t1 - t0) * 0.5
                    inside_sand(b, half, t1)
                    t1 = half
                    dur = t1 - t0
                part = b.main(t0)
                xs_ = [p[0] for p in part.poly]
                left = str(o.get("end") or o.get("edge") or "right") == "left"
                ex = (min(xs_) + 0.8) if left else (max(xs_) - 0.8)
                ep = (ex, b.y0 + b.W / 2)
                r_ = b.T / 2.0

                def db_ev(tt, objs, ov, b=b, ep=ep, t0=t0, t1=t1, part=part, r_=r_):
                    if not (t0 <= tt < t1):
                        return
                    w = np.array(part.world(ep, tt, r_ * 2 + 0.05))
                    k = math.sin((tt - t0) * 2 * math.pi * 2.2) * 0.9
                    lift = 6 * (1 - seg(tt, t0, t0 + 0.5)) + 6 * seg(tt, t1 - 0.5, t1)
                    pad = props.box(-1.6, -r_ * 1.3, 1.6, r_ * 1.3, 0.0, 0.25, mat=mat("sandpaper"), bevel=0.04).xform(
                        props.rot_z(0.0), (float(w[0]), float(w[1] + k), float(w[2] + lift)))
                    objs.append(pad)
                    objs.append(props.hand_on("flat", np.array((w[0] + 0.6, w[1] + k - 0.3, w[2] + lift - 0.6)), props.rot_z(2.2), obj=797))
                    dst = props.dust(int(t0 * 7) % 991, (w[0], w[1]), 1.6, 0.0, n=30, age=(tt - t0) / (t1 - t0))
                    if dst is not None:
                        objs.append(dst)

                events.append((t0, t1, db_ev))
                sfx.append((t0 + 0.5, "sand", dur - 1.0))
                focus.append((t0, t1, part.world(ep, t0), 0.35, 34))
            elif kind == "sand":
                for i, _ in clamp_ends:                      # keo khô rồi: tháo kẹp trước khi chà
                    events[i] = (events[i][0], min(events[i][1], t0), events[i][2])
                part = b.main(t0)
                cen = part.c

                def sd_ev(tt, objs, ov, b=b, cen=cen, t0=t0, t1=t1):
                    if not (t0 <= tt < t1):
                        return
                    part = b.part_at(cen, tt)
                    st = part.pose(tt)
                    k = math.sin((tt - t0) * 2 * math.pi * 1.6) * min(b.L * 0.3, 8.0)
                    lift = 8 * (1 - seg(tt, t0, t0 + 0.5)) + 8 * seg(tt, t1 - 0.5, t1)
                    w = part.world((cen[0] + k, cen[1]), tt, b.T + 0.02 + lift)
                    objs.append(props.sander(tuple(w), rz=st[3]))
                    dst = props.dust(int(t0 * 7) % 991, (w[0], w[1]), 3.0, b.T, n=60, age=(tt - t0) / (t1 - t0))
                    if dst is not None:
                        objs.append(dst)

                events.append((t0, t1, sd_ev))
                sfx.append((t0 + 0.5, "sand", dur - 1.0))
                focus.append((t0, t1, part.world(cen, t0), 0.6, 34))
            elif kind in ("note", "check"):
                text = str(o.get("text") or ("Done" if kind == "check" else ""))[:40]
                at = o.get("at")
                anchor = None
                if isinstance(at, (list, tuple)) and len(at) >= 2:
                    anchor = (b, b.p(at[0], at[1]))

                def nt_ev(tt, objs, ov, kind=kind, text=text, anchor=anchor, t0=t0, t1=t1, b=b):
                    if "HOLD" in text.upper() and any(h0 - 0.5 <= tt < h1 for h0, h1 in held):
                        return
                    a = pulse(tt, t0 + 0.2, t1, 0.3)
                    if not a:
                        return
                    if anchor:
                        w = world_of(anchor[0], anchor[1], tt)
                        pos = (w[0], w[1] - 2.0, w[2])
                    else:
                        part = b.main(tt)
                        w = part.world(part.c, tt)
                        pos = (w[0], w[1] + b.W * 0.5 + 3.0, w[2])
                    if kind == "check":
                        ov.append(("badge", (pos[0], pos[1] + 2.5, pos[2]), "check", a))
                        if text:
                            ov.append(("pill", (pos[0], pos[1] - 1.0, pos[2]), text, "green", a))
                    elif text:
                        ov.append(("pill", pos, text, "dark", a))

                events.append((t0, t1, nt_ev))
                if kind == "check":
                    sfx.append((t0 + 0.25, "ding", 1.0))

    # every finished tip ends on a green check and a ting
    res = S["result"] if "result" in S.beats else None
    if res is not None and not any(o.get("op") == "check" for s in steps if s["key"] == "result" for o in s["do"]):
        t_ok = res.t0 + 1.2

        def ok_ev(tt, objs, ov, t_ok=t_ok):
            a = pulse(tt, t_ok, res.t1 - 0.2, 0.3)
            if a:
                part = first.main(tt)
                w = part.world(part.c, tt)
                ov.append(("badge", (w[0], w[1] + first.W * 0.5 + 5.0, w[2]), "check", a))

        events.append((t_ok, res.t1, ok_ev))
        sfx.append((t_ok + 0.05, "ding", 1.0))

    # ---- camera: wide on the boards, then over each action, wide again for the result
    dist_wide = 34 + extent * 1.45
    wide = Camera(target=(0, -0.5, 0), dist=dist_wide, tilt=26, fov=24)
    cam = CamTrack(Camera(target=(0, 0, 0), dist=dist_wide * 0.8, tilt=44, azim=-26, fov=28))
    cam.to(S["intro"].t0 + 1.0, S["intro"].t1 - 1.0, wide)
    side = 1
    near_ = [(f[0], f[1]) for f in focus if len(f) > 5]               # đoạn đang quay cận chiêu chính
    last_ = 0.0
    for f0, f1, p, k, tilt, *close in sorted(focus, key=lambda f: (f[0], 0 if len(f) > 5 else 1)):
        if not close and any(a - 0.3 <= f0 < b_ - 0.3 for a, b_ in near_):
            continue
        d = max(38.0, 30 + extent * 1.45 * k)
        side = -side
        azim, zc = 8 * side, 0.5
        if close:                                     # cận cảnh cho đúng mẹo: góc máy và khoảng cách riêng
            azim, d, zc = close[0], close[1], float(p[2])
            if props.VERT:
                d *= 1.15
        start_ = max(f0 - 0.5, last_)                                  # hai lượt chồng nhau thì nối tiếp, khỏi giật
        last_ = max(f0 + 0.7, start_ + 0.6)
        cam.to(start_, last_, Camera(target=(float(p[0]), float(p[1]) - 0.5, zc), dist=d, tilt=tilt, azim=azim, fov=26))
    if res is not None:
        cam.to(res.t0, res.t0 + 1.6, Camera(target=(0, 0, 0.5), dist=dist_wide * 0.95, tilt=30, azim=-14, fov=24))
        cam.to(res.t1 - 2.5, res.t1, Camera(target=(0, 0, 0.5), dist=dist_wide * 0.9, tilt=32, azim=12, fov=24))

    fit_all()
    dirt[:] = [d for d in dirt if not (d["kind"] == "foam" and d["b"].kind == "part")]
    for d in dirt:                                    # bọt không ai lau thì tan dần sau khi chà xong
        if d["kind"] == "foam" and d["off"] > 1e8:
            d["off"] = d["end"] + 1.2 + rng.uniform(0, 1.0)
    for b in order:                                   # xe máy: chi tiết trên thảm
        if b.kind == "part":
            geo = part_geo(b)
            if b.part == "chain":
                pm = props.chain_mesh(geo["x0"], geo["x1"], geo["y"], b.T)
                stickers.append((-1.0, 1e9, b, (b.x0 + b.L / 2, b.y0 + b.W / 2), lambda tt, pm=pm: pm))
            elif b.part == "plug":
                pm = props.plug_mesh(geo["x0"], geo["y"], b.T)
                stickers.append((-1.0, 1e9, b, (b.x0 + b.L / 2, b.y0 + b.W / 2), lambda tt, pm=pm: pm))
            else:
                cache = {}
                mk = marks.get(b.id, [])

                def disc_fn(tt, geo=geo, b=b, mk=mk, cache=cache):
                    key = tuple(sorted(k for t_, k in mk if tt >= t_))
                    if key not in cache:
                        cache[key] = props.disc_mesh(geo["c"][0], geo["c"][1], geo["R"], b.T, marked=key)
                    return cache[key]
                stickers.append((-1.0, 1e9, b, (b.x0 + b.L / 2, b.y0 + b.W / 2), disc_fn))
    for b in order:                                   # luống đất: khung gỗ quanh
        if b.mat == "soil":
            def plank(cx, cy, length, turn, b=b):
                return box(-length / 2, -0.8, length / 2, 0.8, 0, b.T + 0.35, mat=mat("bed_wood"), bevel=0.15).xform(rot_z(turn), (cx, cy, 0.0))
            fr = merge([plank(b.x0 + b.L / 2, b.y0 - 0.8, b.L + 3.2, 0.0), plank(b.x0 + b.L / 2, b.y0 + b.W + 0.8, b.L + 3.2, 0.0),
                        plank(b.x0 - 0.8, b.y0 + b.W / 2, b.W, math.pi / 2), plank(b.x0 + b.L + 0.8, b.y0 + b.W / 2, b.W, math.pi / 2)])
            stickers.append((-1.0, 1e9, b, (b.x0 + b.L / 2, b.y0 + b.W / 2), lambda tt, fr=fr: fr))
    for b in order:
        mine = [d for d in dirt if d["b"] is b]
        if not mine:
            continue
        zz = top(b)

        def dirt_mesh(tt, mine=mine, zz=zz):
            ms = []
            for d in mine:
                if d["on"] <= tt < d["off"]:
                    lift = d.get("z") or {"stain": 0.035, "wet": 0.07, "powder": 0.08, "foam": 0.1, "hole": 0.04}.get(d["kind"], 0.05)
                    r = d["r"] * (min(1.0, (tt - d["on"]) / 0.15) if d["kind"] != "stain" else 1.0)
                    ms.append(disc((d["x"], d["y"], zz + lift), max(0.04, r), mat(d["mat"]), n=10, obj=963))
            return merge(ms) if ms else None
        stickers.append((-1.0, 1e9, b, (b.x0 + b.L / 2, b.y0 + b.W / 2), dirt_mesh))

    def xform(attach, m):
        b, p = attach
        part = b.part_at(p, cur[0])
        R, tr = part.piece.matrix(part.pose(cur[0]))
        return m.xform(R, tr)

    cur = [0.0]
    grid = []
    for k in range(-10, 11):
        grid.append(ribbon([(k * 8.0, -80), (k * 8.0, 80)], 0.07, mat("line_faint"), z=0.01, obj=941))
        grid.append(ribbon([(-90, k * 8.0), (90, k * 8.0)], 0.07, mat("line_faint"), z=0.01, obj=941))

    def frame(t):
        cur[0] = t
        objs = [ground("mat_green")] + grid
        for b in order:
            for q in b.alive(t):
                objs.append(q.piece.at(q.pose(t)))
        for t_from, t_until, b, p, fn in stickers:
            if t_from <= t < t_until:
                m = fn(t)
                if m is not None:
                    objs.append(xform((b, p), m))
        objs += pen.marks(t, xform=lambda attach, m: xform(attach, m) if attach is not None else m)
        objs += saw.kerfs(t)
        sm = saw.mesh(t) if saw.cuts else None
        if sm is not None:
            objs.append(sm)
        ov = chrome(S, t, n, tip["title"], tip["tools"])
        for e0, e1, fn in events:
            if e0 <= t < e1:
                fn(t, objs, ov)
        h = pen.hand(t)
        if h is not None:
            objs.append(h)
        ch = carry.mesh(t) if carry.yaws else None
        if ch is not None:
            objs.append(ch)
        return [o for o in objs if o is not None], cam.at(t), ov

    def head_low(t):                                  # thẻ «You need» nằm thấp, khỏi che chỗ rò
        low = 1790 if props.VERT else 1072
        cut = S["intro"].t0 + off + 3.4 if "intro" in S.beats else 1e9      # gone before the piece drops there
        out = []
        for it in chrome(S, t, n, tip["title"], tip["tools"]):
            if it[0] != "tools":
                out.append(it)
            elif t < cut:
                out.append(("tools", it[1], it[2] * clamp01((cut - t) / 0.3), low))
        return out

    if not place:
        return Scene(S, frame, sfx, Light(center=(0, 0, 0), radius=max(48.0, extent * 0.9)))

    def frame_on_site(t):
        """Mở đầu: chỗ lắp đang rò. Kết thúc: khớp mới đã lắp vào đúng chỗ, mở van cho nước chảy."""
        for key, fixed in (("intro", False), ("result", True)):
            b = S.beats.get(key)
            if b is not None and (b.t0 <= t < b.t1 or (key == "intro" and t < b.t0) or (key == "result" and t >= b.t1)):
                objs, c, ov = places.frame(place, fixed, t, b.t0, b.t1, off)
                return objs, c, head_low(t) + ov
        return frame(t)

    intro_ = S.beats.get("intro")
    if intro_ is not None:
        w = intro_.t0 + off
        sfx.append((intro_.t0, "leak", off + 1.4, 1.3))
        sfx.append((w + 0.45, "creak", 0.8))
        sfx.extend(((w + 1.8, "sand", 0.8), (w + 2.8, "sand", 0.8), (w + 4.3, "tap", 1.0)))
    res_ = S.beats.get("result")
    if res_ is not None:                             # bàn thợ không còn cảnh «result»: bỏ tiếng ting cũ, ting khi nước chảy
        sfx[:] = [x for x in sfx if not (x[1] == "ding" and res_.t0 <= x[0] < res_.t1)]
        sfx.append((res_.t0 + 2.0, "tap", 1.0))
        sfx.append((res_.t0 + 2.4, "creak", 0.6))
        sfx.append((res_.t0 + 3.7, "ding", 1.0))
        sfx.append((res_.t0 + 3.15, "water", res_.t1 - res_.t0 - 3.15, 1.6))
    return Scene(S, frame_on_site, sfx, Light(center=(0, 0, 0), radius=max(66.0, extent * 0.9)))
