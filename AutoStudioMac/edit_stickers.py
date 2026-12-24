"""Nhan dan dung san cho trang Edit: ve bang PIL (khong can mang, khong dinh ban quyen), nen trong suot.

catalog()  -> [(nhom, [(ma, ten), ...]), ...]
path(ma)   -> duong dan PNG (ve lan dau, luu cache trong ~/SmartCutData/stickers/_built)
aspect(ma) -> rong / cao cua anh
Nhan dan cua nguoi dung: bo file .png/.webp/.gif vao thu muc user_folder().
"""
import math, os, random, shutil
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import edit_render as R
import edit_sticker_motion as M

VERSION = "v1"
S = 4                                                   # sieu mau: ve gap 4 roi thu nho cho mem canh
RED = ("#ff4b4b", "#d3081f"); BLUE = ("#4d94ff", "#1c55d9"); GREEN = ("#3de07f", "#0f9d49")
ORANGE = ("#ffb13d", "#f0620c"); PURPLE = ("#a56bff", "#6a2fe0"); DARK = ("#4a4f5e", "#1b1e28")
YELLOW = ("#ffe566", "#ffb800"); PINK = ("#ff7eb6", "#e0307a"); WHITE = ("#ffffff", "#d6dbe6")


def user_folder():
    d = Path(os.path.expanduser("~")) / "SmartCutData" / "stickers"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _font(name, size, weight=None):
    p = R.bundled_fonts().get(name)
    if not p:
        return ImageFont.load_default()
    f = ImageFont.truetype(str(p), max(8, int(size)))
    if weight:
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
    return f


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _grad(w, h, top, bottom):
    a, b = _rgb(top), _rgb(bottom)
    col = Image.new("RGBA", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        col.putpixel((0, y), tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    return col.resize((w, h))


def _mask_img(size, painter):
    m = Image.new("L", size, 0)
    painter(ImageDraw.Draw(m))
    return m


def _fill(img, mask, colors):
    """To mau do dau (top, bottom) len vung mask (do dau tinh theo khung bao cua mask)."""
    bb = mask.getbbox()
    if not bb:
        return
    g = _grad(img.width, max(2, bb[3] - bb[1]), *colors)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(g, (0, bb[1]), mask.crop((0, bb[1], img.width, bb[3])))
    img.alpha_composite(layer)


def _dilate(mask, d):
    """No vung mask ra d diem anh (nhanh: lam mo Gauss + nguong mem; MaxFilter qua cham tren anh lon)."""
    if d <= 0:
        return mask
    sigma = max(.8, d / 1.9)
    return mask.filter(ImageFilter.GaussianBlur(sigma)).point(lambda v: min(255, v * 10))


def _stroke(img, mask, color, width):
    """Vien quanh mask (mo rong + tru phan trong)."""
    big = _dilate(mask, width)
    ring = ImageChops.subtract(big, mask)
    layer = Image.new("RGBA", img.size, _rgb(color) + (255,))
    layer.putalpha(ring)
    img.alpha_composite(layer)


def _shadow(img, dy=6, blur=8, alpha=120):
    a = img.getchannel("A").filter(ImageFilter.GaussianBlur(blur * S))
    a = a.point(lambda v: v * alpha // 255)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh.putalpha(a)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, dy * S))
    out.alpha_composite(img)
    return out


def _gloss(img, mask, strength=70, height=.5):
    """Dai sang phia tren nut cho co khoi."""
    w, h = img.size
    gl = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(gl)
    d.rectangle((0, 0, w, int(h * height)), fill=strength)
    gl = ImageChops.multiply(gl, mask)
    layer = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    layer.putalpha(gl)
    img.alpha_composite(layer)


def _shape(w, h, painter, colors, outline=None, ow=3, gloss=True, shadow=True, pad=10):
    """Ve 1 hinh co do bong, vien va dai sang tren canvas (w+2pad) x (h+2pad)."""
    W, H = (w + pad * 2) * S, (h + pad * 2) * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mask = _mask_img((W, H), painter)
    _fill(img, mask, colors)
    if gloss:
        _gloss(img, mask)
    if outline:
        _stroke(img, mask, outline, ow * S)
    return _shadow(img) if shadow else img


def _finish(img):
    w, h = img.size
    return img.resize((w // S, h // S), Image.LANCZOS)


def _text(img, text, box, font="Anton", fill="#ffffff", stroke=None, sw=0, weight=None, maxsize=400, dy=0):
    """Chu dat vua khung box (x0,y0,x1,y1 theo diem anh that, da nhan S)."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    size = maxsize * S
    while size > 12:
        f = _font(font, size / S * 1.0 if False else size, weight)
        bb = d.textbbox((0, 0), text, font=f, stroke_width=sw * S)
        if bb[2] - bb[0] <= (x1 - x0) and bb[3] - bb[1] <= (y1 - y0):
            break
        size = int(size * .94)
    f = _font(font, size, weight)
    bb = d.textbbox((0, 0), text, font=f, stroke_width=sw * S)
    x = x0 + (x1 - x0 - (bb[2] - bb[0])) / 2 - bb[0]
    y = y0 + (y1 - y0 - (bb[3] - bb[1])) / 2 - bb[1] + dy * S
    d.text((x, y), text, font=f, fill=fill, stroke_width=sw * S, stroke_fill=stroke or fill)
    return size


# ------------------------------------------------------------------ hinh co ban (toa do 0..100)
def _P(pts, ox, oy, k):
    return [(ox + x * k, oy + y * k) for x, y in pts]


def _bez(p0, p1, p2, p3, n=18):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def poly_star(cx, cy, r, n=5, inner=.45, rot=-90):
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180 / n)
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def poly_heart(cx, cy, r):
    pts = []
    for i in range(120):
        t = i / 120 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x / 17 * r, cy - y / 17 * r + r * .06))
    return pts


def poly_thumb(ox, oy, k):
    """Ban tay ngon cai: tra ve (cac hinh to mau, cac duong ke ngon)."""
    shapes = [("rr", (6, 46, 27, 94), 4), ("rr", (30, 48, 93, 94), 9)]
    shapes.append(("line", (46, 52, 58, 17), 17))
    return shapes


def draw_thumb(d, ox, oy, k, fill, line=None):
    """Ve ngon cai + ban tay trong o vuong 100 tai (ox,oy) ty le k; d la ImageDraw tren L hoac RGBA."""
    r = lambda b, rad: d.rounded_rectangle([ox + b[0] * k, oy + b[1] * k, ox + b[2] * k, oy + b[3] * k], radius=rad * k, fill=fill)
    if fill is not None:
        r((5, 47, 26, 94), 4)
        r((29, 49, 94, 94), 9)
        d.line([ox + 44 * k, oy + 55 * k, ox + 57 * k, oy + 20 * k], fill=fill, width=int(19 * k))
        d.ellipse([ox + 48 * k, oy + 8 * k, ox + 66 * k, oy + 28 * k], fill=fill)
        d.rounded_rectangle([ox + 36 * k, oy + 36 * k, ox + 62 * k, oy + 62 * k], radius=6 * k, fill=fill)
    if line:
        for y in (60, 71, 82):
            d.line([ox + 62 * k, oy + y * k, ox + 92 * k, oy + y * k], fill=line, width=max(1, int(2.4 * k)))
        d.line([ox + 30 * k, oy + 52 * k, ox + 30 * k, oy + 90 * k], fill=line, width=max(1, int(2.4 * k)))


def draw_bell(d, cx, cy, k, fill, clap=None):
    d.ellipse([cx - 5 * k, cy - 36 * k, cx + 5 * k, cy - 24 * k], fill=fill)
    d.ellipse([cx - 25 * k, cy - 30 * k, cx + 25 * k, cy + 18 * k], fill=fill)
    d.polygon([(cx - 25 * k, cy), (cx + 25 * k, cy), (cx + 36 * k, cy + 30 * k), (cx - 36 * k, cy + 30 * k)], fill=fill)
    d.rounded_rectangle([cx - 39 * k, cy + 27 * k, cx + 39 * k, cy + 38 * k], radius=5 * k, fill=fill)
    d.ellipse([cx - 9 * k, cy + 34 * k, cx + 9 * k, cy + 52 * k], fill=clap or fill)


def draw_cursor(d, ox, oy, k, fill, line):
    pts = [(0, 0), (0, 70), (17, 54), (29, 82), (42, 76), (31, 49), (54, 49)]
    pts = [(ox + x * k, oy + y * k) for x, y in pts]
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=line, width=max(1, int(4 * k)), joint="curve")


def draw_flame(d, ox, oy, k, fill):
    p = _bez((50, 98), (12, 96), (6, 62), (30, 40), 14) + _bez((30, 40), (34, 56), (42, 56), (44, 52), 8)[1:] + \
        _bez((44, 52), (40, 28), (52, 14), (58, 2), 12)[1:] + _bez((58, 2), (66, 22), (92, 46), (90, 70), 14)[1:] + \
        _bez((90, 70), (88, 90), (68, 98), (50, 98), 14)[1:]
    d.polygon(_P(p, ox, oy, k), fill=fill)


def draw_bolt(d, ox, oy, k, fill):
    d.polygon(_P([(60, 2), (16, 56), (44, 56), (34, 98), (84, 38), (54, 38)], ox, oy, k), fill=fill)


def draw_crown(d, ox, oy, k, fill):
    d.polygon(_P([(6, 84), (2, 26), (28, 52), (50, 10), (72, 52), (98, 26), (94, 84)], ox, oy, k), fill=fill)
    d.rounded_rectangle([ox + 6 * k, oy + 84 * k, ox + 94 * k, oy + 96 * k], radius=4 * k, fill=fill)


def draw_check(d, ox, oy, k, color, width):
    d.line(_P([(22, 54), (43, 74), (80, 30)], ox, oy, k), fill=color, width=int(width * k), joint="curve")
    for x, y in ((22, 54), (80, 30)):
        r = width * k / 2
        d.ellipse([ox + x * k - r, oy + y * k - r, ox + x * k + r, oy + y * k + r], fill=color)


def draw_cross(d, ox, oy, k, color, width):
    for a, b in (((26, 26), (74, 74)), ((74, 26), (26, 74))):
        d.line(_P([a, b], ox, oy, k), fill=color, width=int(width * k))
        for x, y in (a, b):
            r = width * k / 2
            d.ellipse([ox + x * k - r, oy + y * k - r, ox + x * k + r, oy + y * k + r], fill=color)


def draw_share(d, ox, oy, k, color):
    """Mui ten cong khai (chia se): cung cong + dau mui ten."""
    d.line(_P(_bez((14, 78), (14, 40), (40, 32), (66, 32), 18), ox, oy, k), fill=color, width=int(11 * k), joint="curve")
    d.polygon(_P([(62, 8), (94, 32), (62, 56)], ox, oy, k), fill=color)


def draw_bubble_icon(d, ox, oy, k, fill):
    d.rounded_rectangle([ox + 8 * k, oy + 14 * k, ox + 92 * k, oy + 70 * k], radius=14 * k, fill=fill)
    d.polygon(_P([(24, 66), (24, 92), (52, 68)], ox, oy, k), fill=fill)


# ------------------------------------------------------------------ cac nhom nhan dan
def pill(label, colors, icon=None, w=620, h=210, font="Anton", size=150, weight=None, tcolor="#ffffff", dy=-2):
    pad = 12
    def painter(d):
        d.rounded_rectangle([pad * S, pad * S, (pad + w) * S, (pad + h) * S], radius=h * S // 2, fill=255)
    img = _shape(w, h, painter, colors, outline="#ffffff", ow=4)
    d = ImageDraw.Draw(img)
    x0 = (pad + h * .22) * S
    if icon:
        isz = h * .56
        ix, iy = (pad + h * .26) * S, (pad + (h - isz) / 2) * S
        icon(d, ix, iy, isz * S / 100)
        x0 = (pad + h * .26 + isz + h * .08) * S
    _text(img, label, (x0, (pad + h * .13) * S, (pad + w - h * .28) * S, (pad + h * .87) * S), font=font, fill=tcolor, weight=weight, maxsize=size, dy=dy)
    return _finish(img)


def circle_icon(colors, painter_icon, d=360, ring="#ffffff", shape="circle"):
    pad = 12
    def painter(dr):
        dr.ellipse([pad * S, pad * S, (pad + d) * S, (pad + d) * S], fill=255)
    img = _shape(d, d, painter, colors, outline=ring, ow=7)
    dr = ImageDraw.Draw(img)
    painter_icon(dr, (pad + d * .2) * S, (pad + d * .2) * S, d * .6 * S / 100)
    return _finish(img)


def burst(label, colors, d=420, spikes=14, font="Bangers", tcolor="#ffffff", outline="#ffffff", sub=None, rot=0, inner=.80):
    pad = 14
    cx = cy = (pad + d / 2) * S
    pts = []
    for i in range(spikes * 2):
        a = math.radians(rot + i * 180 / spikes)
        r = d / 2 * S * (1 if i % 2 == 0 else inner)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    def painter(dr):
        dr.polygon(pts, fill=255)
    img = _shape(d, d, painter, colors, outline=outline, ow=5)
    _text(img, label, (cx - d * .34 * S, cy - d * .2 * S, cx + d * .34 * S, cy + d * .2 * S), font=font, fill=tcolor, stroke="#000000", sw=3, maxsize=240, dy=2)
    return _finish(img)


def badge_num(n, colors):
    return circle_icon(colors, lambda dr, ox, oy, k: None) if False else _num_badge(str(n), colors)


def _num_badge(text, colors, d=300):
    pad = 12
    def painter(dr):
        dr.ellipse([pad * S, pad * S, (pad + d) * S, (pad + d) * S], fill=255)
    img = _shape(d, d, painter, colors, outline="#ffffff", ow=6)
    _text(img, text, ((pad + d * .2) * S, (pad + d * .16) * S, (pad + d * .8) * S, (pad + d * .84) * S), font="Anton", fill="#ffffff", stroke="#00000055", sw=2, maxsize=360, dy=3)
    return _finish(img)


def plain(w, h, painter_fn, colors, outline="#ffffff", ow=4, gloss=True, pad=12):
    img = _shape(w, h, lambda d: painter_fn(d, pad * S, w * S, h * S), colors, outline=outline, ow=ow, gloss=gloss, pad=pad)
    return img


def icon_only(draw_fn, colors=None, d=300, line=None, outline="#ffffff"):
    """Bieu tuong don (co vien trang day cho de thay tren moi nen)."""
    pad = 18
    W = (d + pad * 2) * S
    m = Image.new("L", (W, W), 0)
    draw_fn(ImageDraw.Draw(m), pad * S, pad * S, d * S / 100, 255, None)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    if outline:
        _stroke(img, m, outline, 7 * S)
        # nen vien: to mau trang vao vung stroke + vung chinh roi to mau len
        base = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        big = _dilate(m, 7 * S)
        base.putalpha(big)
        wl = Image.new("RGBA", (W, W), _rgb(outline) + (255,))
        wl.putalpha(big)
        img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        img.alpha_composite(wl)
    col = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    _fill(col, m, colors or YELLOW)
    img.alpha_composite(col)
    if line:
        dr = ImageDraw.Draw(img)
        draw_fn(dr, pad * S, pad * S, d * S / 100, None, line)
    return _finish(_shadow(img, 5, 6, 110))


# ---- ve tung loai (ham tra ve Image RGBA da thu nho) ------------------------------------------
def s_like():
    return pill("LIKE", BLUE, icon=lambda d, x, y, k: draw_thumb(d, x, y, k, "#ffffff", "#2a62c8"), w=520)


def s_like_vi():
    return pill("THÍCH", BLUE, icon=lambda d, x, y, k: draw_thumb(d, x, y, k, "#ffffff", "#2a62c8"), w=560)


def s_subscribe():
    return pill("SUBSCRIBE", RED, w=760, size=160)


def s_dangky():
    return pill("ĐĂNG KÝ", RED, w=640)


def s_dangky_bell():
    return pill("ĐĂNG KÝ", RED, icon=lambda d, x, y, k: draw_bell(d, x + 50 * k, y + 34 * k, k * .8, "#ffe566", "#ffb800"), w=720)


def s_theodoi():
    return pill("THEO DÕI", RED, w=640)


def s_share():
    return pill("CHIA SẺ", GREEN, icon=lambda d, x, y, k: draw_share(d, x, y, k, "#ffffff"), w=640)


def s_comment():
    return pill("BÌNH LUẬN", PURPLE, icon=lambda d, x, y, k: draw_bubble_icon(d, x, y, k, "#ffffff"), w=760)


def s_more():
    return pill("XEM THÊM", ORANGE, w=640)


def s_subscribed():
    return pill("ĐÃ ĐĂNG KÝ", DARK, icon=lambda d, x, y, k: draw_bell(d, x + 50 * k, y + 34 * k, k * .8, "#ffffff", "#c9ced9"), w=840, size=140)


def s_next():
    return pill("XEM TIẾP  ➜", BLUE, w=700) if False else pill("XEM TIẾP", BLUE, icon=lambda d, x, y, k: d.polygon(_P([(10, 18), (62, 50), (10, 82)], x, y, k), fill="#ffffff"), w=700)


def s_thanks():
    return pill("CẢM ƠN ĐÃ XEM", PINK, w=960, size=140)


def s_bell():
    return icon_only(lambda d, x, y, k, f, l: draw_bell(d, x + 50 * k, y + 40 * k, k * 1.0, f, f) if f else draw_bell(d, x + 50 * k, y + 40 * k, k * 1.0, l, l) if False else draw_bell(d, x + 50 * k, y + 40 * k, k, f if f is not None else None, None), YELLOW, outline="#ffffff")


def _bell_icon():
    pad = 20
    d = 300
    W = (d + pad * 2) * S
    m = Image.new("L", (W, W), 0)
    draw_bell(ImageDraw.Draw(m), pad * S + d * S / 2, pad * S + d * S * .42, d * S / 100 * .86, 255, 255)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    big = _dilate(m, 7 * S)
    white = Image.new("RGBA", (W, W), (255, 255, 255, 255)); white.putalpha(big)
    img.alpha_composite(white)
    col = Image.new("RGBA", (W, W), (0, 0, 0, 0)); _fill(col, m, YELLOW); img.alpha_composite(col)
    _gloss(img, m, 60, .45)
    return img


def s_bell_icon():
    return _finish(_shadow(_bell_icon(), 6, 7, 120))


def s_bell_notif():
    img = _bell_icon()
    W = img.width
    d = ImageDraw.Draw(img)
    cx, cy, r = W * .74, W * .27, W * .13
    d.ellipse([cx - r - 6 * S, cy - r - 6 * S, cx + r + 6 * S, cy + r + 6 * S], fill="#ffffff")
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#ff2d2d")
    _text(img, "1", (cx - r * .6, cy - r * .7, cx + r * .6, cy + r * .75), font="Anton", fill="#ffffff", maxsize=200)
    return _finish(_shadow(img, 6, 7, 120))


def _icon_shape(pointsfn, colors, d=300, pad=20, ring="#ffffff", rw=14):
    W = (d + pad * 2) * S
    m = Image.new("L", (W, W), 0)
    pointsfn(ImageDraw.Draw(m), pad * S, pad * S, d * S / 100)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    if ring:
        big = _dilate(m, rw * S // 2)
        white = Image.new("RGBA", (W, W), _rgb(ring) + (255,)); white.putalpha(big); img.alpha_composite(white)
    col = Image.new("RGBA", (W, W), (0, 0, 0, 0)); _fill(col, m, colors); img.alpha_composite(col)
    _gloss(img, m, 55, .45)
    return img


def s_thumb():
    img = _icon_shape(lambda d, x, y, k: draw_thumb(d, x, y, k, 255), BLUE)
    dr = ImageDraw.Draw(img)
    pad, d = 20, 300
    draw_thumb(dr, pad * S, pad * S, d * S / 100, None, "#1a45a8")
    return _finish(_shadow(img, 6, 7, 120))


def s_thumb_gold():
    img = _icon_shape(lambda d, x, y, k: draw_thumb(d, x, y, k, 255), YELLOW)
    dr = ImageDraw.Draw(img)
    draw_thumb(dr, 20 * S, 20 * S, 300 * S / 100, None, "#c98a00")
    return _finish(_shadow(img, 6, 7, 120))


def s_heart():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_heart(x + 50 * k, y + 50 * k, 52 * k), fill=255), RED), 6, 7, 120))


def s_heart_pink():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_heart(x + 50 * k, y + 50 * k, 52 * k), fill=255), PINK), 6, 7, 120))


def s_star():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_star(x + 50 * k, y + 54 * k, 54 * k, 5, .46), fill=255), YELLOW), 6, 7, 120))


def s_sparkle():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_star(x + 50 * k, y + 50 * k, 54 * k, 4, .2), fill=255), ("#fff7b0", "#ffd21f"), rw=10), 5, 6, 90))


def s_flame():
    img = _icon_shape(lambda d, x, y, k: draw_flame(d, x, y, k, 255), ORANGE)
    dr = ImageDraw.Draw(img)
    inner = Image.new("L", img.size, 0)
    draw_flame(ImageDraw.Draw(inner), 20 * S + 300 * S * .22, 20 * S + 300 * S * .38, 300 * S / 100 * .56, 255)
    col = Image.new("RGBA", img.size, (0, 0, 0, 0)); _fill(col, inner, ("#fff3a0", "#ffc800")); img.alpha_composite(col)
    return _finish(_shadow(img, 6, 7, 120))


def s_bolt():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: draw_bolt(d, x, y, k, 255), ("#fff27a", "#ffae00")), 6, 7, 120))


def s_crown():
    return _finish(_shadow(_icon_shape(lambda d, x, y, k: draw_crown(d, x, y, k, 255), YELLOW), 6, 7, 120))


def s_check():
    return circle_icon(GREEN, lambda d, x, y, k: draw_check(d, x - 10 * k, y - 10 * k, k * 1.35, "#ffffff", 13))


def s_cross():
    return circle_icon(RED, lambda d, x, y, k: draw_cross(d, x - 10 * k, y - 10 * k, k * 1.35, "#ffffff", 13))


def s_question():
    img = circle_icon(BLUE, lambda d, x, y, k: None)
    W = img.width
    w4 = Image.new("RGBA", (W * S, W * S), (0, 0, 0, 0))
    _text(w4, "?", (W * S * .26, W * S * .16, W * S * .74, W * S * .86), font="Anton", fill="#ffffff", maxsize=400, dy=4)
    return Image.alpha_composite(img, w4.resize((W, W), Image.LANCZOS))


def s_exclaim():
    pad = 14
    d = 340
    def painter(dr):
        dr.polygon([((pad + d / 2) * S, pad * S + 10 * S), ((pad + d - 6) * S, (pad + d * .88) * S), ((pad + 6) * S, (pad + d * .88) * S)], fill=255)
        dr.rounded_rectangle([(pad + 6) * S, (pad + d * .78) * S, (pad + d - 6) * S, (pad + d * .9) * S], radius=22 * S, fill=255)
    img = _shape(d, d, painter, YELLOW, outline="#ffffff", ow=6)
    _text(img, "!", ((pad + d * .38) * S, (pad + d * .3) * S, (pad + d * .62) * S, (pad + d * .84) * S), font="Anton", fill="#2b2b2b", maxsize=300, dy=2)
    return _finish(img)


def s_smile():
    return _emoji(0)


def s_wow():
    return _emoji(1)


def s_love():
    return _emoji(2)


def s_cool():
    return _emoji(3)


def _emoji(kind, d=340):
    pad = 12
    def painter(dr):
        dr.ellipse([pad * S, pad * S, (pad + d) * S, (pad + d) * S], fill=255)
    img = _shape(d, d, painter, ("#ffe97a", "#ffb41f"), outline="#c97d00", ow=5, gloss=True)
    dr = ImageDraw.Draw(img)
    cx = (pad + d / 2) * S
    cy = (pad + d / 2) * S
    u = d * S / 100
    ink = "#3b2300"
    if kind == 2:
        for sx in (-1, 1):
            dr.polygon(poly_heart(cx + sx * 21 * u, cy - 9 * u, 15 * u), fill="#ff2d55")
    elif kind == 3:
        dr.rounded_rectangle([cx - 38 * u, cy - 20 * u, cx + 38 * u, cy - 2 * u], radius=6 * u, fill="#111111")
        for sx in (-1, 1):
            dr.rounded_rectangle([cx + sx * 20 * u - 18 * u, cy - 22 * u, cx + sx * 20 * u + 18 * u, cy + 8 * u], radius=9 * u, fill="#111111")
    else:
        for sx in (-1, 1):
            dr.ellipse([cx + sx * 21 * u - 6 * u, cy - 20 * u, cx + sx * 21 * u + 6 * u, cy + 4 * u], fill=ink)
    if kind == 1:
        dr.ellipse([cx - 11 * u, cy + 12 * u, cx + 11 * u, cy + 40 * u], fill=ink)
    else:
        dr.arc([cx - 30 * u, cy - 10 * u, cx + 30 * u, cy + 34 * u], 15, 165, fill=ink, width=int(5 * u))
    return _finish(img)


def s_arrow(angle=0, colors=YELLOW):
    pad = 14
    w, h = 420, 220
    def painter(d):
        pts = [(0, 70), (250, 70), (250, 10), (410, 110), (250, 210), (250, 150), (0, 150)]
        d.polygon([(pad * S + x * S, pad * S + (y - 10) * S) for x, y in pts], fill=255)
    img = _shape(w, h - 20, painter, colors, outline="#ffffff", ow=6)
    if angle:
        img = img.rotate(angle, expand=True, resample=Image.BICUBIC)
    return _finish(img)


def s_arrow_curved(colors=("#ff4b4b", "#d3081f")):
    pad = 20
    W, H = 460, 380
    pts = _bez((40, 340), (30, 120), (230, 20), (380, 110), 40)
    ang = math.atan2(pts[-1][1] - pts[-4][1], pts[-1][0] - pts[-4][0])
    def painter(d):
        sh = [(pad * S + x * S, pad * S + y * S) for x, y in pts]
        d.line(sh, fill=255, width=int(34 * S), joint="curve")
        for x, y in (sh[0],):
            d.ellipse([x - 17 * S, y - 17 * S, x + 17 * S, y + 17 * S], fill=255)
        tip = (pts[-1][0] + math.cos(ang) * 48, pts[-1][1] + math.sin(ang) * 48)
        l = (pts[-1][0] + math.cos(ang + math.pi / 2) * 52, pts[-1][1] + math.sin(ang + math.pi / 2) * 52)
        r = (pts[-1][0] + math.cos(ang - math.pi / 2) * 52, pts[-1][1] + math.sin(ang - math.pi / 2) * 52)
        d.polygon([(pad * S + tip[0] * S, pad * S + tip[1] * S), (pad * S + l[0] * S, pad * S + l[1] * S), (pad * S + r[0] * S, pad * S + r[1] * S)], fill=255)
    img = _shape(W, H, painter, colors, outline="#ffffff", ow=6, gloss=False, pad=pad)
    return _finish(img)


def s_chevrons():
    pad = 14
    W, H = 380, 260
    def painter(d):
        for dx in (0, 150):
            pts = [(40, 0), (130, 0), (230, 130), (130, 260), (40, 260), (140, 130)]
            d.polygon([(pad * S + (x + dx) * S, pad * S + y * S) for x, y in pts], fill=255)
    return _finish(_shape(W, H, painter, ("#7fe6ff", "#1aa7e6"), outline="#ffffff", ow=6, pad=pad))


def s_pointer():
    pad = 14
    d = 300
    img = Image.new("RGBA", ((d + pad * 2) * S,) * 2, (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    draw_cursor(dr, pad * S + 40 * S, pad * S + 20 * S, d * S / 100 * .82, "#ffffff", "#111111")
    return _finish(_shadow(img, 6, 6, 140))


def s_circle_hl():
    """Vong tron khoanh tay (do) de nhan manh mot vung."""
    pad = 20
    W, H = 520, 340
    rnd = random.Random(7)
    pts = []
    for i in range(0, 430):
        a = math.radians(-200 + i)
        k = 1 + (i / 430) * .06 + math.sin(i / 40) * .012
        pts.append((pad + W / 2 + math.cos(a) * W / 2 * k, pad + H / 2 + math.sin(a) * H / 2 * k))
    img = Image.new("RGBA", ((W + pad * 2) * S, (H + pad * 2) * S), (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    prev = None
    for i, (x, y) in enumerate(pts):
        r = (10 + 6 * math.sin(i / 70.0)) * S
        d.ellipse([x * S - r, y * S - r, x * S + r, y * S + r], fill=255)
    _fill(img, m, ("#ff5a5a", "#e01616"))
    _stroke(img, m, "#ffffff", 4 * S)
    return _finish(_shadow(img, 4, 5, 110))


def s_frame_hl():
    pad = 20
    W, H = 560, 340
    def painter(d):
        o = pad * S
        d.rounded_rectangle([o, o, o + W * S, o + H * S], radius=26 * S, fill=255)
        d.rounded_rectangle([o + 16 * S, o + 16 * S, o + (W - 16) * S, o + (H - 16) * S], radius=14 * S, fill=0)
    return _finish(_shape(W, H, painter, ("#ffe566", "#ffb800"), outline="#ffffff", ow=3, gloss=False, pad=pad))


def s_underline():
    pad = 16
    W, H = 640, 90
    pts = [(pad + x, pad + 45 + math.sin(x / 38.0) * 14 + x * .02) for x in range(0, W, 3)]
    img = Image.new("RGBA", ((W + pad * 2) * S, (H + pad * 2) * S), (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    d.line([(x * S, y * S) for x, y in pts], fill=255, width=int(20 * S), joint="curve")
    for (x, y) in (pts[0], pts[-1]):
        d.ellipse([x * S - 10 * S, y * S - 10 * S, x * S + 10 * S, y * S + 10 * S], fill=255)
    _fill(img, m, ("#ffe566", "#ffb800"))
    _stroke(img, m, "#ffffff", 3 * S)
    return _finish(_shadow(img, 4, 5, 100))


def s_bubble(colors=WHITE, tail="left", text=None, tcolor="#1b1e28"):
    pad = 14
    W, H = 560, 300
    def painter(d):
        o = pad * S
        d.rounded_rectangle([o, o, o + W * S, o + (H - 60) * S], radius=60 * S, fill=255)
        tx = o + (110 if tail == "left" else W - 110) * S
        s = 1 if tail == "left" else -1
        d.polygon([(tx, o + (H - 90) * S), (tx + s * 90 * S, o + (H - 90) * S), (tx - s * 10 * S, o + H * S)], fill=255)
    img = _shape(W, H, painter, colors, outline="#2b2f3d", ow=5, gloss=False)
    if text:
        _text(img, text, ((pad + 60) * S, (pad + 40) * S, (pad + W - 60) * S, (pad + H - 100) * S), font="Anton", fill=tcolor, weight=None, maxsize=300)
    return _finish(img)


def s_thought():
    pad = 14
    W, H = 560, 320
    def painter(d):
        o = pad * S
        d.ellipse([o, o, o + W * S, o + (H - 80) * S], fill=255)
        d.ellipse([o + 80 * S, o + (H - 80) * S, o + 130 * S, o + (H - 40) * S], fill=255)
        d.ellipse([o + 40 * S, o + (H - 40) * S, o + 70 * S, o + H * S], fill=255)
    return _finish(_shape(W, H, painter, WHITE, outline="#2b2f3d", ow=5, gloss=False, pad=pad))


def s_plate(colors, accent):
    pad = 14
    W, H = 900, 170
    def painter(d):
        o = pad * S
        d.rounded_rectangle([o, o, o + W * S, o + H * S], radius=26 * S, fill=255)
    img = _shape(W, H, painter, colors, outline=None, gloss=True, pad=pad)
    d = ImageDraw.Draw(img)
    o = pad * S
    d.rounded_rectangle([o, o, o + 44 * S, o + H * S], radius=26 * S, fill=accent)
    d.rectangle([o + 22 * S, o, o + 44 * S, o + H * S], fill=accent)
    return _finish(img)


def s_label(text, colors, tcolor="#ffffff", w=520, h=150, font="Anton", size=110):
    return pill(text, colors, w=w, h=h, size=size, font=font, tcolor=tcolor)


def s_ribbon(text, colors, w=640, h=210):
    pad = 14
    def painter(d):
        o = pad * S
        d.polygon([(o, o + 20 * S), (o + w * S, o + 20 * S), (o + (w - 40) * S, o + (h / 2) * S), (o + w * S, o + (h - 20) * S), (o, o + (h - 20) * S), (o + 40 * S, o + (h / 2) * S)], fill=255)
    img = _shape(w, h, painter, colors, outline="#ffffff", ow=5, pad=pad)
    _text(img, text, ((pad + 80) * S, (pad + 30) * S, (pad + w - 80) * S, (pad + h - 30) * S), font="Anton", fill="#ffffff", maxsize=220, dy=0)
    return _finish(img)


def s_confetti():
    rnd = random.Random(11)
    W, H = 640, 460
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cols = ["#ff4b4b", "#ffd21f", "#3de07f", "#4d94ff", "#ff7eb6", "#a56bff", "#ff9a3d"]
    for i in range(70):
        x, y = rnd.uniform(20, W - 20), rnd.uniform(20, H - 20)
        w, h = rnd.uniform(12, 26), rnd.uniform(26, 50)
        piece = Image.new("RGBA", (int(w * S), int(h * S)), (0, 0, 0, 0))
        ImageDraw.Draw(piece).rounded_rectangle([0, 0, piece.width - 1, piece.height - 1], radius=3 * S, fill=rnd.choice(cols))
        piece = piece.rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
        img.alpha_composite(piece, (int(x * S - piece.width / 2), int(y * S - piece.height / 2)))
    return _finish(img)


def s_music():
    pad = 20
    def painter(d, x, y, k):
        d.ellipse([x + 8 * k, y + 64 * k, x + 40 * k, y + 90 * k], fill=255)
        d.ellipse([x + 52 * k, y + 54 * k, x + 84 * k, y + 80 * k], fill=255)
        d.rectangle([x + 34 * k, y + 14 * k, x + 42 * k, y + 78 * k], fill=255)
        d.rectangle([x + 78 * k, y + 4 * k, x + 86 * k, y + 68 * k], fill=255)
        d.polygon([(x + 34 * k, y + 14 * k), (x + 86 * k, y + 4 * k), (x + 86 * k, y + 28 * k), (x + 34 * k, y + 38 * k)], fill=255)
    return _finish(_shadow(_icon_shape(painter, PURPLE), 6, 7, 120))


# ------------------------------------------------------------------ bo them: ghep nhieu bo phan, mat cam xuc, do vat, phim, trang tri
def compose(W, H, parts, sc=1.0, ring=14, pad=20, ringcolor="#ffffff", gloss=True, deco=None, sh=(6, 7, 120)):
    """Ghep nhieu phan nhieu mau thanh 1 nhan dan: parts = [(painter(d,ox,oy,k), (mau tren, mau duoi)) | ("erase", painter)]."""
    Wd, Hd = (W + pad * 2) * S, (H + pad * 2) * S
    ox = oy = pad * S
    k = S * sc
    erase = Image.new("L", (Wd, Hd), 0)
    for it in parts:
        if it[0] == "erase":
            it[1](ImageDraw.Draw(erase), ox, oy, k)
    masks = []
    for painter, colors in (x for x in parts if x[0] != "erase"):
        m = Image.new("L", (Wd, Hd), 0)
        painter(ImageDraw.Draw(m), ox, oy, k)
        if erase.getbbox():
            m = ImageChops.subtract(m, erase)
        masks.append((m, colors))
    union = masks[0][0]
    for m, _ in masks[1:]:
        union = ImageChops.lighter(union, m)
    img = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    if ring:
        white = Image.new("RGBA", (Wd, Hd), _rgb(ringcolor) + (255,))
        white.putalpha(_dilate(union, ring * S // 2))
        img.alpha_composite(white)
    for m, colors in masks:
        layer = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
        _fill(layer, m, colors)
        img.alpha_composite(layer)
    if gloss:
        _gloss(img, union, 40, .4)
    if deco:
        deco(ImageDraw.Draw(img), img, ox, oy, k)
    return _finish(_shadow(img, *sh))


def _rr(b, r):
    return lambda d, ox, oy, k: d.rounded_rectangle([ox + b[0] * k, oy + b[1] * k, ox + b[2] * k, oy + b[3] * k], radius=r * k, fill=255)


def _el(b):
    return lambda d, ox, oy, k: d.ellipse([ox + b[0] * k, oy + b[1] * k, ox + b[2] * k, oy + b[3] * k], fill=255)


def _pg(pts):
    return lambda d, ox, oy, k: d.polygon([(ox + x * k, oy + y * k) for x, y in pts], fill=255)


def _ln(pts, w, caps=True):
    def f(d, ox, oy, k):
        q = [(ox + x * k, oy + y * k) for x, y in pts]
        d.line(q, fill=255, width=int(w * k), joint="curve")
        if caps:
            for x, y in (q[0], q[-1]):
                r = w * k / 2
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return f


def _arcp(b, a0, a1, w):
    return lambda d, ox, oy, k: d.arc([ox + b[0] * k, oy + b[1] * k, ox + b[2] * k, oy + b[3] * k], a0, a1, fill=255, width=int(w * k))


def _multi(*fs):
    def f(d, ox, oy, k):
        for g in fs:
            g(d, ox, oy, k)
    return f


GOLD = ("#ffe566", "#f0a000"); SILVER = ("#f2f4f8", "#aab2c2"); BRONZE = ("#ffb36b", "#b9601f")
GRAY = ("#c9ced9", "#7c8496"); BLK = ("#3b4050", "#14161e"); SKY = ("#8fe3ff", "#1fa6e6"); CREAM = ("#fffbe8", "#f6e3a3")


def auto_pill(label, colors, icon=None, h=210, font="Anton", tcolor="#ffffff", minw=420):
    f = _font(font, h * .62 * S)
    bb = ImageDraw.Draw(Image.new("L", (4, 4))).textbbox((0, 0), label, font=f)
    tw = (bb[2] - bb[0]) / S
    w = int(max(minw, tw + h * (.95 if not icon else 1.55)))
    return pill(label, colors, icon=icon, w=w, h=h, font=font, size=int(h * .72), tcolor=tcolor)


def _dot_icon(color):
    return lambda d, x, y, k: d.ellipse([x + 14 * k, y + 14 * k, x + 86 * k, y + 86 * k], fill=color)


def _heart_icon(d, x, y, k):
    d.polygon(poly_heart(x + 50 * k, y + 48 * k, 46 * k), fill="#ffffff")


def _play_icon(d, x, y, k):
    d.polygon(_P([(18, 8), (88, 50), (18, 92)], x, y, k), fill="#ffffff")


def _bell_white(d, x, y, k):
    draw_bell(d, x + 50 * k, y + 34 * k, k * .8, "#ffffff", "#ffffff")


def _star_icon(d, x, y, k):
    d.polygon(poly_star(x + 50 * k, y + 54 * k, 50 * k, 5, .46), fill="#ffe566")


def s_play_btn():
    return compose(300, 300, [(_el((4, 4, 96, 96)), ("#ff5252", "#d3081f")), (_pg([(38, 28), (74, 50), (38, 72)]), WHITE)], sc=3, ring=14)


def _round_stamp(text, color, sub=None, d=360):
    pad = 20
    W = (d + pad * 2) * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    c = W / 2
    for r, w in ((d / 2, 12), (d / 2 - 30, 4)):
        dr.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], outline=color, width=int(w * S))
    _text(img, text, (c - d * .36 * S, c - d * .17 * S, c + d * .36 * S, c + d * .17 * S), font="Anton", fill=color, maxsize=240)
    if sub:
        _text(img, sub, (c - d * .3 * S, c + d * .2 * S, c + d * .3 * S, c + d * .32 * S), font="Anton", fill=color, maxsize=90)
    img = img.rotate(-14, resample=Image.BICUBIC)
    return _finish(_shadow(img, 3, 3, 70))


def s_tag(text, colors):
    pad = 16
    W, H = 640, 260
    def painter(d):
        o = pad * S
        d.polygon([(o + 130 * S, o), (o + W * S, o), (o + W * S, o + H * S), (o + 130 * S, o + H * S), (o, o + H * S / 2)], fill=255)
        d.rounded_rectangle([o + 100 * S, o, o + W * S, o + H * S], radius=26 * S, fill=255)
        d.polygon([(o + 130 * S, o), (o + 100 * S, o), (o, o + H * S / 2), (o + 100 * S, o + H * S), (o + 130 * S, o + H * S)], fill=255)
        d.ellipse([o + 70 * S, o + H * S / 2 - 22 * S, o + 114 * S, o + H * S / 2 + 22 * S], fill=0)
    img = _shape(W, H, painter, colors, outline="#ffffff", ow=5, pad=pad)
    _text(img, text, ((pad + 170) * S, (pad + 40) * S, (pad + W - 40) * S, (pad + H - 40) * S), font="Anton", fill="#ffffff", maxsize=200)
    return _finish(img)


def s_quote(char, colors):
    pad = 14
    W, H = 260, 260
    img = Image.new("RGBA", ((W + pad * 2) * S, (H + pad * 2) * S), (0, 0, 0, 0))
    _text(img, char, (pad * S, pad * S + 30 * S, (pad + W) * S, (pad + H) * S + 120 * S), font="Anton", fill="#ffffff", maxsize=900)
    m = img.getchannel("A")
    col = Image.new("RGBA", img.size, (0, 0, 0, 0))
    _fill(col, m, colors)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(col)
    return _finish(_shadow(out, 4, 5, 90))


# ---- mat cam xuc
def face(kind, d=340):
    pad = 14
    angry = kind == "angry"
    colors = ("#ff9a6a", "#e5301e") if angry else (("#9fe4ff", "#35a8ee") if kind == "cold" else ("#ffe97a", "#ffb41f"))
    def painter(dr):
        dr.ellipse([pad * S, pad * S, (pad + d) * S, (pad + d) * S], fill=255)
    img = _shape(d, d, painter, colors, outline="#c97d00" if not angry else "#a31208", ow=5)
    dr = ImageDraw.Draw(img)
    cx = cy = (pad + d / 2) * S
    u = d * S / 100
    ink = "#3b2300"
    def eye_dot(sx, w=12, h=24, y=-10):
        dr.ellipse([cx + sx * 21 * u - w / 2 * u, cy + y * u, cx + sx * 21 * u + w / 2 * u, cy + (y + h) * u], fill=ink)
    def eye_arc_up(sx):          # ^ ^
        dr.arc([cx + sx * 21 * u - 11 * u, cy - 12 * u, cx + sx * 21 * u + 11 * u, cy + 12 * u], 200, 340, fill=ink, width=int(5 * u))
    def eye_arc_down(sx):        # u u (nham)
        dr.arc([cx + sx * 21 * u - 11 * u, cy - 14 * u, cx + sx * 21 * u + 11 * u, cy + 8 * u], 20, 160, fill=ink, width=int(5 * u))
    def smile(w=30, top=-8, bot=34, a0=15, a1=165):
        dr.arc([cx - w * u, cy + top * u, cx + w * u, cy + bot * u], a0, a1, fill=ink, width=int(5 * u))
    def frown(w=24, top=16, bot=46):
        dr.arc([cx - w * u, cy + top * u, cx + w * u, cy + bot * u], 200, 340, fill=ink, width=int(5 * u))
    def brow(sx, a, b):
        dr.line([cx + sx * a[0] * u, cy + a[1] * u, cx + sx * b[0] * u, cy + b[1] * u], fill=ink, width=int(6 * u))
    def tear(sx, y0=6, y1=36, col="#4cc3ff"):
        dr.ellipse([cx + sx * 27 * u - 6 * u, cy + y0 * u, cx + sx * 27 * u + 6 * u, cy + y1 * u], fill=col)
    if kind == "smile":
        eye_dot(-1); eye_dot(1); smile()
    elif kind == "wow":
        eye_dot(-1); eye_dot(1)
        dr.ellipse([cx - 11 * u, cy + 12 * u, cx + 11 * u, cy + 40 * u], fill=ink)
    elif kind == "love":
        for sx in (-1, 1):
            dr.polygon(poly_heart(cx + sx * 21 * u, cy - 9 * u, 15 * u), fill="#ff2d55")
        smile()
    elif kind == "cool":
        dr.rounded_rectangle([cx - 38 * u, cy - 20 * u, cx + 38 * u, cy - 2 * u], radius=6 * u, fill="#111111")
        for sx in (-1, 1):
            dr.rounded_rectangle([cx + sx * 20 * u - 18 * u, cy - 22 * u, cx + sx * 20 * u + 18 * u, cy + 8 * u], radius=9 * u, fill="#111111")
        smile()
    elif kind == "laugh":
        eye_arc_up(-1); eye_arc_up(1)
        dr.pieslice([cx - 34 * u, cy - 4 * u, cx + 34 * u, cy + 50 * u], 0, 180, fill=ink)
        dr.ellipse([cx - 16 * u, cy + 28 * u, cx + 16 * u, cy + 50 * u], fill="#ff6b81")
        for sx in (-1, 1):
            dr.ellipse([cx + sx * 40 * u - 6 * u, cy - 4 * u, cx + sx * 40 * u + 6 * u, cy + 16 * u], fill="#4cc3ff")
    elif kind == "cry":
        eye_arc_down(-1); eye_arc_down(1); frown()
        for sx in (-1, 1):
            dr.rounded_rectangle([cx + sx * 24 * u - 5 * u, cy - 2 * u, cx + sx * 24 * u + 5 * u, cy + 40 * u], radius=5 * u, fill="#4cc3ff")
    elif kind == "angry":
        eye_dot(-1, 12, 18, -4); eye_dot(1, 12, 18, -4)
        brow(-1, (36, -22), (10, -10)); brow(1, (36, -22), (10, -10)); frown(22, 18, 46)
    elif kind == "sad":
        eye_dot(-1); eye_dot(1)
        brow(-1, (34, -22), (10, -32)); brow(1, (34, -22), (10, -32)); frown(20, 22, 48); tear(1, 12, 36)
    elif kind == "wink":
        eye_dot(-1); eye_arc_up(1); smile()
    elif kind == "tongue":
        eye_dot(-1); eye_dot(1); smile(30, -8, 30)
        dr.rounded_rectangle([cx + 2 * u, cy + 18 * u, cx + 22 * u, cy + 42 * u], radius=9 * u, fill="#ff6b81")
    elif kind == "blush":
        eye_arc_up(-1); eye_arc_up(1); smile(24, -2, 30)
        for sx in (-1, 1):
            dr.ellipse([cx + sx * 34 * u - 11 * u, cy + 6 * u, cx + sx * 34 * u + 11 * u, cy + 22 * u], fill="#ff8aa3")
    elif kind == "scared":
        for sx in (-1, 1):
            dr.ellipse([cx + sx * 21 * u - 13 * u, cy - 22 * u, cx + sx * 21 * u + 13 * u, cy + 8 * u], fill="#ffffff", outline=ink, width=int(3 * u))
            dr.ellipse([cx + sx * 21 * u - 4 * u, cy - 12 * u, cx + sx * 21 * u + 4 * u, cy - 2 * u], fill=ink)
        dr.ellipse([cx - 16 * u, cy + 16 * u, cx + 16 * u, cy + 38 * u], fill=ink)
        dr.ellipse([cx + 36 * u, cy - 36 * u, cx + 48 * u, cy - 12 * u], fill="#4cc3ff")
    elif kind == "sleepy":
        eye_arc_down(-1); eye_arc_down(1)
        dr.ellipse([cx - 9 * u, cy + 18 * u, cx + 9 * u, cy + 34 * u], fill=ink)
        _text(img, "Z", (cx + 28 * u, cy - 48 * u, cx + 48 * u, cy - 22 * u), font="Anton", fill="#2a62c8", maxsize=120)
    elif kind == "think":
        eye_dot(-1); eye_dot(1)
        brow(1, (34, -26), (10, -22))
        dr.line([cx - 14 * u, cy + 26 * u, cx + 16 * u, cy + 20 * u], fill=ink, width=int(5 * u))
    elif kind == "kiss":
        eye_arc_up(-1); eye_arc_up(1)
        dr.ellipse([cx - 8 * u, cy + 16 * u, cx + 8 * u, cy + 34 * u], fill="#e0304f")
        dr.polygon(poly_heart(cx + 42 * u, cy + 18 * u, 11 * u), fill="#ff2d55")
    elif kind == "cold":
        eye_dot(-1); eye_dot(1)
        dr.line([cx - 20 * u, cy + 26 * u, cx - 10 * u, cy + 20 * u, cx, cy + 26 * u, cx + 10 * u, cy + 20 * u, cx + 20 * u, cy + 26 * u], fill=ink, width=int(4 * u))
    elif kind == "dizzy":
        for sx in (-1, 1):
            dr.line([cx + sx * 21 * u - 9 * u, cy - 14 * u, cx + sx * 21 * u + 9 * u, cy + 4 * u], fill=ink, width=int(5 * u))
            dr.line([cx + sx * 21 * u - 9 * u, cy + 4 * u, cx + sx * 21 * u + 9 * u, cy - 14 * u], fill=ink, width=int(5 * u))
        dr.pieslice([cx - 22 * u, cy + 10 * u, cx + 22 * u, cy + 46 * u], 180, 360, fill=ink)
    return _finish(img)


# ---- do vat
def o_trophy():
    return compose(300, 300, [
        (_arcp((2, 14, 36, 50), 90, 270, 8), GOLD), (_arcp((64, 14, 98, 50), 270, 90, 8), GOLD),
        (_pg([(22, 8), (78, 8), (74, 42), (62, 60), (38, 60), (26, 42)]), GOLD), (_rr((43, 58, 57, 76), 2), GOLD), (_rr((28, 74, 72, 92), 5), ("#c98a00", "#7a5200")),
    ], sc=3, deco=lambda d, img, ox, oy, k: d.polygon(poly_star(ox + 50 * k, oy + 30 * k, 14 * k, 5, .46), fill="#ffffffcc"))


def o_medal():
    return compose(300, 300, [
        (_pg([(28, 4), (46, 4), (62, 46), (44, 46)]), ("#ff5a5a", "#c4101c")), (_pg([(72, 4), (54, 4), (38, 46), (56, 46)]), ("#4d94ff", "#1c55d9")),
        (_el((20, 38, 80, 98)), GOLD), 
    ], sc=3, deco=lambda d, img, ox, oy, k: (d.ellipse([ox + 28 * k, oy + 46 * k, ox + 72 * k, oy + 90 * k], outline="#b87a00", width=int(3 * k)), d.polygon(poly_star(ox + 50 * k, oy + 69 * k, 17 * k, 5, .46), fill="#ffffff")))


def o_gift():
    return compose(300, 300, [
        (_rr((12, 44, 88, 94), 5), RED), (_rr((6, 32, 94, 48), 5), ("#ff8a8a", "#e0301e")), (_rr((43, 32, 57, 94), 0), YELLOW),
        (_el((16, 8, 50, 36)), YELLOW), (_el((50, 8, 84, 36)), YELLOW), (_el((42, 22, 58, 38)), ("#ffb800", "#e08a00")),
    ], sc=3)


def o_balloon():
    return compose(300, 300, [
        (_ln([(50, 80), (44, 88), (56, 94), (50, 100)], 2.6), GRAY), (_pg([(50, 70), (42, 82), (58, 82)]), ("#c4101c", "#8a0a14")), (_el((16, 2, 84, 76)), ("#ff7a7a", "#d3081f")),
    ], sc=3, deco=lambda d, img, ox, oy, k: d.ellipse([ox + 28 * k, oy + 14 * k, ox + 40 * k, oy + 30 * k], fill="#ffffff88"))


def o_rocket():
    return compose(300, 300, [
        (_pg([(40, 66), (60, 66), (50, 96)]), ORANGE), (_pg([(34, 52), (14, 80), (36, 72)]), RED), (_pg([(66, 52), (86, 80), (64, 72)]), RED),
        (_pg([(50, 2), (68, 26), (68, 70), (32, 70), (32, 26)]), WHITE), (_pg([(32, 28), (50, 2), (68, 28)]), RED), (_el((40, 34, 60, 54)), SKY),
    ], sc=3)


def o_diamond():
    return compose(300, 300, [
        (_pg([(10, 38), (30, 14), (70, 14), (90, 38), (50, 92)]), SKY), (_pg([(10, 38), (30, 14), (44, 38)]), ("#c8f2ff", "#6fd2ff")), (_pg([(90, 38), (70, 14), (56, 38)]), ("#c8f2ff", "#6fd2ff")),
        (_pg([(30, 14), (70, 14), (56, 38), (44, 38)]), ("#e8fbff", "#9fe4ff")),
    ], sc=3)


def o_coin():
    return compose(300, 300, [(_el((4, 4, 96, 96)), GOLD), (_el((17, 17, 83, 83)), ("#ffd13a", "#e59500"))], sc=3,
                   deco=lambda d, img, ox, oy, k: _text(img, "$", (ox + 28 * k, oy + 24 * k, ox + 72 * k, oy + 76 * k), font="Anton", fill="#ffffff", maxsize=300))


def o_bulb():
    dy = 16
    rays = [_ln([(50 + 40 * math.cos(math.radians(a)), 32 + dy + 40 * math.sin(math.radians(a))), (50 + 50 * math.cos(math.radians(a)), 32 + dy + 50 * math.sin(math.radians(a)))], 5) for a in (-160, -125, -90, -55, -20)]
    return compose(300, 300, [(_multi(*rays), YELLOW), (_el((24, 8 + dy, 76, 56 + dy)), ("#fff7a0", "#ffd21f")), (_pg([(35, 48 + dy), (65, 48 + dy), (60, 70 + dy), (40, 70 + dy)]), ("#ffe566", "#e8a800")), (_rr((38, 70 + dy, 62, 80 + dy), 4), GRAY)], sc=3)


def o_magnifier():
    return compose(300, 300, [
        (_ln([(62, 62), (92, 92)], 12), ("#8a5a2b", "#5a3412")), (_el((6, 6, 70, 70)), ("#d9dee8", "#8c93a3")), (_el((16, 16, 60, 60)), ("#e8fbff", "#7fd2f5")),
    ], sc=3)


def o_eyes():
    return compose(300, 300, [(_el((4, 22, 48, 80)), WHITE), (_el((52, 22, 96, 80)), WHITE), (_el((22, 42, 42, 66)), BLK), (_el((70, 42, 90, 66)), BLK)], sc=3)


def o_thumb_down():
    img = _icon_shape(lambda d, x, y, k: draw_thumb(d, x, y, k, 255), RED)
    draw_thumb(ImageDraw.Draw(img), 20 * S, 20 * S, 300 * S / 100, None, "#8a0a14")
    img = img.rotate(180, resample=Image.BICUBIC)
    return _finish(_shadow(img, 6, 7, 120))


def o_sun():
    rays = [_pg([(50 + 30 * math.cos(math.radians(a)), 50 + 30 * math.sin(math.radians(a))), (50 + 47 * math.cos(math.radians(a + 11)), 50 + 47 * math.sin(math.radians(a + 11))), (50 + 47 * math.cos(math.radians(a - 11)), 50 + 47 * math.sin(math.radians(a - 11)))]) for a in range(0, 360, 45)]
    return compose(300, 300, [(_multi(*rays), ORANGE), (_el((24, 24, 76, 76)), YELLOW)], sc=3, ring=12)


def o_moon():
    return compose(300, 300, [(_el((10, 6, 90, 94)), ("#fff7b0", "#f5c518")), ("erase", _el((34, -6, 114, 82)))], sc=3, ring=12)


def o_cloud():
    return compose(300, 300, [(_multi(_el((6, 40, 46, 80)), _el((26, 16, 70, 62)), _el((52, 30, 94, 76)), _rr((20, 56, 82, 82), 12)), ("#ffffff", "#c9d6e8"))], sc=3, ringcolor="#8fa6c4", ring=8)


def o_rainbow():
    cols = ["#ff4b4b", "#ffa63d", "#ffe14d", "#3de07f", "#4d94ff", "#a56bff"]
    parts = []
    for i, c in enumerate(cols):
        r = 46 - i * 6.5
        parts.append((_arcp((50 - r, 56 - r, 50 + r, 56 + r), 180, 360, 7), (c, c)))
    return compose(300, 190, parts, sc=3, ring=10, gloss=False)


def o_snow():
    arms = []
    for a in range(0, 180, 60):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        arms.append(_ln([(50 - 44 * c, 50 - 44 * s_), (50 + 44 * c, 50 + 44 * s_)], 7))
    return compose(300, 300, [(_multi(*arms), ("#d6f3ff", "#4cb8f0"))], sc=3)


# ---- phim & review
def m_clapper():
    stripes = [_pg([(10 + i * 21, 10 - i * 0 + 6), (24 + i * 21, 4 + 6), (34 + i * 21, 4 + 6), (20 + i * 21, 10 + 6)]) for i in range(4)] if False else []
    return compose(300, 300, [
        (_rr((8, 36, 92, 92), 5), BLK),
        (_pg([(6, 14), (94, 4), (96, 28), (8, 38)]), ("#f4f6fa", "#b6bdca")),
        (_multi(*[_pg([(14 + i * 22, 14), (28 + i * 22, 12.5), (36 + i * 22, 33), (22 + i * 22, 34.5)]) for i in range(4)]), BLK),
        (_pg([(14, 54), (86, 54), (86, 60), (14, 60)]), ("#6a7184", "#4a5062")), (_pg([(14, 68), (66, 68), (66, 74), (14, 74)]), ("#6a7184", "#4a5062")),
    ], sc=3, gloss=False)


def m_reel():
    holes = [_el((50 + 26 * math.cos(math.radians(a)) - 9, 50 + 26 * math.sin(math.radians(a)) - 9, 50 + 26 * math.cos(math.radians(a)) + 9, 50 + 26 * math.sin(math.radians(a)) + 9)) for a in (-90, -18, 54, 126, 198)]
    return compose(300, 300, [(_el((4, 4, 96, 96)), ("#4a5062", "#14161e")), (_multi(*holes), ("#dfe4ee", "#aab2c2")), (_el((42, 42, 58, 58)), ("#dfe4ee", "#aab2c2"))], sc=3)


def m_ticket():
    return compose(300, 300, [
        (_rr((4, 24, 96, 76), 6), ("#ffd13a", "#e59500")),
        ("erase", _el((-10, 38, 10, 62))), ("erase", _el((90, 38, 110, 62))),
        (_multi(*[_rr((68, 28 + i * 6, 70, 31 + i * 6), 0) for i in range(8)]), ("#c98a00", "#a56e00")),
    ], sc=3, ring=10, deco=lambda d, img, ox, oy, k: _text(img, "VÉ", (ox + 14 * k, oy + 36 * k, ox + 62 * k, oy + 64 * k), font="Anton", fill="#ffffff", maxsize=200))


def m_popcorn():
    bumps = [_el((cx - 13, cy - 13, cx + 13, cy + 13)) for cx, cy in ((24, 30), (40, 22), (58, 22), (74, 30), (32, 42), (50, 36), (68, 42))]
    return compose(300, 300, [
        (_multi(*bumps), CREAM),
        (_pg([(18, 44), (82, 44), (72, 96), (28, 96)]), WHITE),
        (_multi(_pg([(24, 44), (36, 44), (38, 96), (31, 96)]), _pg([(46, 44), (58, 44), (57, 96), (47, 96)]), _pg([(66, 44), (78, 44), (70, 96), (63, 96)])), RED),
    ], sc=3)


def m_camera():
    return compose(300, 300, [
        (_rr((32, 14, 62, 30), 4), GRAY), (_rr((6, 26, 94, 84), 10), ("#5a6075", "#232632")), (_el((28, 32, 72, 76)), GRAY), (_el((34, 38, 66, 70)), ("#3b6fd9", "#0f2a6b")), (_rr((76, 34, 88, 42), 3), ("#ffe566", "#f0a000")),
    ], sc=3)


def m_rating(text):
    pad = 16
    d = 340
    def painter(dr):
        dr.ellipse([pad * S, pad * S, (pad + d) * S, (pad + d) * S], fill=255)
    img = _shape(d, d, painter, GOLD, outline="#ffffff", ow=6, pad=pad)
    dr = ImageDraw.Draw(img)
    c = (pad + d / 2) * S
    dr.polygon(poly_star(c, c - d * .22 * S, d * .13 * S, 5, .46), fill="#ffffff")
    _text(img, text, (c - d * .3 * S, c - d * .06 * S, c + d * .3 * S, c + d * .36 * S), font="Anton", fill="#ffffff", stroke="#b87a00", sw=2, maxsize=300)
    return _finish(img)


def m_stars_row(n=5, colors=YELLOW):
    pad = 14
    step = 120
    W, H = step * n, 130
    def painter(dr):
        for i in range(n):
            dr.polygon(poly_star((pad + step / 2 + i * step) * S, (pad + 70) * S, 56 * S, 5, .46), fill=255)
    return _finish(_shape(W, H, painter, colors, outline="#ffffff", ow=4, pad=pad))


def d_hearts():
    pad = 14
    W, H = 420, 200
    def painter(dr):
        for cx, cy, r in ((90, 120, 70), (210, 90, 90), (330, 125, 62)):
            dr.polygon(poly_heart((pad + cx) * S, (pad + cy) * S, r * S), fill=255)
    return _finish(_shape(W, H, painter, PINK, outline="#ffffff", ow=4, pad=pad))


def d_sparkles():
    pad = 14
    W, H = 360, 300
    def painter(dr):
        for cx, cy, r in ((100, 160, 100), (250, 90, 70), (260, 220, 50), (40, 40, 34)):
            dr.polygon(poly_star((pad + cx) * S, (pad + cy) * S, r * S, 4, .2), fill=255)
    return _finish(_shape(W, H, painter, ("#fff7b0", "#ffd21f"), outline="#ffffff", ow=3, pad=pad, gloss=False))


def d_glow(color, d=360):
    g = Image.radial_gradient("L").resize((d, d), Image.LANCZOS).point(lambda v: max(0, int(255 - v * 1.42)))      # =0 tai ria hinh tron
    g = g.point(lambda v: int(min(255, (v / 255.0) ** 1.5 * 255)))
    im = Image.new("RGBA", (d, d), _rgb(color) + (255,))
    im.putalpha(g)
    return im


def d_ring(color="#ffe566", d=380):
    pad = 14
    img = Image.new("RGBA", ((d + pad * 2) * S,) * 2, (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    c = (d / 2 + pad) * S
    for r, w in ((d / 2, 12), (d / 2 - 28, 5)):
        dr.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], outline=color, width=int(w * S))
    m = img.getchannel("A")
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    _stroke(out, m, "#ffffff", 3 * S)
    out.alpha_composite(img)
    return _finish(_shadow(out, 3, 4, 90))


def d_sunburst(color="#ffe566", d=520, rays=14):
    img = Image.new("RGBA", (d * S, d * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    c = d * S / 2
    for i in range(rays):
        a0 = math.radians(i * 360 / rays)
        a1 = math.radians(i * 360 / rays + 360 / rays / 2)
        dr.polygon([(c, c), (c + c * math.cos(a0), c + c * math.sin(a0)), (c + c * math.cos(a1), c + c * math.sin(a1))], fill=_rgb(color) + (235,))
    fade = Image.radial_gradient("L").resize(img.size, Image.LANCZOS).point(lambda v: max(0, int(255 - v * 1.42)))
    a = ImageChops.multiply(img.getchannel("A"), fade)
    img.putalpha(a)
    return _finish(img)


def d_bubbles():
    rnd = random.Random(5)
    W, H = 560, 420
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    for _ in range(26):
        r = rnd.choice((14, 20, 30, 44, 58)) * S
        x, y = rnd.uniform(60, W - 60) * S, rnd.uniform(60, H - 60) * S
        dr.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 220), width=int(3 * S), fill=(180, 230, 255, 70))
        dr.ellipse([x - r * .55, y - r * .6, x - r * .2, y - r * .25], fill=(255, 255, 255, 200))
    return _finish(img)


def d_filmstrip():
    W, H = 900, 130
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, W * S, H * S], fill="#14161e")
    for i in range(18):
        x = (14 + i * 50) * S
        for y in (12, H - 28):
            dr.rounded_rectangle([x, y * S, x + 26 * S, (y + 16) * S], radius=3 * S, fill="#f2f4f8")
    for i in range(6):
        dr.rectangle([(20 + i * 146) * S, 40 * S, (20 + i * 146 + 126) * S, (H - 40) * S], fill="#2c3040")
    return _finish(img)


def d_confetti2():
    rnd = random.Random(23)
    W, H = 640, 460
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    cols = ["#ff4b4b", "#ffd21f", "#3de07f", "#4d94ff", "#ff7eb6", "#a56bff"]
    for _ in range(46):
        x, y = rnd.uniform(20, W - 20) * S, rnd.uniform(20, H - 20) * S
        r = rnd.uniform(7, 15) * S
        c = rnd.choice(cols)
        if rnd.random() < .5:
            dr.ellipse([x - r, y - r, x + r, y + r], fill=c)
        else:
            dr.polygon(poly_star(x, y, r * 1.6, 5, .5, rnd.uniform(0, 72)), fill=c)
    return _finish(img)


# ---- chi tro
def a_rot(angle, colors=YELLOW):
    return s_arrow(angle, colors)


def a_double(colors=("#ffe566", "#ffb800")):
    pad = 14
    W, H = 460, 190
    def painter(d):
        o = pad * S
        d.polygon([(o + 150 * S, o + 50 * S), (o + 310 * S, o + 50 * S), (o + 310 * S, o), (o + 460 * S, o + 95 * S), (o + 310 * S, o + 190 * S), (o + 310 * S, o + 140 * S), (o + 150 * S, o + 140 * S), (o + 150 * S, o + 190 * S), (o, o + 95 * S), (o + 150 * S, o)], fill=255)
    return _finish(_shape(W, H, painter, colors, outline="#ffffff", ow=6, pad=pad))


def a_curve_flip(colors, vflip=False, hflip=False):
    im = s_arrow_curved(colors)
    if hflip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if vflip:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    return im


def a_sketch(color="#ffffff"):
    """Mui ten ve tay (net mong, mau don)."""
    pad = 14
    W, H = 460, 240
    pts = _bez((20, 190), (80, 60), (230, 40), (400, 90), 40)
    rnd = random.Random(3)
    pts = [(x + rnd.uniform(-1.5, 1.5), y + rnd.uniform(-1.5, 1.5)) for x, y in pts]
    img = Image.new("RGBA", ((W + pad * 2) * S, (H + pad * 2) * S), (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    dr = ImageDraw.Draw(m)
    dr.line([((pad + x) * S, (pad + y) * S) for x, y in pts], fill=255, width=int(11 * S), joint="curve")
    ex, ey = pts[-1]
    for a in (-155, 155):
        ang = math.radians(a)
        dr.line([((pad + ex) * S, (pad + ey) * S), ((pad + ex + 62 * math.cos(ang + .25)) * S, (pad + ey + 62 * math.sin(ang + .25)) * S)], fill=255, width=int(11 * S))
    for x, y in (pts[0], (ex, ey)):
        dr.ellipse([(pad + x - 5.5) * S, (pad + y - 5.5) * S, (pad + x + 5.5) * S, (pad + y + 5.5) * S], fill=255)
    _fill(img, m, (color, color))
    _stroke(img, m, "#111111", 3 * S)
    return _finish(_shadow(img, 3, 4, 90))


def a_circle(colors):
    im = s_circle_hl()
    m = im.getchannel("A")
    return im


def hl_frame(colors, ring="#ffffff"):
    pad = 20
    W, H = 560, 340
    def painter(d):
        o = pad * S
        d.rounded_rectangle([o, o, o + W * S, o + H * S], radius=26 * S, fill=255)
        d.rounded_rectangle([o + 16 * S, o + 16 * S, o + (W - 16) * S, o + (H - 16) * S], radius=14 * S, fill=0)
    return _finish(_shape(W, H, painter, colors, outline=ring, ow=3, gloss=False, pad=pad))


def hl_brackets(color="#ffffff"):
    pad = 20
    W, H = 560, 340
    L = 90
    def painter(d):
        o = pad * S
        for (x0, y0, sx, sy) in ((0, 0, 1, 1), (W, 0, -1, 1), (0, H, 1, -1), (W, H, -1, -1)):
            x, y = o + x0 * S, o + y0 * S
            d.line([(x, y + sy * L * S), (x, y), (x + sx * L * S, y)], fill=255, width=int(16 * S), joint="curve")
    return _finish(_shape(W, H, painter, (color, color), outline="#111111", ow=3, gloss=False, pad=pad))


def hl_tap():
    pad = 20
    d = 320
    img = Image.new("RGBA", ((d + pad * 2) * S,) * 2, (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    c = (d / 2 + pad) * S
    for r, a, w in ((d / 2, 120, 10), (d / 2 - 46, 190, 12), (d / 2 - 92, 255, 14)):
        dr.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], outline=(255, 255, 255, a), width=int(w * S))
    dr.ellipse([c - 26 * S, c - 26 * S, c + 26 * S, c + 26 * S], fill=(255, 255, 255, 255))
    return _finish(_shadow(img, 3, 4, 80))


def hl_mark(kind):
    pad = 20
    d = 320
    img = Image.new("RGBA", ((d + pad * 2) * S,) * 2, (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    if kind == "tick":
        draw_check(ImageDraw.Draw(m), pad * S, pad * S, d * S / 100, 255, 18)
        cols = GREEN
    else:
        draw_cross(ImageDraw.Draw(m), pad * S, pad * S, d * S / 100, 255, 18)
        cols = RED
    _fill(img, m, cols)
    _stroke(img, m, "#ffffff", 5 * S)
    return _finish(_shadow(img, 5, 6, 110))


def hl_underline(colors, style="wave"):
    pad = 16
    W, H = 640, 90
    if style == "wave":
        pts = [(pad + x, pad + 45 + math.sin(x / 38.0) * 14 + x * .02) for x in range(0, W, 3)]
    elif style == "zigzag":
        pts = [(pad + x, pad + 45 + (16 if (x // 40) % 2 else -16)) for x in range(0, W + 1, 40)]
    else:
        pts = [(pad + x, pad + 28) for x in (0, W)]
    img = Image.new("RGBA", ((W + pad * 2) * S, (H + pad * 2) * S), (0, 0, 0, 0))
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    lines = [pts] if style != "double" else [pts, [(x, y + 34) for x, y in pts]]
    for ln in lines:
        d.line([(x * S, y * S) for x, y in ln], fill=255, width=int(14 * S), joint="curve")
        for (x, y) in (ln[0], ln[-1]):
            d.ellipse([x * S - 7 * S, y * S - 7 * S, x * S + 7 * S, y * S + 7 * S], fill=255)
    _fill(img, m, colors)
    _stroke(img, m, "#ffffff", 3 * S)
    return _finish(_shadow(img, 4, 5, 100))


def a_chev(angle):
    return s_chevrons().rotate(angle, expand=True, resample=Image.BICUBIC)


# ---- khung chu
def b_bubble_text(text, colors, tcolor, tail="left"):
    return s_bubble(colors, tail, text=text, tcolor=tcolor)


def b_plate(colors, text_hint=None, h=150, w=760, accent=None):
    pad = 14
    def painter(d):
        d.rounded_rectangle([pad * S, pad * S, (pad + w) * S, (pad + h) * S], radius=h * S // 2 if text_hint == "pill" else 24 * S, fill=255)
    img = _shape(w, h, painter, colors, outline="#ffffff", ow=4, pad=pad)
    if accent:
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([(pad + 14) * S, (pad + h - 24) * S, (pad + w - 14) * S, (pad + h - 14) * S], radius=5 * S, fill=accent)
    return _finish(img)


def b_stripe(colors, w=860, h=150):
    pad = 14
    def painter(d):
        o = pad * S
        d.polygon([(o + 40 * S, o), (o + w * S, o), (o + (w - 40) * S, o + h * S), (o, o + h * S)], fill=255)
    return _finish(_shape(w, h, painter, colors, outline="#ffffff", ow=4, pad=pad))


def b_speech_burst(colors):
    pad = 14
    W, H = 560, 380
    def painter(d):
        o = pad * S
        cx, cy = o + W * S / 2, o + (H - 40) * S / 2
        pts = []
        for i in range(28):
            a = math.radians(i * 360 / 28)
            r = 1 if i % 2 == 0 else .82
            pts.append((cx + math.cos(a) * W * S / 2 * r, cy + math.sin(a) * (H - 40) * S / 2 * r))
        d.polygon(pts, fill=255)
        d.polygon([(cx - 60 * S, cy + 90 * S), (cx - 20 * S, cy + 100 * S), (cx - 110 * S, o + H * S)], fill=255)
    return _finish(_shape(W, H, painter, colors, outline="#2b2f3d", ow=5, gloss=False, pad=pad))


# ------------------------------------------------------------------ danh muc
def _pl(sid, name, label, colors, **kw):
    return (sid, name, lambda: auto_pill(label, colors, **kw))


def _bu(sid, name, label, colors, **kw):
    return (sid, name, lambda: burst(label, colors, **kw))


def _lb(sid, name, label, colors, **kw):
    return (sid, name, lambda: auto_pill(label, colors, h=170, **kw))


def _cat():
    social = [
        ("sub_dangky", "Đăng ký", s_dangky), ("sub_dangky_bell", "Đăng ký + chuông", s_dangky_bell), ("sub_subscribe", "Subscribe", s_subscribe),
        ("sub_dadangky", "Đã đăng ký", s_subscribed), ("sub_theodoi", "Theo dõi", s_theodoi), ("sub_like", "Like", s_like), ("sub_thich", "Thích", s_like_vi),
        ("sub_share", "Chia sẻ", s_share), ("sub_comment", "Bình luận", s_comment), ("sub_more", "Xem thêm", s_more), ("sub_next", "Xem tiếp", s_next),
        ("sub_thanks", "Cảm ơn đã xem", s_thanks), ("sub_bell", "Chuông", s_bell_icon), ("sub_bell1", "Chuông có báo", s_bell_notif),
        ("sub_thumb", "Ngón cái xanh", s_thumb), ("sub_thumb_gold", "Ngón cái vàng", s_thumb_gold), ("sub_pointer", "Con trỏ chuột", s_pointer),
        _pl("sub_dangkykenh", "Đăng ký kênh", "ĐĂNG KÝ KÊNH", RED), _pl("sub_follow", "Follow", "FOLLOW", BLUE), _pl("sub_followme", "Follow me", "FOLLOW ME", PURPLE),
        _pl("sub_likeshare", "Like & Share", "LIKE & SHARE", BLUE), _pl("sub_lss", "Like Share Subscribe", "LIKE · SHARE · SUBSCRIBE", RED),
        _pl("sub_bamchuong", "Bấm chuông", "BẤM CHUÔNG", ORANGE, icon=lambda d, x, y, k: draw_bell(d, x + 50 * k, y + 34 * k, k * .8, "#ffffff", "#ffffff")),
        _pl("sub_thatim", "Thả tim", "THẢ TIM", PINK, icon=lambda d, x, y, k: d.polygon(poly_heart(x + 50 * k, y + 48 * k, 46 * k), fill="#ffffff")),
        _pl("sub_thichchiase", "Thích & chia sẻ", "THÍCH & CHIA SẺ", BLUE), _pl("sub_videokhac", "Xem video khác", "XEM VIDEO KHÁC", PURPLE),
        _pl("sub_linkcmt", "Link ở bình luận", "LINK Ở BÌNH LUẬN", GREEN), _pl("sub_linkmota", "Link ở mô tả", "LINK Ở MÔ TẢ", GREEN), _pl("sub_linkbio", "Link bio", "LINK BIO", DARK),
        _pl("sub_live", "LIVE", "LIVE", RED, icon=lambda d, x, y, k: d.ellipse([x + 16 * k, y + 16 * k, x + 84 * k, y + 84 * k], fill="#ffffff")),
        _pl("sub_rec", "REC", "REC", DARK, icon=lambda d, x, y, k: d.ellipse([x + 16 * k, y + 16 * k, x + 84 * k, y + 84 * k], fill="#ff2d2d")),
        _pl("sub_hd", "HD", "HD", DARK, minw=280, h=160), _pl("sub_4k", "4K", "4K", PURPLE, minw=280, h=160), _pl("sub_trailer", "Trailer", "TRAILER", ORANGE),
        ("sub_play", "Nút phát", s_play_btn),
    ]
    emph = [
        _bu("hot", "HOT", "HOT", ORANGE, rot=3), _bu("new", "NEW", "NEW!", ("#ffe566", "#ffb800"), spikes=12), _bu("sale", "SALE", "SALE", RED, spikes=16),
        _bu("free", "FREE", "FREE", GREEN, spikes=12), _bu("moi", "MỚI", "MỚI", PINK, spikes=14), _bu("top1", "TOP 1", "TOP 1", PURPLE, spikes=18, inner=.84),
        _bu("vip", "VIP", "VIP", ("#ffe566", "#f0a000"), spikes=20, inner=.9), _bu("full", "FULL HD", "FULL HD", BLUE, spikes=12),
        _bu("wow", "WOW", "WOW!", PURPLE, spikes=12, rot=8), _bu("omg", "OMG", "OMG!", PINK, spikes=16), _bu("boom", "BOOM", "BOOM!", ORANGE, spikes=22, inner=.7),
        _bu("pow", "POW", "POW!", ("#4d94ff", "#7a3cf0"), spikes=18, inner=.72), _bu("soc", "SỐC", "SỐC!", RED, spikes=20, inner=.74), _bu("hay", "HAY", "HAY!", GREEN, spikes=14),
        _bu("g50", "-50%", "-50%", RED, spikes=16), _bu("g30", "-30%", "-30%", ORANGE, spikes=16), _bu("g70", "-70%", "-70%", PURPLE, spikes=16), _bu("p100", "100%", "100%", GREEN, spikes=18),
        _bu("best", "BEST", "BEST", ("#ffe566", "#f0a000"), spikes=16), _bu("top3", "TOP 3", "TOP 3", BLUE, spikes=18, inner=.84), _bu("top5", "TOP 5", "TOP 5", GREEN, spikes=18, inner=.84),
        _bu("top10", "TOP 10", "TOP 10", RED, spikes=18, inner=.84),
        _lb("siehot", "Siêu hot", "SIÊU HOT", RED), _lb("dungbo", "Đừng bỏ lỡ", "ĐỪNG BỎ LỠ", ORANGE), _lb("gioihan", "Giới hạn", "GIỚI HẠN", PURPLE),
        _lb("suthat", "Sự thật", "SỰ THẬT", DARK), _lb("batngo", "Bất ngờ", "BẤT NGỜ", PINK), _lb("canhbao", "Cảnh báo", "CẢNH BÁO", RED), _lb("chinhhang", "Chính hãng", "CHÍNH HÃNG", GREEN),
        _lb("mustwatch", "Must watch", "MUST WATCH", BLUE), _lb("noibat", "Nổi bật", "NỔI BẬT", PINK), _lb("freeship", "Freeship", "FREESHIP", GREEN),
        ("tag_gia", "Giá sốc", lambda: s_tag("GIÁ SỐC", RED)), ("tag_new", "Hàng mới", lambda: s_tag("HÀNG MỚI", BLUE)),
        ("stamp_ok", "Đã kiểm chứng", lambda: _round_stamp("ĐÃ DUYỆT", "#1fae5a", "KIỂM CHỨNG")), ("stamp_no", "Tin giả", lambda: _round_stamp("TIN GIẢ", "#e0301e", "KHÔNG ĐÚNG")),
        ("warn", "Cảnh báo ⚠", s_exclaim), ("check", "Đúng ✓", s_check), ("cross", "Sai ✗", s_cross), ("question", "Hỏi ?", s_question),
    ]
    emo = [("face_" + k, n, (lambda k=k: face(k))) for k, n in (
        ("smile", "Cười"), ("wow", "Wow"), ("love", "Mắt tim"), ("cool", "Kính ngầu"), ("laugh", "Cười ra nước mắt"), ("cry", "Khóc"), ("angry", "Giận"), ("sad", "Buồn"),
        ("wink", "Nháy mắt"), ("tongue", "Lè lưỡi"), ("blush", "Đỏ mặt"), ("scared", "Sợ"), ("sleepy", "Buồn ngủ"), ("think", "Suy nghĩ"), ("kiss", "Hôn"), ("cold", "Run"), ("dizzy", "Choáng"))] + [
        ("heart", "Tim đỏ", s_heart), ("heart_pink", "Tim hồng", s_heart_pink), ("hearts", "Ba trái tim", d_hearts), ("star", "Sao vàng", s_star), ("sparkle", "Lấp lánh", s_sparkle),
        ("sparkles", "Chùm lấp lánh", d_sparkles), ("flame", "Lửa", s_flame), ("bolt", "Tia sét", s_bolt), ("crown", "Vương miện", s_crown), ("music", "Nốt nhạc", s_music),
        ("thumbdown", "Ngón cái xuống", o_thumb_down),
    ]
    things = [
        ("o_trophy", "Cúp", o_trophy), ("o_medal", "Huy chương", o_medal), ("o_gift", "Hộp quà", o_gift), ("o_balloon", "Bóng bay", o_balloon), ("o_rocket", "Tên lửa", o_rocket),
        ("o_diamond", "Kim cương", o_diamond), ("o_coin", "Đồng xu", o_coin), ("o_bulb", "Bóng đèn ý tưởng", o_bulb), ("o_magnifier", "Kính lúp", o_magnifier), ("o_eyes", "Đôi mắt", o_eyes),
        ("o_sun", "Mặt trời", o_sun), ("o_moon", "Trăng", o_moon), ("o_cloud", "Mây", o_cloud), ("o_rainbow", "Cầu vồng", o_rainbow), ("o_snow", "Bông tuyết", o_snow),
    ]
    movie = [
        ("m_clapper", "Bảng clap", m_clapper), ("m_reel", "Cuộn phim", m_reel), ("m_ticket", "Vé xem phim", m_ticket), ("m_popcorn", "Bắp rang", m_popcorn), ("m_camera", "Máy quay", m_camera),
        ("m_stars5", "5 sao", lambda: m_stars_row(5)), ("m_stars3", "3 sao", lambda: m_stars_row(3)), ("m_r95", "Điểm 9.5", lambda: m_rating("9.5")), ("m_r90", "Điểm 9.0", lambda: m_rating("9.0")),
        ("m_r80", "Điểm 8.0", lambda: m_rating("8.0")), ("m_r10", "Điểm 10", lambda: m_rating("10")),
        _pl("m_hay", "Phim hay", "PHIM HAY", GREEN), _pl("m_dangxem", "Đáng xem", "ĐÁNG XEM", BLUE), _pl("m_khongnenxem", "Không nên xem", "KHÔNG NÊN XEM", RED), _pl("m_phimdo", "Phim dở", "PHIM DỞ", DARK),
        _pl("m_review", "Review phim", "REVIEW PHIM", ORANGE), _pl("m_tomtat", "Tóm tắt phim", "TÓM TẮT PHIM", BLUE), _pl("m_phantich", "Phân tích", "PHÂN TÍCH", PURPLE),
        _pl("m_giaithich", "Giải thích kết phim", "GIẢI THÍCH KẾT PHIM", PINK), _pl("m_spoiler", "Có spoiler", "CÓ SPOILER", RED), _pl("m_nospoiler", "Không spoiler", "KHÔNG SPOILER", GREEN),
        ("rib_t1", "Tập 1", lambda: s_ribbon("TẬP 1", RED)), ("rib_t2", "Tập 2", lambda: s_ribbon("TẬP 2", ORANGE)), ("rib_t3", "Tập 3", lambda: s_ribbon("TẬP 3", GREEN)),
        ("rib_tcuoi", "Tập cuối", lambda: s_ribbon("TẬP CUỐI", PURPLE)), ("rib_p1", "Phần 1", lambda: s_ribbon("PHẦN 1", BLUE)), ("rib_p2", "Phần 2", lambda: s_ribbon("PHẦN 2", PURPLE)),
        ("rib_p3", "Phần 3", lambda: s_ribbon("PHẦN 3", PINK)), ("rib_end", "Kết thúc", lambda: s_ribbon("KẾT THÚC", DARK)), ("rib_ep", "Đón xem tiếp", lambda: s_ribbon("ĐÓN XEM TIẾP", BLUE)),
    ]
    arrows = [
        ("arr_r", "Mũi tên phải", lambda: s_arrow(0)), ("arr_d", "Mũi tên xuống", lambda: s_arrow(-90)), ("arr_u", "Mũi tên lên", lambda: s_arrow(90)), ("arr_l", "Mũi tên trái", lambda: s_arrow(180)),
        ("arr_ur", "Chéo lên phải", lambda: s_arrow(45)), ("arr_dr", "Chéo xuống phải", lambda: s_arrow(-45)), ("arr_dl", "Chéo xuống trái", lambda: s_arrow(-135)), ("arr_ul", "Chéo lên trái", lambda: s_arrow(135)),
        ("arr_red", "Mũi tên đỏ", lambda: s_arrow(0, RED)), ("arr_red_d", "Mũi tên đỏ xuống", lambda: s_arrow(-90, RED)), ("arr_green", "Mũi tên xanh lá", lambda: s_arrow(0, GREEN)), ("arr_blue", "Mũi tên xanh", lambda: s_arrow(0, BLUE)),
        ("arr_double", "Hai chiều", a_double), ("arr_curve", "Mũi tên cong", s_arrow_curved), ("arr_curve_y", "Cong vàng", lambda: s_arrow_curved(YELLOW)),
        ("arr_curve_f", "Cong lật", lambda: a_curve_flip(RED, hflip=True)), ("arr_curve_d", "Cong xuống", lambda: a_curve_flip(RED, vflip=True)), ("arr_curve_df", "Cong xuống lật", lambda: a_curve_flip(RED, True, True)),
        ("arr_sketch", "Vẽ tay trắng", lambda: a_sketch("#ffffff")), ("arr_sketch_y", "Vẽ tay vàng", lambda: a_sketch("#ffe14d")), ("arr_sketch_r", "Vẽ tay đỏ", lambda: a_sketch("#ff4b4b")),
        ("chevrons", "Mũi tên kép", s_chevrons), ("chevrons_u", "Vuốt lên", lambda: a_chev(90)), ("chevrons_d", "Vuốt xuống", lambda: a_chev(-90)), ("chevrons_l", "Kép trái", lambda: a_chev(180)),
        ("circle_hl", "Khoanh tròn đỏ", s_circle_hl), ("frame_hl", "Khung vàng", s_frame_hl), ("frame_red", "Khung đỏ", lambda: hl_frame(RED)), ("frame_green", "Khung xanh lá", lambda: hl_frame(GREEN)),
        ("frame_white", "Khung trắng", lambda: hl_frame(("#ffffff", "#e3e8f2"), "#111111")), ("frame_cyan", "Khung xanh dương", lambda: hl_frame(SKY)),
        ("brackets", "Khung ngắm", lambda: hl_brackets("#ffffff")), ("brackets_y", "Khung ngắm vàng", lambda: hl_brackets("#ffe14d")), ("tap", "Chạm", hl_tap),
        ("mark_tick", "Dấu tích lớn", lambda: hl_mark("tick")), ("mark_x", "Dấu X lớn", lambda: hl_mark("x")),
        ("underline", "Gạch chân vàng", s_underline), ("underline_r", "Gạch chân đỏ", lambda: hl_underline(RED)), ("underline_z", "Gạch chân zigzag", lambda: hl_underline(YELLOW, "zigzag")),
        ("underline_d", "Gạch đôi", lambda: hl_underline(GREEN, "double")), ("underline_s", "Gạch thẳng", lambda: hl_underline(BLUE, "line")),
    ]
    frames = [
        ("bub_l", "Thoại trái", lambda: s_bubble(WHITE, "left")), ("bub_r", "Thoại phải", lambda: s_bubble(WHITE, "right")), ("bub_y", "Thoại vàng", lambda: s_bubble(("#fff2a8", "#ffd84a"), "left")),
        ("bub_b", "Thoại xanh", lambda: s_bubble(("#bfe0ff", "#6fb1ff"), "right")), ("bub_p", "Thoại hồng", lambda: s_bubble(("#ffd0e6", "#ff8fc0"), "left")), ("bub_g", "Thoại xanh lá", lambda: s_bubble(("#c9f7d9", "#6fe0a0"), "right")),
        ("bub_dark", "Thoại đen", lambda: s_bubble(("#4a4f5e", "#1b1e28"), "left")), ("bub_ex", "Thoại !", lambda: b_bubble_text("!", ("#fff2a8", "#ffd84a"), "#e0301e", "left")), ("bub_q", "Thoại ?", lambda: b_bubble_text("?", WHITE, "#2a62c8", "right")),
        ("bub_burst", "Thoại nổ", lambda: b_speech_burst(("#fff7a8", "#ffd21f"))), ("bub_burst_r", "Thoại nổ đỏ", lambda: b_speech_burst(("#ff8a8a", "#e0301e"))), ("thought", "Suy nghĩ", s_thought),
        ("plate_blue", "Thanh tên xanh", lambda: s_plate(BLUE, "#ffe566")), ("plate_red", "Thanh tên đỏ", lambda: s_plate(RED, "#ffffff")), ("plate_dark", "Thanh tên đen", lambda: s_plate(DARK, "#ff4b4b")),
        ("plate_gold", "Thanh tên vàng", lambda: s_plate(("#ffe566", "#f0a000"), "#1b1e28")), ("plate_green", "Thanh tên lá", lambda: s_plate(GREEN, "#ffffff")), ("plate_purple", "Thanh tên tím", lambda: s_plate(PURPLE, "#ffe566")),
        ("plate_pink", "Thanh tên hồng", lambda: s_plate(PINK, "#ffffff")), ("plate_white", "Thanh tên trắng", lambda: s_plate(("#ffffff", "#dfe5f0"), "#4d94ff")),
        ("box_blue", "Khung chữ xanh", lambda: b_plate(BLUE)), ("box_red", "Khung chữ đỏ", lambda: b_plate(RED)), ("box_dark", "Khung chữ đen", lambda: b_plate(DARK, accent="#ffe566")),
        ("box_gold", "Khung chữ vàng", lambda: b_plate(("#ffe566", "#f0a000"))), ("box_white", "Khung chữ trắng", lambda: b_plate(("#ffffff", "#dfe5f0"))), ("box_pill", "Khung viên thuốc", lambda: b_plate(PURPLE, "pill")),
        ("box_pill_g", "Viên thuốc lá", lambda: b_plate(GREEN, "pill")), ("box_pill_o", "Viên thuốc cam", lambda: b_plate(ORANGE, "pill")),
        ("stripe_red", "Dải chéo đỏ", lambda: b_stripe(RED)), ("stripe_blue", "Dải chéo xanh", lambda: b_stripe(BLUE)), ("stripe_dark", "Dải chéo đen", lambda: b_stripe(DARK)), ("stripe_gold", "Dải chéo vàng", lambda: b_stripe(("#ffe566", "#f0a000"))),
        ("quote_o", "Dấu trích “", lambda: s_quote("“", YELLOW)), ("quote_c", "Dấu trích ”", lambda: s_quote("”", YELLOW)),
    ]
    decor = [
        ("confetti", "Hoa giấy", s_confetti), ("confetti2", "Hoa giấy 2", d_confetti2), ("bubbles", "Bong bóng xà phòng", d_bubbles), ("filmstrip", "Dải phim", d_filmstrip),
        ("ring_y", "Vòng sáng vàng", lambda: d_ring("#ffe566")), ("ring_w", "Vòng sáng trắng", lambda: d_ring("#ffffff")), ("ring_r", "Vòng sáng đỏ", lambda: d_ring("#ff4b4b")),
        ("glow_w", "Quầng sáng trắng", lambda: d_glow("#ffffff")), ("glow_y", "Quầng sáng vàng", lambda: d_glow("#ffd21f")), ("glow_o", "Quầng sáng cam", lambda: d_glow("#ff7a1a")),
        ("glow_p", "Quầng sáng hồng", lambda: d_glow("#ff4fa3")), ("glow_b", "Quầng sáng xanh", lambda: d_glow("#3d8bff")), ("glow_g", "Quầng sáng lá", lambda: d_glow("#3de07f")),
        ("rays_y", "Tia nắng vàng", lambda: d_sunburst("#ffe566")), ("rays_w", "Tia nắng trắng", lambda: d_sunburst("#ffffff")), ("rays_r", "Tia đỏ", lambda: d_sunburst("#ff4b4b", rays=18)),
    ]
    TEAL = ("#4fe3d0", "#0c9e8f"); GOLD = ("#ffe566", "#f0a000"); SKYB = ("#7cc8ff", "#2a7de0")
    greet = [
        _pl("g_tet", "Chúc mừng năm mới", "CHÚC MỪNG NĂM MỚI", RED), _pl("g_hny", "Happy New Year", "HAPPY NEW YEAR", GOLD, tcolor="#7a1010"),
        _pl("g_xmas", "Giáng sinh vui vẻ", "GIÁNG SINH VUI VẺ", GREEN), _pl("g_merry", "Merry Christmas", "MERRY CHRISTMAS", RED),
        _pl("g_sn", "Sinh nhật vui vẻ", "SINH NHẬT VUI VẺ", PINK), _pl("g_hbd", "Happy Birthday", "HAPPY BIRTHDAY", PURPLE),
        _pl("g_cm", "Chúc mừng", "CHÚC MỪNG", ORANGE), _pl("g_camon", "Cảm ơn", "CẢM ƠN", BLUE), _pl("g_thanks", "Thank you", "THANK YOU", TEAL),
        _pl("g_xinchao", "Xin chào", "XIN CHÀO", GREEN), _pl("g_hello", "Hello", "HELLO", SKYB), _pl("g_tambiet", "Tạm biệt", "TẠM BIỆT", DARK),
        _pl("g_bye", "Bye bye", "BYE BYE", PURPLE), _pl("g_yeu", "Yêu thương", "YÊU THƯƠNG", PINK), _pl("g_ily", "I love you", "I LOVE YOU", RED),
        _pl("g_hp", "Hạnh phúc", "HẠNH PHÚC", GOLD, tcolor="#5a2a00"), _pl("g_kt", "Mừng khai trương", "MỪNG KHAI TRƯƠNG", RED), _pl("g_val", "Valentine", "VALENTINE", PINK),
        _pl("g_83", "Mừng 8/3", "MỪNG 8/3", PINK), _pl("g_2010", "Mừng 20/10", "MỪNG 20/10", PURPLE), _pl("g_2011", "Mừng 20/11", "MỪNG 20/11", BLUE),
        _pl("g_trungthu", "Trung thu", "TRUNG THU", ORANGE), _pl("g_anlanh", "An khang thịnh vượng", "AN KHANG THỊNH VƯỢNG", RED), _pl("g_vanyy", "Vạn sự như ý", "VẠN SỰ NHƯ Ý", GOLD, tcolor="#7a1010"),
    ]
    shop = [
        _pl("b_xemngay", "Xem ngay", "XEM NGAY", RED), _pl("b_muangay", "Mua ngay", "MUA NGAY", ORANGE), _pl("b_dathang", "Đặt hàng", "ĐẶT HÀNG", GREEN),
        _pl("b_inbox", "Inbox", "INBOX", BLUE), _pl("b_nhantin", "Nhắn tin", "NHẮN TIN", SKYB), _pl("b_goingay", "Gọi ngay", "GỌI NGAY", GREEN),
        _pl("b_conhang", "Còn hàng", "CÒN HÀNG", TEAL), _pl("b_hethang", "Hết hàng", "HẾT HÀNG", DARK), _pl("b_giamgia", "Giảm giá", "GIẢM GIÁ", RED),
        _pl("b_km", "Khuyến mãi", "KHUYẾN MÃI", PINK), _pl("b_qua", "Quà tặng", "QUÀ TẶNG", PURPLE), _pl("b_bh", "Bảo hành", "BẢO HÀNH", BLUE),
        _pl("b_doitra", "Đổi trả", "ĐỔI TRẢ", GREEN), _pl("b_order", "Order", "ORDER", ORANGE), _pl("b_m1t1", "Mua 1 tặng 1", "MUA 1 TẶNG 1", RED),
        _pl("b_homnay", "Chỉ hôm nay", "CHỈ HÔM NAY", PURPLE), _pl("b_docquyen", "Độc quyền", "ĐỘC QUYỀN", GOLD, tcolor="#5a2a00"),
        _bu("b_flash", "Flash sale", "FLASH", RED, spikes=18, inner=.78), _bu("b_deal", "Hot deal", "DEAL", ORANGE, spikes=14), _bu("b_g10", "-10%", "-10%", GREEN, spikes=16),
        _bu("b_g20", "-20%", "-20%", BLUE, spikes=16), _bu("b_g40", "-40%", "-40%", PINK, spikes=16), _bu("b_g60", "-60%", "-60%", PURPLE, spikes=16),
        _bu("b_g80", "-80%", "-80%", RED, spikes=16), _bu("b_g90", "-90%", "-90%", DARK, spikes=16),
    ]
    react = [
        _bu("r_haha", "HAHA", "HAHA", YELLOW, spikes=14, rot=5), _bu("r_lol", "LOL", "LOL", PINK, spikes=12), _bu("r_dinh", "ĐỈNH", "ĐỈNH", RED, spikes=18),
        _bu("r_xin", "XỊN", "XỊN", PURPLE, spikes=16), _bu("r_yeah", "YEAH", "YEAH!", GREEN, spikes=14), _bu("r_nooo", "NOOO", "NOOO!", DARK, spikes=20, inner=.7),
        _bu("r_aww", "AWW", "AWW", PINK, spikes=12), _bu("r_toang", "TOANG", "TOANG!", ORANGE, spikes=22, inner=.7), _bu("r_chill", "CHILL", "CHILL", TEAL, spikes=12),
        _lb("r_quada", "Quá đã", "QUÁ ĐÃ", ORANGE), _lb("r_cuoixiu", "Cười xỉu", "CƯỜI XỈU", YELLOW, tcolor="#5a2a00"), _lb("r_hetnuoc", "Hết nước chấm", "HẾT NƯỚC CHẤM", PURPLE),
        _lb("r_ulatroi", "U là trời", "U LÀ TRỜI", PINK), _lb("r_chandong", "Chấn động", "CHẤN ĐỘNG", RED), _lb("r_khotin", "Khó tin", "KHÓ TIN", BLUE),
        _lb("r_thatluon", "Thật luôn?", "THẬT LUÔN?", DARK), _lb("r_oidoioi", "Ối dồi ôi", "ỐI DỒI ÔI", GREEN), _lb("r_buon", "Buồn ghê", "BUỒN GHÊ", SKYB),
        _lb("r_dinhcao", "Đỉnh cao", "ĐỈNH CAO", GOLD, tcolor="#5a2a00"), _lb("r_tuyetvoi", "Tuyệt vời", "TUYỆT VỜI", GREEN),
    ]
    COLS = (("do", "đỏ", RED), ("cam", "cam", ORANGE), ("vang", "vàng", YELLOW), ("la", "lá", GREEN), ("xanh", "xanh", BLUE), ("tim", "tím", PURPLE), ("hong", "hồng", PINK), ("ngoc", "ngọc", TEAL))
    shapes = [("sh_star_" + k, "Sao " + n, (lambda c=c: _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_star(x + 50 * k, y + 54 * k, 54 * k, 5, .46), fill=255), c), 6, 7, 120))))
              for k, n, c in COLS] + [
              ("sh_heart_" + k, "Tim " + n, (lambda c=c: _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_heart(x + 50 * k, y + 52 * k, 50 * k), fill=255), c), 6, 7, 120))))
              for k, n, c in COLS] + [
              ("sh_spark_" + k, "Lấp lánh " + n, (lambda c=c: _finish(_shadow(_icon_shape(lambda d, x, y, k: d.polygon(poly_star(x + 50 * k, y + 50 * k, 54 * k, 4, .2), fill=255), c, rw=10), 5, 6, 90))))
              for k, n, c in COLS] + [
              ("sh_dot_" + k, "Chấm tròn " + n, (lambda c=c: _finish(_shadow(_icon_shape(lambda d, x, y, k: d.ellipse([x + 6 * k, y + 6 * k, x + 94 * k, y + 94 * k], fill=255), c), 5, 6, 100))))
              for k, n, c in COLS]
    numbers = [("num%d" % i, "Số %d" % i, (lambda i=i: _num_badge(str(i), [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE, PINK, DARK, RED, BLUE][i - 1]))) for i in range(1, 11)]
    return [("Mạng xã hội", social), ("Nhấn mạnh", emph), ("Cảm xúc", emo), ("Đồ vật", things), ("Phim & review", movie), ("Chỉ trỏ", arrows), ("Khung chữ", frames), ("Trang trí", decor), ("Số đếm", numbers), ("Lời chúc & lễ", greet), ("Bán hàng", shop), ("Bình luận vui", react), ("Hình màu", shapes), ("Nhãn động", [(sid, name, lambda sid=sid: M.poster(sid)) for sid, name in M.ITEMS])]


CATALOG = _cat()
MOTION_IDS = frozenset(sid for sid, _ in M.ITEMS)
_BY_ID = {sid: (cat, name, fn) for cat, rows in CATALOG for sid, name, fn in rows}


def catalog():
    return [(cat, [(sid, name) for sid, name, _ in rows]) for cat, rows in CATALOG]


def ids():
    return list(_BY_ID)


def built_folder():
    d = user_folder() / "_built" / VERSION
    d.mkdir(parents=True, exist_ok=True)
    return d


def render(sid):
    return _BY_ID[sid][2]()


def bundled_folder():
    return Path(__file__).resolve().parent / "edit_assets" / "stickers"


def build(dest=None, only=None, log=print):
    """Ve san toan bo nhan dan ra thu muc (dung khi phat hanh: python edit_stickers.py build)."""
    dest = Path(dest) if dest else bundled_folder()
    dest.mkdir(parents=True, exist_ok=True)
    for sid in only or ids():
        _write(sid, dest / asset_name(sid), optimize=True)
    log("Da ve %d nhan dan vao %s" % (len(only or ids()), dest))


def asset_name(sid):
    return sid + (".apng" if sid in MOTION_IDS else ".png")


def _write(sid, out, optimize=False):
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=out.parent, suffix=".tmp", delete=False) as f:
        tmp = Path(f.name)
    try:
        if sid in MOTION_IDS:
            M.save(sid,tmp)
        else:
            render(sid).save(tmp, "PNG", optimize=optimize)
        os.replace(tmp,out)
    finally:
        tmp.unlink(missing_ok=True)


def path(sid):
    if sid not in _BY_ID:
        raise KeyError(sid)
    pre = bundled_folder() / asset_name(sid)
    if pre.is_file() and pre.stat().st_size > 200:
        return pre
    p = built_folder() / asset_name(sid)
    if not p.is_file() or p.stat().st_size < 200:
        _write(sid,p)
    return p


def aspect(sid_or_path):
    p = path(sid_or_path) if sid_or_path in _BY_ID else Path(sid_or_path)
    with Image.open(p) as im:
        return im.width / max(1, im.height)


IMG_EXT = (".png", ".apng", ".webp", ".gif", ".jpg", ".jpeg", ".bmp")
MAX_USER = 4000                                          # tran so anh doc tu cac thu muc lien ket (de bang chon khong dung may)


def _roots_file():
    return user_folder() / "_folders.json"


def user_roots():
    """Cac thu muc nguoi dung da lien ket (khong chep file, doc truc tiep tu o dia)."""
    import json
    try:
        d = json.loads(_roots_file().read_text(encoding="utf8"))
    except Exception:
        return []
    return [x for x in d if isinstance(x, str) and os.path.isdir(x)] if isinstance(d, list) else []


def _save_roots(rows):
    import json
    f = _roots_file()
    tmp = f.with_suffix(".part")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")
    os.replace(tmp, f)


def add_user_root(folder):
    """Lien ket 1 thu muc (gom thu muc con). Tra ve so anh doc duoc trong do."""
    d = os.path.abspath(folder)
    if not os.path.isdir(d):
        raise ValueError("Không phải thư mục: %s" % folder)
    rows = user_roots()
    if d not in rows:
        _save_roots(rows + [d])
    return len(_scan(d))


def remove_user_root(folder):
    _save_roots([x for x in user_roots() if x != folder])


def _scan(root):
    out = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if not x.startswith((".", "_")))
        for n in sorted(files, key=str.lower):
            if n.lower().endswith(IMG_EXT) and not n.startswith((".", "_")):
                out.append(Path(cur) / n)
                if len(out) >= MAX_USER:
                    return out
    return out


def video_folder():
    """Noi luu nhan dan dong tach tu video (video_stickers.py): moi video 1 thu muc con."""
    d = user_folder() / "tach-tu-video"
    d.mkdir(parents=True, exist_ok=True)
    return d


def user_entries():
    """[(duong dan, nhom)] — nhom la ten thu muc con (hoac thu muc lien ket) de loc."""
    rows = []
    base = user_folder()
    for p in sorted(base.iterdir(), key=lambda x: x.name.lower()):
        if p.is_file() and p.suffix.lower() in IMG_EXT and not p.name.startswith((".", "_")):
            rows.append((p, "Đã chép"))
    vf = video_folder()
    for p in _scan(str(vf)):
        rel = p.parent.relative_to(vf)
        rows.append((p, "Từ video / " + " / ".join(rel.parts) if rel.parts else "Từ video"))
    for root in user_roots():
        for p in _scan(root):
            rel = p.parent.relative_to(root)
            rows.append((p, " / ".join(rel.parts) if rel.parts else (os.path.basename(root.rstrip("\\/")) or root)))
        if len(rows) >= MAX_USER:
            break
    return rows[:MAX_USER]


def user_stickers():
    return [p for p, _ in user_entries()]


def import_user(src):
    """Chep 1 anh vao thu muc nhan dan cua toi (khong ghi de)."""
    src = Path(src)
    dst = user_folder() / src.name
    k = 2
    while dst.exists():
        dst = user_folder() / ("%s (%d)%s" % (src.stem, k, src.suffix))
        k += 1
    shutil.copyfile(src, dst)
    return dst


def ready(src):
    """Duong dan dung duoc cho ffmpeg.
    - WebP dong / PNG dong (APNG luu duoi .png) -> APNG (ffmpeg khong doc WebP dong; Edit chi coi .gif/.apng la hinh dong)
    - vong qua ngan (1-2 khung) -> lap lai cho du >= 6 khung: ffmpeg <= 6.1 dung hinh o APNG 2 khung, mot so ban ffmpeg moi con treo
    Con lai giu nguyen."""
    p = Path(src)
    ext = p.suffix.lower()
    if ext not in (".webp", ".png", ".apng"):
        return str(p)
    try:
        with Image.open(p) as im:
            n = getattr(im, "n_frames", 1)
            if n <= 1 or (ext == ".apng" and n >= 3):
                return str(p)
            if n * im.width * im.height * 4 > (600 << 20):         # qua nang de doi trong bo nho: de nguyen
                return str(p)
            import hashlib
            st = p.stat()
            key = hashlib.sha1(("%s|%s|%s|v2" % (p.resolve(), st.st_size, st.st_mtime_ns)).encode("utf8", "replace")).hexdigest()[:16]
            out = user_folder() / "_conv" / (key + ".apng")
            if out.exists():
                return str(out)
            out.parent.mkdir(parents=True, exist_ok=True)
            reps = 1 if n >= 3 else (6 + n - 1) // n
            frames, durs = [], []
            for i in range(n):
                im.seek(i)
                frames.append(im.convert("RGBA").copy())
                durs.append(max(20, int(im.info.get("duration", 40) or 40)))
            frames, durs = frames * reps, durs * reps
            tmp = out.with_suffix(".part")
            frames[0].save(tmp, format="PNG", save_all=True, append_images=frames[1:], duration=durs, loop=0, disposal=0, blend=0)
            os.replace(tmp, out)
            return str(out)
    except Exception:
        return str(p)


def thumb(sid_or_path, box=(88, 64)):
    if sid_or_path in MOTION_IDS:
        im = render(sid_or_path)
        im.thumbnail(box, Image.LANCZOS)
        return im
    p = path(sid_or_path) if sid_or_path in _BY_ID else Path(sid_or_path)
    with Image.open(p) as im:
        im = im.convert("RGBA")
        im.thumbnail(box, Image.LANCZOS)
        return im.copy()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build(sys.argv[2] if len(sys.argv) > 2 else None)

