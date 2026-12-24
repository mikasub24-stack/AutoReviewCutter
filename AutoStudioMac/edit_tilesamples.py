# -*- coding: utf-8 -*-
"""Hinh dong mau tren tung o hoat anh chu (kieu CapCut): moi o mot GIF nho do CHINH ham xuat (edit_render.render) tao ra,
nen mau giong het ban xuat. Tao san luc build (python edit_tilesamples.py <ffmpeg>) vao edit_assets/tiles; thieu tep nao thi
tao ngam tren may khi mo tab, mot tep mot luc, luu o ~/AutoStudioData/edit_tiles (nhe cho may 4 GB)."""
import hashlib, os, shutil, sys, tempfile
from pathlib import Path

VERSION = "t2"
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
    k = _key(field, name) + ".gif"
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


def make(ff, field, name, dest=None):
    """Tao GIF mau cho mot hoat anh chu bang ham xuat that. Tra ve duong dan."""
    import subprocess
    from PIL import Image
    import edit_render as R
    dest = Path(dest or cache_dir()) / (_key(field, name) + ".gif")
    tmp = Path(tempfile.mkdtemp(prefix="tile-"))
    added = _SIZE not in R.SIZES
    try:
        if added:
            R.SIZES[_SIZE] = (192, 108)
        bg = tmp / "bg.png"
        Image.new("RGB", (192, 108), (30, 34, 46)).save(bg)
        lay, dur = _layer(field, name)
        p = dict(clips=[dict(path=str(bg), **{"in": 0., "out": dur}, max=3600., audio=False)], audio=[], layers=[lay],
                 size=_SIZE, fps=25, source_gain=0)
        out = tmp / "s.mp4"
        R.render(ff, p, out, auto=False)
        subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-i", str(out), "-vf", "fps=%d" % FPS,
                        str(tmp / "f%03d.png")], check=True, stdin=subprocess.DEVNULL, capture_output=True,
                       creationflags=getattr(R, "NOWIN", 0))
        frames = [Image.open(f).convert("RGB").crop((24, 14, 168, 94)).resize((W, H), Image.LANCZOS) for f in sorted(tmp.glob("f*.png"))]
        if not frames:
            raise ValueError("không có khung hình")
        frames += [frames[-1]] * 4 if field != "anim_out" else [frames[0].point(lambda v: 0)] * 0
        pal = [f.quantize(colors=96, method=Image.Quantize.MEDIANCUT) for f in frames]
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_suffix(".part")
        pal[0].save(part, format="GIF", save_all=True, append_images=pal[1:], duration=int(1000 / FPS), loop=0, optimize=True)
        os.replace(part, dest)
        return dest
    finally:
        if added:
            R.SIZES.pop(_SIZE, None)
        shutil.rmtree(tmp, ignore_errors=True)


def all_items():
    import edit_render as R
    out = []
    for field, names in (("anim_in", R.TEXT_ENTER), ("anim_loop", R.TEXT_LOOP), ("anim_out", R.TEXT_EXIT)):
        out += [(field, n) for n in names if n != "Không"]
    return out


def frames(path):
    """[(khung PIL RGB, so ms hien)] cua GIF mau (khung giong nhau lien tiep da gop, giu thoi gian)."""
    from PIL import Image, ImageSequence
    with Image.open(path) as im:
        return [(f.convert("RGB"), int(f.info.get("duration", 100) or 100)) for f in ImageSequence.Iterator(im)]


if __name__ == "__main__":
    ff = sys.argv[1] if len(sys.argv) > 1 else shutil.which("ffmpeg")
    dest = bundled_dir()
    dest.mkdir(parents=True, exist_ok=True)
    keep = set()
    for field, name in all_items():
        p = make(ff, field, name, dest)
        keep.add(p.name)
        print(field, name, p.stat().st_size)
    for old in dest.glob("*.gif"):
        if old.name not in keep:
            old.unlink()
