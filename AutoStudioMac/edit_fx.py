# -*- coding: utf-8 -*-
"""Hieu ung hinh cho clip hang Video (tab Edit): lam mo, sac net, vien toi, nhieu hat, pixel, ap phich. DU LIEU THUAN (khong tkinter):
khung xem (numpy / PIL) va xuat ffmpeg dung CHUNG mot cong thuc; moi hieu ung la mot cuong do 0..100 (0 = tat) nen keo thanh la chinh duoc.

Khoa luu thang trong clip (bo han khoa khi ve 0, project cu khong doi):
  fxblur lam mo   fxsharp sac net   fxvig vien toi   fxgrain nhieu hat   fxpix pixel hoa   fxpost ap phich (it mau)
Kich thuoc luon tinh THEO KHUNG HINH (ti le voi canh ngan), nen clip 720p hay 4K nhin nhu nhau, khung xem nho cung khop ban xuat.
Thu tu ap: ap phich -> pixel -> lam mo -> sac net -> vien toi -> nhieu hat (sau buoc chinh mau, truoc buoc dat hinh vao khung)."""
import math

FX = (("fxblur", "Làm mờ"), ("fxsharp", "Sắc nét"), ("fxvig", "Viền tối"), ("fxgrain", "Nhiễu hạt"), ("fxpix", "Pixel"), ("fxpost", "Áp phích"))
KEYS = tuple(k for k, _ in FX)
LABELS = dict(FX)

BLUR_FRAC = 0.03            # lam mo 100 = ban kinh 3% canh ngan (box 2 luot ~ gauss)
SHARP_MAX = 2.0             # sac net 100 = he so unsharp 2,0
VIG_MIN, VIG_MAX = 0.15, 1.10     # goc vien toi (radian): 0 -> khong co, 100 -> 1,10
GRAIN_MAX = 40.0            # nhieu hat 100 = bien do +-40 / 255
PIX_MAX = 24.0              # pixel 100 = o vuong 25 lan nho hon khung
VIG_REACH = 0.9             # do thuc nghiem: bo loc vignette cua ffmpeg toi het o ~0,9 nua duong cheo


def value(c, key):
    try:
        v = float(c.get(key, 0) or 0)
    except (TypeError, ValueError):
        return 0.0
    if v != v:
        return 0.0
    v = max(0.0, min(100.0, v))
    return v if v >= 0.5 else 0.0


def active(c, key):
    return not c.get("gap") and value(c, key) > 0


def has_fx(c):
    return not c.get("gap") and any(value(c, k) for k in KEYS)


def levels(c):
    s = value(c, "fxpost") / 100.0
    return max(3, int(round(12 - s * 9))) if s else 256


def pix_k(c):
    return 1.0 + value(c, "fxpix") / 100.0 * PIX_MAX


def ffmpeg(c):
    """Chuoi loc ffmpeg (dau «,» o cuoi) - '' neu khong co hieu ung. Dat SAU chinh mau, TRUOC buoc dat hinh vao khung."""
    if not has_fx(c):
        return ""
    out = []
    if value(c, "fxpost"):
        n = levels(c)
        e = "round(val/255*%d)*255/%d" % (n - 1, n - 1)
        out.append("format=rgb24,lutrgb=r='%s':g='%s':b='%s'" % (e, e, e))
    out.append("format=yuv444p")
    if value(c, "fxpix"):
        k = pix_k(c)
        out.append("scale=w='max(2,trunc(iw/%.3f))':h='max(2,trunc(ih/%.3f))':flags=area" % (k, k))
        out.append("scale=w='iw*%.3f':h='ih*%.3f':flags=neighbor" % (k, k))
    if value(c, "fxblur"):
        r = value(c, "fxblur") / 100.0 * BLUR_FRAC
        out.append("boxblur=luma_radius='max(1,min(w,h)*%.5f)':luma_power=2:chroma_radius='max(1,min(cw,ch)*%.5f)':chroma_power=2" % (r, r))
    if value(c, "fxsharp"):
        out.append("unsharp=5:5:%.3f:5:5:0" % (value(c, "fxsharp") / 100.0 * SHARP_MAX))
    if value(c, "fxvig"):
        out.append("vignette=angle=%.4f:eval=init:dither=0" % vig_angle(c))
    if value(c, "fxgrain"):
        out.append("noise=alls=%d:allf=t+u" % max(1, round(value(c, "fxgrain") / 100.0 * GRAIN_MAX)))
    return ",".join(out) + ","


def vig_angle(c):
    return VIG_MIN + (VIG_MAX - VIG_MIN) * value(c, "fxvig") / 100.0


def vig_factor(w, h, angle):
    """Ma tran he so sang (h x w) cua vien toi: cos^4(goc * khoang cach tu tam / nua duong cheo), giong bo loc vignette cua ffmpeg."""
    import numpy as np
    ys, xs = np.mgrid[0:h, 0:w].astype("float32")
    d = np.hypot(xs + .5 - w / 2.0, ys + .5 - h / 2.0) / max(1e-6, VIG_REACH * math.hypot(w / 2.0, h / 2.0))
    cs = np.cos(np.minimum(d, 1.0) * angle)
    return cs ** 4


def preview(im, c, t=0.0):
    """Ap cac hieu ung len mot khung PIL RGB (cung cong thuc nhu luc xuat); tra ve anh moi hoac chinh `im` neu khong co gi."""
    if not has_fx(c):
        return im
    import numpy as np
    from PIL import Image, ImageFilter
    out = im.convert("RGB")
    W, H = out.size
    if value(c, "fxpost"):
        n = levels(c)
        x = np.asarray(out, dtype=np.float32)
        out = Image.fromarray(np.clip(np.floor(x / 255.0 * (n - 1) + .5) * 255.0 / (n - 1) + .5, 0, 255).astype("uint8"), "RGB")
    if value(c, "fxpix"):
        k = pix_k(c)
        small = out.resize((max(2, int(W / k)), max(2, int(H / k))), Image.BOX)
        out = small.resize((W, H), Image.NEAREST)
    if value(c, "fxblur"):
        r = max(1.0, min(W, H) * value(c, "fxblur") / 100.0 * BLUR_FRAC)
        ri = int(r)
        out = out.filter(ImageFilter.BoxBlur(ri)).filter(ImageFilter.BoxBlur(ri))
    if value(c, "fxsharp"):
        a = value(c, "fxsharp") / 100.0 * SHARP_MAX
        x = np.asarray(out, dtype=np.float32)
        b = np.asarray(out.filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32)
        out = Image.fromarray(np.clip(x + a * (x - b) + .5, 0, 255).astype("uint8"), "RGB")
    if value(c, "fxvig"):
        x = np.asarray(out, dtype=np.float32) * vig_factor(W, H, vig_angle(c))[:, :, None]
        out = Image.fromarray(np.clip(x + .5, 0, 255).astype("uint8"), "RGB")
    if value(c, "fxgrain"):
        amp = max(1, round(value(c, "fxgrain") / 100.0 * GRAIN_MAX))
        rng = np.random.default_rng(int(t * 30) & 0xFFFF)
        x = np.asarray(out, dtype=np.float32) + rng.uniform(-amp, amp, size=(H, W, 1)).astype("float32")
        out = Image.fromarray(np.clip(x + .5, 0, 255).astype("uint8"), "RGB")
    return out


def describe(c):
    return [LABELS[k] for k in KEYS if value(c, k)]
