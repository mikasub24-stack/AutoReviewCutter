# -*- coding: utf-8 -*-
"""Chinh mau, bo loc, mo dan vao / ra va xoay cho clip hang Video (tab Edit). DU LIEU THUAN (khong tkinter) de khung xem va xuat ffmpeg dung CHUNG mot cong thuc.

Khoa luu thang trong clip (bo han khoa khi ve mac dinh, project cu khong doi):
  flt  ten bo loc (FILTERS)           br  do sang   -100..100     ct  tuong phan -100..100
  sa   bao hoa  -100..100             wm  do am (lanh <-> am) -100..100
  fi   mo dan vao (giay)              fo  mo dan ra (giay)        turn  xoay 0 / 90 / 180 / 270 do (thuan chieu kim dong ho)

Mau: anh RGB 0..1 -> (1) ma tran 3x3, cat 0..1 -> (2) moi kenh  v*C + K, cat 0..1.  Xuat ffmpeg = colorchannelmixer (1) + lutrgb (2); khung xem = numpy cung hai buoc.
Mo dan: nhan sang / mau / tieng voi he so F(t) = min(1, (t+lo)/fi, (tong-lo-t)/fo) (t = giay tren timeline ke tu dau clip; lo = phan clip da bi cat ra o doan xuat song song)."""
import math

BR_RANGE = 0.30            # do sang +-100 = cong them +-0,30 (thang 0..1)
CT_SPAN = 0.50             # tuong phan +-100 = he so 1 +- 0,5 (quanh xam trung binh)
WARM = 0.08                # do am +-100 = +-0,08 cho kenh do (+) va xanh duong (-)
LUMA = (0.2126, 0.7152, 0.0722)
TURNS = (0, 90, 180, 270)
FADE_MAX = 30.0


def _eye():
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _diag(r, g, b):
    return [[r, 0.0, 0.0], [0.0, g, 0.0], [0.0, 0.0, b]]


def sat_matrix(s):
    """Bao hoa s (1 = giu nguyen, 0 = den trang): tron mau voi do sang theo trong so Rec.709."""
    return [[(s if i == j else 0.0) + (1.0 - s) * LUMA[j] for j in range(3)] for i in range(3)]


def _contrast_k(c, bright=0.0):
    return 0.5 * (1.0 - c) + bright


# name -> (ma tran, tuong phan, do sang them (0..1)). Ten hien tren o chon bo loc; «Không» = khong dung bo loc.
FILTERS = {
    "Không": (_eye(), 1.0, 0.0),
    "Đen trắng": ([list(LUMA)] * 3, 1.05, 0.0),
    "Cổ điển": ([[0.393, 0.769, 0.189], [0.349, 0.686, 0.168], [0.272, 0.534, 0.131]], 0.95, 0.02),
    "Ấm": (_diag(1.07, 1.0, 0.90), 1.0, 0.0),
    "Lạnh": (_diag(0.92, 1.0, 1.08), 1.0, 0.0),
    "Điện ảnh": (_mul(sat_matrix(0.88), _diag(1.05, 1.0, 0.95)), 1.12, 0.0),
    "Tươi": (sat_matrix(1.35), 1.06, 0.0),
}
FILTER_NAMES = tuple(FILTERS)


def _num(c, key, lo, hi, default=0.0):
    try:
        v = float(c.get(key, default))
    except (TypeError, ValueError):
        return default
    if v != v:
        return default
    return max(lo, min(hi, v))


def filter_name(c):
    n = c.get("flt")
    return n if n in FILTERS and n != "Không" else ""


def turn_of(c):
    try:
        v = int(round(float(c.get("turn", 0)))) % 360
    except (TypeError, ValueError):
        return 0
    return v if v in TURNS else 0


def fade_in(c):
    return _num(c, "fi", 0.0, FADE_MAX)


def fade_out(c):
    return _num(c, "fo", 0.0, FADE_MAX)


def has_color(c):
    if c.get("gap"):
        return False
    return bool(filter_name(c)) or any(abs(_num(c, k, -100, 100)) >= 0.5 for k in ("br", "ct", "sa", "wm"))


def has_fade(c):
    return not c.get("gap") and (fade_in(c) >= 0.05 or fade_out(c) >= 0.05)


def has_turn(c):
    return not c.get("gap") and turn_of(c) != 0


def is_default(c):
    return not (has_color(c) or has_fade(c) or has_turn(c))


def color_params(c):
    """(M, C, K): ma tran 3x3, he so tuong phan C, do lech moi kenh K=(kr,kg,kb) o thang 0..1 - dung cho CA khung xem lan xuat."""
    m0, c0, b0 = FILTERS.get(filter_name(c) or "Không")
    sa = _num(c, "sa", -100, 100) / 100.0
    s = 1.0 + sa                                              # -100 -> 0 (den trang), +100 -> 2
    m = _mul(sat_matrix(s), m0)
    m = [[max(-2.0, min(2.0, v)) for v in row] for row in m]  # colorchannelmixer chi nhan -2..2
    ct = 1.0 + _num(c, "ct", -100, 100) / 100.0 * CT_SPAN
    br = _num(c, "br", -100, 100) / 100.0 * BR_RANGE
    wm = _num(c, "wm", -100, 100) / 100.0 * WARM
    k0 = _contrast_k(c0, b0)                                  # loc truoc, chinh tay sau: x2 = x1*c0 + k0 ; x3 = x2*ct + ku  ->  x3 = x1*(c0*ct) + (k0*ct + ku)
    ku = _contrast_k(ct, br)
    k = (k0 * ct + ku + wm, k0 * ct + ku, k0 * ct + ku - wm)
    return m, c0 * ct, k


def ffmpeg_color(c):
    """Chuoi loc ffmpeg (dau «,» o cuoi) - '' neu clip khong chinh mau. Dat TRUOC buoc dat hinh vao khung (thanh den hai ben khong bi doi mau)."""
    if not has_color(c):
        return ""
    m, ct, k = color_params(c)
    names = ("rr", "rg", "rb", "gr", "gg", "gb", "br", "bg", "bb")
    mix = ":".join("%s=%.5f" % (n, m[i // 3][i % 3]) for i, n in enumerate(names))
    lut = ":".join("%s='clip(val*%.5f%+.4f,minval,maxval)'" % (ch, ct, kk * 255.0) for ch, kk in zip("rgb", k))
    return "format=rgb24,colorchannelmixer=%s,lutrgb=%s," % (mix, lut)


def ffmpeg_turn(c):
    t = turn_of(c) if not c.get("gap") else 0
    return {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[t]


def ffmpeg_pre(c):
    """Xoay roi chinh mau (sau buoc lat, truoc buoc dat hinh)."""
    return ffmpeg_turn(c) + ffmpeg_color(c)


def turn_aspect(aspect, c):
    """Ti le rong / cao cua hinh sau khi xoay (90 / 270 do doi rong <-> cao)."""
    return (1.0 / aspect if aspect else aspect) if turn_of(c) in (90, 270) else aspect


# ---- mo dan -------------------------------------------------------------------------------------------------------------

def fade_factor(c, t, total, lo=0.0):
    """He so nhan 0..1 tai giay `t` tren timeline cua clip dai `total` giay (lo = phan dau clip da bi cat roi, xuat theo doan)."""
    if not has_fade(c):
        return 1.0
    f = 1.0
    fi, fo = fade_in(c), fade_out(c)
    if fi >= 0.05:
        f = min(f, (t + lo) / fi)
    if fo >= 0.05:
        f = min(f, (total - lo - t) / fo)
    return max(0.0, min(1.0, f))


def _fade_expr(c, total, lo):
    parts = []
    fi, fo = fade_in(c), fade_out(c)
    if fi >= 0.05:
        parts.append("(t+%.4f)/%.4f" % (lo, fi))
    if fo >= 0.05:
        parts.append("(%.4f-t)/%.4f" % (total - lo, fo))
    expr = "1"
    for part in parts:                                  # min() cua ffmpeg chi nhan hai doi so: long nhau
        expr = "min(%s,%s)" % (expr, part)
    return "max(0,%s)" % expr


def ffmpeg_fade_video(c, total, lo=0.0):
    """',eq=...' lam sang / mau tat dan ve den (chi khi clip co mo dan); dat sau fps+format=yuv420p, thoi gian da bat dau tu 0."""
    if not has_fade(c):
        return ""
    f = _fade_expr(c, total, lo)
    return ",eq=contrast='%s':brightness='-0.5*(1-%s)':saturation='%s':eval=frame" % (f, f, f)


def ffmpeg_fade_audio(c, total, lo=0.0):
    """',volume=...' tieng nho dan cung nhip voi hinh."""
    if not has_fade(c):
        return ""
    return ",volume='%s':eval=frame" % _fade_expr(c, total, lo)


# ---- khung xem (numpy / PIL) ----------------------------------------------------------------------------------------------

def preview(im, c, t=0.0, total=None):
    """Ap xoay, mau va mo dan (theo t) len mot khung PIL RGB, dung cong thuc nhu luc xuat. Tra ve anh moi (hoac chinh `im` neu khong co gi)."""
    if c.get("gap") or is_default(c):
        return im
    from PIL import Image
    out = im
    turn = turn_of(c)
    if turn:
        out = out.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}[turn])    # thuan chieu kim dong ho
    f = fade_factor(c, t, total if total is not None else float("inf")) if has_fade(c) else 1.0
    if not has_color(c) and f >= 0.999:
        return out
    import numpy as np
    x = np.asarray(out.convert("RGB"), dtype=np.float32) / 255.0
    if has_color(c):
        m, ct, k = color_params(c)
        x = np.clip(x @ np.asarray(m, dtype=np.float32).T, 0.0, 1.0)
        x = np.clip(x * ct + np.asarray(k, dtype=np.float32), 0.0, 1.0)
    if f < 0.999:
        x = x * f
    return Image.fromarray((x * 255.0 + 0.5).astype("uint8"), "RGB")


def describe(c):
    """Chuoi ngan hien tren clip o timeline («Cổ điển · mờ dần · xoay 90°») - '' neu khong co gi."""
    out = []
    if filter_name(c):
        out.append(filter_name(c))
    elif has_color(c):
        out.append("chỉnh màu")
    if has_fade(c):
        out.append("mờ dần")
    if has_turn(c):
        out.append("xoay %d°" % turn_of(c))
    return " · ".join(out)


# ---- o nhap cua bang thuoc tinh (edit_tab) -----------------------------------------------------------------------------------

KEYS = ("flt", "br", "ct", "sa", "wm", "fi", "fo", "turn")


def field_values(c):
    """Gia tri hien tren o nhap («adj_...»): mac dinh la «Không» / 0."""
    g = lambda k: "%g" % round(_num(c, k, -100, 100), 2)
    return {"adj_flt": filter_name(c) or "Không", "adj_br": g("br"), "adj_ct": g("ct"), "adj_sa": g("sa"), "adj_wm": g("wm"),
            "adj_fi": "%g" % round(fade_in(c), 2), "adj_fo": "%g" % round(fade_out(c), 2), "adj_turn": str(turn_of(c))}


def _read(f, key, lo, hi, label):
    raw = str(f.get(key, "") if f.get(key, "") is not None else "").strip().replace(",", ".")
    if raw == "":
        return 0.0
    try:
        v = float(raw)
    except ValueError:
        raise ValueError("%s phải là số." % label)
    if not (lo <= v <= hi):
        raise ValueError("%s từ %g đến %g." % (label, lo, hi))
    return v


def apply_fields(o, f, total):
    """Kiem tra cac o nhap roi ghi vao clip `o` (tai cho): gia tri mac dinh thi bo han khoa. `total` = thoi luong clip tren timeline (giay).
    Nem ValueError tieng Viet neu gia tri sai (clip khong bi doi mot phan)."""
    new = {}
    name = str(f.get("flt") or "Không").strip()
    if name not in FILTERS:
        raise ValueError("Bộ lọc màu không có trong danh sách.")
    new["flt"] = name if name != "Không" else None
    for k, label in (("br", "Độ sáng"), ("ct", "Tương phản"), ("sa", "Bão hòa"), ("wm", "Độ ấm")):
        v = _read(f, k, -100, 100, label)
        new[k] = round(v, 1) if abs(v) >= 0.5 else None
    fi = _read(f, "fi", 0, FADE_MAX, "Mờ dần vào (giây)")
    fo = _read(f, "fo", 0, FADE_MAX, "Mờ dần ra (giây)")
    fi, fo = (fi if fi >= 0.05 else 0.0), (fo if fo >= 0.05 else 0.0)
    if fi + fo > total + 1e-6:
        raise ValueError("Mờ dần vào + mờ dần ra (%g + %g giây) dài hơn clip (%.2f giây)." % (fi, fo, total))
    new["fi"], new["fo"] = (round(fi, 2) or None), (round(fo, 2) or None)
    try:
        turn = int(float(str(f.get("turn", "0") or "0").replace(",", ".")))
    except ValueError:
        raise ValueError("Xoay chỉ nhận 0, 90, 180 hoặc 270 độ.")
    if turn not in TURNS:
        raise ValueError("Xoay chỉ nhận 0, 90, 180 hoặc 270 độ.")
    new["turn"] = turn or None
    for k, v in new.items():
        if v is None:
            o.pop(k, None)
        else:
            o[k] = v
    return o


def reset(o):
    for k in KEYS:
        o.pop(k, None)
    return o
