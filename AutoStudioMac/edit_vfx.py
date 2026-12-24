# -*- coding: utf-8 -*-
"""Hieu ung dong (kieu CapCut) va chuyen canh vao cho clip hang Video (tab Edit). DU LIEU THUAN (khong tkinter):
khung xem (PIL / numpy) va xuat ffmpeg dung CHUNG mot cong thuc.

Khoa luu trong clip (bo han khoa khi tat, project cu khong doi):
  vfx  ma hieu ung (EFFECTS)     vfxa  cuong do 0..100 (mac dinh 60)
  tr   ma chuyen canh (TRANS)    trd   thoi luong chuyen canh (giay, mac dinh theo kieu)
Ap SAU khi dat hinh vao khung (ca khung w x h, ke ca thanh den), truoc buoc mo dan. Thoi gian T = giay tinh tu dau clip tren timeline
(xuat song song cat giua clip: T = t + lo) - khung xem truyen dung giay do.
Hieu ung «tron» (mix) tinh ban day du roi tron voi hinh goc theo cuong do (blend normal); hieu ung «tham so» dung cuong do lam bien do."""
import math
from functools import lru_cache

LUMA = (0.2126, 0.7152, 0.0722)
LUMA601 = (0.299, 0.587, 0.114)

# ma -> (ten, kieu) ; kieu: "mix" = tron theo cuong do, "par" = cuong do la tham so, "time" = chay theo thoi gian
_EFFECTS = (
    ("neg", "Âm bản", "mix"), ("sol", "Phơi sáng ngược", "mix"),
    ("mirl", "Gương trái", "mix"), ("mirr", "Gương phải", "mix"), ("mirt", "Gương trên", "mix"), ("mirb", "Gương dưới", "mix"),
    ("sp2h", "Chia đôi ngang", "mix"), ("sp2v", "Chia đôi dọc", "mix"), ("sp4", "Chia 4 ô", "mix"), ("sp9", "Chia 9 ô", "mix"),
    ("emb", "Nổi khối", "mix"), ("edge", "Viền nét", "mix"), ("sketch", "Phác thảo bút chì", "mix"), ("comic", "Truyện tranh", "mix"),
    ("duo1", "Hai tông xanh tím", "mix"), ("duo2", "Hai tông cam xanh", "mix"), ("duo3", "Hai tông hồng", "mix"),
    ("duo4", "Hai tông vàng", "mix"), ("duo5", "Hai tông đỏ", "mix"), ("duo6", "Hai tông xanh lá", "mix"),
    ("thermal", "Ảnh nhiệt", "mix"), ("night", "Nhìn đêm", "mix"),
    ("rgb", "Tách màu RGB", "par"), ("vhs", "Băng VHS", "par"), ("mbh", "Mờ chuyển động ngang", "par"), ("mbv", "Mờ chuyển động dọc", "par"),
    ("lbox", "Viền điện ảnh", "par"),
    ("shake", "Rung", "time"), ("quake", "Động đất", "time"), ("pulse", "Nhịp phóng", "time"), ("heart", "Nhịp tim", "time"),
    ("strobe", "Nhấp nháy trắng", "time"), ("strobeb", "Nhấp nháy đen", "time"), ("film", "Phim cũ nhấp nháy", "time"),
    ("huec", "Đổi màu liên tục", "time"), ("bwfl", "Đen trắng nháy", "time"), ("glitch", "Nhiễu sóng", "time"), ("sway", "Lắc lư", "time"),
    ("zslow", "Zoom chậm", "time"), ("zbeat", "Zoom giật nhịp", "time"), ("flare", "Lóe sáng", "time"),
    ("snow", "Tuyết rơi", "part"), ("rain", "Mưa", "part"), ("bokeh", "Đốm sáng bay", "part"), ("hearts", "Tim bay", "part"),
    ("confetti", "Pháo giấy", "part"), ("leak", "Ánh sáng rò rỉ", "part"), ("stars", "Sao lấp lánh", "part"),
)
EFFECTS = {k: (n, m) for k, n, m in _EFFECTS}
NAME_OF = {k: n for k, n, _ in _EFFECTS}
ID_OF = {n: k for k, n, _ in _EFFECTS}
NONE = "Không"
NAMES = (NONE,) + tuple(n for _, n, _ in _EFFECTS)
DEFAULT_AMOUNT = 60.0

DUO = {"duo1": ((30, 20, 90), (120, 230, 255)), "duo2": ((10, 40, 80), (255, 170, 60)), "duo3": ((60, 10, 60), (255, 180, 210)),
       "duo4": ((40, 30, 10), (255, 230, 120)), "duo5": ((20, 0, 10), (255, 80, 70)), "duo6": ((5, 40, 20), (180, 255, 150)),
       "night": ((0, 18, 0), (150, 255, 120))}
THERMAL = ((20, 0, 140), (230, 30, 40), (255, 240, 80))
EMBOSS = (-2, -1, 0, -1, 1, 1, 0, 1, 2)
LAPLACE = (-1, -1, -1, -1, 8, -1, -1, -1, -1)

# chuyen canh vao (o dau clip): ma -> (ten, thoi luong mac dinh). flash / black la hai kieu cu cua Tu dung (giu nguyen cach xuat).
_TRANS = (("flash", "Chớp trắng", .2), ("black", "Chớp đen", .14), ("fade", "Hiện dần từ đen", .5), ("wfade", "Hiện dần từ trắng", .5),
          ("zin", "Phóng to vào", .45), ("zout", "Thu nhỏ vào", .45),
          ("sl", "Trượt từ trái", .4), ("sr", "Trượt từ phải", .4), ("su", "Trượt từ trên", .4), ("sd", "Trượt từ dưới", .4),
          ("wl", "Quét từ trái", .45), ("wr", "Quét từ phải", .45), ("wu", "Quét từ trên", .45), ("wd", "Quét từ dưới", .45),
          ("spin", "Xoay vào", .5), ("spinr", "Xoay ngược vào", .5), ("shk", "Rung vào", .4), ("glit", "Giật nhiễu vào", .4),
          ("strb", "Nháy sáng vào", .5), ("mblr", "Mờ ngang vào", .4), ("blr", "Mờ vào", .5), ("gry", "Đen trắng vào", .6), ("ngi", "Âm bản vào", .4))
TRANS_LEN = {k: d for k, _, d in _TRANS}
TRANS_NAME = {k: n for k, n, _ in _TRANS}
TRANS_ID = {n: k for k, n, _ in _TRANS}
TRANS_NAMES = (NONE,) + tuple(n for _, n, _ in _TRANS)
OLD_TRANS = ("flash", "black")
TRD_MIN, TRD_MAX = .1, 2.0


def _f(v):
    return "%.6f" % float(v)


def effect_of(c):
    k = c.get("vfx")
    return k if k in EFFECTS and not c.get("gap") else None


def amount(c):
    try:
        v = float(c.get("vfxa", DEFAULT_AMOUNT))
    except (TypeError, ValueError):
        v = DEFAULT_AMOUNT
    if v != v:
        v = DEFAULT_AMOUNT
    return max(0.0, min(100.0, v)) / 100.0


def active(c):
    return effect_of(c) is not None and amount(c) > 0.004


def trans_of(c):
    t = c.get("tr")
    return t if t in TRANS_LEN and not c.get("gap") else None


def trans_len(c, kind=None):
    kind = kind or trans_of(c)
    if not kind:
        return 0.0
    try:
        v = float(c.get("trd")) if c.get("trd") is not None else TRANS_LEN[kind]
    except (TypeError, ValueError):
        v = TRANS_LEN[kind]
    if v != v:
        v = TRANS_LEN[kind]
    return max(TRD_MIN, min(TRD_MAX, v))


def _even(v):
    return max(2, int(round(v / 2.0)) * 2)


def _gray_mixer():
    r, g, b = LUMA
    return "colorchannelmixer=" + ":".join("%s%s=%.4f" % (o, i, v) for o in "rgb" for i, v in zip("rgb", (r, g, b)))


def _lut3(exprs):
    return "lutrgb=r='%s':g='%s':b='%s'" % exprs


def _duo_expr(a, b):
    return tuple("clip(%d+%d*val/255,0,255)" % (x, y - x) for x, y in zip(a, b))


def _thermal_expr():
    lo, mid, hi = THERMAL
    return tuple("if(lt(val,128),%d+%d*val/128,%d+%d*(val-128)/127)" % (lo[i], mid[i] - lo[i], mid[i], hi[i] - mid[i]) for i in range(3))


def _conv(m, bias=0):
    s = " ".join(str(v) for v in m)
    return "format=gbrp,convolution=" + ":".join("%dm='%s':%drdiv=1:%dbias=%d" % (p, s, p, p, bias) for p in range(3))


def _zoomer(w, h, Z, L):
    """Phong / thu ca khung theo bieu thuc Z(t) quanh tam, dan len nen den (khung luon w x h)."""
    return (f"split[{L}a][{L}b];[{L}a]drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill[{L}k];"
            f"[{L}b]scale=w='2*trunc(({w}*({Z})+1)/2)':h='2*trunc(({h}*({Z})+1)/2)':eval=frame[{L}z];"
            f"[{L}k][{L}z]overlay=x='(W-w)/2':y='(H-h)/2':eval=frame:format=yuv420")


def _sat_mixer(s):
    r, g, b = LUMA
    rows = [[(s if i == j else 0.0) + (1.0 - s) * (r, g, b)[j] for j in range(3)] for i in range(3)]
    return "colorchannelmixer=" + ":".join("%s%s=%.4f" % ("rgb"[i], "rgb"[j], rows[i][j]) for i in range(3) for j in range(3))


def _static_full(k, w, h, L):
    """Chuoi loc cho hieu ung «tron» o muc day du (dau vao yuv420p w x h)."""
    if k == "neg":
        return "negate"
    if k == "sol":
        e = "if(gt(val,128),255-val,val)"
        return "format=rgb24," + _lut3((e, e, e))
    if k in ("mirl", "mirr"):
        crop = "crop=iw/2:ih:0:0" if k == "mirl" else "crop=iw/2:ih:iw/2:0"
        pair = f"[{L}p][{L}q]hstack" if k == "mirl" else f"[{L}q][{L}p]hstack"
        return f"{crop},split[{L}p][{L}m];[{L}m]hflip[{L}q];{pair}"
    if k in ("mirt", "mirb"):
        crop = "crop=iw:ih/2:0:0" if k == "mirt" else "crop=iw:ih/2:0:ih/2"
        pair = f"[{L}p][{L}q]vstack" if k == "mirt" else f"[{L}q][{L}p]vstack"
        return f"{crop},split[{L}p][{L}m];[{L}m]vflip[{L}q];{pair}"
    if k == "sp2h":
        return f"crop=iw/2:ih:iw/4:0,split[{L}p][{L}q];[{L}p][{L}q]hstack"
    if k == "sp2v":
        return f"crop=iw:ih/2:0:ih/4,split[{L}p][{L}q];[{L}p][{L}q]vstack"
    if k == "sp4":
        return (f"scale={_even(w / 2)}:{_even(h / 2)}:flags=bicubic,split=4[{L}a][{L}b][{L}c][{L}d];"
                f"[{L}a][{L}b]hstack[{L}t];[{L}c][{L}d]hstack[{L}u];[{L}t][{L}u]vstack")
    if k == "sp9":
        return (f"scale={_even(w / 3)}:{_even(h / 3)}:flags=bicubic,split=3[{L}a][{L}b][{L}c];[{L}a][{L}b][{L}c]hstack=3,"
                f"split=3[{L}d][{L}e][{L}f];[{L}d][{L}e][{L}f]vstack=3")
    if k == "emb":
        return _conv(EMBOSS)
    if k == "edge":
        return _conv(LAPLACE)
    if k == "sketch":
        return "format=rgb24," + _gray_mixer() + "," + _conv(tuple(-v for v in LAPLACE), 255)
    if k == "comic":
        e = "round(val/255*4)*255/4"
        return "format=rgb24," + _sat_mixer(1.6) + "," + _lut3((e, e, e))
    if k in DUO:
        return "format=rgb24," + _gray_mixer() + "," + _lut3(_duo_expr(*DUO[k]))
    if k == "thermal":
        return "format=rgb24," + _gray_mixer() + "," + _lut3(_thermal_expr())
    raise KeyError(k)


def _rgb_px(w, a, frac):
    return int(round(a * frac * w))


def _glitch_j(T):
    return f"(mod(floor({T}*12)*7919,13)/6.5-1)*lt(mod(floor({T}*12)*31,7),3)"


def ffmpeg(c, w, h, lo=0.0, tag="0", folder=None):
    """',...' them vao sau buoc dat hinh vao khung (truoc mo dan); '' neu clip khong co hieu ung dong."""
    if not active(c):
        return ""
    k, a = effect_of(c), amount(c)
    L = "vx%s" % tag
    mode = EFFECTS[k][1]
    sp = speed(c)
    T = "(t+%s)" % _f(lo) if abs(sp - 1) < 1e-6 else "((t+%s)*%s)" % (_f(lo), _f(sp))
    fit = f"format=yuv420p,scale={w}:{h}:flags=bicubic,setsar=1"
    if mode == "mix":
        full = _static_full(k, w, h, L + "f")
        if a >= .995:
            return f",{full},{fit}"
        return f",split[{L}o][{L}i];[{L}i]{full},{fit}[{L}e];[{L}e][{L}o]blend=all_mode=normal:all_opacity={a:.4f}"
    if k == "rgb":
        d = _rgb_px(w, a, .02)
        return f",format=gbrp,rgbashift=rh={-d}:bh={d}:edge=smear,{fit}" if d else ""
    if k == "vhs":
        d = _rgb_px(w, a, .008) + 1
        return f",format=gbrp,rgbashift=rh={d}:bh={-d}:edge=smear,noise=alls={int(round(6 + 14 * a))}:allf=t+u,format=yuv420p,hue=s=0.75,{fit}"
    if k in ("mbh", "mbv"):
        kk = 1.0 + a * 15.0
        sw, sh = (max(2, int(w / kk)), h) if k == "mbh" else (w, max(2, int(h / kk)))
        return f",scale={sw}:{sh}:flags=area,scale={w}:{h}:flags=bicubic,setsar=1"
    if k == "lbox":
        b = int(round(h * (.04 + .12 * a)))
        return f",drawbox=x=0:y=0:w=iw:h={b}:color=black:t=fill,drawbox=x=0:y=ih-{b}:w=iw:h={b}:color=black:t=fill"
    if k in ("shake", "quake", "glitch"):
        s, fx, fy, amp = {"shake": (1 + .08 * a, 41, 37, .9), "quake": (1 + .14 * a, 71, 63, 1.0), "glitch": (1.06, 0, 0, .9 * a)}[k]
        sw, sh = _even(w * s), _even(h * s)
        if k == "glitch":
            xs, ys = f"(iw-ow)/2*(1+{amp:.4f}*{_glitch_j(T)})", "(ih-oh)/2"
        else:
            xs, ys = f"(iw-ow)/2*(1+{amp}*sin({T}*{fx}))", f"(ih-oh)/2*(1+{amp}*cos({T}*{fy}))"
        out = f",scale={sw}:{sh}:flags=bicubic,crop={w}:{h}:x='{xs}':y='{ys}'"
        if k == "glitch":
            d = _rgb_px(w, a, .012)
            if d:
                out += f",format=gbrp,rgbashift=rh={d}:bh={-d}:edge=smear,format=yuv420p"
        return out + ",setsar=1"
    if k in ("pulse", "heart", "zslow", "zbeat"):
        return "," + _zoomer(w, h, _zoom_expr(k, a, T), L)
    if mode == "part":
        name = texture_file(k, w, h, a, folder)
        tw, th, x, y = _part_motion(k, w, h, T)
        return f",setsar=1[{L}m];movie={name},format=rgba[{L}p];[{L}m][{L}p]overlay=x='{x}':y='{y}':eval=frame:format=yuv420"
    if k in ("strobe", "strobeb", "film", "flare"):
        col = "black" if k in ("strobeb", "film") else ("#fff2d0" if k == "flare" else "white")
        return (f",split[{L}o][{L}i];[{L}i]drawbox=x=0:y=0:w=iw:h=ih:color={col}:t=fill[{L}c];"
                f"[{L}o][{L}c]blend=all_expr='A+(B-A)*({_flash_expr(k, a, ('(T+%s)' % _f(lo) if abs(sp - 1) < 1e-6 else '((T+%s)*%s)' % (_f(lo), _f(sp))))})'")
    if k == "huec":
        return f",hue=h='{a * 180:.3f}*{T}'"
    if k == "bwfl":
        return f",hue=s='if(lt(mod({T}*2,1),0.5),{1 - a:.4f},1)'"
    if k == "sway":
        s = 1.1
        sw, sh = _even(w * s), _even(h * s)
        return (f",scale={sw}:{sh}:flags=bicubic,rotate=a='{.07 * a:.5f}*sin(2*PI*0.8*{T})':fillcolor=black:bilinear=1,"
                f"crop={w}:{h}:(iw-ow)/2:(ih-oh)/2,setsar=1")
    return ""


def _zoom_expr(k, a, T):
    if k == "zslow":
        return f"1+{.3 * a:.5f}*(1-exp(-{T}/3))"
    if k == "zbeat":
        return f"1+{.2 * a:.5f}*pow(max(0,1-mod({T},1)/0.25),2)"
    if k == "pulse":
        return f"1+{.12 * a:.5f}*pow(abs(sin(2*PI*{T})),6)"
    return f"1+{.14 * a:.5f}*max(pow(max(0,sin(2*PI*{T})),16),0.6*pow(max(0,sin(2*PI*{T}-0.9)),16))"


def _flash_expr(k, a, T):
    if k == "flare":
        return f"{.9 * a:.5f}*pow(max(0,1-mod({T},2)/0.35),3)"
    if k == "film":
        return f"{.18 * a:.5f}*(0.5+0.5*sin({T}*47)*sin({T}*29))"
    return f"{.85 * a:.5f}*pow(max(0,cos(2*PI*{T}*3)),8)"


# ---- cung cong thuc cho khung xem (Python) ------------------------------------------------------------------------------------

def zoom_factor(k, a, T):
    if k == "zslow":
        return 1 + .3 * a * (1 - math.exp(-T / 3))
    if k == "zbeat":
        return 1 + .2 * a * max(0.0, 1 - (T % 1) / .25) ** 2
    s = math.sin(2 * math.pi * T)
    if k == "pulse":
        return 1 + .12 * a * abs(s) ** 6
    return 1 + .14 * a * max(max(0.0, s) ** 16, .6 * max(0.0, math.sin(2 * math.pi * T - .9)) ** 16)


def flash_factor(k, a, T):
    if k == "flare":
        return .9 * a * max(0.0, 1 - (T % 2) / .35) ** 3
    if k == "film":
        return .18 * a * (.5 + .5 * math.sin(T * 47) * math.sin(T * 29))
    return .85 * a * max(0.0, math.cos(2 * math.pi * T * 3)) ** 8


def glitch_j(T):
    n = math.floor(T * 12)
    return ((n * 7919) % 13 / 6.5 - 1) * (1 if (n * 31) % 7 < 3 else 0)


def _arr(im):
    import numpy as np
    return np.asarray(im.convert("RGB"), dtype=np.float32)


def _img(x):
    import numpy as np
    from PIL import Image
    return Image.fromarray(np.clip(x + .5, 0, 255).astype("uint8"), "RGB")


def _shift(ch, dx):
    """out[x] = in[x - dx] (kep o mep), giong rgbashift edge=smear."""
    import numpy as np
    W = ch.shape[1]
    idx = np.clip(np.arange(W) - dx, 0, W - 1)
    return ch[:, idx]


def _rgbshift(x, rh, bh):
    import numpy as np
    return np.stack((_shift(x[:, :, 0], rh), x[:, :, 1], _shift(x[:, :, 2], bh)), axis=2)


def _gray(x):
    import numpy as np
    return np.floor(x[:, :, 0] * LUMA[0] + x[:, :, 1] * LUMA[1] + x[:, :, 2] * LUMA[2] + .5)


def _lut_gray(g, fn):
    import numpy as np
    lut = np.array([[fn(v, i) for i in range(3)] for v in range(256)], dtype=np.float32)
    return lut[np.clip(g, 0, 255).astype("int32")]


def _kernel(im, m, bias=0):
    from PIL import ImageFilter
    return im.filter(ImageFilter.Kernel((3, 3), m, scale=1, offset=bias))


def _sat(x, s, w=LUMA):
    import numpy as np
    y = x[:, :, 0] * w[0] + x[:, :, 1] * w[1] + x[:, :, 2] * w[2]
    return y[:, :, None] + (x - y[:, :, None]) * s


def _static_preview(k, im):
    from PIL import Image, ImageOps
    W, H = im.size
    if k == "neg":
        return ImageOps.invert(im.convert("RGB"))
    if k == "sol":
        return ImageOps.solarize(im.convert("RGB"), 129)
    if k in ("mirl", "mirr", "mirt", "mirb", "sp2h", "sp2v"):
        hw, hh = W // 2, H // 2
        box = {"mirl": (0, 0, hw, H), "mirr": (W // 2, 0, W // 2 + hw, H), "mirt": (0, 0, W, hh), "mirb": (0, H // 2, W, H // 2 + hh),
               "sp2h": (W // 4, 0, W // 4 + hw, H), "sp2v": (0, H // 4, W, H // 4 + hh)}[k]
        p = im.crop(box)
        if k in ("mirl", "mirr", "sp2h"):
            q = p.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if k != "sp2h" else p
            out = Image.new("RGB", (hw * 2, H))
            first, second = (p, q) if k != "mirr" else (q, p)
            out.paste(first, (0, 0))
            out.paste(second, (hw, 0))
        else:
            q = p.transpose(Image.Transpose.FLIP_TOP_BOTTOM) if k != "sp2v" else p
            out = Image.new("RGB", (W, hh * 2))
            first, second = (p, q) if k != "mirb" else (q, p)
            out.paste(first, (0, 0))
            out.paste(second, (0, hh))
        return out if out.size == (W, H) else out.resize((W, H), Image.BICUBIC)
    if k in ("sp4", "sp9"):
        n = 2 if k == "sp4" else 3
        cw, ch = _even(W / n), _even(H / n)
        cell = im.resize((cw, ch), Image.BICUBIC)
        out = Image.new("RGB", (cw * n, ch * n))
        for i in range(n):
            for j in range(n):
                out.paste(cell, (i * cw, j * ch))
        return out if out.size == (W, H) else out.resize((W, H), Image.BICUBIC)
    if k == "emb":
        return _kernel(im.convert("RGB"), EMBOSS[::-1])
    if k == "edge":
        return _kernel(im.convert("RGB"), LAPLACE)
    if k == "sketch":
        g = _gray(_arr(im))
        gi = _img(__import__("numpy").stack((g, g, g), axis=2))
        return _kernel(gi, tuple(-v for v in LAPLACE), 255)
    if k == "comic":
        import numpy as np
        x = np.clip(np.floor(_sat(_arr(im), 1.6) + .5), 0, 255)
        return _img(np.floor(x / 255 * 4 + .5) * 255 / 4)
    if k in DUO:
        lo, hi = DUO[k]
        return _img(_lut_gray(_gray(_arr(im)), lambda v, i: max(0, min(255, lo[i] + (hi[i] - lo[i]) * v // 255))))
    if k == "thermal":
        lo, mid, hi = THERMAL
        f = lambda v, i: lo[i] + (mid[i] - lo[i]) * v // 128 if v < 128 else mid[i] + (hi[i] - mid[i]) * (v - 128) // 127
        return _img(_lut_gray(_gray(_arr(im)), f))
    raise KeyError(k)


def _hue_rotate(im, deg, sat=1.0):
    """Xoay sac do trong mat phang Cb / Cr (nhu bo loc hue cua ffmpeg) va nhan bao hoa."""
    import numpy as np
    from PIL import Image
    y = np.asarray(im.convert("YCbCr"), dtype=np.float32)
    u, v = y[:, :, 1] - 128.0, y[:, :, 2] - 128.0
    a = math.radians(deg)
    ca, sa = math.cos(a) * sat, math.sin(a) * sat
    y[:, :, 1] = u * ca - v * sa + 128.0
    y[:, :, 2] = v * ca + u * sa + 128.0
    return Image.fromarray(np.clip(y + .5, 0, 255).astype("uint8"), "YCbCr").convert("RGB")


def _zoom_canvas(im, z):
    from PIL import Image
    W, H = im.size
    sw, sh = max(2, int(round(W * z))), max(2, int(round(H * z)))
    pic = im.resize((sw, sh), Image.BILINEAR)
    out = Image.new("RGB", (W, H))
    out.paste(pic, ((W - sw) // 2, (H - sh) // 2))
    return out


def _scaled_crop(im, s, fx, fy):
    """Phong s lan roi cat lai W x H voi vi tri (0..1 cua phan du) fx, fy."""
    from PIL import Image
    W, H = im.size
    sw, sh = max(W, int(round(W * s))), max(H, int(round(H * s)))
    big = im.resize((sw, sh), Image.BICUBIC)
    x0 = int(round((sw - W) * max(0.0, min(1.0, fx))))
    y0 = int(round((sh - H) * max(0.0, min(1.0, fy))))
    return big.crop((x0, y0, x0 + W, y0 + H))


def preview(im, c, t=0.0):
    """Ap hieu ung dong len khung PIL (ca khung xem) tai giay t tinh tu dau clip."""
    if not active(c):
        return im
    from PIL import Image
    t = t * speed(c)
    k, a = effect_of(c), amount(c)
    mode = EFFECTS[k][1]
    im = im.convert("RGB")
    W, H = im.size
    if mode == "mix":
        full = _static_preview(k, im)
        return full if a >= .995 else Image.blend(im, full, a)
    if k == "rgb":
        d = _rgb_px(W, a, .02)
        return _img(_rgbshift(_arr(im), -d, d)) if d else im
    if k == "vhs":
        import numpy as np
        d = _rgb_px(W, a, .008) + 1
        x = _rgbshift(_arr(im), d, -d)
        n = int(round(6 + 14 * a))
        rng = np.random.default_rng(int(t * 30) & 0xFFFF)
        x = x + rng.uniform(-n, n, size=x.shape).astype("float32")
        return _hue_rotate(_img(x), 0, .75)
    if k in ("mbh", "mbv"):
        kk = 1.0 + a * 15.0
        sw, sh = (max(2, int(W / kk)), H) if k == "mbh" else (W, max(2, int(H / kk)))
        return im.resize((sw, sh), Image.BOX).resize((W, H), Image.BICUBIC)
    if k == "lbox":
        from PIL import ImageDraw
        b = int(round(H * (.04 + .12 * a)))
        out = im.copy()
        d = ImageDraw.Draw(out)
        d.rectangle((0, 0, W, b - 1), fill="black")
        d.rectangle((0, H - b, W, H), fill="black")
        return out
    if k in ("shake", "quake"):
        s, fx, fy, amp = {"shake": (1 + .08 * a, 41, 37, .9), "quake": (1 + .14 * a, 71, 63, 1.0)}[k]
        return _scaled_crop(im, s, .5 * (1 + amp * math.sin(t * fx)), .5 * (1 + amp * math.cos(t * fy)))
    if k == "glitch":
        out = _scaled_crop(im, 1.06, .5 * (1 + .9 * a * glitch_j(t)), .5)
        d = _rgb_px(W, a, .012)
        return _img(_rgbshift(_arr(out), d, -d)) if d else out
    if k in ("pulse", "heart", "zslow", "zbeat"):
        return _zoom_canvas(im, zoom_factor(k, a, t))
    if mode == "part":
        return _part_preview(im, k, a, t)
    if k in ("strobe", "strobeb", "film", "flare"):
        f = max(0.0, min(1.0, flash_factor(k, a, t)))
        col = "black" if k in ("strobeb", "film") else ("#fff2d0" if k == "flare" else "white")
        return Image.blend(im, Image.new("RGB", (W, H), col), f) if f > .001 else im
    if k == "huec":
        return _hue_rotate(im, a * 180 * t)
    if k == "bwfl":
        return _hue_rotate(im, 0, 1 - a) if (t * 2) % 1 < .5 else im
    if k == "sway":
        s = 1.1
        sw, sh = max(W, int(round(W * s))), max(H, int(round(H * s)))
        big = im.resize((sw, sh), Image.BICUBIC).rotate(-math.degrees(.07 * a * math.sin(2 * math.pi * .8 * t)), Image.BILINEAR, fillcolor="black")
        x0, y0 = (sw - W) // 2, (sh - H) // 2
        return big.crop((x0, y0, x0 + W, y0 + H))
    return im


# ---- hat roi / bay (tuyet, mua, tim...): mot tam anh trong suot lap lai, troi theo thoi gian ------------------------------

PART_SEED = {"snow": 11, "rain": 23, "bokeh": 37, "hearts": 41, "confetti": 53, "leak": 61, "stars": 71}


def _part_motion(k, w, h, T):
    """(rong, cao) tam anh va bieu thuc x, y (ffmpeg) cua lop hat. Tam anh = 2 x 2 o w x h lap kin nen troi lien mach."""
    if k == "rain":
        return 2 * w, 2 * h, f"-mod({T}*{w * .35:.2f},{w})", f"-{h}+mod({T}*{h * 2.4:.2f},{h})"
    if k == "leak":
        return 2 * w, h, f"-{w}+mod({T}*{w * .25:.2f},{w})", "0"
    sp = {"snow": .14, "bokeh": -.06, "hearts": -.16, "confetti": .22, "stars": 0.0}[k]
    if sp >= 0:
        return w, 2 * h, "0", f"-{h}+mod({T}*{h * sp:.2f},{h})" if sp else "0"
    return w, 2 * h, "0", f"-mod({T}*{h * -sp:.2f},{h})"


def _part_offset(k, W, H, T):
    if k == "rain":
        return -((T * W * .35) % W), -H + (T * H * 2.4) % H
    if k == "leak":
        return -W + (T * W * .25) % W, 0
    sp = {"snow": .14, "bokeh": -.06, "hearts": -.16, "confetti": .22, "stars": 0.0}[k]
    if sp > 0:
        return 0, -H + (T * H * sp) % H
    if sp < 0:
        return 0, -((T * H * -sp) % H)
    return 0, 0


def _heart(d, cx, cy, r, col):
    d.ellipse((cx - r, cy - r * .9, cx, cy + r * .1), fill=col)
    d.ellipse((cx, cy - r * .9, cx + r, cy + r * .1), fill=col)
    d.polygon(((cx - r * .98, cy - r * .25), (cx + r * .98, cy - r * .25), (cx, cy + r * 1.05)), fill=col)


def _wrap_blur(im, r):
    """Lam mo ma van lap lien mach (lam mo tren ban ghep 3 x 3 roi lay o giua)."""
    from PIL import Image, ImageFilter
    W, H = im.size
    big = Image.new("RGBA", (W * 3, H * 3))
    for i in range(3):
        for j in range(3):
            big.paste(im, (i * W, j * H))
    return big.filter(ImageFilter.GaussianBlur(r)).crop((W, H, 2 * W, 2 * H))


def tile(k, W, H, a):
    """O W x H trong suot (RGBA), lap lien mach theo chieu troi; vi tri hat tinh theo ti le khung nen khung xem va ban xuat giong nhau."""
    import random
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(PART_SEED[k])
    m = min(W, H)
    big = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    al = lambda v: int(max(0, min(255, v * (.35 + .65 * a))))

    def wrap(fn, x, y, ext):           # ve ca ban sao o canh doi dien de o lap lien
        for dx in (-W, 0, W):
            for dy in (-H, 0, H):
                if -ext <= x + dx <= W + ext and -ext <= y + dy <= H + ext:
                    fn(x + dx, y + dy)
    if k == "snow":
        for _ in range(int(60 + 140 * a)):
            x, y, r = rnd.random() * W, rnd.random() * H, m * (.003 + rnd.random() * .007)
            wrap(lambda X, Y: d.ellipse((X - r, Y - r, X + r, Y + r), fill=(255, 255, 255, al(230))), x, y, r)
        big = _wrap_blur(big, max(.6, m * .0015))
    elif k == "rain":
        for _ in range(int(80 + 220 * a)):
            x, y, ln = rnd.random() * W, rnd.random() * H, m * (.03 + rnd.random() * .05)
            wrap(lambda X, Y: d.line((X, Y, X - ln * .15, Y + ln), fill=(200, 215, 235, al(150)), width=max(1, int(m * .0018))), x, y, ln)
    elif k == "bokeh":
        for _ in range(int(14 + 22 * a)):
            x, y, r = rnd.random() * W, rnd.random() * H, m * (.02 + rnd.random() * .05)
            col = rnd.choice(((255, 214, 150), (255, 180, 200), (190, 220, 255), (255, 255, 220)))
            wrap(lambda X, Y: d.ellipse((X - r, Y - r, X + r, Y + r), fill=col + (al(110),)), x, y, r)
        big = _wrap_blur(big, max(1., m * .006))
    elif k == "hearts":
        for _ in range(int(10 + 22 * a)):
            x, y, r = rnd.random() * W, rnd.random() * H, m * (.015 + rnd.random() * .025)
            col = rnd.choice(((255, 70, 110), (255, 120, 160), (255, 40, 80)))
            wrap(lambda X, Y: _heart(d, X, Y, r, col + (al(220),)), x, y, r * 1.2)
    elif k == "confetti":
        for _ in range(int(50 + 120 * a)):
            x, y, s = rnd.random() * W, rnd.random() * H, m * (.006 + rnd.random() * .01)
            col = rnd.choice(((255, 80, 80), (255, 210, 60), (80, 200, 255), (120, 230, 120), (220, 120, 255)))
            ang = rnd.random() * math.pi
            pts = lambda X, Y: [(X + s * math.cos(ang + q) * (1.8 if i % 2 == 0 else 1), Y + s * math.sin(ang + q) * (1.8 if i % 2 == 0 else 1))
                                for i, q in enumerate((0, math.pi / 2, math.pi, 3 * math.pi / 2))]
            wrap(lambda X, Y: d.polygon(pts(X, Y), fill=col + (al(235),)), x, y, s * 2)
    elif k == "leak":
        for cx, cy, r, col in ((.3, .25, .55, (255, 150, 60)), (.75, .7, .45, (255, 90, 120)), (.55, .1, .3, (255, 220, 140))):
            X, Y, R = cx * W, cy * H, r * m
            wrap(lambda A, B: d.ellipse((A - R, B - R, A + R, B + R), fill=col + (al(90),)), X, Y, R)
        big = _wrap_blur(big, max(2., m * .08))
    elif k == "stars":
        for _ in range(int(25 + 45 * a)):
            x, y, r = rnd.random() * W, rnd.random() * H, m * (.004 + rnd.random() * .01)
            pts = [(x + (r if i % 2 == 0 else r * .3) * math.cos(i * math.pi / 4), y + (r if i % 2 == 0 else r * .3) * math.sin(i * math.pi / 4)) for i in range(8)]
            d.polygon(pts, fill=(255, 250, 210, al(230)))
    return big


@lru_cache(maxsize=6)
def texture(k, w, h, a):
    """Tam anh lop hat (RGBA) ghep 2 x 2 (hoac 2 x 1) o tile() theo _part_motion."""
    from PIL import Image
    tw, th, _, _ = _part_motion(k, w, h, "0")
    one = tile(k, w, h, a)
    out = Image.new("RGBA", (tw, th))
    for x in range(0, tw, w):
        for y in range(0, th, h):
            out.paste(one, (x, y))
    return out


def texture_file(k, w, h, a, folder=None):
    """Ten tep tam anh trong thu muc xuat (ffmpeg chay trong thu muc do nen chi can ten, khong lo ky tu dac biet cua duong dan)."""
    import os
    name = "vfx_%s_%dx%d_%d.png" % (k, w, h, int(round(a * 100)))
    if folder is not None:
        p = os.path.join(str(folder), name)
        if not os.path.exists(p):
            texture(k, w, h, a).save(p)
    return name


def _part_preview(im, k, a, t):
    from PIL import Image
    W, H = im.size
    tex = texture(k, W, H, a)
    x, y = _part_offset(k, W, H, t)
    base = im.convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(tex, (int(round(x)), int(round(y))))
    return Image.alpha_composite(base, layer).convert("RGB")


# ---- chuyen canh vao ------------------------------------------------------------------------------------------------------------

def out_clip(c):
    """Clip gia de dung lai cong thuc chuyen canh vao cho HOAT ANH RA (kieu CapCut «Ra»): tro / trod -> tr / trd."""
    k = c.get("tro")
    if k not in TRANS_LEN or c.get("gap"):
        return None
    d = dict(c, tr=k)
    d.pop("trd", None)
    if c.get("trod") is not None:
        d["trd"] = c["trod"]
    return d


def trans_out_ffmpeg(c, w, h, lo=0.0, tag="0", whole=None):
    """Hoat anh ra o cuoi clip: cung cong thuc voi chuyen canh vao nhung thoi gian dem nguoc tu cuoi clip."""
    c2 = out_clip(c)
    if c2 is None or not whole:
        return ""
    k = c2["tr"]
    d = trans_len(c2)
    if k in OLD_TRANS:
        st = float(whole) - d - float(lo)
        return f",fade=t=out:st={max(0.0, st):.4f}:d={d:.4f}:color={'white' if k == 'flash' else 'black'}"
    return trans_ffmpeg(c2, w, h, lo, "o" + str(tag), rev=float(whole))


def trans_out_preview(im, c, sec, whole):
    c2 = out_clip(c)
    if c2 is None:
        return im
    left = float(whole) - float(sec)
    if c2["tr"] in OLD_TRANS:
        d = trans_len(c2)
        a = max(0.0, min(1.0, 1 - left / d))
        if a <= 0:
            return im
        from PIL import Image
        im = im.convert("RGB")
        return Image.blend(im, Image.new("RGB", im.size, (255, 255, 255) if c2["tr"] == "flash" else (0, 0, 0)), a)
    return trans_preview(im, c2, left)


def trans_ffmpeg(c, w, h, lo=0.0, tag="0", rev=None):
    """',...' chuyen canh vao kieu moi (khong gom flash / black cu); '' neu khong co. rev = do dai clip: dem thoi gian nguoc tu cuoi (hoat anh ra)."""
    k = trans_of(c)
    if not k or k in OLD_TRANS:
        return ""
    d = trans_len(c)
    L = "tx%s" % tag
    T = "(t+%s)" % _f(lo) if rev is None else "(%s-(t+%s))" % (_f(rev), _f(lo))
    p = f"min(1,max(0,{T}/{d:.4f}))"
    e = f"pow(1-{p},2)"
    if k == "zin":
        return "," + _zoomer(w, h, f"1+0.6*{e}", L)
    if k == "zout":
        return "," + _zoomer(w, h, f"max(0.05,1-0.6*{e})", L)
    if k in ("sl", "sr", "su", "sd"):
        x, y = {"sl": (f"-W*{e}", "0"), "sr": (f"W*{e}", "0"), "su": ("0", f"-H*{e}"), "sd": ("0", f"H*{e}")}[k]
        return (f",split[{L}a][{L}b];[{L}a]drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill[{L}k];"
                f"[{L}k][{L}b]overlay=x='{x}':y='{y}':eval=frame:format=yuv420")
    if k in ("wl", "wr", "wu", "wd"):
        q = f"(1-{e})"
        x, y = {"wl": (f"W*{q}", "0"), "wr": (f"-W*{q}", "0"), "wu": ("0", f"H*{q}"), "wd": ("0", f"-H*{q}")}[k]
        return (f",split[{L}a][{L}b];[{L}b]drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill[{L}k];"
                f"[{L}a][{L}k]overlay=x='{x}':y='{y}':eval=frame:format=yuv420")
    if k in ("spin", "spinr"):
        return f",rotate=a='{'-' if k == 'spin' else ''}2*PI*{e}':fillcolor=black:bilinear=1"
    if k in ("shk", "glit"):
        sw, sh = _even(w * 1.1), _even(h * 1.1)
        xs = f"(iw-ow)/2*(1+{e}*sin({T}*53))" if k == "shk" else f"(iw-ow)/2*(1+{e}*{_glitch_j(T)})"
        ys = f"(ih-oh)/2*(1+{e}*cos({T}*47))" if k == "shk" else "(ih-oh)/2"
        return (f",split[{L}a][{L}b];[{L}b]scale={sw}:{sh}:flags=bicubic,"
                f"crop={w}:{h}:x='{xs}':y='{ys}',setsar=1[{L}s];"
                f"[{L}a][{L}s]overlay=0:0:enable='lt({T},{d:.4f})':format=yuv420")
    BT = "(T+%s)" % _f(lo) if rev is None else "(%s-(T+%s))" % (_f(rev), _f(lo))
    be = f"pow(max(0,1-{BT}/{d:.4f}),2)"
    if k in ("fade", "wfade"):
        col = "black" if k == "fade" else "white"
        lin = f"max(0,1-{BT}/{d:.4f})"
        return (f",split[{L}a][{L}b];[{L}b]drawbox=x=0:y=0:w=iw:h=ih:color={col}:t=fill[{L}c];"
                f"[{L}a][{L}c]blend=all_expr='A+(B-A)*{lin}'")
    if k == "strb":
        return (f",split[{L}a][{L}b];[{L}b]drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill[{L}c];"
                f"[{L}a][{L}c]blend=all_expr='A+(B-A)*{be}*pow(abs(cos(2*PI*{BT}*6)),2)'")
    other = {"blr": "boxblur=%d:2" % max(2, min(w, h) // 30), "gry": "hue=s=0", "ngi": "negate",
             "mblr": "scale=%d:%d:flags=area,scale=%d:%d:flags=bicubic" % (max(2, w // 14), h, w, h)}[k]
    return f",split[{L}a][{L}b];[{L}b]{other}[{L}c];[{L}a][{L}c]blend=all_expr='A+(B-A)*{be}'"


def trans_preview(im, c, sec):
    """Khung xem cua chuyen canh vao kieu moi tai giay `sec` tinh tu dau clip."""
    k = trans_of(c)
    if not k or k in OLD_TRANS:
        return im
    d = trans_len(c)
    p = max(0.0, min(1.0, float(sec) / d))
    if p >= 1.0:
        return im
    from PIL import Image, ImageFilter
    im = im.convert("RGB")
    W, H = im.size
    e = (1 - p) ** 2
    if k == "zin":
        return _zoom_canvas(im, 1 + .6 * e)
    if k == "zout":
        return _zoom_canvas(im, max(.05, 1 - .6 * e))
    if k in ("sl", "sr", "su", "sd"):
        out = Image.new("RGB", (W, H))
        out.paste(im, {"sl": (int(round(-W * e)), 0), "sr": (int(round(W * e)), 0), "su": (0, int(round(-H * e))), "sd": (0, int(round(H * e)))}[k])
        return out
    if k in ("wl", "wr", "wu", "wd"):
        q = 1 - e
        out = im.copy()
        black = Image.new("RGB", (W, H))
        out.paste(black, {"wl": (int(round(W * q)), 0), "wr": (int(round(-W * q)), 0), "wu": (0, int(round(H * q))), "wd": (0, int(round(-H * q)))}[k])
        return out
    if k in ("spin", "spinr"):
        return im.rotate((1 if k == "spin" else -1) * math.degrees(2 * math.pi * e), Image.BILINEAR, fillcolor="black")
    if k == "shk":
        return _scaled_crop(im, 1.1, .5 * (1 + e * math.sin(sec * 53)), .5 * (1 + e * math.cos(sec * 47)))
    if k == "glit":
        return _scaled_crop(im, 1.1, .5 * (1 + e * glitch_j(sec)), .5)
    if k == "strb":
        return Image.blend(im, Image.new("RGB", (W, H), "white"), max(0.0, min(1.0, e * abs(math.cos(2 * math.pi * sec * 6)) ** 2)))
    if k in ("fade", "wfade"):
        return Image.blend(im, Image.new("RGB", (W, H), "black" if k == "fade" else "white"), 1 - p)
    if k == "blr":
        r = max(2, min(W, H) // 30)
        other = im.filter(ImageFilter.BoxBlur(r)).filter(ImageFilter.BoxBlur(r))
    elif k == "gry":
        other = _hue_rotate(im, 0, 0)
    elif k == "mblr":
        other = im.resize((max(2, W // 14), H), Image.BOX).resize((W, H), Image.BICUBIC)
    else:
        from PIL import ImageOps
        other = ImageOps.invert(im)
    return Image.blend(im, other, e)


# ---- o nhap cua bang thuoc tinh ----------------------------------------------------------------------------------------------

SPEED_MIN, SPEED_MAX = .2, 3.0


def speed(c):
    """Toc do chay cua hieu ung dong (1 = mac dinh): rung, nhap nhay, tuyet roi, doi mau... nhanh / cham theo."""
    try:
        v = float(c.get("vfxs", 1) or 1)
    except (TypeError, ValueError):
        v = 1.0
    return max(SPEED_MIN, min(SPEED_MAX, v)) if v == v else 1.0


def field_values(c):
    k = c.get("vfx") if c.get("vfx") in EFFECTS else None
    t = c.get("tr") if c.get("tr") in TRANS_LEN else None
    return {"adj_vfx": NAME_OF.get(k, NONE), "adj_vfxa": "%g" % round(amount(c) * 100 if k else DEFAULT_AMOUNT, 1), "adj_vfxs": "%g" % round(speed(c) if k else 1.0, 2),
            "adj_tr": TRANS_NAME.get(t, NONE), "adj_trd": "%g" % round(trans_len(c, t) if t else .5, 2)}


def apply_fields(new, f):
    """Doc o nhap (vfx, vfxa, tr, trd) vao dict `new` (gia tri None = bo khoa). Nem ValueError tieng Viet neu sai."""
    name = str(f.get("vfx") or NONE).strip()
    if name != NONE and name not in ID_OF:
        raise ValueError("Hiệu ứng động không có trong danh sách.")
    new["vfx"] = ID_OF.get(name)
    raw = str(f.get("vfxa") if f.get("vfxa") is not None else "").strip().replace(",", ".")
    try:
        a = float(raw) if raw else DEFAULT_AMOUNT
    except ValueError:
        raise ValueError("Cường độ hiệu ứng phải là số.")
    if not 0 <= a <= 100:
        raise ValueError("Cường độ hiệu ứng từ 0 đến 100.")
    new["vfxa"] = round(a, 1) if new["vfx"] and abs(a - DEFAULT_AMOUNT) >= .05 else None
    if "vfxs" in f:
        raw = str(f.get("vfxs") if f.get("vfxs") is not None else "").strip().replace(",", ".")
        try:
            sv = float(raw) if raw else 1.0
        except ValueError:
            raise ValueError("Tốc độ hiệu ứng phải là số.")
        if not SPEED_MIN - 1e-9 <= sv <= SPEED_MAX + 1e-9:
            raise ValueError("Tốc độ hiệu ứng từ %g đến %g×." % (SPEED_MIN, SPEED_MAX))
        new["vfxs"] = round(sv, 2) if new["vfx"] and abs(sv - 1) >= .005 else None
    tname = str(f.get("tr") or NONE).strip()
    if tname != NONE and tname not in TRANS_ID:
        raise ValueError("Chuyển cảnh không có trong danh sách.")
    new["tr"] = TRANS_ID.get(tname)
    raw = str(f.get("trd") if f.get("trd") is not None else "").strip().replace(",", ".")
    try:
        d = float(raw) if raw else None
    except ValueError:
        raise ValueError("Thời lượng chuyển cảnh phải là số.")
    if d is not None and not TRD_MIN - 1e-9 <= d <= TRD_MAX + 1e-9:
        raise ValueError("Thời lượng chuyển cảnh từ %g đến %g giây." % (TRD_MIN, TRD_MAX))
    new["trd"] = round(d, 2) if new["tr"] and d is not None and abs(d - TRANS_LEN[new["tr"]]) >= .005 else None
    return new


def describe(c):
    out = []
    if active(c):
        out.append(NAME_OF[effect_of(c)])
    if trans_of(c):
        out.append(TRANS_NAME[trans_of(c)])
    return out
