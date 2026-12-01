# -*- coding: utf-8 -*-
"""Kieu chu phu de (mau chu, vien, nen bo goc, bong) + vi tri + vung che sub cu: DU LIEU THUAN (khong tkinter, khong pycapcut) de giao dien, ban ghi project va kiem thu dung chung.
Moi kieu la dict don gian, luu thang trong settings.json."""
import copy, re, uuid

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

LOOK_DEFAULT = dict(
    id="", name="Kiểu mới", color="#FFFFFF", alpha=100, bold=False, italic=False, underline=False,
    border=dict(on=True, color="#000000", width=40, alpha=100),
    bg=dict(on=False, color="#000000", alpha=60, radius=30, padx=14, pady=14),
    shadow=dict(on=False, color="#000000", alpha=60, distance=5, angle=-45, blur=15),
)

# Cac kieu co san (nguoi dung sua / them / xoa thoai mai; bam "Mac dinh" de lay lai)
PRESETS = [
    dict(name="Trắng viền đen", color="#FFFFFF", border=dict(on=True, color="#000000", width=40)),
    dict(name="Vàng viền đen", color="#FFD400", border=dict(on=True, color="#000000", width=40)),
    dict(name="Trắng nền đen mờ", color="#FFFFFF", border=dict(on=False), bg=dict(on=True, color="#000000", alpha=65, radius=30, padx=14, pady=10)),
    dict(name="Đen nền trắng bo tròn", color="#111111", border=dict(on=False), bg=dict(on=True, color="#FFFFFF", alpha=100, radius=100, padx=18, pady=10)),
    dict(name="Chữ vàng nền đỏ bo", color="#FFE14D", bold=True, border=dict(on=False), bg=dict(on=True, color="#D7263D", alpha=100, radius=45, padx=16, pady=10)),
    dict(name="Trắng + bóng đổ", color="#FFFFFF", border=dict(on=False), shadow=dict(on=True, color="#000000", alpha=70, distance=6, angle=-45, blur=20)),
    dict(name="Neon xanh", color="#7CF6FF", border=dict(on=True, color="#0077FF", width=55), shadow=dict(on=True, color="#00A2FF", alpha=80, distance=0, angle=-45, blur=60)),
    dict(name="Đỏ viền trắng", color="#FF3B3B", bold=True, border=dict(on=True, color="#FFFFFF", width=55)),
]

COVER_DEFAULT = dict(mode="off", x=0.0, y=-0.8, w=1.0, h=0.16, color="#000000", alpha=100, fx="模糊", level=80, learned=None, place="fx")      # mode: off | blur   (bo thanh nen den: chi con Blur; cai dat cu "bar" tu chuyen sang blur)
POS_DEFAULT = dict(x=0.0, y=-0.8)


def _hex(v, default):
    return v.upper() if isinstance(v, str) and HEX.match(v) else default


def _num(v, default, lo, hi):
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = default
    return max(lo, min(hi, v))


def new_id():
    return "k" + uuid.uuid4().hex[:6]


def norm_look(d=None):
    """Dict bat ky -> kieu day du, da kep vao khoang hop le."""
    base = copy.deepcopy(LOOK_DEFAULT)
    d = d if isinstance(d, dict) else {}
    out = dict(id=str(d.get("id") or ""), name=str(d.get("name") or base["name"])[:40],
               color=_hex(d.get("color"), base["color"]), alpha=int(_num(d.get("alpha"), 100, 0, 100)),
               bold=bool(d.get("bold", False)), italic=bool(d.get("italic", False)), underline=bool(d.get("underline", False)))
    b = d.get("border") if isinstance(d.get("border"), dict) else {}
    out["border"] = dict(on=bool(b.get("on", base["border"]["on"])), color=_hex(b.get("color"), base["border"]["color"]),
                         width=_num(b.get("width"), base["border"]["width"], 0, 100), alpha=int(_num(b.get("alpha"), 100, 0, 100)))
    g = d.get("bg") if isinstance(d.get("bg"), dict) else {}
    out["bg"] = dict(on=bool(g.get("on", base["bg"]["on"])), color=_hex(g.get("color"), base["bg"]["color"]), alpha=int(_num(g.get("alpha"), base["bg"]["alpha"], 0, 100)),
                     radius=_num(g.get("radius"), base["bg"]["radius"], 0, 100), padx=_num(g.get("padx"), base["bg"]["padx"], 0, 100), pady=_num(g.get("pady"), base["bg"]["pady"], 0, 100))
    s = d.get("shadow") if isinstance(d.get("shadow"), dict) else {}
    out["shadow"] = dict(on=bool(s.get("on", base["shadow"]["on"])), color=_hex(s.get("color"), base["shadow"]["color"]), alpha=int(_num(s.get("alpha"), base["shadow"]["alpha"], 0, 100)),
                         distance=_num(s.get("distance"), base["shadow"]["distance"], 0, 100), angle=_num(s.get("angle"), base["shadow"]["angle"], -180, 180),
                         blur=_num(s.get("blur"), base["shadow"]["blur"], 0, 100))
    return out


def default_looks():
    out = []
    for p in PRESETS:
        d = copy.deepcopy(LOOK_DEFAULT)
        for k, v in p.items():
            if isinstance(v, dict):
                d[k].update(v)
            else:
                d[k] = v
        d["id"] = "d%d" % len(out)                  # id co dinh cho kieu co san -> chon lai dung sau khi mo lai chuong trinh
        out.append(norm_look(d))
    return out


def norm_looks(lst):
    """Danh sach kieu tu settings.json -> danh sach hop le (rong / hong thi lay kieu co san); id khong trung."""
    out, seen = [], set()
    for d in lst if isinstance(lst, list) else []:
        if not isinstance(d, dict):
            continue
        k = norm_look(d)
        if not k["id"] or k["id"] in seen:
            k["id"] = new_id()
        seen.add(k["id"])
        out.append(k)
    return out or default_looks()


def norm_pos(d=None):
    d = d if isinstance(d, dict) else {}
    return dict(x=_num(d.get("x"), 0.0, -1.0, 1.0), y=_num(d.get("y"), -0.8, -1.0, 1.0))


def norm_cover(d=None):
    """Vung che sub cu: vi tri + kich thuoc (-1..1) + hieu ung lam mo: fx = ten hieu ung trong pycapcut, level = do mo 0..100,
    learned = hieu ung «Mo» HOC tu project that cua nguoi dung (dict {name, entry}) hoac None (dung fx).
    place = fx (clip hieu ung tren TRACK HIEU UNG, mac dinh) | clip (ban sao video + mat na tren track video)."""
    d = d if isinstance(d, dict) else {}
    mode = "blur" if d.get("mode") in ("bar", "blur") else "off"
    lv = d.get("learned")
    learned = dict(name=str(lv.get("name") or ""), entry=lv["entry"]) if isinstance(lv, dict) and isinstance(lv.get("entry"), dict) and lv["entry"].get("effect_id") else None
    return dict(mode=mode, x=_num(d.get("x"), 0.0, -1.0, 1.0), y=_num(d.get("y"), -0.8, -1.0, 1.0), w=_num(d.get("w"), 1.0, 0.05, 1.0), h=_num(d.get("h"), 0.16, 0.02, 1.0),
                color=_hex(d.get("color"), "#000000"), alpha=int(_num(d.get("alpha"), 100, 5, 100)),
                fx=str(d.get("fx") or "模糊"), level=int(_num(d.get("level"), 80, 0, 100)), learned=learned,
                place="clip" if d.get("place") == "clip" else "fx")


def rgb01(h):
    h = _hex(h, "#000000")
    return tuple(round(int(h[i:i + 2], 16) / 255.0, 4) for i in (1, 3, 5))


def look_text(k):
    """Mo ta ngan cac phan dang bat cua 1 kieu (de hien o chu thich)."""
    k = norm_look(k)
    parts = ["chữ %s" % k["color"]]
    if k["bold"]:
        parts.append("đậm")
    if k["italic"]:
        parts.append("nghiêng")
    if k["underline"]:
        parts.append("gạch chân")
    if k["border"]["on"]:
        parts.append("viền %s" % k["border"]["color"])
    if k["bg"]["on"]:
        parts.append("nền %s%s" % (k["bg"]["color"], " bo %d%%" % k["bg"]["radius"] if k["bg"]["radius"] > 0 else ""))
    if k["shadow"]["on"]:
        parts.append("bóng")
    return ", ".join(parts)
