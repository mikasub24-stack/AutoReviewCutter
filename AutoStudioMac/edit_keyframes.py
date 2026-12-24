# -*- coding: utf-8 -*-
"""Khung hinh chinh (keyframe) kieu CapCut cho tab Edit: moi diem ghi thoi gian (giay tinh tu dau clip / lop) va gia tri
cac thuoc tinh; giua hai diem gia tri doi deu (tuyen tinh). Khung xem (value / apply_*) va ban xuat ffmpeg (expr) dung chung cong thuc.

  clip hang Video:  zoom (1 = vua khung), ox, oy (lech tam theo ti le khung)
  lop anh / video chong / nhan dan:  x, y (tam, 0..1), w, h (kich thuoc, 0..1)
  lop chu:  x, y, size
"""
import copy

CLIP_KEYS = ("zoom", "ox", "oy")
LAYER_KEYS = ("x", "y", "w", "h")
TEXT_KEYS = ("x", "y", "size")
NEAR = 1 / 50.0          # hai diem cach nhau duoi 1/50 giay la cung mot diem


def keys_for(o, clip=False):
    if clip:
        return CLIP_KEYS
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


def _default(o, k, clip):
    if clip:
        return {"zoom": 1.0, "ox": 0.0, "oy": 0.0}[k]
    return float(o.get(k, {"x": .5, "y": .5, "w": .3, "h": .3, "size": .048}[k]))


def value(o, k, t, clip=False):
    """Gia tri thuoc tinh k tai giay t (tinh tu dau clip / lop)."""
    pts = [p for p in points(o) if k in p]
    if not pts:
        if clip:
            try:
                return float(o.get(k, _default(o, k, clip)))
            except (TypeError, ValueError):
                return _default(o, k, clip)
        return _default(o, k, clip)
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
    out = "%.6f" % float(pts[-1][k])
    for a, b in reversed(list(zip(pts, pts[1:]))):
        span = max(1e-6, b["t"] - a["t"])
        va, vb = float(a[k]), float(b[k])
        seg = "(%.6f+%.6f*(%s-%.6f)/%.6f)" % (va, vb - va, T, a["t"], span)
        out = "if(lte(%s,%.6f),%s,%s)" % (T, b["t"], seg, out)
    return "if(lte(%s,%.6f),%.6f,%s)" % (T, pts[0]["t"], float(pts[0][k]), out)


def apply_clip(c, t):
    """Ban sao clip voi zoom / ox / oy tai giay t (khung xem dung roi ve nhu clip thuong)."""
    if not has(c):
        return c
    d = dict(c)
    for k in CLIP_KEYS:
        d[k] = value(c, k, t, True)
    return d


def apply_layer(o, t):
    if not has(o):
        return o
    d = dict(o)
    for k in keys_for(o):
        d[k] = value(o, k, t)
    return d


def snapshot(o, clip=False):
    vals = {}
    for k in keys_for(o, clip):
        if clip:
            try:
                vals[k] = float(o.get(k, _default(o, k, clip)))
            except (TypeError, ValueError):
                vals[k] = _default(o, k, clip)
        else:
            vals[k] = _default(o, k, clip)
    return vals


def set_key(o, t, vals):
    """Them / thay diem tai giay t (diem cach duoi NEAR giay thi thay). Tra ve so diem."""
    t = max(0.0, round(float(t), 3))
    pts = [p for p in points(o) if abs(p["t"] - t) >= NEAR]
    pts.append(dict({k: round(float(v), 5) for k, v in vals.items()}, t=t))
    pts.sort(key=lambda p: p["t"])
    o["kf"] = pts
    return len(pts)


def remove_key(o, t):
    pts = [p for p in points(o) if abs(p["t"] - float(t)) >= NEAR]
    if pts:
        o["kf"] = pts
    else:
        o.pop("kf", None)
    return len(pts)


def at(o, t):
    """Diem nam ngay tai giay t (trong NEAR), hoac None."""
    for p in points(o):
        if abs(p["t"] - float(t)) < NEAR:
            return p
    return None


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
    if not has(c):
        return ""
    T = "(t+%.6f)" % float(lo)
    Z = "max(0.1,min(4,%s))" % expr(c, "zoom", T, True)
    X = expr(c, "ox", T, True)
    Y = expr(c, "oy", T, True)
    L = "kf%s" % tag
    return (f",split[{L}a][{L}b];[{L}a]drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill[{L}k];"
            f"[{L}b]scale=w='2*trunc(({w}*({Z})+1)/2)':h='2*trunc(({h}*({Z})+1)/2)':eval=frame[{L}z];"
            f"[{L}k][{L}z]overlay=x='(W-w)/2+({X})*W':y='(H-h)/2+({Y})*H':eval=frame:format=yuv420")
