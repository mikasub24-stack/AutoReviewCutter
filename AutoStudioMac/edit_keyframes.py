# -*- coding: utf-8 -*-
"""Khung hinh chinh (keyframe) kieu CapCut cho tab Edit: moi diem ghi thoi gian (giay tinh tu dau clip / lop) va gia tri
cac thuoc tinh; giua hai diem gia tri doi deu (tuyen tinh). Khung xem (value / apply_*) va ban xuat ffmpeg (expr) dung chung cong thuc.

  clip hang Video:  zoom (1 = vua khung), ox, oy (lech tam theo ti le khung)
  lop anh / video chong / nhan dan:  x, y (tam, 0..1), w, h (kich thuoc, 0..1), opacity (0..1), rot (do, theo chieu kim)
  lop chu:  x, y, size, opacity, rot (goc xoay cua chu nam trong o["txs"]["rot"])
  moi thu co tieng (clip, line am thanh, video chong):  gain (1 = 100 %) - mot diem co the chi ghi am luong, chi ghi hinh, hoac ca hai
"""
import copy

CLIP_KEYS = ("zoom", "ox", "oy")
LAYER_KEYS = ("x", "y", "w", "h", "opacity", "rot")
TEXT_KEYS = ("x", "y", "size", "opacity", "rot")
BLUR_KEYS = ("x", "y")
SOUND_KEYS = ("gain",)
VISUAL = ("zoom", "ox", "oy", "x", "y", "w", "h", "size", "opacity", "rot")
NEAR = 1 / 50.0          # hai diem cach nhau duoi 1/50 giay la cung mot diem


def keys_for(o, clip=False):
    if clip:
        return CLIP_KEYS
    if o.get("kind") == "audio":
        return SOUND_KEYS
    if o.get("kind") == "blur":
        return BLUR_KEYS
    return TEXT_KEYS if o.get("kind") == "text" else LAYER_KEYS


def points(o):
    """Danh sach diem da sap theo thoi gian (bo diem hong)."""
    out = []
    for p in o.get("kf") or ():
        if not isinstance(p, dict):
            continue
        try:
            t = float(p.get("t"))
        except (TypeError, ValueError):
            continue
        if t == t and t >= 0:
            out.append(dict(p, t=t))
    out.sort(key=lambda p: p["t"])
    return out


def has(o):
    return bool(points(o)) and not o.get("gap")


def keyed(o, keys):
    """Co diem nao ghi mot trong cac thuoc tinh `keys` (mot ten hoac mot bo ten) khong."""
    keys = (keys,) if isinstance(keys, str) else keys
    return not o.get("gap") and any(k in p for p in points(o) for k in keys)


def visual(o):
    """Co diem ve hinh (vi tri, co, do mo, xoay) khong - diem chi ghi am luong khong doi cach dung hinh."""
    return keyed(o, VISUAL)


def current(o, k):
    """Gia tri dang dat tren doi tuong (khong tinh diem)."""
    base = {"x": .5, "y": .5, "w": .3, "h": .3, "size": .048, "opacity": 1.0, "rot": 0.0,
            "gain": 0.0 if o.get("kind") == "video" else 1.0, "zoom": 1.0, "ox": 0.0, "oy": 0.0}[k]
    src = (o.get("txs") or {}) if k == "rot" and o.get("kind") == "text" else o
    try:
        return float(src.get(k, base))
    except (TypeError, ValueError):
        return base


def assign(o, k, v):
    """Ghi gia tri vao dung cho (goc xoay cua chu nam trong txs)."""
    if k == "rot" and o.get("kind") == "text":
        o["txs"] = dict(o.get("txs") or {}, rot=round(float(v), 2))
    else:
        o[k] = round(float(v), 5)


def _default(o, k, clip):
    if clip and k in CLIP_KEYS:
        return {"zoom": 1.0, "ox": 0.0, "oy": 0.0}[k]
    return current(o, k)


def value(o, k, t, clip=False):
    """Gia tri thuoc tinh k tai giay t (tinh tu dau clip / lop)."""
    pts = [p for p in points(o) if k in p]
    if not pts:
        return current(o, k)
    t = float(t)
    if t <= pts[0]["t"]:
        return float(pts[0][k])
    for a, b in zip(pts, pts[1:]):
        if t <= b["t"]:
            span = max(1e-6, b["t"] - a["t"])
            return float(a[k]) + (float(b[k]) - float(a[k])) * (t - a["t"]) / span
    return float(pts[-1][k])


def expr(o, k, T, clip=False):
    """Bieu thuc ffmpeg cua thuoc tinh k theo bien thoi gian T (chuoi, giay tinh tu dau clip / lop); cung gia tri voi value()."""
    pts = [p for p in points(o) if k in p]
    if not pts:
        return "%.6f" % value(o, k, 0, clip)
    if len(pts) == 1:
        return "%.6f" % float(pts[0][k])
    pairs = list(zip(pts, pts[1:]))

    def node(i, j):                       # chia doi (khong long if() noi tiep): bam theo vat co hang chuc diem
        if i == j:
            a, b = pairs[i]
            span = max(1e-6, b["t"] - a["t"])
            va, vb = float(a[k]), float(b[k])
            return "(%.6f+%.6f*(%s-%.6f)/%.6f)" % (va, vb - va, T, a["t"], span)
        m = (i + j) // 2
        return "if(lte(%s,%.6f),%s,%s)" % (T, pairs[m][1]["t"], node(i, m), node(m + 1, j))

    inner = "if(lte(%s,%.6f),%s,%.6f)" % (T, pts[-1]["t"], node(0, len(pairs) - 1), float(pts[-1][k]))
    return "if(lte(%s,%.6f),%.6f,%s)" % (T, pts[0]["t"], float(pts[0][k]), inner)


def apply_clip(c, t):
    """Ban sao clip voi zoom / ox / oy tai giay t (khung xem dung roi ve nhu clip thuong)."""
    if not keyed(c, CLIP_KEYS):
        return c
    d = dict(c)
    for k in CLIP_KEYS:
        d[k] = value(c, k, t, True)
    return d


def apply_layer(o, t):
    if not visual(o):
        return o
    d = dict(o)
    for k in keys_for(o):
        if keyed(o, k):
            assign(d, k, value(o, k, t))
    return d


def snapshot(o, clip=False, keys=None):
    return {k: current(o, k) for k in (keys or keys_for(o, clip))}


def set_key(o, t, vals):
    """Them diem tai giay t; da co diem cach duoi NEAR giay thi gop vao (giu cac thuoc tinh khac cua diem do). Tra ve so diem."""
    t = max(0.0, round(float(t), 3))
    merged = {}
    for p in points(o):
        if abs(p["t"] - t) < NEAR:
            merged.update(p)
    merged.update({k: round(float(v), 5) for k, v in vals.items()})
    merged["t"] = t
    pts = [p for p in points(o) if abs(p["t"] - t) >= NEAR] + [merged]
    pts.sort(key=lambda p: p["t"])
    o["kf"] = pts
    return len(pts)


def remove_key(o, t, keys=None):
    """Bo diem tai giay t. Co `keys`: chi bo cac thuoc tinh do (diem con thuoc tinh khac thi giu)."""
    pts = []
    for p in points(o):
        if abs(p["t"] - float(t)) < NEAR:
            if keys is not None:
                rest = {k: v for k, v in p.items() if k == "t" or k not in keys}
                if len(rest) > 1:
                    pts.append(rest)
            continue
        pts.append(p)
    if pts:
        o["kf"] = pts
    else:
        o.pop("kf", None)
    return len(pts)


def at(o, t, keys=None):
    """Diem nam ngay tai giay t (trong NEAR), hoac None; co `keys` thi diem phai ghi mot trong cac thuoc tinh do."""
    for p in points(o):
        if abs(p["t"] - float(t)) < NEAR and (keys is None or any(k in p for k in keys)):
            return p
    return None


def volume(o, offset=0., static=1.0, peak=10.0):
    """Bo loc ffmpeg am luong: co diem am luong thi doi theo diem (t + offset = giay tinh tu dau clip / lop), khong thi muc co dinh `static`."""
    if not keyed(o, "gain"):
        return "volume=%.4f" % static
    e = expr(o, "gain", "(t+%.6f)" % float(offset))
    return "volume=volume='max(0,min(%.4f,%s))':eval=frame" % (peak, e)


def gain_curve(o, n, sr):
    """Am luong tung mau (n mau, sr Hz) cua mot lop co diem am luong; None neu khong co."""
    pts = [p for p in points(o) if "gain" in p]
    if not pts:
        return None
    import numpy as np
    return np.interp(np.arange(n, dtype=np.float64) / sr, [p["t"] for p in pts], [float(p["gain"]) for p in pts]).astype(np.float32)


def shift(o, dt):
    """Doi tat ca diem khi cat bo dau clip / lop (dt giay bi cat); bi cat qua diem nao thi them diem o dau voi gia tri ngay cho cat."""
    if not o.get("kf"):
        return
    old = points(o)
    keys = sorted({k for p in old for k in p if k != "t"})
    clip = "zoom" in keys
    pts = [dict(p, t=round(p["t"] - dt, 3)) for p in old]
    keep = [p for p in pts if p["t"] > NEAR / 2]
    if any(p["t"] <= NEAR / 2 for p in pts):
        first = {k: round(value(o, k, dt, clip), 5) for k in keys}
        keep.insert(0, dict(first, t=0.0))
    o["kf"] = keep


def segments(o, dur):
    """Cac doan [a, b] (giay tinh tu dau lop) noi giua cac diem, phu het 0..dur (chu: moi doan mot dong ASS)."""
    ts = sorted({0.0, float(dur)} | {min(float(dur), max(0.0, p["t"])) for p in points(o)})
    return [(a, b) for a, b in zip(ts, ts[1:]) if b - a > 1e-3]


def clip_filter(w, h, c, lo, tag):
    """',...' phong / thu / dich ca khung theo diem (sau khi hinh da vua khung w x h, den quanh) - nhu thu phong + keo trong khung xem."""
    if not keyed(c, CLIP_KEYS):
        return ""
    T = "(t+%.6f)" % float(lo)
    Z = "max(0.1,min(4,%s))" % expr(c, "zoom", T, True)
    X = expr(c, "ox", T, True)
    Y = expr(c, "oy", T, True)
    L = "kf%s" % tag
    return (f",split[{L}a][{L}b];[{L}a]drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill[{L}k];"
            f"[{L}b]scale=w='2*trunc(({w}*({Z})+1)/2)':h='2*trunc(({h}*({Z})+1)/2)':eval=frame[{L}z];"
            f"[{L}k][{L}z]overlay=x='(W-w)/2+({X})*W':y='(H-h)/2+({Y})*H':eval=frame:format=yuv420")
