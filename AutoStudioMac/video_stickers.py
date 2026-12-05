"""Tach nhan dan DONG tu video nen den (kieu goi nhan dan "Like / Subscribe" tren nen den).

Moi nhan dan -> 1 file APNG trong suot giu nguyen chuyen dong; Edit them nhu GIF/APNG (lap lai khi xuat).
Cach lam: doc tung khung, coi diem sang la noi dung, tach thanh cac doan o cho nen den hoan toan
hoac noi dung doi han sang nhan dan khac, bo nen den bang cach "gỡ nền đen" (alpha = do sang, mau chia lai),
vung den nam KIN trong hinh (vien den, chu den) duoc giu dac chu khong bi tro thanh trong suot.
Video da co kenh trong suot (webm/mov alpha) thi dung luon kenh do.
"""
import os
import re
import subprocess
import threading
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import edit_render as R

THR = 24               # sang hon muc nay moi tinh la noi dung (nen den that ~0, nhieu nen HEVC/H264 < 10)
BLANK = 20             # khung co it hon so diem nay = khung trong
MIN_FRAMES = 6         # doan ngan hon (~0,2 giay) bo di: la nhap nhay, khong phai nhan dan
MAX_SIDE = 1920
PAD = 8


class Cancelled(Exception):
    pass


def probe(ff, path):
    msg = R.shell(ff, ["-hide_banner", "-i", os.fspath(path)], timeout=30).stderr.decode("utf-8", "replace")
    stream = re.search(r"Stream .*Video: [^\r\n]+", msg)
    if not stream:
        raise ValueError("Không thấy hình trong tệp: " + Path(path).name)
    info = R.probe(ff, path)
    w, h = info["size"] or (0, 0)
    if not w or not h:
        raise ValueError("Không đọc được kích thước video.")
    rot = re.search(r"rotation of (-?\d+(?:\.\d+)?) degrees", msg)
    if rot and abs(round(float(rot.group(1)) / 90)) % 2:
        w, h = h, w
    fps = re.search(r"(\d+(?:\.\d+)?) fps", stream.group())
    fps = float(fps.group(1)) if fps else 30.
    alpha = bool(re.search(r"\b(yuva\w*|rgba|bgra|argb|abgr|gbrap\w*|ya8)\b", stream.group()))
    k = min(1., MAX_SIDE / max(w, h))
    return dict(size=(max(2, int(w * k)), max(2, int(h * k))), fps=min(max(fps, 1.), 120.), alpha=alpha, dur=info["dur"])


def _frames(ff, path, size, alpha, cancel):
    w, h = size
    n = 4 if alpha else 3
    cmd = [ff, "-v", "error", "-i", os.fspath(path), "-an", "-vf", "scale=%d:%d" % (w, h), "-f", "rawvideo", "-pix_fmt", "rgba" if alpha else "rgb24", "-"]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=getattr(R, "NOWIN", 0))
    try:
        while True:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            b = p.stdout.read(w * h * n)
            if len(b) < w * h * n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, n)
    finally:
        p.kill()
        p.stdout.close()
        p.wait()


def _fg(frame, alpha):
    if alpha:
        return frame[..., 3] > 8
    return frame.max(axis=2) > THR


def analyze(ff, path, info, cancel=None, progress=None):
    """Mot luot doc: moi khung -> (so diem, hop, mau trung binh); tra ve danh sach doan [(dau, cuoi)] (cuoi tinh ca)."""
    w, h = info["size"]
    rows, prev = [], None
    total = max(1, int(info["dur"] * info["fps"]))
    for i, fr in enumerate(_frames(ff, path, info["size"], info["alpha"], cancel)):
        fg = _fg(fr, info["alpha"])
        n = int(fg.sum())
        if n <= BLANK:
            rows.append(None)
            prev = None
        else:
            cols = np.flatnonzero(fg.any(axis=0))
            rws = np.flatnonzero(fg.any(axis=1))
            box = (int(cols[0]), int(rws[0]), int(cols[-1]) + 1, int(rws[-1]) + 1)
            mean = fr[fg][:, :3].astype(np.float32).mean(axis=0)
            iou = 1.
            if prev is not None:
                union = int(np.logical_or(prev, fg).sum())
                iou = float(np.logical_and(prev, fg).sum()) / union if union else 1.
            rows.append(dict(n=n, box=box, mean=mean, iou=iou))
            prev = fg
        if progress and i % 8 == 0:
            progress(min(45., 45. * i / total), "Đang dò các nhãn dán trong video…")
    return split(rows)


def jump(a, b):
    """Hai khung lien tiep co phai hai nhan dan khac nhau khong."""
    if a["n"] > 5000:
        r = b["n"] / a["n"]
        if r > 2.5 or r < .4:
            return True
    if a["n"] > 1500 and b["iou"] < .12:
        return True
    if a["n"] > 1500 and b["n"] > 1500 and float(np.abs(a["mean"] - b["mean"]).sum()) > 90.:
        return True
    return False


def split(rows):
    segs, start = [], None
    for i, r in enumerate(rows):
        if r is None:
            if start is not None:
                segs.append((start, i - 1))
                start = None
            continue
        if start is None:
            start = i
        elif jump(rows[i - 1], r):
            segs.append((start, i - 1))
            start = i
    if start is not None:
        segs.append((start, len(rows) - 1))
    keep = []
    for a, b in segs:
        if b - a + 1 < MIN_FRAMES:
            continue
        if max(rows[i]["n"] for i in range(a, b + 1)) < 400:
            continue
        keep.append((a, b, union_box(rows[a:b + 1])))
    return keep


def union_box(rows):
    x0 = min(r["box"][0] for r in rows)
    y0 = min(r["box"][1] for r in rows)
    x1 = max(r["box"][2] for r in rows)
    y1 = max(r["box"][3] for r in rows)
    return x0, y0, x1, y1


def fill_holes(fg):
    """Vung KHONG sang nam kin trong hinh (vien den, chu den) -> tro thanh 'thuoc hinh'."""
    try:
        from scipy.ndimage import binary_fill_holes
        return binary_fill_holes(fg)
    except ImportError:
        pass
    h, w = fg.shape
    pad = np.zeros((h + 2, w + 2), np.uint8)
    pad[1:-1, 1:-1] = fg.astype(np.uint8) * 255
    im = Image.fromarray(pad).copy()          # .copy(): anh tu numpy chi doc, floodfill se am tham khong lam gi
    ImageDraw.floodfill(im, (0, 0), 128)
    holes = np.asarray(im)[1:-1, 1:-1] == 0
    return fg | holes


def key_black(rgb):
    """RGB tren nen den -> RGBA: alpha = do sang, mau chia lai; phan nam sau trong hinh giu dac."""
    f = rgb.astype(np.float32)
    m = f.max(axis=2)
    fg = m > THR
    filled = fill_holes(fg)
    core = np.asarray(Image.fromarray(filled.astype(np.uint8) * 255, "L").filter(ImageFilter.MinFilter(7))) > 127
    soft = np.where(m > 8, m / 255., 0.).astype(np.float32)
    alpha = np.where(core, 1., soft)
    color = np.where(core[..., None], f, np.clip(f / np.maximum(soft, 1e-3)[..., None], 0, 255))
    color = np.where((alpha > 0)[..., None], color, 0)
    out = np.empty(rgb.shape[:2] + (4,), np.uint8)
    out[..., :3] = np.clip(color + .5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(alpha * 255 + .5, 0, 255).astype(np.uint8)
    return out


def _durations(n, fps):
    t, out = 0., []
    for k in range(1, n + 1):
        e = round(k * 1000. / fps)
        out.append(max(10, e - round(t)))
        t = e
    return out


def save_apng(frames, path, fps):
    tmp = Path(str(path) + ".part")
    imgs = [Image.fromarray(f, "RGBA") for f in frames]
    imgs[0].save(tmp, format="PNG", save_all=True, append_images=imgs[1:], duration=_durations(len(imgs), fps), loop=0, disposal=1, blend=0)
    os.replace(tmp, path)


def extract(video, out_dir, ff, progress=None, cancel=None):
    """Tach tat ca nhan dan trong video; tra ve [dict(path, frames, size, start, end)] (start/end theo giay)."""
    progress = progress or (lambda p, m: None)
    info = probe(ff, video)
    segs = analyze(ff, video, info, cancel, progress)
    if not segs:
        raise ValueError("Không tìm thấy nhãn dán nào (video cần nền đen hoặc có kênh trong suốt).")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w\- ]+", "", Path(video).stem).strip() or "nhandan"
    W, H = info["size"]
    results, buf, k = [], [], 0
    wanted = {a: (b, box) for a, b, box in segs}
    cur = None
    for i, fr in enumerate(_frames(ff, video, info["size"], info["alpha"], cancel)):
        if cur is None and i in wanted:
            cur = (i,) + wanted[i]
            buf = []
        if cur is not None:
            a, b, box = cur
            x0, y0, x1, y1 = box
            x0, y0, x1, y1 = max(0, x0 - PAD), max(0, y0 - PAD), min(W, x1 + PAD), min(H, y1 + PAD)
            crop = fr[y0:y1, x0:x1]
            buf.append(np.ascontiguousarray(crop) if info["alpha"] else key_black(crop))
            if i >= b:
                k += 1
                f = out_dir / ("%s-%02d.apng" % (stem, k))
                save_apng(buf, f, info["fps"])
                results.append(dict(path=str(f), frames=len(buf), size=(x1 - x0, y1 - y0), start=a / info["fps"], end=(b + 1) / info["fps"]))
                cur, buf = None, []
                progress(45. + 55. * (i + 1) / max(1, segs[-1][1] + 1), "Đã tách %d/%d nhãn dán…" % (k, len(segs)))
    return results
