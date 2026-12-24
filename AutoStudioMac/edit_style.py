"""Kieu phu de chon o tab Long tieng (phong CapCut, kieu chu, co chu, vi tri) -> lop chu cua Edit.

Edit chi dung cac phong di kem (edit_render.BUNDLED_FONTS) va 12 kieu chu co san (LOOKS), nen:
  * phong: khop theo ten (khong phan biet hoa thuong / dau cach / gach duoi); khong co thi dung phong mac dinh va noi ro;
  * kieu chu: chon kieu GAN NHAT (mau chu, vien, nen, bong);
  * co chu / vi tri: doi sang ti le theo chieu cao khung va toa do 0..1 cua Edit.
Khong import tkinter -> kiem duoc o moi noi.
"""
import re

import edit_render

DEFAULT_FONT = "Be Vietnam Pro"
DEFAULT_SIZE = .048          # co 5 cua CapCut ~ .048 chieu cao khung (uoc luong tuyen tinh)
DEFAULT_X, DEFAULT_Y = .5, .86
_REF_SIZE = 5.0


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def pick_font(*names):
    """Ten phong CapCut (hien thi hoac ten thanh vien) -> (ten phong Edit, co_khop).
    co_khop False = khong co phong tuong ung trong Edit nen dung phong mac dinh."""
    bundled = list(edit_render.BUNDLED_FONTS)
    keyed = {_norm(b): b for b in bundled}
    wanted = [_norm(n) for n in names if _norm(n)]
    for w in wanted:
        if w in keyed:
            return keyed[w], True
    for w in wanted:                                         # "Oswald Light" -> "Oswald"; "Montserrat Black" -> "Montserrat"
        best = max((k for k in keyed if w.startswith(k)), key=len, default=None)
        if best:
            return keyed[best], True
    return DEFAULT_FONT, not wanted                         # khong chon gi (mac dinh CapCut) = khong co gi de khop


def _rgb(h):
    h = str(h or "").lstrip("#")
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def _dist(a, b):
    a, b = _rgb(a), _rgb(b)
    if a is None or b is None:
        return 441.
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** .5


def nearest_look(look):
    """Kieu chu CapCut (dict color / border / bg / shadow) -> ten kieu gan nhat trong edit_render.LOOKS."""
    look = look if isinstance(look, dict) else {}
    border, bg, shadow = (look.get(k) if isinstance(look.get(k), dict) else {} for k in ("border", "bg", "shadow"))
    colour = look.get("color") or "#FFFFFF"
    has_border, has_bg, has_shadow = bool(border.get("on")), bool(bg.get("on")), bool(shadow.get("on"))
    best, score = edit_render.LOOKS[0], None
    basic = getattr(edit_render, "BASIC_LOOKS", edit_render.LOOKS)                 # chi so voi 13 kieu goc (kieu them 2.6.35 de nguoi dung tu chon)
    for name, (fg, stroke, back, shade) in zip(basic, edit_render.PALETTES[:len(basic)]):
        s = _dist(colour, fg)
        if has_border:
            s += _dist(border.get("color"), stroke) if stroke else 300.
        elif stroke:
            s += 250.
        if has_bg:
            s += _dist(bg.get("color"), back) if back else 300.
        elif back:
            s += 300.
        s += 0. if has_shadow == bool(shade) else 60.
        if score is None or s < score:
            best, score = name, s
    return best


def from_sub_style(style, font_display=""):
    """style = dict(font, size, look, pos) cua tab Long tieng (hoac None) -> (dict cho lop chu Edit, [dong ghi chu cho log])."""
    style = style if isinstance(style, dict) else {}
    notes = []
    shown = str(font_display or "").strip()
    if not shown or shown.lower().startswith("mặc định") or shown.lower().startswith("mac dinh"):
        shown = ""
    name, ok = pick_font(shown, style.get("font") or "")
    if shown and not ok:
        notes.append("Phông «%s» của CapCut chưa có trong Edit nên dùng «%s» (thêm file phông vào Edit nếu cần đúng phông)." % (shown, name))
    look = nearest_look(style["look"]) if isinstance(style.get("look"), dict) else edit_render.LOOKS[0]
    src = (style.get("look") or {}).get("name") if isinstance(style.get("look"), dict) else ""
    size = style.get("size")
    try:
        size = edit_render.clamp(float(size) / _REF_SIZE * DEFAULT_SIZE, .02, .2)
    except (TypeError, ValueError):
        size = DEFAULT_SIZE
    pos = style.get("pos") if isinstance(style.get("pos"), dict) else {}
    try:
        x = edit_render.clamp(.5 + float(pos["x"]) / 2, .02, .98)
        y = edit_render.clamp(.5 - float(pos["y"]) / 2, .02, .98)
    except (KeyError, TypeError, ValueError):
        x, y = DEFAULT_X, DEFAULT_Y
    notes.append("Chữ trong Edit: phông «%s», kiểu «%s»%s, cỡ %.1f%%." % (name, look, (" (gần nhất với «%s»)" % src) if src else "", size * 100))
    return dict(font=name, font_file="@" + name, look=look, size=round(size, 4), x=round(x, 4), y=round(y, 4)), notes
