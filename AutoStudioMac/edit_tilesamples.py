# -*- coding: utf-8 -*-
"""Hinh dong mau tren tung o hoat anh chu (kieu CapCut): moi o mot GIF nho do CHINH ham xuat (edit_render.render) tao ra,
nen mau giong het ban xuat. Tao san luc build (python edit_tilesamples.py <ffmpeg>) vao edit_assets/tiles; thieu tep nao thi
tao ngam tren may khi mo tab, mot tep mot luc, luu o ~/AutoStudioData/edit_tiles (nhe cho may 4 GB)."""
import hashlib, os, shutil, sys, tempfile
from pathlib import Path

VERSION = "t3"
SCENE_VERSION = "p1"
W, H = 72, 40                 # kich thuoc o (px)
FPS = 10
_SIZE = "192 × 108"
TEXT = "Chữ chạy"


def _key(field, name):
    ver = SCENE_VERSION if field in ("vfx", "tr") else VERSION      # doi nhan vat trong anh mau -> tao lai o hieu ung / chuyen canh
    return hashlib.md5(("%s|%s|%s" % (ver, field, name)).encode("utf-8")).hexdigest()[:16]


def bundled_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return Path(base) / "edit_assets" / "tiles"


def cache_dir():
    d = Path(os.path.expanduser("~")) / "AutoStudioData" / "edit_tiles"
    d.mkdir(parents=True, exist_ok=True)
    return d


def find(field, name):
    """Duong dan GIF mau da co (ban kem app hoac ban da tao tren may), None neu chua co."""
    k = _key(field, name) + ".png"
    for d in (bundled_dir(), cache_dir()):
        p = d / k
        if p.is_file() and p.stat().st_size > 100:
            return p
    return None


def _layer(field, name):
    import edit_render as R
    dur = 2.4 if field == "anim_loop" else 1.6
    lay = dict(kind="text", text=TEXT, start=0., end=dur, x=.5, y=.5, size=.42, font="Be Vietnam Pro",
               font_file="@Be Vietnam Pro", look=R.LOOKS[0])
    lay[field] = name
    return lay, dur


def scene(path, tint=0):
    """Anh mau tu ve cho o hieu ung video / chuyen canh / bo loc: mot nhan vat nguoi ro mat (nua than tren) truoc canh
    nhieu mau, de thay ro hieu ung lam gi voi nguoi. tint 1 = nhan vat va canh thu hai (chuyen canh). Ve 4x roi thu nho cho min."""
    from PIL import Image, ImageDraw
    k = 4
    im = Image.new("RGB", (192 * k, 108 * k))
    d = ImageDraw.Draw(im)
    box = lambda x0, y0, x1, y1: (x0 * k, y0 * k, x1 * k, y1 * k)
    pts = lambda *p: [(x * k, y * k) for x, y in p]
    oval = lambda b, c: d.ellipse(box(*b), fill=c)
    top, bot = ((64, 150, 235), (255, 196, 140)) if not tint else ((38, 36, 96), (214, 84, 148))
    for y in range(108 * k):
        f = y / (108 * k - 1.)
        d.line((0, y, 192 * k, y), fill=tuple(int(a + (b - a) * f) for a, b in zip(top, bot)))
    oval((146, 10, 174, 38), (255, 232, 130) if not tint else (236, 236, 255))
    for x, w, h, c in ((4, 22, 46, 0), (28, 16, 32, 1), (138, 18, 40, 1), (160, 26, 54, 0)):          # nha phia sau: co net doc / ngang cho hieu ung lo ro
        col = ((66, 104, 150), (88, 128, 168))[c] if not tint else ((52, 40, 92), (74, 54, 112))[c]
        d.rectangle(box(x, 92 - h, x + w, 92), fill=col)
        for wy in range(92 - h + 4, 88, 9):
            for wx in range(x + 3, x + w - 3, 7):
                d.rectangle(box(wx, wy, wx + 3, wy + 4), fill=(255, 226, 140) if tint else (214, 236, 255))
    d.rectangle(box(0, 90, 192, 108), fill=(70, 150, 92) if not tint else (44, 30, 70))
    skin, shade = ((255, 208, 170), (232, 170, 134)) if not tint else ((214, 150, 112), (184, 118, 86))
    hair = (78, 46, 34) if not tint else (30, 22, 40)
    cloth, cloth2 = ((226, 64, 72), (255, 255, 255)) if not tint else ((40, 186, 196), (250, 214, 80))
    cx = 92
    if tint:                                                                                            # nhan vat thu hai: toc dai
        d.rounded_rectangle(box(cx - 30, 16, cx + 30, 82), radius=26 * k, fill=hair)
    d.rounded_rectangle(box(cx - 44, 77, cx + 44, 132), radius=26 * k, fill=cloth)                      # vai, than
    d.rectangle(box(cx - 9, 62, cx + 9, 82), fill=shade)                                               # co
    d.polygon(pts((cx - 14, 76), (cx, 92), (cx + 14, 76)), fill=skin)
    d.line(pts((cx - 16, 76), (cx, 94), (cx + 16, 76)), fill=cloth2, width=4 * k, joint="curve")        # co ao
    oval((cx - 29, 38, cx - 19, 52), skin); oval((cx + 19, 38, cx + 29, 52), skin)                     # tai
    oval((cx - 24, 15, cx + 24, 71), skin)                                                             # mat
    d.pieslice(box(cx - 27, 9, cx + 27, 61), 180, 360, fill=hair)                                       # toc
    d.polygon(pts((cx - 27, 35), (cx - 22, 47), (cx - 18, 30), (cx - 4, 33), (cx + 14, 26), (cx + 22, 31), (cx + 24, 47), (cx + 27, 35), (cx + 14, 19), (cx - 12, 20)), fill=hair)
    for ex in (cx - 10, cx + 10):
        oval((ex - 5, 40, ex + 5, 49), (255, 255, 255))
        oval((ex - 2.6, 41.4, ex + 2.6, 48.2), (40, 28, 30))
        oval((ex - .4, 42.4, ex + 1.6, 44.4), (255, 255, 255))
        d.line(pts((ex - 6, 36.8), (ex, 35.8), (ex + 6, 36.8)), fill=hair, width=2 * k, joint="curve")
    d.line(pts((cx, 47), (cx - 2, 54), (cx + 1.5, 54.5)), fill=shade, width=int(1.4 * k), joint="curve")   # mui
    oval((cx - 20, 50, cx - 11, 56), (255, 160, 150) if not tint else (208, 108, 100))                  # ma hong
    oval((cx + 11, 50, cx + 20, 56), (255, 160, 150) if not tint else (208, 108, 100))
    d.chord(box(cx - 10, 49, cx + 10, 65), 15, 165, fill=(160, 40, 60))                                 # mieng cuoi
    d.chord(box(cx - 8, 56, cx + 8, 63), 0, 180, fill=(255, 122, 130))
    d.line(pts((cx + 36, 92), (cx + 52, 70)), fill=cloth, width=13 * k)                                 # tay vay
    oval((cx + 45, 55, cx + 61, 72), skin)
    for i, (fx, fy) in enumerate(((47, 51), (52, 49), (57, 51), (61, 55))):
        d.line(pts((cx + 53, 66), (cx + fx, fy)), fill=skin, width=int(3.6 * k))
        oval((cx + fx - 1.8, fy - 1.8, cx + fx + 1.8, fy + 1.8), skin)
    im.resize((192, 108), Image.LANCZOS).save(path)
    return path


def make(ff, field, name, dest=None):
    """Tao GIF mau cho mot hoat anh chu / hieu ung video / chuyen canh bang ham xuat that. Tra ve duong dan."""
    import subprocess
    from PIL import Image
    import edit_render as R
    dest = Path(dest or cache_dir()) / (_key(field, name) + ".png")
    tmp = Path(tempfile.mkdtemp(prefix="tile-"))
    added = _SIZE not in R.SIZES
    try:
        if added:
            R.SIZES[_SIZE] = (192, 108)
        bg = tmp / "bg.png"
        if field == "vfx":
            scene(bg)
            dur = 2.0
            p = dict(clips=[dict(path=str(bg), **{"in": 0., "out": dur}, max=3600., audio=False, vfx=name)], audio=[], layers=[],
                     size=_SIZE, fps=25, source_gain=0)
        elif field == "tr":
            scene(bg)
            b2 = scene(tmp / "b2.png", 1)
            dur = 2.0
            p = dict(clips=[dict(path=str(bg), **{"in": 0., "out": .6}, max=3600., audio=False),
                            dict(path=str(b2), **{"in": 0., "out": 1.4}, max=3600., audio=False, tr=name, trd=.8)],
                     audio=[], layers=[], size=_SIZE, fps=25, source_gain=0)
        else:
            Image.new("RGB", (192, 108), (30, 34, 46)).save(bg)
            lay, dur = _layer(field, name)
            p = dict(clips=[dict(path=str(bg), **{"in": 0., "out": dur}, max=3600., audio=False)], audio=[], layers=[lay],
                     size=_SIZE, fps=25, source_gain=0)
        out = tmp / "s.mp4"
        R.render(ff, p, out, auto=False)
        subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", str(out), "-vf", "fps=%d" % FPS,
                        str(tmp / "f%03d.png")], check=True, stdin=subprocess.DEVNULL, capture_output=True,
                       creationflags=getattr(R, "NOWIN", 0))
        box = (24, 14, 168, 94) if field not in ("vfx", "tr") else (0, 0, 192, 108)
        frames = [Image.open(f).convert("RGB").crop(box).resize((W, H), Image.LANCZOS) for f in sorted(tmp.glob("f*.png"))]
        if not frames:
            raise ValueError("không có khung hình")
        if field in ("anim_in", "tr"):
            frames += [frames[-1]] * 4
        from PIL import ImageChops, PngImagePlugin
        seq = []                                         # gop khung giong nhau lien tiep, giu thoi gian
        for f in frames:
            if seq and not ImageChops.difference(seq[-1][0], f).getbbox():
                seq[-1][1] += int(1000 / FPS)
            else:
                seq.append([f, int(1000 / FPS)])
        strip = Image.new("RGB", (W * len(seq), H))
        for i, (f, _) in enumerate(seq):
            strip.paste(f, (i * W, 0))
        info = PngImagePlugin.PngInfo()
        info.add_text("ms", ",".join(str(ms) for _, ms in seq))
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(".part")
        strip.save(part, format="PNG", pnginfo=info, optimize=True)
        os.replace(part, dest)
        return dest
    finally:
        if added:
            R.SIZES.pop(_SIZE, None)
        shutil.rmtree(tmp, ignore_errors=True)


def all_items():
    import edit_render as R
    out = []
    import edit_vfx as V
    for field, names in (("anim_in", R.TEXT_ENTER), ("anim_loop", R.TEXT_LOOP), ("anim_out", R.TEXT_EXIT)):
        out += [(field, n) for n in names if n != "Không"]
    out += [("vfx", k) for k in V.EFFECTS]
    out += [("tr", k) for k in V.TRANS_LEN]
    return out


def frames(path):
    """[(khung PIL RGB, so ms hien)] cua anh mau (dai khung ngang, thoi gian moi khung ghi trong tep)."""
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        ms = [int(x) for x in str(im.text.get("ms", "")).split(",") if x.strip().isdigit()]
        n = max(1, im.width // W)
        ms = (ms + [100] * n)[:n]
        rgb = im.convert("RGB")
        return [(rgb.crop((i * W, 0, (i + 1) * W, H)), ms[i]) for i in range(n)]


if __name__ == "__main__":
    ff = sys.argv[1] if len(sys.argv) > 1 else shutil.which("ffmpeg")
    dest = bundled_dir()
    dest.mkdir(parents=True, exist_ok=True)
    keep = set()
    for field, name in all_items():
        p = make(ff, field, name, dest)
        keep.add(p.name)
        print(field, name, p.stat().st_size)
    for old in dest.glob("*.png"):
        if old.name not in keep:
            old.unlink()
