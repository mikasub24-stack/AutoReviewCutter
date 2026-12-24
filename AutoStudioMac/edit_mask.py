# -*- coding: utf-8 -*-
"""Mat na (kieu CapCut «Mặt nạ»): Chia doi, Dai phim, Hinh tron, Hinh chu nhat, Ngoi sao, Trai tim.
o["mask"] = {t, x, y (lech tam, phan khung -0.5..0.5), rot (do), w, h (phan khung), fe (lam mo vien 0..100), rd (bo goc 0..100), inv}.
Khung xem va ban xuat dung CHUNG mot anh mat na ve bang PIL (xuat: PNG tam + alphamerge), nen ra giong het nhau."""
import math

SHAPES = (("split", "Chia đôi"), ("film", "Dải phim"), ("circle", "Hình tròn"), ("rect", "Hình chữ nhật"), ("star", "Ngôi sao"), ("heart", "Trái tim"))
NAME = dict(SHAPES)
ICON = {"split": "◧", "film": "▤", "circle": "◯", "rect": "▢", "star": "☆", "heart": "♡"}
DEFAULT = {"split": dict(w=1., h=1.), "film": dict(w=1., h=.4), "circle": dict(w=.5, h=.5), "rect": dict(w=.6, h=.6),
           "star": dict(w=.5, h=.5), "heart": dict(w=.5, h=.5)}


def get(o):
    m = (o or {}).get("mask")
    return m if isinstance(m, dict) and m.get("t") in NAME else None


def new(t):
    d = dict(t=t, x=0., y=0., rot=0., fe=0., rd=0., inv=False)
    d.update(DEFAULT.get(t, dict(w=.5, h=.5)))
    return d


def _f(m, k, d=0.):
    try:
        return float(m.get(k, d))
    except (TypeError, ValueError):
        return d


def _star(cx, cy, rx, ry):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 1. if i % 2 == 0 else .42
        pts.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
    return pts


def _heart(cx, cy, rx, ry):
    pts = []
    for i in range(120):
        t = 2 * math.pi * i / 120
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + rx * x / 16., cy - ry * (y + 2.5) / 15.))
    return pts


def image(W, H, m):
    """Anh mat na «L» W×H (255 = giu, 0 = trong)."""
    from PIL import Image, ImageDraw, ImageFilter
    W, H = max(2, int(W)), max(2, int(H))
    t = m.get("t")
    S = 3                                                     # ve tren khung rong gap 3 roi xoay + cat: hinh xoay khong bi hut goc
    big = Image.new("L", (W * S, H * S), 0)
    d = ImageDraw.Draw(big)
    cx, cy = W * S / 2 + _f(m, "x") * W, H * S / 2 + _f(m, "y") * H
    w, h = max(1., _f(m, "w", .5) * W), max(1., _f(m, "h", .5) * H)
    if t == "split":
        d.rectangle((0, 0, W * S, cy), fill=255)             # giu nua tren duong chia
    elif t == "film":
        d.rectangle((0, cy - h / 2, W * S, cy + h / 2), fill=255)
    elif t == "circle":
        d.ellipse((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), fill=255)
    elif t == "rect":
        r = max(0., min(w, h) / 2 * max(0., min(100., _f(m, "rd"))) / 100.)
        d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=r, fill=255)
    elif t == "star":
        d.polygon(_star(cx, cy, w / 2, h / 2), fill=255)
    elif t == "heart":
        d.polygon(_heart(cx, cy, w / 2, h / 2), fill=255)
    rot = _f(m, "rot")
    if abs(rot) > .01:
        big = big.rotate(-rot, resample=Image.BILINEAR, center=(cx, cy))
    out = big.crop((W * (S - 1) // 2, H * (S - 1) // 2, W * (S - 1) // 2 + W, H * (S - 1) // 2 + H))
    fe = max(0., min(100., _f(m, "fe")))
    if fe > 0:
        out = out.filter(ImageFilter.GaussianBlur(fe / 100. * min(W, H) * .12))
    if m.get("inv"):
        from PIL import ImageOps
        out = ImageOps.invert(out)
    return out


def apply(pic, m, black=False):
    """Khung xem: ap mat na len anh PIL (lop chong: trong suot ngoai mat na; clip chinh black=True: den ngoai mat na)."""
    from PIL import Image, ImageChops
    mk = image(pic.width, pic.height, m)
    if black:
        base = Image.new("RGB", pic.size, (0, 0, 0))
        return Image.composite(pic.convert("RGB"), base, mk)
    pic = pic.convert("RGBA")
    pic.putalpha(ImageChops.multiply(pic.getchannel("A"), mk))
    return pic


def ffmpeg(m, W, H, folder, label):
    """Doan loc ffmpeg (noi tiep sau mot chuoi dang chay) ap mat na: tra ve (doan_truoc_nhan, doan_sau) hoac None.
    Ghi PNG mat na vao thu muc tam cua lan xuat (ffmpeg chay voi cwd = thu muc do, nen movie= chi can ten file)."""
    if not m:
        return None
    from pathlib import Path
    name = "mask_%s.png" % label
    image(W, H, m).save(Path(folder) / name)
    return name
