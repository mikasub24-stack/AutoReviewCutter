# -*- coding: utf-8 -*-
"""Nhan ra canh CHI CO NEN VA CHU (the tieu de, slide, man hinh chu tren nen mau / chuyen mau / nen mo / nen giay)
de khong lay lam canh phim. frame_flags() chi bat duoc nen DEN va nen TRANG; o day doc chu bang RapidOCR nen nen mau nao cung bat duoc.
Loai ca TAM BIA ghep nhieu anh (kieu thumbnail): mot dong tieu de rat to kem nhieu o chu, du nen day hinh.

Cach lam: lay 2 khung/giay, chi doc chu nhung khung co nhieu vung trong (re), roi loai khi CHU LA NOI DUNG CHINH va phan con lai khong co hinh gi.
Phu de o day canh phim / logo goc nho KHONG lam canh bi loai."""
import os, json, threading
import numpy as np
from . import core

SFPS = 2                 # khung/giay dem do chu
LONG = 640               # canh dai cua khung doc chu
VERSION = 2
PREFILTER = 0.35         # ti le o trong toi thieu moi dang doc chu
PLAIN = 0.86             # >= 86% o ngoai vung chu khong co net nao = nen tron / chuyen mau / mo
BARE = 0.97              # nen trong tron
BUSY_MAX_BIG = 0.55      # chu chiem rat lon: chi can hon nua phan con lai trong
SOFT = 30                # nguong net mo
TITLE_H = 0.15           # tam bia: co dong chu cao >= 15% khung ...
TITLE_W = 0.40           # ... va rong >= 40% khung ...
TITLE_BOXES = 5          # ... kem it nhat 5 o chu (phu de / bien hieu thuong khong toi muc nay)
DET_SIDE = 480           # canh dai khi chi do vung chu (khong doc), cho nhanh

NOTE = [""]              # ly do khong doc duoc chu (ghi vao nhat ky)
_ENG = [None, False]     # [bo doc, da thu nap chua]
_LOCK = threading.Lock()


def engine():
    """RapidOCR (kem san trong ban cai). None neu may khong co (khong bao gio nem loi)."""
    with _LOCK:
        if not _ENG[1]:
            _ENG[1] = True
            try:
                import ortfix
                ortfix.install()
            except Exception:
                pass
            err = None
            for mod in ("rapidocr_onnxruntime", "rapidocr"):
                try:
                    _ENG[0] = __import__(mod, fromlist=["RapidOCR"]).RapidOCR()
                    break
                except Exception as e:                       # noqa
                    err = e
            # mac dinh RapidOCR PHONG khung cho canh ngan >= 736 px (cham gap ~4 lan): ta chi thu nho khi qua lon
            det = getattr(_ENG[0], "text_det", None)
            for o in (det, getattr(det, "preprocess_op", None)):
                if o is not None and hasattr(o, "limit_type") and hasattr(o, "limit_side_len"):
                    o.limit_type, o.limit_side_len = "max", 960
            if _ENG[0] is None:
                NOTE[0] = "không nạp được RapidOCR: %s" % str(err)[:200]
        return _ENG[0]


def read_boxes(eng, rgb):
    """[(x0, y0, x1, y1)] theo ti le khung cho cac dong chu doc duoc (diem >= 0.5, it nhat 2 ky tu)."""
    h, w = rgb.shape[:2]
    r = eng(np.ascontiguousarray(rgb[..., ::-1]), use_cls=False)
    res = r[0] if isinstance(r, tuple) else r
    if res is None:
        return []
    if hasattr(res, "boxes"):                                  # rapidocr 2.x / 3.x
        res = list(zip(res.boxes if res.boxes is not None else [], res.txts or [], res.scores or []))
    out = []
    for item in res:
        try:
            box, text, score = item[0], item[1], float(item[2])
        except Exception:
            continue
        if score < 0.5 or len(str(text).strip()) < 2:
            continue
        p = np.asarray(box, np.float32)
        out.append((float(p[:, 0].min()) / w, float(p[:, 1].min()) / h, float(p[:, 0].max()) / w, float(p[:, 1].max()) / h))
    return out


def is_cover(boxes):
    """True = tam bia ghep chu: tieu de rat to + nhieu o chu, khong can nen tron."""
    return len(boxes) >= TITLE_BOXES and any(y1 - y0 >= TITLE_H and x1 - x0 >= TITLE_W for x0, y0, x1, y1 in boxes)


def find_boxes(eng, rgb):
    """Chi DO vung chu (khong doc chu) tren anh thu nho: nhanh hon doc day du nhieu lan. [] neu bo doc khong ho tro."""
    import cv2
    det = getattr(eng, "text_det", None) or getattr(eng, "text_detector", None)
    if det is None:
        return []
    h, w = rgb.shape[:2]
    s = min(1.0, DET_SIDE / max(w, h))
    small = cv2.resize(np.ascontiguousarray(rgb), (max(32, int(round(w * s))), max(32, int(round(h * s)))), interpolation=cv2.INTER_AREA)
    try:
        found = det(np.ascontiguousarray(small[..., ::-1]))[0]
    except Exception:                                          # noqa
        return []
    sh, sw = small.shape[:2]
    out = []
    for box in (found if found is not None else []):
        p = np.asarray(box, np.float32).reshape(-1, 2)
        out.append((float(p[:, 0].min()) / sw, float(p[:, 1].min()) / sh, float(p[:, 0].max()) / sw, float(p[:, 1].max()) / sh))
    return out


def edge_map(rgb, level=80):
    """Anh net (bool) o canh dai 320: lam mo nhe de bo hat giay / nhieu nen. level thap = bat ca net mo."""
    import cv2
    h, w = rgb.shape[:2]
    s = 320.0 / max(w, h)
    g = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY)
    g = cv2.resize(g, (max(32, int(round(w * s))), max(32, int(round(h * s)))), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(g, (3, 3), 0)
    mag = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    return mag > level


def empty_share(edge, text=None, nx=16, ny=9):
    """Ti le o (ngoai vung chu) gan nhu khong co net nao."""
    h, w = edge.shape
    if w < h:
        nx, ny = ny, nx
    ys = np.linspace(0, h, ny + 1).astype(int)
    xs = np.linspace(0, w, nx + 1).astype(int)
    empty = total = 0
    for j in range(ny):
        for i in range(nx):
            e = edge[ys[j]:ys[j + 1], xs[i]:xs[i + 1]]
            if text is not None:
                free = ~text[ys[j]:ys[j + 1], xs[i]:xs[i + 1]]
                if free.mean() < 0.75:
                    continue                                   # o nay la chu
                e = e[free]
            total += 1
            empty += bool(e.mean() < 0.015)
    return empty / total if total else 1.0


def is_card(boxes, edge, soft=None):
    """True = khung chi co nen va chu."""
    if not boxes:
        return False
    h, w = edge.shape
    text = np.zeros((h, w), bool)
    central = np.zeros((h, w), bool)
    big = np.zeros((h, w), bool)
    for x0, y0, x1, y1 in boxes:
        ix0, ix1 = max(0, int(x0 * w) - 4), min(w, int(np.ceil(x1 * w)) + 4)
        iy0, iy1 = max(0, int(y0 * h) - 4), min(h, int(np.ceil(y1 * h)) + 4)
        text[iy0:iy1, ix0:ix1] = True
        if 0.08 <= (y0 + y1) / 2 <= 0.74:                       # khong tinh phu de day / logo sat mep tren
            a, b, c, d = int(y0 * h), int(np.ceil(y1 * h)), int(x0 * w), int(np.ceil(x1 * w))
            central[a:b, c:d] = True
            if y1 - y0 >= 0.055:
                big[a:b, c:d] = True
    empty = empty_share(edge, text)
    ca, cb = float(central.mean()), float(big.mean())
    if empty >= PLAIN and (cb >= 0.016 or ca >= 0.030):       # 1 logo / ten kenh nho (< 1,6% khung) khong tinh
        return True                                            # chu o giua tren nen tron / mo / chuyen mau
    if ca >= 0.14 and empty >= BUSY_MAX_BIG:
        return True                                            # chu day man hinh
    if soft is None or float(text.mean()) < 0.030:
        return False
    return empty_share(soft, text) >= BARE                     # nen tron tuyet doi (khong ca net mo), chi co chu: phu de o dau cung tinh


def _ppm(f):
    """1 khung tu luong PPM (mang kem kich thuoc), None khi het."""
    if f.readline().strip() != b"P6":
        return None
    dim = f.readline().split()
    f.readline()
    if len(dim) != 2:
        return None
    w, h = int(dim[0]), int(dim[1])
    buf = f.read(w * h * 3)
    if len(buf) < w * h * 3:
        return None
    return np.frombuffer(buf, np.uint8).reshape(h, w, 3)


def scan(path, dur=0.0, crop=None, progress=lambda f: None, cancel=lambda: False, eng=None):
    """Danh sach so thu tu khung (2 khung/giay) la the chu. None neu khong doc duoc chu."""
    import cv2
    eng = eng or engine()
    if eng is None:
        return None
    ep = core.STOP_EPOCH[0]
    vf = core._crop_vf(dict(crop=crop)) + "fps=%d,scale='if(gt(iw,ih),%d,-2)':'if(gt(iw,ih),-2,%d)'" % (SFPS, LONG, LONG)

    def attempt(hw):
        p = core.popen([core.ffmpeg(), "-v", "error"] + core.hw_args(hw) + ["-i", path, "-an", "-sn", "-vf", vf, "-pix_fmt", "rgb24", "-f", "image2pipe", "-vcodec", "ppm", "-"],
                       stdout=core.subprocess.PIPE, stderr=core.subprocess.DEVNULL)
        hits, n, last, verdict = [], 0, None, False
        seen, cover = None, False

        def changed(rgb, before):
            small = cv2.resize(np.ascontiguousarray(rgb), (80, 45), interpolation=cv2.INTER_AREA).astype(np.int16)
            diff = None if before is None else np.abs(small - before)
            return small, diff is None or diff.mean() > 3.0 or (diff.max(axis=2) > 40).mean() > 0.012      # khung khac lan doc truoc: doc lai

        while True:
            rgb = _ppm(p.stdout)
            if rgb is None:
                break
            edge = edge_map(rgb)
            if empty_share(edge) >= PREFILTER:
                small, new = changed(rgb, last)
                if new:
                    boxes = read_boxes(eng, rgb)
                    verdict = is_card(boxes, edge, edge_map(rgb, SOFT)) or is_cover(boxes)
                    last = small
                if verdict:
                    hits.append(n)
            elif n % SFPS == 0:                                # khung nhieu chi tiet: moi giay soi 1 khung xem co phai tam bia chu to
                small, new = changed(rgb, seen)
                if new:                                        # do vung chu truoc (nhanh), nghi la bia thi moi doc chu de chac
                    cover = is_cover(find_boxes(eng, rgb)) and is_cover(read_boxes(eng, rgb))
                    seen = small
                if cover:
                    hits.extend(range(n, n + SFPS))
            n += 1
            if dur:
                progress(min(0.99, n / SFPS / dur))
            if cancel():
                p.kill()
                raise RuntimeError("Đã dừng")
        p.wait()
        if core.STOP_EPOCH[0] != ep:
            raise RuntimeError("Đã dừng")
        if hw and (p.returncode != 0 or n < 1):
            raise core.HwFail("ffmpeg giai ma GPU loi (ma %s, %d khung)" % (p.returncode, n))
        return hits

    return core.with_hw(attempt)


def to_mask(hits, n):
    """Khung 2 khung/giay -> mat na theo luoi core.FPS, noi them 1 o moi ben cho doan chuyen canh."""
    m = np.zeros(n, bool)
    step = core.FPS / float(SFPS)
    for i in hits:
        a = int(i * step)
        m[max(0, a - 1):min(n, int(np.ceil((i + 1) * step)) + 1)] = True
    return m


def hits_for(path, dur=0.0, crop=None, progress=lambda f: None, cancel=lambda: False):
    """Ket qua doc chu cua 1 video (luu canh file phan tich de lan sau khoi doc lai). None = khong doc duoc (khong lam hong viec phan tich)."""
    cf = os.path.join(os.path.expanduser("~"), "SmartCutData", "cache", core._akey(path) + "_text.json")
    try:
        c = json.load(open(cf, encoding="utf-8"))
        if c.get("v") == VERSION:
            progress(1.0)
            return c["hit"]
    except Exception:
        pass
    hits = None
    try:
        hits = scan(path, float(dur or 0.0), crop, progress, cancel)
    except Exception as e:                                      # noqa
        if "Đã dừng" in str(e):
            raise
        NOTE[0] = "lỗi khi đọc chữ: %s" % str(e)[:200]
    if hits is not None:
        try:
            os.makedirs(os.path.dirname(cf), exist_ok=True)
            json.dump(dict(v=VERSION, hit=hits), open(cf, "w", encoding="utf-8"))
        except Exception:
            pass
    progress(1.0)
    return hits


def apply(d, hits):
    """Gan d['textcard']; tra ve so giay bi coi la the chu."""
    if hits is None:
        return 0.0
    d["textcard"] = to_mask(hits, len(d["mean"]))
    return float(d["textcard"].sum()) / core.FPS


def attach(path, d, progress=lambda f: None, cancel=lambda: False):
    apply(d, hits_for(path, d.get("dur"), d.get("crop"), progress, cancel))
    return d
