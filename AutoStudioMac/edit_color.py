# -*- coding: utf-8 -*-
"""HSL theo tung dai mau va duong cong mau (kieu CapCut «HSL» / «Đường cong») cho clip hang Video. DU LIEU THUAN (khong tkinter).

Khoa luu thang trong clip (bo han khoa khi ve mac dinh):
  hsl    {"r": [sac do, bao hoa, do sang], ...}  moi so -100..100; dai: r o y g c b p m (do, cam, vang, luc, lam ngoc, duong, tim, hong)
  curve  {"m": [[x,y],...], "r": ..., "g": ..., "b": ...}  diem 0..1; "m" = ca ba kenh, roi toi tung kenh

Khung xem va ban xuat dung CHUNG mot bang LUT 3 chieu (33 muc): PIL Color3DLUT va ffmpeg lut3d (noi suy ba tuyen) -> nhin sao xuat vay."""
import hashlib
import json
import os
import uuid
from pathlib import Path

SIZE = 33
BANDS = (("r", "Đỏ", 0.0, "#ff4d4d"), ("o", "Cam", 30.0, "#ff9838"), ("y", "Vàng", 60.0, "#ffe03a"), ("g", "Lục", 120.0, "#46d369"),
         ("c", "Lam ngọc", 180.0, "#2fd5d5"), ("b", "Dương", 240.0, "#4a7dff"), ("p", "Tím", 280.0, "#a35bff"), ("m", "Hồng", 320.0, "#ff57b9"))
BAND_KEYS = tuple(b[0] for b in BANDS)
CHANNELS = (("m", "Tất cả", "#e9ecf5"), ("r", "Đỏ", "#ff5c5c"), ("g", "Lục", "#4fd873"), ("b", "Lam", "#5a8cff"))
HUE_STEP = 30.0      # sac do +-100 = xoay +-30 do trong dai do
LIGHT_STEP = 0.25    # do sang +-100 = +-0,25 (thang 0..1)
IDENTITY = [[0.0, 0.0], [1.0, 1.0]]
MAX_POINTS = 12
KEYS = ("hsl", "curve")


def clean_hsl(raw):
    """Chi giu dai co chinh: {dai: [h, s, l]} (None neu khong co gi)."""
    out = {}
    if isinstance(raw, dict):
        for k in BAND_KEYS:
            v = raw.get(k)
            try:
                v = [round(max(-100.0, min(100.0, float(x))), 1) for x in v][:3]
            except (TypeError, ValueError):
                continue
            if len(v) == 3 and any(abs(x) >= 0.5 for x in v):
                out[k] = v
    return out or None


def clean_points(raw):
    """Diem duong cong: sap theo x, khong trung x, du hai dau 0 va 1; None neu la duong thang mac dinh."""
    pts = {}
    try:
        for x, y in raw:
            pts[round(max(0.0, min(1.0, float(x))), 3)] = round(max(0.0, min(1.0, float(y))), 3)
    except (TypeError, ValueError):
        return None
    if not pts:
        return None
    if 0.0 not in pts:
        pts[0.0] = 0.0
    if 1.0 not in pts:
        pts[1.0] = 1.0
    out = [[x, pts[x]] for x in sorted(pts)][:MAX_POINTS]
    if all(abs(x - y) < 0.002 for x, y in out):
        return None
    return out


def clean_curve(raw):
    out = {}
    if isinstance(raw, dict):
        for key, _name, _color in CHANNELS:
            pts = clean_points(raw[key]) if raw.get(key) else None
            if pts:
                out[key] = pts
    return out or None


def store(c, hsl=None, curve=None):
    """Ghi vao clip `c` (tai cho): gia tri mac dinh thi bo han khoa. None = giu nguyen."""
    if hsl is not None:
        v = clean_hsl(hsl)
        if v:
            c["hsl"] = v
        else:
            c.pop("hsl", None)
    if curve is not None:
        v = clean_curve(curve)
        if v:
            c["curve"] = v
        else:
            c.pop("curve", None)
    return c


def active(c):
    return bool(not c.get("gap") and (clean_hsl(c.get("hsl")) or clean_curve(c.get("curve"))))


def describe(c):
    out = []
    if clean_hsl(c.get("hsl")):
        out.append("HSL")
    if clean_curve(c.get("curve")):
        out.append("đường cong")
    return out


def curve_values(points, xs):
    """Duong cong muot khong vot qua (noi suy bac ba don dieu, Fritsch-Carlson) qua cac diem, tinh tai cac vi tri xs (numpy)."""
    import numpy as np
    px = np.array([p[0] for p in points], dtype=np.float64)
    py = np.array([p[1] for p in points], dtype=np.float64)
    n = len(px)
    if n == 2:
        return np.interp(xs, px, py)
    h = np.diff(px)
    d = np.diff(py) / h
    m = np.empty(n)
    m[0], m[-1] = d[0], d[-1]
    m[1:-1] = (d[:-1] + d[1:]) / 2.0
    for i in range(n - 1):
        if abs(d[i]) < 1e-12:
            m[i] = m[i + 1] = 0.0
            continue
        a, b = m[i] / d[i], m[i + 1] / d[i]
        if a < 0:
            m[i] = a = 0.0
        if b < 0:
            m[i + 1] = b = 0.0
        s = a * a + b * b
        if s > 9.0:
            t = 3.0 / s ** 0.5
            m[i], m[i + 1] = t * a * d[i], t * b * d[i]
    i = np.clip(np.searchsorted(px, xs, side="right") - 1, 0, n - 2)
    t = (xs - px[i]) / h[i]
    t2, t3 = t * t, t * t * t
    out = (2 * t3 - 3 * t2 + 1) * py[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * py[i + 1] + (t3 - t2) * h[i] * m[i + 1]
    return np.clip(out, 0.0, 1.0)


def _apply_hsl(rgb, hsl):
    """rgb: (N, 3) 0..1. Moi diem mau thuoc hai dai ke nhau theo goc sac do; xam (khong sac) khong bi doi."""
    import numpy as np
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    hi = rgb.max(axis=1)
    lo = rgb.min(axis=1)
    delta = hi - lo
    light = (hi + lo) / 2.0
    den = 1.0 - np.abs(2.0 * light - 1.0)
    sat = np.where(den > 1e-6, delta / np.maximum(den, 1e-6), 0.0)
    safe = np.maximum(delta, 1e-6)
    hue = np.where(hi == r, ((g - b) / safe) % 6.0, np.where(hi == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0)) * 60.0
    hue = np.where(delta > 1e-6, hue, 0.0)
    centers = [b_[2] for b_ in BANDS] + [360.0]
    shift = np.zeros(len(rgb))
    smul = np.zeros(len(rgb))
    ladd = np.zeros(len(rgb))
    for i, key in enumerate(BAND_KEYS):
        v = hsl.get(key)
        if not v:
            continue
        c = centers[i]
        left = centers[i - 1] if i else BANDS[-1][2] - 360.0
        right = centers[i + 1]
        x = hue if i else np.where(hue > 180.0, hue - 360.0, hue)      # dai do nam vat qua 0 do
        w = np.where(x <= c, (x - left) / (c - left), (right - x) / (right - c))
        w = np.clip(w, 0.0, 1.0)
        shift += w * v[0] / 100.0 * HUE_STEP
        smul += w * v[1] / 100.0
        ladd += w * v[2] / 100.0 * LIGHT_STEP
    colored = np.clip(sat * 4.0, 0.0, 1.0)                              # cang gan xam cang it bi anh huong
    hue = (hue + shift * colored) % 360.0
    sat = np.clip(sat * (1.0 + smul * colored), 0.0, 1.0)
    light = np.clip(light + ladd * colored, 0.0, 1.0)
    chroma = (1.0 - np.abs(2.0 * light - 1.0)) * sat
    k = hue / 60.0
    second = chroma * (1.0 - np.abs(k % 2.0 - 1.0))
    zero = np.zeros_like(chroma)
    sector = np.floor(k).astype(int) % 6
    table = ((chroma, second, zero), (second, chroma, zero), (zero, chroma, second), (zero, second, chroma), (second, zero, chroma), (chroma, zero, second))
    out = np.empty_like(rgb)
    for ch in range(3):
        out[:, ch] = np.choose(sector, [row[ch] for row in table])
    return np.clip(out + (light - chroma / 2.0)[:, None], 0.0, 1.0)


_cache = {}


def signature(c):
    return json.dumps([clean_hsl(c.get("hsl")), clean_curve(c.get("curve"))], sort_keys=True)


def table(c, size=SIZE):
    """Bang LUT (size^3, 3) float32, kenh DO chay nhanh nhat (dung thu tu cua .cube va cua PIL)."""
    import numpy as np
    key = (signature(c), size)
    hit = _cache.get(key)
    if hit is not None:
        return hit
    ramp = np.linspace(0.0, 1.0, size)
    bb, gg, rr = np.meshgrid(ramp, ramp, ramp, indexing="ij")
    out = np.stack([rr.ravel(), gg.ravel(), bb.ravel()], axis=1)
    hsl = clean_hsl(c.get("hsl"))
    if hsl:
        out = _apply_hsl(out, hsl)
    curve = clean_curve(c.get("curve"))
    if curve:
        for ch, name in enumerate(("r", "g", "b")):
            v = out[:, ch]
            if "m" in curve:
                v = curve_values(curve["m"], v)
            if name in curve:
                v = curve_values(curve[name], v)
            out[:, ch] = v
    out = out.astype(np.float32)
    if len(_cache) > 24:
        _cache.clear()
    _cache[key] = out
    return out


def preview(im, c):
    """Ap LUT len anh PIL RGB; khong co chinh gi thi tra lai chinh anh do."""
    if not active(c):
        return im
    from PIL import ImageFilter
    lut = ImageFilter.Color3DLUT(SIZE, table(c))
    return im.convert("RGB").filter(lut)


def cube_text(c):
    rows = ["LUT_3D_SIZE %d" % SIZE]
    rows.extend("%.6f %.6f %.6f" % (r, g, b) for r, g, b in table(c).tolist())
    return "\n".join(rows) + "\n"


def ffmpeg(c, tmp):
    """Ghi tep .cube vao thu muc tam cua lenh xuat (ffmpeg chay tai do nen dung ten tuong doi) va tra ve chuoi loc (dau «,» o cuoi); '' neu khong chinh."""
    if not active(c):
        return ""
    name = "col_%s.cube" % hashlib.sha1(signature(c).encode("utf-8")).hexdigest()[:12]
    path = Path(tmp) / name
    if not path.is_file():                                  # xuat song song co the goi cung luc: ghi ra tep rieng roi doi ten
        part = path.with_name("%s.%s.tmp" % (name, uuid.uuid4().hex[:8]))
        part.write_text(cube_text(c), encoding="ascii")
        try:
            os.replace(part, path)
        except OSError:
            part.unlink(missing_ok=True)
            if not path.is_file():
                raise
    return "format=rgb24,lut3d=file=%s:interp=trilinear," % name
