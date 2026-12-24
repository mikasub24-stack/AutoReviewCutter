# -*- coding: utf-8 -*-
"""Hinh dong mau tren tung o hoat anh chu (kieu CapCut): moi o mot GIF nho do CHINH ham xuat (edit_render.render) tao ra,
nen mau giong het ban xuat. Tao san luc build (python edit_tilesamples.py <ffmpeg>) vao edit_assets/tiles; thieu tep nao thi
tao ngam tren may khi mo tab, mot tep mot luc, luu o ~/AutoStudioData/edit_tiles (nhe cho may 4 GB)."""
import hashlib, os, shutil, sys, tempfile
from pathlib import Path

VERSION = "t3"
W, H = 72, 40                 # kich thuoc o (px)
FPS = 10
_SIZE = "192 × 108"
TEXT = "Chữ chạy"


def _key(field, name):
    return hashlib.md5(("%s|%s|%s" % (VERSION, field, name)).encode("utf-8")).hexdigest()[:16]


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
    """Anh mau tu ve (troi, mat troi, doi, nguoi) cho o hieu ung video / chuyen canh; tint 1 = canh thu hai (chuyen canh)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (192, 108))
    d = ImageDraw.Draw(im)
    top, bot = ((40, 110, 200), (250, 180, 120)) if not tint else ((30, 40, 90), (200, 80, 140))
    for y in range(108):
        f = y / 107.
        d.line((0, y, 191, y), fill=tuple(int(a + (b - a) * f) for a, b in zip(top, bot)))
    d.ellipse((128, 14, 162, 48), fill=(255, 236, 150) if not tint else (240, 240, 255))
    d.polygon([(0, 108), (0, 70), (40, 52), (84, 74), (130, 56), (192, 80), (192, 108)], fill=(40, 120, 70) if not tint else (60, 40, 90))
    d.polygon([(0, 108), (0, 88), (60, 78), (120, 92), (192, 84), (192, 108)], fill=(25, 85, 50) if not tint else (40, 25, 60))
    d.ellipse((52, 60, 64, 72), fill=(250, 210, 170))
    d.rectangle((54, 72, 62, 92), fill=(220, 60, 60) if not tint else (60, 200, 220))
    im.save(path)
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
