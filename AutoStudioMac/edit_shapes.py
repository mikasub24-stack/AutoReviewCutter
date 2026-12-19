"""Hinh ve 2D cho tab Edit: chu nhat, bo goc, elip, tam giac, sao, mui ten (4 huong), duong ngang, tim, bong bong thoai, may, luc giac, thoi, cong, tia chop, dau tich, vong, trang khuyet,
sao 6 canh, ngu giac + NET VE TAY (`free`, nhieu diem) + to mau chuyen (fill2 + gdir).

Mot hinh ve la MOT LOP ANH binh thuong (kind="image") kem khoa `shape` = {"t","fill","line","lw","rad"}:
  - net ve tay `free`: shape = {"t":"free","line","lw","pts":[[x,y]...]} voi x,y thuoc 0..1 TRONG HOP cua lop (hop lon hon net ve moi mot nua do day net de khong bi cat);
  - keo tha, co gian, thoi gian, do mo, hieu ung vao / ra, xuat song song... deu dung san cua lop anh;
  - anh PNG cua lop duoc VE LAI dung kich thuoc o khung xem (render) va luc xuat (materialize), nen keo to / nho khong bi mo hay meo net.
Do day net `lw` tinh theo % CHIEU CAO KHUNG HINH (khong theo hinh) de khung xem va ban xuat giong nhau o moi do phan giai.
Module thuan (Pillow), khong can Tk."""
import hashlib
import json
import math
import os
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SHAPES = (("Chữ nhật", "rect"), ("Bo góc", "round"), ("Elip", "ellipse"), ("Tam giác", "triangle"), ("Sao 5 cánh", "star"),
          ("Mũi tên phải", "arrow_r"), ("Mũi tên trái", "arrow_l"), ("Mũi tên lên", "arrow_u"), ("Mũi tên xuống", "arrow_d"),
          ("Đường ngang", "line"), ("Trái tim", "heart"), ("Bong bóng thoại", "bubble"), ("Mây", "cloud"), ("Lục giác", "hexagon"), ("Ngũ giác", "pentagon"),
          ("Hình thoi", "diamond"), ("Dấu cộng", "plus"), ("Tia chớp", "bolt"), ("Dấu tích", "check"), ("Vòng tròn", "ring"), ("Trăng khuyết", "moon"), ("Sao 6 cánh", "star6"))
FREE = "free"
FREE_NAME = "Nét vẽ tay"
NAMES = tuple(n for n, _ in SHAPES)                      # cac dang CHON duoc o o «Hình vẽ» (net ve tay chi sinh ra bang but)
IDS = {i: n for n, i in SHAPES}
IDS[FREE] = FREE_NAME
BY_NAME = {n: i for n, i in SHAPES}
GDIRS = (("Ngang", "h"), ("Dọc", "v"), ("Chéo ↘", "d1"), ("Chéo ↗", "d2"), ("Tròn", "r"))
GDIR_NAMES = tuple(n for n, _ in GDIRS)
GDIR_BY_NAME = {n: i for n, i in GDIRS}
GDIR_IDS = {i: n for n, i in GDIRS}
MAX_PTS = 3000
STROKE_ONLY = ("line", "check", FREE)                    # dang chi co net (mau nen = mau net)
COLORS = (("Đỏ", "#e53935"), ("Cam", "#fb8c00"), ("Vàng", "#fdd835"), ("Xanh lá", "#43a047"), ("Xanh dương", "#1e88e5"),
          ("Tím", "#8e24aa"), ("Hồng", "#ec407a"), ("Trắng", "#ffffff"), ("Đen", "#000000"), ("Xám", "#9e9e9e"))
COLOR_NAMES = ("Không",) + tuple(n for n, _ in COLORS)
LW_MAX = 20.0                  # % chieu cao khung hinh
LW_DEFAULT = 1.0
RAD_DEFAULT = 25.0             # % nua canh ngan (chi dung cho «Bo góc»)
SS_LIMIT = 3000                # sieu lay mau (chong rang cua): canh dai nhat sau khi nhan toi da ngan nay
_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def color(value):
    """Ten mau («Đỏ»), ma #RGB / #RRGGBB -> '#rrggbb'; «Không» / rong -> None. Sai thi nem ValueError tieng Viet."""
    v = str(value if value is not None else "").strip()
    if v == "" or v.lower() in ("không", "khong", "none"):
        return None
    for n, h in COLORS:
        if v.lower() == n.lower():
            return h
    m = _HEX.match(v)
    if not m:
        raise ValueError("Màu «%s» không hiểu: gõ tên (Đỏ, Vàng, Trắng…) hoặc mã #RRGGBB." % v[:20])
    h = m.group(1).lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h


def color_label(hexval):
    """Ten dep cua mau dung san, hoac chinh ma hex; None -> «Không»."""
    if not hexval:
        return "Không"
    for n, h in COLORS:
        if h == hexval:
            return n
    return hexval


def new(shape_id="rect"):
    """Hinh moi: nen do (duong ngang: net do), khong vien."""
    if shape_id not in IDS or shape_id == FREE:
        raise ValueError("Dạng hình không có.")
    s = {"t": shape_id, "fill": COLORS[0][1], "lw": LW_DEFAULT}
    if shape_id == "round":
        s["rad"] = RAD_DEFAULT
    return s


def normalize(shape):
    """Ban sach cua `shape` (chi giu khoa hop le, mau chuan hoa); hong thi nem ValueError."""
    if not isinstance(shape, dict) or shape.get("t") not in IDS:
        raise ValueError("Hình vẽ không hợp lệ.")
    out = {"t": shape["t"]}
    for k in ("fill", "fill2", "line"):
        c = color(shape.get(k))
        if c and (k != "fill2" or shape["t"] not in STROKE_ONLY):
            out[k] = c
    if out.get("fill2") and not out.get("fill"):
        out.pop("fill2")
    g = shape.get("gdir", "h")
    if out.get("fill2"):
        out["gdir"] = g if g in GDIR_IDS else "h"
    if shape["t"] == FREE:
        pts = shape.get("pts")
        if not isinstance(pts, (list, tuple)) or len(pts) < 1 or len(pts) > MAX_PTS:
            raise ValueError("Nét vẽ tay cần từ 1 đến %d điểm." % MAX_PTS)
        try:
            out["pts"] = [[round(min(1.0, max(0.0, float(x))), 4), round(min(1.0, max(0.0, float(y))), 4)] for x, y in pts]
        except (TypeError, ValueError):
            raise ValueError("Các điểm của nét vẽ tay không hợp lệ.")
    try:
        lw = float(shape.get("lw", LW_DEFAULT))
        rad = float(shape.get("rad", RAD_DEFAULT))
    except (TypeError, ValueError):
        raise ValueError("Độ dày viền / bo góc phải là số.")
    out["lw"] = round(min(max(lw, 0.0), LW_MAX), 2)
    if shape["t"] == "round":
        out["rad"] = round(min(max(rad, 0.0), 100.0), 1)
    return out


def visible(shape):
    """Co gi de ve khong: mau nen, hoac vien (mau vien + day > 0)."""
    s = normalize(shape)
    if s["t"] in STROKE_ONLY:
        return bool(s.get("fill") or s.get("line")) and s["lw"] > 0
    return bool(s.get("fill") or (s.get("line") and s["lw"] > 0))


def describe(shape):
    try:
        return "Hình vẽ: " + IDS[normalize(shape)["t"]]
    except ValueError:
        return "Hình vẽ"


def field_values(shape):
    """Gia tri hien tren o nhap («shp_...»)."""
    s = normalize(shape)
    return {"shp_t": IDS[s["t"]], "shp_fill": color_label(s.get("fill")), "shp_fill2": color_label(s.get("fill2")), "shp_gdir": GDIR_IDS.get(s.get("gdir", "h"), "Ngang"),
            "shp_line": color_label(s.get("line")), "shp_lw": "%g" % s["lw"], "shp_rad": "%g" % s.get("rad", RAD_DEFAULT)}


def apply_fields(shape, f):
    """Tu cac o nhap -> `shape` moi (kiem tra, nem ValueError tieng Viet). Khong sua `shape` cu."""
    name = str(f.get("t") or IDS[shape["t"]]).strip()
    if shape["t"] == FREE and name in (FREE_NAME, FREE):
        new_shape = {"t": FREE, "pts": shape.get("pts"), "fill": color(f.get("fill")), "line": color(f.get("line"))}
    elif name not in BY_NAME:
        raise ValueError("Dạng hình không có trong danh sách.")
    else:
        new_shape = {"t": BY_NAME[name], "fill": color(f.get("fill")), "line": color(f.get("line"))}
        c2 = color(f.get("fill2"))
        gd = str(f.get("gdir") or "").strip()
        if c2 and not new_shape["fill"]:
            raise ValueError("Chọn «Màu nền» trước, rồi mới chọn «Màu thứ hai» để chuyển màu.")
        if c2:
            if gd and gd not in GDIR_BY_NAME and gd not in GDIR_IDS:
                raise ValueError("Hướng chuyển màu không có trong danh sách.")
            new_shape["fill2"], new_shape["gdir"] = c2, GDIR_BY_NAME.get(gd, gd if gd in GDIR_IDS else "h")
    for k, label, hi in (("lw", "Viền dày", LW_MAX), ("rad", "Bo góc", 100.0)):
        raw = str(f.get(k, "") if f.get(k, "") is not None else "").strip().replace(",", ".")
        if raw == "":
            raw = "%g" % (LW_DEFAULT if k == "lw" else RAD_DEFAULT)
        try:
            v = float(raw)
        except ValueError:
            raise ValueError("%s phải là số." % label)
        if not 0 <= v <= hi:
            raise ValueError("%s từ 0 đến %g." % (label, hi))
        new_shape[k] = v
    s = normalize(new_shape)
    if not visible(s):
        raise ValueError("Hình cần có màu nền, hoặc màu viền với độ dày lớn hơn 0.")
    return s


# ---- ve --------------------------------------------------------------------------------------------------------------

def _rgb(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), 255)


def _arrow(length, breadth):
    """Mui ten huong +u trong hop length x breadth (toa do u doc theo mui ten, v ngang)."""
    cy = breadth / 2
    head = min(length * 0.5, breadth * 0.9)
    half = breadth * 0.2
    return [(0, cy - half), (length - head, cy - half), (length - head, 0), (length, cy), (length - head, breadth),
            (length - head, cy + half), (0, cy + half)]


def _fit_unit(pts):
    """Keo gian da giac ve vua khit hop don vi 0..1."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    sx, sy = (x1 - x0) or 1.0, (y1 - y0) or 1.0
    return [((x - x0) / sx, (y - y0) / sy) for x, y in pts]


def _heart():
    pts = []
    for k in range(120):
        t = 2 * math.pi * k / 120
        pts.append((16 * math.sin(t) ** 3, -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
    return _fit_unit(pts)


def _cloud():
    """Dam may = hop cac hinh tron + chu nhat o day; lay bien theo tia tu tam (mot da giac lien)."""
    circles = ((0.25, 0.65, 0.20), (0.42, 0.42, 0.24), (0.68, 0.48, 0.22), (0.80, 0.68, 0.18))
    rect = (0.25, 0.55, 0.80, 0.86)
    cx, cy = 0.52, 0.64
    pts = []
    n = 240
    for k in range(n):
        a = 2 * math.pi * k / n
        dx, dy = math.cos(a), math.sin(a)
        best = 0.0
        tx = ((rect[2] - cx) / dx if dx > 1e-9 else (rect[0] - cx) / dx if dx < -1e-9 else 1e9)
        ty = ((rect[3] - cy) / dy if dy > 1e-9 else (rect[1] - cy) / dy if dy < -1e-9 else 1e9)
        best = min(tx, ty)
        for qx, qy, r in circles:
            ex, ey = cx - qx, cy - qy
            bq = dx * ex + dy * ey
            disc = bq * bq - (ex * ex + ey * ey - r * r)
            if disc >= 0:
                best = max(best, -bq + math.sqrt(disc))
        pts.append((cx + dx * best, cy + dy * best))
    return _fit_unit(pts)


def _bubble():
    rx, ry, body = 0.12, 0.17, 0.78
    pts = []

    def arc(cx, cy, a0, a1):
        for k in range(9):
            a = math.radians(a0 + (a1 - a0) * k / 8)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    arc(1 - rx, ry, -90, 0)                        # tren phai
    arc(1 - rx, body - ry, 0, 90)                  # duoi phai
    pts += [(0.42, body), (0.12, 1.0), (0.2, body)]  # cai duoi
    arc(rx, body - ry, 90, 180)                    # duoi trai
    arc(rx, ry, 180, 270)                          # tren trai
    return pts


def _moon():
    n = 240
    ocx, ocy, orr = 0.5, 0.5, 0.5
    icx, icy, irr = 0.78, 0.44, 0.42
    outer = [(ocx + orr * math.cos(2 * math.pi * k / n), ocy + orr * math.sin(2 * math.pi * k / n)) for k in range(n)]
    keep = [math.hypot(x - icx, y - icy) > irr for x, y in outer]
    start = next(k for k in range(n) if not keep[k - 1] and keep[k])          # dau cung ngoai con lai
    arc = []
    k = start
    while keep[k % n] and len(arc) < n:
        arc.append(outer[k % n])
        k += 1
    inner = [(icx + irr * math.cos(2 * math.pi * j / n), icy + irr * math.sin(2 * math.pi * j / n)) for j in range(n)]
    inside = [math.hypot(x - ocx, y - ocy) < orr for x, y in inner]
    st = next(j for j in range(n) if not inside[j - 1] and inside[j])
    arc_in = []
    j = st
    while inside[j % n] and len(arc_in) < n:
        arc_in.append(inner[j % n])
        j += 1
    end = arc[-1]
    if math.hypot(end[0] - arc_in[0][0], end[1] - arc_in[0][1]) > math.hypot(end[0] - arc_in[-1][0], end[1] - arc_in[-1][1]):
        arc_in.reverse()
    return _fit_unit(arc + arc_in)


def _plus(a=0.34):
    return [(a, 0), (1 - a, 0), (1 - a, a), (1, a), (1, 1 - a), (1 - a, 1 - a), (1 - a, 1), (a, 1), (a, 1 - a), (0, 1 - a), (0, a), (a, a)]


def _star(n_arms, inner):
    pts = []
    for k in range(2 * n_arms):
        ang = -math.pi / 2 + k * math.pi / n_arms
        r = 1.0 if k % 2 == 0 else inner
        pts.append((0.5 + math.cos(ang) * r / 2, 0.5 + math.sin(ang) * r / 2))
    return pts


_UNIT = {
    "hexagon": lambda: [(0.25, 0), (0.75, 0), (1, 0.5), (0.75, 1), (0.25, 1), (0, 0.5)],
    "pentagon": lambda: [(0.5, 0), (1, 0.38), (0.81, 1), (0.19, 1), (0, 0.38)],
    "diamond": lambda: [(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)],
    "plus": _plus,
    "bolt": lambda: [(0.58, 0), (0.12, 0.56), (0.44, 0.56), (0.3, 1), (0.9, 0.38), (0.56, 0.38), (0.8, 0)],
    "star6": lambda: _star(6, 0.55),
    "heart": _heart, "cloud": _cloud, "bubble": _bubble, "moon": _moon,
}
_UNIT_CACHE = {}
CHECK_PTS = ((0.0, 0.58), (0.36, 1.0), (1.0, 0.0))


def _points(t, W, H):
    if t in _UNIT:
        if t not in _UNIT_CACHE:
            _UNIT_CACHE[t] = _fit_unit(_UNIT[t]())
        return [(x * W, y * H) for x, y in _UNIT_CACHE[t]]
    if t == "triangle":
        return [(W / 2, 0), (W, H), (0, H)]
    if t == "star":
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            r = 1.0 if k % 2 == 0 else 0.382
            pts.append((W / 2 + math.cos(ang) * r * W / 2, H / 2 + math.sin(ang) * r * H / 2))
        return pts
    if t in ("arrow_r", "arrow_l"):
        a = _arrow(W, H)
        return a if t == "arrow_r" else [(W - u, v) for u, v in a]
    if t in ("arrow_d", "arrow_u"):
        a = _arrow(H, W)
        return [(v, u) for u, v in a] if t == "arrow_d" else [(v, H - u) for u, v in a]
    raise ValueError("Dạng hình không có đa giác.")


def _stroke(d, pts, lw):
    """Net tron dau (cap/join tron) theo day lw pixel, ve len mat na `d` bang 255."""
    if len(pts) >= 2:
        d.line(pts, fill=255, width=lw, joint="curve")
    r = lw / 2
    for x, y in (pts if len(pts) <= 400 else pts[::max(1, len(pts) // 400)] + [pts[-1]]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)


def _gradient(kind, W, H, c1, c2):
    """Anh RGBA W x H chuyen tu c1 sang c2 theo huong `kind`."""
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    fx = xs / max(1, W - 1)
    fy = ys / max(1, H - 1)
    if kind == "v":
        t = fy
    elif kind == "d1":
        t = (fx + fy) / 2
    elif kind == "d2":
        t = (fx + (1 - fy)) / 2
    elif kind == "r":
        t = np.sqrt(((fx - 0.5) * 2) ** 2 + ((fy - 0.5) * 2) ** 2)
    else:
        t = fx
    t = np.clip(t, 0, 1)[..., None]
    a = np.array(c1[:3], np.float32)
    b = np.array(c2[:3], np.float32)
    rgb = a + (b - a) * t
    out = np.empty((H, W, 4), np.uint8)
    out[..., :3] = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = 255
    return Image.fromarray(out, "RGBA")


def render(shape, w, h, frame_h=None):
    """Anh RGBA dung w x h pixel (net muot). frame_h: chieu cao khung hinh cung don vi pixel, de doi % day net ra pixel."""
    s = normalize(shape)
    w, h = max(2, int(w)), max(2, int(h))
    fh = float(frame_h) if frame_h else float(h)
    ss = max(1, min(3, SS_LIMIT // max(w, h)))
    W, H = w * ss, h * ss
    fill = _rgb(s["fill"]) if s.get("fill") else None
    fill2 = _rgb(s["fill2"]) if s.get("fill2") else None
    line = _rgb(s["line"]) if s.get("line") else None
    lw = max(1, round(s["lw"] / 100 * fh * ss)) if s["lw"] > 0 else 0
    lw = min(lw, max(1, min(W, H) // 2))
    t = s["t"]
    fm = Image.new("L", (W, H), 0)                  # mat na vung to mau
    sm = Image.new("L", (W, H), 0)                  # mat na net (vien)
    fd, sd = ImageDraw.Draw(fm), ImageDraw.Draw(sm)
    stroke_col = line
    if t in STROKE_ONLY:
        stroke_col = fill or line
        inset = lw / 2 + 0.5
        if t == "line":
            th = max(1, min(H, lw))
            sd.rounded_rectangle((0, (H - th) / 2, W - 1, (H + th) / 2 - 1), radius=th / 2, fill=255)
        else:
            src = CHECK_PTS if t == "check" else s["pts"]
            pts = [(inset + x * (W - 2 * inset), inset + y * (H - 2 * inset)) for x, y in src]
            _stroke(sd, pts, max(1, lw))
        fill = None
    elif t in ("rect", "round", "ellipse", "ring"):
        box = (0, 0, W - 1, H - 1)
        if t == "rect":
            fd.rectangle(box, fill=255)
            if lw and line:
                sd.rectangle(box, outline=255, width=lw)
        elif t in ("ellipse", "ring"):
            fd.ellipse(box, fill=255)
            if lw and line:
                sd.ellipse(box, outline=255, width=lw)
            if t == "ring":
                hx, hy = W * 0.19, H * 0.19
                hole = (hx, hy, W - 1 - hx, H - 1 - hy)
                fd.ellipse(hole, fill=0)
                if lw and line:
                    sd.ellipse(hole, outline=255, width=lw)
        else:
            rr = min(W, H) / 2 * s.get("rad", RAD_DEFAULT) / 100
            fd.rounded_rectangle(box, radius=rr, fill=255)
            if lw and line:
                sd.rounded_rectangle(box, radius=rr, outline=255, width=lw)
    else:
        inset = lw / 2 + 0.5 if (line and lw) else 0
        pts = [(inset + x * (W - 2 * inset) / W, inset + y * (H - 2 * inset) / H) for x, y in _points(t, W, H)]
        fd.polygon(pts, fill=255)
        if line and lw:
            sd.line(pts + [pts[0], pts[1]], fill=255, width=lw, joint="curve")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if fill and fill2:
        im.paste(_gradient(s.get("gdir", "h"), W, H, fill, fill2), (0, 0), fm)
    elif fill:
        im.paste(Image.new("RGBA", (W, H), fill), (0, 0), fm)
    if stroke_col and lw:
        im.paste(Image.new("RGBA", (W, H), stroke_col), (0, 0), sm)
    return im.resize((w, h), Image.LANCZOS) if ss > 1 else im


# ---- but ve tay: danh sach diem keo chuot -> net muot + hop lop ----------------------------------------------------------

def simplify(pts, tol):
    """Ramer-Douglas-Peucker (khong de quy): bo diem thua, giu dang net trong sai so `tol` (cung don vi voi diem)."""
    n = len(pts)
    if n < 3:
        return list(pts)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        (x1, y1), (x2, y2) = pts[i], pts[j]
        dx, dy = x2 - x1, y2 - y1
        den = math.hypot(dx, dy)
        far, fk = -1.0, -1
        for k in range(i + 1, j):
            x, y = pts[k]
            d = math.hypot(x - x1, y - y1) if den == 0 else abs(dy * (x - x1) - dx * (y - y1)) / den
            if d > far:
                far, fk = d, k
        if far > tol and fk > 0:
            keep[fk] = True
            stack += [(i, fk), (fk, j)]
    return [p for p, k in zip(pts, keep) if k]


def smooth(pts, rounds=2):
    """Chaikin: lam tron goc, giu hai dau nguyen."""
    for _ in range(rounds):
        if len(pts) < 3:
            break
        out = [pts[0]]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            out.append((0.75 * x1 + 0.25 * x2, 0.75 * y1 + 0.25 * y2))
            out.append((0.25 * x1 + 0.75 * x2, 0.25 * y1 + 0.75 * y2))
        out.append(pts[-1])
        pts = out
    return pts


def fit_stroke(points, frame_w, frame_h, color_hex, lw=LW_DEFAULT):
    """Cac diem keo chuot (x, y la PHAN so khung hinh 0..1) -> (shape, geom).
    shape = net `free` da loc diem + lam muot; geom = {"x","y","w","h"} (tam + kich thuoc hop lop theo phan so khung) du rong de net khong bi cat.
    Diem dau/cuoi trung nhau (cham mot cai) -> dau cham tron."""
    pts = [(min(2.0, max(-1.0, float(x))), min(2.0, max(-1.0, float(y)))) for x, y in points]
    if not pts:
        raise ValueError("Chưa có nét nào.")
    fw, fh = float(frame_w), float(frame_h)
    px = [(x * fw, y * fh) for x, y in pts]
    px = simplify(px, max(0.6, fh * 0.0012))
    px = smooth(px, 2)
    if len(px) > MAX_PTS:
        px = px[::-(-len(px) // MAX_PTS)] + [px[-1]]
    lw = min(max(float(lw), 0.1), LW_MAX)
    lw_px = max(1.0, lw / 100 * fh)
    margin = lw_px / 2 + 0.5
    xs, ys = [p[0] for p in px], [p[1] for p in px]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    sx, sy = x1 - x0, y1 - y0

    def even_ceil(v):
        return int(math.ceil(v / 2.0)) * 2

    bw, bh = even_ceil(max(2.0, sx + 2 * margin + 1)), even_ceil(max(2.0, sy + 2 * margin + 1))      # khop cach lop do hop ra so chan pixel (edit_render.rect)
    swp, shp = bw - 2 * margin, bh - 2 * margin
    padx, pady = (swp - sx) / 2, (shp - sy) / 2                                                         # net nam giua hop, giu NGUYEN ti le
    norm = [[(x - x0 + padx) / swp, (y - y0 + pady) / shp] for x, y in px]
    shape = normalize({"t": FREE, "fill": color_hex, "lw": lw, "pts": norm})
    geom = {"x": ((x0 + x1) / 2) / fw, "y": ((y0 + y1) / 2) / fh, "w": min(1.0, (bw + 0.5) / fw), "h": min(1.0, (bh + 0.5) / fh)}
    return shape, geom


_CACHE = {}


def render_cached(shape, w, h, frame_h=None):
    """Nhu render, nho vai ban gan day (keo tha ve lai lien tuc khung xem)."""
    key = (json.dumps(normalize(shape), sort_keys=True), int(w), int(h), round(float(frame_h or h)))
    hit = _CACHE.pop(key, None)
    if hit is None:
        hit = render(shape, w, h, frame_h)
    _CACHE[key] = hit
    while len(_CACHE) > 12:
        _CACHE.pop(next(iter(_CACHE)))
    return hit


# ---- tep PNG cho ffmpeg ----------------------------------------------------------------------------------------------

def folder():
    d = os.environ.get("AUTOSTUDIO_SHAPES_DIR")
    d = Path(d) if d else Path(os.path.expanduser("~")) / "SmartCutData" / "shapes"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ready(shape, w, h, frame_h=None):
    """Duong dan PNG cua hinh o kich thuoc w x h (tao neu chua co; ten theo noi dung nen dung lai duoc)."""
    s = normalize(shape)
    w, h = max(2, int(w)), max(2, int(h))
    key = hashlib.sha1(json.dumps([s, w, h, round(float(frame_h or h)), "v1"], sort_keys=True).encode("utf8")).hexdigest()[:20]
    out = folder() / (key + ".png")
    if not out.exists():
        tmp = out.with_name(out.name + ".part")
        render(s, w, h, frame_h).save(tmp, format="PNG")
        os.replace(tmp, out)
    return str(out)


def materialize(layers, w, h, rect):
    """Danh sach lop moi, trong do moi lop hinh ve tro toi PNG dung kich thuoc luc xuat (w x h = khung hinh xuat, rect = edit_render.rect).
    Lop khac giu nguyen (cung doi tuong)."""
    out = []
    for o in layers:
        if o.get("kind") == "image" and isinstance(o.get("shape"), dict):
            _, _, ww, hh = rect(o, w, h, False)
            o = dict(o, path=ready(o["shape"], ww, hh, h))
        out.append(o)
    return out
