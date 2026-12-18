"""Hinh ve 2D cho tab Edit: chu nhat, bo goc, elip, tam giac, sao, mui ten (4 huong), duong ngang.

Mot hinh ve la MOT LOP ANH binh thuong (kind="image") kem khoa `shape` = {"t","fill","line","lw","rad"}:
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

from PIL import Image, ImageDraw

SHAPES = (("Chữ nhật", "rect"), ("Bo góc", "round"), ("Elip", "ellipse"), ("Tam giác", "triangle"), ("Sao 5 cánh", "star"),
          ("Mũi tên phải", "arrow_r"), ("Mũi tên trái", "arrow_l"), ("Mũi tên lên", "arrow_u"), ("Mũi tên xuống", "arrow_d"),
          ("Đường ngang", "line"))
NAMES = tuple(n for n, _ in SHAPES)
IDS = {i: n for n, i in SHAPES}
BY_NAME = {n: i for n, i in SHAPES}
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
    if shape_id not in IDS:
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
    for k in ("fill", "line"):
        c = color(shape.get(k))
        if c:
            out[k] = c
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
    if s["t"] == "line":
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
    return {"shp_t": IDS[s["t"]], "shp_fill": color_label(s.get("fill")), "shp_line": color_label(s.get("line")),
            "shp_lw": "%g" % s["lw"], "shp_rad": "%g" % s.get("rad", RAD_DEFAULT)}


def apply_fields(shape, f):
    """Tu cac o nhap -> `shape` moi (kiem tra, nem ValueError tieng Viet). Khong sua `shape` cu."""
    name = str(f.get("t") or IDS[shape["t"]]).strip()
    if name not in BY_NAME:
        raise ValueError("Dạng hình không có trong danh sách.")
    new_shape = {"t": BY_NAME[name], "fill": color(f.get("fill")), "line": color(f.get("line"))}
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


def _points(t, W, H):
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


def render(shape, w, h, frame_h=None):
    """Anh RGBA dung w x h pixel (net muot). frame_h: chieu cao khung hinh cung don vi pixel, de doi % day net ra pixel."""
    s = normalize(shape)
    w, h = max(2, int(w)), max(2, int(h))
    fh = float(frame_h) if frame_h else float(h)
    ss = max(1, min(3, SS_LIMIT // max(w, h)))
    W, H = w * ss, h * ss
    fill = _rgb(s["fill"]) if s.get("fill") else None
    line = _rgb(s["line"]) if s.get("line") else None
    lw = max(1, round(s["lw"] / 100 * fh * ss)) if s["lw"] > 0 else 0
    lw = min(lw, max(1, min(W, H) // 2))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = s["t"]
    if t == "line":
        col = fill or line
        th = max(1, min(H, lw))
        d.rounded_rectangle((0, (H - th) / 2, W - 1, (H + th) / 2 - 1), radius=th / 2, fill=col)
    elif t in ("rect", "round", "ellipse"):
        box = (0, 0, W - 1, H - 1)
        kw = dict(fill=fill, outline=line if lw else None, width=lw if (lw and line) else 0)
        if t == "rect":
            d.rectangle(box, **kw)
        elif t == "ellipse":
            d.ellipse(box, **kw)
        else:
            d.rounded_rectangle(box, radius=min(W, H) / 2 * s.get("rad", RAD_DEFAULT) / 100, **kw)
    else:
        inset = lw / 2 + 0.5 if (line and lw) else 0
        pts = [(inset + x * (W - 2 * inset) / W, inset + y * (H - 2 * inset) / H) for x, y in _points(t, W, H)]
        if fill:
            d.polygon(pts, fill=fill)
        if line and lw:
            d.line(pts + [pts[0], pts[1]], fill=line, width=lw, joint="curve")
    return im.resize((w, h), Image.LANCZOS) if ss > 1 else im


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
