# -*- coding: utf-8 -*-
"""Lay phu de CUNG (chu in tren hinh) tu video -> .srt, kem co che DOI CHIEU TIENG THOAI de phat hien cho bi sot.

Cach lam (khong the dam bao tuyet doi 100% voi OCR, nhung moi buoc deu nham khong de sot):
 1. Lay mau day (mac dinh 10 khung/giay) trong vung chu; chi OCR khi chu THAY DOI (so khop mat na chu sang), khong bo qua lan doi chu nao.
 2. Moi doan chu duoc OCR nhieu khung roi bo phieu (loai khung mo/khung dang hien dan) -> chu dung hon.
 3. Phan tich am thanh: cho nao co TIENG NOI ma khong co sub -> quet lai CHAT hon (25 khung/giay, mat na theo canh, nguong thap, mo rong vung).
 4. Cho van chua thay sub thi ghi vao bao cao (kem chu nhin thay NGOAI vung sub neu co) de ban kiem tra bang mat.
 5. Ket qua: <thu muc video>/<ten video>.srt + <ten video>.kiem tra sub.txt (cho nghi sot, dong do tin cay thap).
Phan thuat toan khong phu thuoc giao dien; OCR qua lop 'backend' (RapidOCR) nen test duoc bang backend gia."""
import collections, difflib, math, os, queue, re, shutil, subprocess, threading, time
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait

import numpy as np

from . import ffmpeg_dl as fd
from . import cuefix as CF, slowvideo as SV, srtio, store
from .store import Cancelled, Fatal
from .videoinfo import ffmpeg, _run, probe, out_srt_path, extract_soft, BITMAP_SUBS  # noqa: F401  (dung chung voi giao dien)

NOWIN = fd.NOWIN
DEFAULTS = dict(region=(0.0, 0.68, 1.0, 1.0),     # (x0, y0, x1, y1) theo ty le khung hinh: mac dinh 32% duoi cung
                fps=10.0, bright=200, outline=True, min_conf=0.55, only_cjk=False,
                coverage=True, rescan=True, merge_gap=0.5, workers=0,
                speed=1.0,                      # toc do video DA DOI (0.8 = cham 20%, 1.25 = nhanh 25%): moc thoi gian SRT + bao cao duoc quy ve video do
                rescan_wall=0.0,                 # 0 = tu tinh theo do dai video (5-30 phut dong ho that) cho buoc quet lai ky, tranh treo hang gio
                thorough=False,                  # True: moi dong chu OCR 3 khung roi bo phieu (cham hon, chac hon). Mac dinh: 1 khung neu do tin cay >= FAST_CONF, khong OCR them
                fastdecode=True,                 # bo qua khung khong-tham-chieu luc giai ma (-skip_frame noref): nhanh ~1.4 lan; loi thi tu quay ve doc day du
                hw=False,                        # True: thu giai ma bang card do hoa (-hwaccel auto), khong duoc thi tu quay ve CPU
                slices=0,                        # so doan video quet CUNG LUC (0 = tu chon theo so nhan CPU)
                slice_min=120.0)                 # moi doan quet song song dai toi thieu (giay)
FAST_CONF = 0.94
LIVE = {"ocr": 0, "sec": 0.0}                       # so lan OCR + tong giay OCR cua lan quet dang chay (hien tren thanh tien do de biet cham o dau)
LIVE_LOCK = threading.Lock()


class OcrMissing(Fatal):
    pass


def default_workers():
    """So luong OCR chay song song: it nhan thi 1 (tranh tranh gianh CPU), nhieu nhan thi tang dan."""
    c = os.cpu_count() or 2
    return 1 if c < 4 else 2 if c < 6 else 3 if c < 8 else 4 if c < 12 else 6


def fit_width(img, max_w=1280):
    """Thu nho anh (giu ti le) neu rong hon max_w: OCR tren anh 4K cham hon nhieu ma khong doc chu to tot hon. Khong co cv2 thi giu nguyen."""
    if _cv2 is None or img.ndim < 2:
        return img
    h, w = img.shape[:2]
    if w <= max_w:
        return img
    k = max_w / float(w)
    return _cv2.resize(img, (max_w, max(8, int(round(h * k)))), interpolation=_cv2.INTER_AREA)


# =============================================================== doc khung hinh
def pixel_region(info, region):
    x0, y0, x1, y1 = region
    w, h = info["w"], info["h"]
    cx, cy = int(max(0.0, min(1.0, x0)) * w) // 2 * 2, int(max(0.0, min(1.0, y0)) * h) // 2 * 2
    cw = max(16, (int(max(0.0, min(1.0, x1)) * w) - cx) // 2 * 2)
    ch = max(16, (int(max(0.0, min(1.0, y1)) * h) - cy) // 2 * 2)
    cw, ch = min(cw, w - cx) // 2 * 2, min(ch, h - cy) // 2 * 2
    return cx, cy, cw, ch


def read_frames(video, info, region, fps, start=0.0, dur=None, cancel=None, hw=False, fast=False):
    """Sinh (t_giay, ndarray xam [ch, cw]) tu vung 'region'. fps khung/giay. Dung ffmpeg qua pipe, ket thuc sach (kill) ke ca khi bi dung giua chung.
    hw=True: thu giai ma bang card do hoa; khong doc duoc khung nao thi TU quay ve CPU (khong bao loi).
    fast=True: bo qua cac khung KHONG lam tham chieu (B-frame khong ai dung) ngay luc giai ma (-skip_frame noref): giai ma nhanh ~1.4 lan, van du >= vai chuc khung/giay de lay mau; khong duoc thi tu quay ve doc day du."""
    cx, cy, cw, ch = pixel_region(info, region)
    vf = "fps=%g,crop=%d:%d:%d:%d,format=gray" % (fps, cw, ch, cx, cy)
    cmd = [ffmpeg(), "-v", "error", "-nostdin"]
    if hw:
        cmd += ["-hwaccel", "auto"]
    if fast:
        cmd += ["-skip_frame", "noref"]
    if start and start > 0:
        cmd += ["-ss", "%.3f" % start]
    cmd += ["-i", video]
    if dur:
        cmd += ["-t", "%.3f" % dur]
    cmd += ["-an", "-sn", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=NOWIN, bufsize=cw * ch * 4)
    err = []
    te = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
    te.start()
    n, size = 0, cw * ch
    try:
        while True:
            if cancel and cancel():
                raise Cancelled("Đã dừng")
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield (start or 0.0) + n / float(fps), np.frombuffer(buf, np.uint8).reshape(ch, cw)
            n += 1
    finally:
        try:
            p.kill()
        except Exception:
            pass
        try:
            p.stdout.close()
        except Exception:
            pass
        p.wait()
    if n == 0 and (hw or fast) and not (cancel and cancel()):       # card do hoa / che do nhanh khong giai ma duoc -> thu lai cach thuong
        yield from read_frames(video, info, region, fps, start, dur, cancel, hw=False, fast=False)
        return
    if n == 0 and not (cancel and cancel()):
        msg = (err[0].decode("utf-8", "ignore")[-300:] if err else "")
        if msg.strip():
            raise Fatal("ffmpeg không đọc được hình: %s" % msg)


def full_frame(video, t, cancel=None):
    """1 khung hinh day du tai thoi diem t -> ndarray xam, hoac None."""
    rc, out, err = _run([ffmpeg(), "-v", "error", "-nostdin", "-ss", "%.3f" % max(0.0, t), "-i", video, "-frames:v", "1", "-vf", "format=gray", "-f", "image2pipe", "-vcodec", "png", "-"],
                        cancel, timeout=60)
    if rc != 0 or not out:
        return None
    try:
        import cv2
        return cv2.imdecode(np.frombuffer(out, np.uint8), cv2.IMREAD_GRAYSCALE)
    except Exception:
        return None


# =============================================================== mat na chu
try:
    import cv2 as _cv2
except Exception:                       # noqa
    _cv2 = None


def _dilate(b, r):
    if _cv2 is not None:
        k = _cv2.getStructuringElement(_cv2.MORPH_RECT, (2 * r + 1, 2 * r + 1))
        return _cv2.dilate(b.astype(np.uint8), k) > 0
    out = b.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(b, dy, 0), dx, 1)
    return out


def make_mask(gray, mode="bright", bright=200, outline=True, minpix=0):
    """Mat na (nhi phan, thu nho 1/2) cua cac diem anh 'giong chu'.
    bright : diem sang (>= bright) [va co diem toi (vien den) ngay canh neu outline]  — chu trang/vang co vien (rat pho bien).
    edge   : diem co bien do gat manh (moi mau chu) — dung o luot quet lai ky."""
    s = gray[::2, ::2]
    if mode == "edge":
        a = s.astype(np.int16)
        gx = np.abs(a[:, 1:] - a[:, :-1])
        gy = np.abs(a[1:, :] - a[:-1, :])
        m = np.zeros(s.shape, bool)
        m[:, 1:] |= gx > 70
        m[1:, :] |= gy > 70
        return m
    m = s >= bright
    if minpix and np.count_nonzero(m) < minpix:                     # khung gan nhu khong co diem sang (da so khung video): mat na thuc chi con ISH hon nua, khoi tinh vien den
        return np.zeros(m.shape, bool)
    if outline:
        m &= _dilate(s <= 80, 2)
    return m


def iou(a, b):
    if a is None or b is None:
        return 0.0
    u = np.count_nonzero(a | b)
    return 1.0 if u == 0 else np.count_nonzero(a & b) / float(u)


def mask_bbox(m, scale, shape, pad_x=40, pad_y=22):
    """Khung bao cua mat na (toa do khung goc), nong them le; None neu mat na rong."""
    rows = np.where(m.sum(1) >= 2)[0]
    cols = np.where(m.sum(0) >= 1)[0]
    if len(rows) == 0 or len(cols) == 0:
        return None
    h, w = shape
    y0, y1 = max(0, int(rows[0]) * scale - pad_y), min(h, (int(rows[-1]) + 1) * scale + pad_y)
    x0, x1 = max(0, int(cols[0]) * scale - pad_x), min(w, (int(cols[-1]) + 1) * scale + pad_x)
    return x0, y0, x1, y1


# =============================================================== OCR
class RapidBackend:
    """RapidOCR (PP-OCR qua ONNX, chay offline tren CPU). Ho tro ca ban 1.x (rapidocr_onnxruntime) va 2.x/3.x (rapidocr).
    TOC DO: mac dinh RapidOCR do chu voi limit_type='min', limit_side_len=736 = PHONG anh nho len cho canh ngan nhat >= 736 px. Dai phu de (vd 1280x230) bi phong thanh ~4096x736
    (gap ~10 lan so diem anh) -> moi lan do chu mat vai giay. Ta doi sang limit_type='max' (chi thu nho khi qua lon) — NHUNG chi giu thay doi neu thu thuc te tren may nay thay
    (a) nhanh hon ro va (b) doc ra cung chu; khong thi tra lai nhu cu (xem _tune)."""
    NOTE = ""                                       # ket qua tinh chinh (ghi vao nhat ky khi quet)
    _tuned = None                                   # None = chua thu | False = khong dung | (limit_type, limit_side_len) = dung
    _tlock = threading.Lock()

    def __init__(self):
        self.eng, self.v = None, 0
        err = None
        try:
            import ortfix                               # ORT co GPU (directml / gpu): cac cho khong tu truyen providers phai mac dinh CPU
            ortfix.install()
        except Exception:
            pass
        for mod, v in (("rapidocr_onnxruntime", 1), ("rapidocr", 2)):
            try:
                m = __import__(mod, fromlist=["RapidOCR"])
                self.eng, self.v = m.RapidOCR(), v
                break
            except Exception as e:                      # noqa
                err = e
        if self.eng is None:
            raise OcrMissing("Chưa có thư viện nhận dạng chữ (RapidOCR): %s.\nBản .exe đã kèm sẵn; nếu chạy từ mã nguồn: pip install rapidocr-onnxruntime" % err)
        try:
            self._tune()
        except Exception as e:                          # noqa — tinh chinh hong thi cu chay nhu cu
            RapidBackend._tuned = False
            store.log("OCR tune loi: %r" % e)

    # -- tinh chinh khung do chu
    def _det_objs(self):
        det = getattr(self.eng, "text_det", None)
        objs = [o for o in (det, getattr(det, "preprocess_op", None)) if o is not None]
        return [o for o in objs if hasattr(o, "limit_type") and hasattr(o, "limit_side_len")]

    def _apply(self, objs, vals):
        for o, (t, sl) in zip(objs, vals):
            o.limit_type, o.limit_side_len = t, sl

    @staticmethod
    def _probe_image():
        """Dai phu de gia (nen toi, chu trang vien den) co kich thuoc nhu vung quet that. None neu may khong co phong chu ve duoc."""
        from PIL import Image, ImageDraw, ImageFont
        font = None
        for f in ("arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "LiberationSans-Bold.ttf"):
            try:
                font = ImageFont.truetype(f, 54)
                break
            except Exception:                           # noqa
                continue
        if font is None:
            return None, ""
        text = "Hello world 2024"
        img = Image.new("L", (1280, 230), 40)
        ImageDraw.Draw(img).text((300, 80), text, fill=255, font=font, stroke_width=2, stroke_fill=0)
        return np.array(img), text

    def _timed(self, img):
        t0 = time.time()
        items = self.ocr(img)
        return time.time() - t0, assemble(items, 0.3)[0]

    def _tune(self):
        cls = RapidBackend
        with cls._tlock:
            objs = self._det_objs()
            if not objs:
                if cls._tuned is None:
                    cls._tuned = False
                    cls.NOTE = "OCR: không chỉnh được khung dò chữ (thư viện khác bản dự kiến) — chạy mặc định."
                return
            if cls._tuned is False:
                return
            if cls._tuned:                              # da kiem chung o luong khac: ap dung luon
                self._apply(objs, [cls._tuned] * len(objs))
                return
            orig = [(o.limit_type, o.limit_side_len) for o in objs]
            if str(orig[0][0]).lower() == "max":        # da la 'max' roi
                cls._tuned = False
                return
            img, text = self._probe_image()
            if img is None:
                cls._tuned = False
                return
            self.ocr(np.full((64, 256), 40, np.uint8))                       # khoi dong mo hinh (lan goi dau luon cham hon)
            t_old, s_old = self._timed(img)
            self._apply(objs, [("max", 960)] * len(objs))
            t_new, s_new = self._timed(img)
            same = sim(s_new, s_old) >= 0.8 and (not s_old or len(s_new) >= 0.6 * len(s_old))
            if s_old and same and t_new < 0.85 * t_old:
                cls._tuned = ("max", 960)
                cls.NOTE = "OCR: đã tối ưu khung dò chữ — %.2f → %.2f giây/lần trên dải phụ đề (đọc ra cùng chữ)." % (t_old, t_new)
            else:
                self._apply(objs, orig)
                cls._tuned = False
                cls.NOTE = "OCR: giữ cấu hình mặc định (thử tối ưu: %.2f → %.2f giây/lần, %s)." % (t_old, t_new, "chữ đọc ra khác" if not same else "không nhanh hơn rõ")

    def ocr(self, img):
        """img: ndarray BGR hoac xam. -> [dict(text, score, box=(x0,y0,x1,y1))]"""
        if img.ndim == 2:
            img = np.stack([img] * 3, -1)
        out = []
        if self.v == 1:
            res, _ = self.eng(img, use_cls=False)
            for it in (res or []):
                pts = np.array(it[0], float)
                out.append(dict(text=str(it[1]), score=float(it[2]), box=(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())))
        else:
            r = self.eng(img, use_cls=False)
            txts = getattr(r, "txts", None)
            if txts is None:
                return out
            for tx, sc, bx in zip(txts, r.scores, r.boxes):
                pts = np.array(bx, float)
                out.append(dict(text=str(tx), score=float(sc), box=(pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())))
        return out


_BACKEND = {"factory": RapidBackend}
_TL = threading.local()


def set_backend(factory):
    """Dat ham tao backend OCR (de test bang backend gia). factory() -> doi tuong co .ocr(img)."""
    _BACKEND["factory"] = factory
    _TL.__dict__.clear()


def get_backend():
    """Moi luong 1 ban (RapidOCR khong dam bao an toan khi dung chung giua cac luong)."""
    b = getattr(_TL, "b", None)
    if b is None:
        b = _TL.b = _BACKEND["factory"]()
    return b


CJK_RE = re.compile(r"[㐀-鿿豈-﫿]")
_PUNCT_ONLY = re.compile(r"^[\s\W_]*$", re.U)


def _join(a, b):
    return a + ("" if (CJK_RE.search(a[-1:]) or CJK_RE.search(b[:1])) else " ") + b


def assemble(items, min_conf, only_cjk=False):
    """Cac khoi chu OCR -> (van ban nhieu dong, do tin cay trung binh). Khoi diem thap bi bo."""
    its = [i for i in items if i["score"] >= min_conf and i["text"].strip() and not _PUNCT_ONLY.match(i["text"])]
    if not its:
        return "", 0.0
    its.sort(key=lambda i: ((i["box"][1] + i["box"][3]) / 2, i["box"][0]))
    rows, cur = [], [its[0]]
    for i in its[1:]:
        c = cur[0]
        hh = max(8.0, c["box"][3] - c["box"][1])
        if abs((i["box"][1] + i["box"][3]) / 2 - (c["box"][1] + c["box"][3]) / 2) < 0.6 * hh:
            cur.append(i)
        else:
            rows.append(cur)
            cur = [i]
    rows.append(cur)
    lines = []
    for r in rows:
        r.sort(key=lambda i: i["box"][0])
        t = r[0]["text"].strip()
        for i in r[1:]:
            t = _join(t, i["text"].strip())
        t = re.sub(r"[ \t]+", " ", t).strip()
        if only_cjk and not CJK_RE.search(t):
            continue
        if t:
            lines.append(t)
    if not lines:
        return "", 0.0
    conf = sum(i["score"] for i in its) / len(its)
    return "\n".join(lines), conf


def plausible(text, conf=1.0):
    """Loai chu rac (OCR doc nhieu/canh/hoa van thanh '= J', 'ar |'...). Tieng Trung: can it nhat 1 chu Han va phan lon ky tu la chu/so.
    Chu Latin: can it nhat 1 tu >= 3 chu cai (tu 2 chu cai chi nhan khi diem cao)."""
    t = "".join((text or "").split())
    if not t:
        return False
    cjk = len(CJK_RE.findall(t))
    letters = len(re.findall(r"[^\W\d_]", t, re.U))
    digits = sum(1 for c in t if c.isdigit())
    good = letters + digits
    if good / float(len(t)) < 0.6:
        return False
    if cjk:
        return not (len(t) == 1 and conf < 0.85)
    words = re.findall(r"[^\W\d_]{2,}", text, re.U)
    if not words:
        return digits >= 1 and conf >= 0.85
    longest = max(len(w) for w in words)
    if sum(len(w) for w in words) < 0.6 * good:
        return False
    if longest < 3 and conf < 0.85:
        return False
    return True


def _norm(t):
    return re.sub(r"[\s\W_]+", "", t or "", flags=re.U)


def sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# =============================================================== phan doan chu
class Seg:
    """Mot doan thoi gian ma chu khong doi. Giu lai vai khung dai dien (khong giu het de do ton RAM)."""
    __slots__ = ("t0", "t1", "store", "n", "nxt", "ref", "text", "conf", "px", "dt")

    def __init__(self, t, idx, g, m, px):
        self.t0, self.t1, self.n, self.nxt, self.ref = t, t, 0, 0, m
        self.store, self.text, self.conf, self.px, self.dt = [], "", 0.0, [], 0.0
        self.add(t, idx, g, m, px)

    def add(self, t, idx, g, m, px):
        self.t1 = t
        if self.n >= self.nxt:                                    # luu khung o vi tri 0,1,2,4,8,16... (toi da ~12 khung cho doan rat dai)
            self.store.append((g, m, px))
            self.nxt = max(1, self.n * 2) if self.n else 1
        self.px.append(px)
        self.n += 1

    def candidates(self, k=3):
        """Toi da k khung 'sach nhat': bo khung dang hien/mo dan (it diem hon han muc), uu tien khung it diem la nhat (it vat sang xen vao)."""
        med = float(np.median(self.px))
        ok = [c for c in self.store if c[2] >= 0.8 * med] or list(self.store)
        ok.sort(key=lambda c: c[2])
        return [(c[0], c[1]) for c in ok[:k]]


def ocr_seg(seg, p, backend=None):
    """OCR vai khung dai dien roi bo phieu -> seg.text, seg.conf (rong neu khong co chu hop ly)."""
    t0 = time.time()
    try:
        return _ocr_seg(seg, p, backend)
    finally:
        seg.dt = time.time() - t0
        seg.store, seg.ref = [], None            # doc xong la tra RAM ngay: video dai co hang nghin doan, moi doan giu ~5 MB khung hinh -> hang GB


OCR_ERR = [0]                                   # tong so khung OCR bi loi tu luc mo ung dung


def _ocr_seg(seg, p, backend=None):
    b = backend or get_backend()
    outs = []
    fast = not p.get("thorough")
    for ci, (g, m) in enumerate(seg.candidates(1 if seg.n <= 3 else 3)):
        box = mask_bbox(m, 2, g.shape) if p.get("crop", True) else None
        img = g
        if box is not None and (box[2] - box[0]) * (box[3] - box[1]) < 0.8 * g.shape[0] * g.shape[1]:
            img = g[box[1]:box[3], box[0]:box[2]]
        try:
            items = b.ocr(fit_width(img))
        except Cancelled:
            raise
        except Exception as e:                  # noqa — 1 khung loi khong lam hong ca video
            store.log("OCR loi khung: %r" % e)
            OCR_ERR[0] += 1                      # dem de buoc «bu cho thieu» biet OCR dang hong (khi do KHONG duoc coi cho khong co chu la tieng dong)
            items = []
        t, c = assemble(items, p["min_conf"], p.get("only_cjk", False))
        if t and plausible(t, c):
            outs.append((t, c))
            if fast and ci == 0 and c >= FAST_CONF:                    # khung sach nhat da doc chac chan -> khong ton them 2 lan OCR (nhanh ~2-3 lan tren video chu ro)
                break
    if not outs:
        seg.text, seg.conf = "", 0.0
        return seg
    if len(outs) == 1:
        seg.text, seg.conf = outs[0]
        return seg
    best, bs = None, -1.0
    for i, (t, c) in enumerate(outs):                              # 'medoid': van ban giong cac khung kia nhat, hoa nhau thi lay diem cao hon
        s2 = sum(sim(t, u) for j, (u, _) in enumerate(outs) if j != i) / (len(outs) - 1) + 0.05 * c
        if s2 > bs:
            best, bs = (t, c), s2
    seg.text, seg.conf = best
    return seg


def scan(video, info, p, start=0.0, dur=None, region=None, fps=None, mode="bright", bright=None, minfrac=0.0015, min_conf=None, cancel=None, on_time=None, workers=None, gate=True, stats=None, skip_noise=True):
    """Quet 1 doan video -> danh sach Seg (da OCR). Thoi gian la tuyet doi (giay trong video).
    stats (dict, tuy chon) duoc cong don: frames, segs, ocr (so doan da OCR), ocr_sec (tong giay OCR), skip_gate, skip_noise.
    Chong cham tren video NEN NHIEU (hinh dong, vat sang chay qua vung sub...): khi nhieu doan chi dai 1-2 khung (khong phai chu that) hoac lien tuc doc khong ra chu,
    cac doan RAT NGAN bi bo qua thay vi OCR tung khung. Cho nao co tieng ma bi bo sot se duoc buoc 'doi chieu tieng thoai' quet lai ky."""
    region = region or p["region"]
    fps = float(fps or p["fps"])
    bright = bright if bright is not None else p["bright"]
    pp = dict(p)
    if min_conf is not None:
        pp["min_conf"] = min_conf
    decide = p.get("decide")                                        # None | ham(seg) -> bool: False = khong OCR doan nay (dung cho che do «bu cau thieu»: doan da co trong SRT)
    iou_prev = float(p.get("iou_prev") or 0.85)                    # do giong toi thieu voi khung truoc / voi khung dau doan de coi la CUNG chu (che do bu: nhay hon de bat chu doi giua cau)
    iou_ref = float(p.get("iou_ref") or 0.70)
    if p.get("minfrac"):
        minfrac = float(p["minfrac"])
    if "gate" in p:
        gate = bool(p["gate"])
    st = stats if stats is not None else {}
    for k in ("frames", "segs", "ocr", "ocr_sec", "skip_gate", "skip_noise", "skip_cov", "loop_sec", "wait_sec"):
        st.setdefault(k, 0)
    cx, cy, cw, ch = pixel_region(info, region)
    minpix = max(12, int(minfrac * (cw // 2) * (ch // 2)))
    nw = workers or p.get("workers") or default_workers()
    pool = ThreadPoolExecutor(max_workers=nw)
    pending, done_segs = [], []

    ref = {"px": []}                                                # px cua cac doan DA doc ra chu -> dung de bo qua nhanh cac manh nhieu / nen
    short_n = max(2, int(round(0.3 * fps)))                         # doan < ~0.3 giay la 'ngan'
    recent = collections.deque(maxlen=30)                           # 1 = doan ngan, trong 30 doan gan nhat
    run = {"empty": 0}                                              # so doan lien tiep doc khong ra chu

    def take(d):
        done_segs.append(d)
        st["ocr"] += 1
        st["ocr_sec"] += d.dt
        with LIVE_LOCK:                                              # so lieu song cho thanh tien do (nhieu doan quet song song)
            LIVE["ocr"] += 1
            LIVE["sec"] += d.dt
        if d.text:
            ref["px"].append(max(d.px))
            run["empty"] = 0
        else:
            run["empty"] += 1

    def noisy():
        return (len(recent) >= 12 and sum(recent) >= 0.6 * len(recent)) or run["empty"] >= 30

    def submit(seg):
        st["segs"] += 1
        while pending and pending[0].done():                         # nhat ket qua da xong (theo thu tu) de cap nhat 'chu that' lam moc
            take(pending.pop(0).result())
        if decide is not None and not decide(seg):                   # da co cau tuong ung trong SRT: khong ton OCR
            st["skip_cov"] += 1
            return
        short = seg.n < short_n
        recent.append(1 if short else 0)
        if gate and skip_noise and short and noisy():                # nen nhieu: manh cuc ngan gan nhu chac chan khong phai phu de (chi bo khi con co buoc doi chieu tieng thoai de cuu)
            st["skip_noise"] += 1
            return
        if len(ref["px"]) >= 3 and gate:
            r = float(np.median(ref["px"]))
            if max(seg.px) < 0.15 * r or (seg.n == 1 and seg.px[0] < 0.5 * r):    # qua it diem 'giong chu' so voi chu that: khung nhieu / chu dang hien dan
                st["skip_gate"] += 1
                return
        pending.append(pool.submit(ocr_seg, seg, pp))
        while len(pending) > nw * 4:                                 # chan bo nho: khong cho hang doi khung hinh phinh to
            tw = time.time()
            take(pending.pop(0).result())
            st["wait_sec"] += time.time() - tw

    K = 3 if fps >= 8 else 2                                        # so khung lien tiep 1 diem phai 'giong chu' moi tinh la chu (nhieu vat sang chay qua hiem khi trung 3 khung)
    cur, prev, hist = None, None, collections.deque(maxlen=K - 1)
    idx = 0
    dt = 1.0 / fps
    t_loop = time.time()
    try:
        for t, g in read_frames(video, info, region, fps, start, dur, cancel, hw=bool(p.get("hw")), fast=bool(p.get("fastdecode", True))):
            st["frames"] += 1
            if on_time:
                on_time(t)
            mr = make_mask(g, mode, bright, p["outline"], minpix)
            m = None                                                       # chi giu diem 'giong chu' co mat o K khung lien tiep:
            if len(hist) == K - 1 and all(h.shape == mr.shape for h in hist):      # chu that dung yen, con vat sang chay qua / nen dong thi khong
                m = mr
                for h in hist:
                    m = m & h
            hist.append(mr)
            n = int(np.count_nonzero(m)) if m is not None else 0
            if n < minpix:
                if cur is not None:
                    cur.t1 = t
                    submit(cur)
                    cur = None
                prev = None
                idx += 1
                continue
            if cur is None:
                cur = Seg(max(start or 0.0, t - (K - 1) * dt), idx, g, m, n)      # chu da co mat tu K-1 khung truoc -> thoi diem bat dau la khung dau tien do
            else:
                if iou(m, prev) < iou_prev or iou(m, cur.ref) < iou_ref:   # chu doi (hoac dang hien/mat dan)
                    cur.t1 = t
                    submit(cur)
                    cur = Seg(max(start or 0.0, t - (K - 1) * dt), idx, g, m, n)
                else:
                    cur.add(t, idx, g, m, n)
            prev = m
            idx += 1
        if cur is not None:
            cur.t1 = cur.t1 + 1.0 / fps
            submit(cur)
        st["loop_sec"] += time.time() - t_loop                       # giai ma + tinh mat na + chia doan (da gom ca luc cho hang doi OCR: tru wait_sec)
        tw = time.time()
        for f in pending:
            take(f.result())
        st["wait_sec"] += time.time() - tw
        pending.clear()
    except BaseException:
        for f in pending:
            f.cancel()
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    return done_segs


def default_slices(dur, slice_min=120.0):
    """So doan video quet CUNG LUC: may < 4 nhan thi 1 (khong loi gi them), con lai ~1 doan / 2 nhan (toi da 6); moi doan >= slice_min giay."""
    c = os.cpu_count() or 2
    n = 1 if c < 4 else min(6, c // 2)                              # moi doan giai ma bang ffmpeg rieng (da luong) -> ~1 doan / 2 nhan; video 2 gio tren may 8 nhan: 4 doan cung luc
    return max(1, min(n, int(float(dur) // float(slice_min))))


def scan_all(video, info, p, on_time=None, cancel=None, stats=None, skip_noise=True, region=None):
    """Nhu scan() nhung chia video thanh vai doan thoi gian quet SONG SONG (giai ma + tinh mat na + OCR cua moi doan chay luong rieng) khi may nhieu nhan.
    Chu nam vat qua moc cat bi tach lam 2 doan cung chu -> finalize() gop lai. -> list Seg theo thoi gian."""
    dur = float(info.get("duration") or 0)
    ns = int(p.get("slices") or 0) or default_slices(dur, p.get("slice_min", 120.0))
    ns = max(1, min(ns, int(dur // max(1.0, float(p.get("slice_min", 120.0)))) or 1))
    if ns <= 1:
        return scan(video, info, p, region=region, on_time=on_time, cancel=cancel, stats=stats, skip_noise=skip_noise)
    bounds = [dur * i / ns for i in range(ns + 1)]
    sts = [dict() for _ in range(ns)]
    prog, lk = [0.0] * ns, threading.Lock()
    nw = max(1, -(-int(p.get("workers") or default_workers()) // ns))               # chia so luong OCR cho cac doan

    def mk(i):
        a = bounds[i]

        def f(t):
            if on_time is None:
                return
            with lk:
                prog[i] = max(0.0, t - a)
                tot = sum(prog)
            on_time(min(dur, tot))                                                   # tien do chung = tong so giay video da quet o moi doan
        return f

    stop = threading.Event()                                                         # 1 doan loi -> dung het cac doan con lai ngay, khong de chay not hang phut
    cancel2 = lambda: stop.is_set() or bool(cancel and cancel())  # noqa: E731

    def job(i):
        last = i == ns - 1
        try:
            return scan(video, info, p, start=bounds[i], dur=None if last else bounds[i + 1] - bounds[i], region=region, cancel=cancel2, on_time=mk(i), workers=nw, stats=sts[i],
                        skip_noise=skip_noise)
        except BaseException:
            stop.set()
            raise
    ex = ThreadPoolExecutor(max_workers=ns)
    futs = [ex.submit(job, i) for i in range(ns)]
    out = []
    try:
        wait(futs, return_when=FIRST_EXCEPTION)
    finally:
        ex.shutdown(wait=True)
    errs = [f.exception() for f in futs if not f.cancelled() and f.exception() is not None]
    if errs:
        first = [e for e in errs if not isinstance(e, Cancelled)] or errs              # loi that (Fatal...) uu tien hon 'Cancelled' do ta tu dat
        if cancel and cancel():
            first = [e for e in errs if isinstance(e, Cancelled)] or first
        raise first[0]
    for f in futs:
        out += f.result()
    if stats is not None:
        for sd in sts:
            for k, v in sd.items():
                stats[k] = stats.get(k, 0) + v
        stats["slices"] = ns
    out.sort(key=lambda sg: sg.t0)
    return out


# =============================================================== don dep ket qua
def finalize(segs, merge_gap=0.5, fps=10.0):
    """Seg da OCR -> [dict(start, end, text, conf, n)] sap xep, da gop nhap nhay / bo manh chu dang hien dan, khong chong len nhau."""
    items = sorted(([s.t0, s.t1, s.text, s.conf, s.n] for s in segs if s.text.strip()), key=lambda x: x[0])
    # 1) gop cac doan lien nhau co cung chu (nhap nhay, doi canh)
    merged = []
    for it in items:
        if merged and it[0] - merged[-1][1] <= merge_gap and sim(it[2], merged[-1][2]) >= 0.88:
            last = merged[-1]
            last[1] = max(last[1], it[1])
            last[4] += it[4]
            if it[3] > last[3]:
                last[2], last[3] = it[2], it[3]
        else:
            merged.append(list(it))
    # 2) doan chi 1 khung, diem thap = nhieu (khong phai chu that)
    merged = [m for m in merged if not (m[4] <= 1 and m[3] < 0.8)]
    # 3) manh ngan la 1 phan cua cau ben canh (chu hien dan / mo dan) -> nhap vao cau dai hon
    short = 0.45
    i = 0
    while i < len(merged):
        a = merged[i]
        dur = a[1] - a[0]
        nb = None
        for j in (i + 1, i - 1):
            if 0 <= j < len(merged):
                b = merged[j]
                gap = (b[0] - a[1]) if j > i else (a[0] - b[1])
                if gap <= 0.3 and len(_norm(b[2])) > len(_norm(a[2])) and _norm(a[2]) and _norm(a[2]) in _norm(b[2]):
                    nb = b
        if nb is not None and dur <= short:
            nb[0], nb[1] = min(nb[0], a[0]), max(nb[1], a[1])
            merged.pop(i)
            continue
        i += 1
    merged.sort(key=lambda x: x[0])
    # 4) do dai toi thieu, khong chong len nhau
    res = []
    for k, (a, b, t, c, n) in enumerate(merged):
        nxt = merged[k + 1][0] if k + 1 < len(merged) else None
        b = max(b, a + 0.35)
        if nxt is not None:
            b = min(b, nxt)
        if b - a < 0.05:
            continue
        res.append(dict(start=a, end=b, text=t, conf=c, n=n))
    return res


def rescan_window(video, info, p, a, b, region, fps=5.0, min_conf=0.45, cancel=None, deadline=None):
    """Quet lai KY mot doan: OCR deu moi 1/fps giay (khong dua vao mat na — chay ca khi chu mau toi / nen nhieu), khung gan nhu y het khung truoc thi dung lai ket qua.
    -> [dict(start, end, text, conf, n)]"""
    bk = get_backend()
    samples, prev_small, prev_res = [], None, ("", 0.0)
    for t, g in read_frames(video, info, region, fps, a, max(0.5, b - a), cancel):
        if deadline and time.time() > deadline:                      # het gio cho buoc quet lai ky -> dung (giu phan da doc)
            break
        small = g[::3, ::3].astype(np.int16)
        # 'y het khung truoc' = gan nhu khong co diem nao doi manh (chu hien/mat di chi doi vai % diem, nen KHONG dung trung binh toan khung)
        if prev_small is not None and small.shape == prev_small.shape and float(np.mean(np.abs(small - prev_small) > 25)) < 0.002:
            samples.append((t,) + prev_res)
            continue
        try:
            items = bk.ocr(fit_width(g))
        except Cancelled:
            raise
        except Exception:                       # noqa
            items = []
        tx, c = assemble(items, min_conf, p.get("only_cjk", False))
        if tx and not plausible(tx, c):
            tx, c = "", 0.0
        prev_small, prev_res = small, (tx, c)
        samples.append((t, tx, c))
    out, cur = [], None
    for t, tx, c in samples:
        if not tx:
            if cur:
                out.append(cur)
                cur = None
            continue
        if cur and sim(cur["text"], tx) >= 0.8:
            cur["end"] = t + 1.0 / fps
            cur["n"] += 1
            if c > cur["conf"]:
                cur["text"], cur["conf"] = tx, c
        else:
            if cur:
                out.append(cur)
            cur = dict(start=t, end=t + 1.0 / fps, text=tx, conf=c, n=1)
    if cur:
        out.append(cur)
    return [e for e in out if e["n"] >= 2 or (e["conf"] >= 0.85 and len(_norm(e["text"])) >= 4)]


def rescan_all(video, info, p, wins, wide, entries, cancel, log, on_prog=None):
    """Quet lai ky cac cua so 'co tieng ma chua thay sub', CHAY SONG SONG (moi cua so 1 luong, moi luong 1 ban OCR) va GIOI HAN thoi gian that
    (p['rescan_wall'] giay) + tong do dai video (p['rescan_budget'] giay): video dai nhieu nhieu khong the treo hang gio o buoc nay.
    Dong moi duoc them vao `entries` (tai cho, da loai trung). -> so dong tim them. Cua so bi bo se nam lai trong bao cao."""
    budget = float(p.get("rescan_budget", 900))
    wall = float(p.get("rescan_wall") or 0) or max(300.0, min(1800.0, 0.15 * float(info.get("duration") or 0)))   # video dai thi cho quet lai ky lau hon (toi da 30 phut): khong de sot
    deadline = time.time() + wall
    chosen, spent = [], 0.0
    for a, b in wins:
        if spent + (b - a) > budget and chosen:
            break
        chosen.append((a, b))
        spent += b - a
    if len(chosen) < len(wins):
        log("Chỉ quét lại kỹ %d/%d đoạn đầu (giới hạn %d giây hình) — các đoạn còn lại chỉ ghi vào báo cáo." % (len(chosen), len(wins), int(budget)))
    nw = max(1, min(len(chosen), p.get("workers") or default_workers()))
    ran = {"n": 0}

    def job(a, b):
        if cancel() or time.time() > deadline:
            return None
        ran["n"] += 1
        return rescan_window(video, info, p, a, b, wide, fps=5.0, cancel=cancel, deadline=deadline)
    rescued = 0
    with ThreadPoolExecutor(max_workers=nw) as ex:
        futs = [(a, b, ex.submit(job, a, b)) for a, b in chosen]
        for k, (a, b, f) in enumerate(futs):
            if on_prog:
                on_prog(k, len(futs), a)
            try:
                res = f.result()
            except BaseException:
                for _, _, g in futs:
                    g.cancel()
                raise
            for e in (res or []):
                nb = next((o for o in entries if e["start"] <= o["end"] + 0.5 and o["start"] <= e["end"] + 0.5 and sim(o["text"], e["text"]) >= 0.88), None)
                if nb is not None:                                   # cung cau voi dong ben canh -> keo dai moc thoi gian (dung noi dung, chi thieu doan dau/cuoi), khong them dong trung
                    if e["start"] < nb["start"] - 0.05 or e["end"] > nb["end"] + 0.05:
                        nb["start"], nb["end"] = min(nb["start"], e["start"]), max(nb["end"], e["end"])
                        nb["extended"] = True
                        rescued += 1
                elif not _dup(e, entries):
                    e["rescued"] = True
                    entries.append(e)
                    rescued += 1
    if time.time() > deadline and ran["n"] < len(chosen):
        log("Hết thời gian quét lại kỹ (%d giây): đã quét %d/%d đoạn — đoạn chưa quét nằm trong báo cáo." % (int(wall), ran["n"], len(chosen)))
    return rescued


# =============================================================== am thanh: tim cho co TIENG NOI
def speech_segments(video, cancel=None, progress=None):
    """-> [(t0, t1)] cac doan co tieng noi / am thanh noi bat (nang luong 200-3500 Hz cao hon nen cuc bo ~9 dB). Khong nhan dang loi."""
    cmd = [ffmpeg(), "-v", "error", "-nostdin", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=NOWIN, bufsize=1 << 20)
    FR = 320                                                      # 20 ms @ 16 kHz
    win = np.hanning(FR).astype(np.float32)
    lo, hi = 4, 70                                                # bin 50 Hz: 200..3500 Hz
    db, rest = [], b""
    try:
        while True:
            if cancel and cancel():
                raise Cancelled("Đã dừng")
            buf = p.stdout.read(16000 * 2 * 20)
            if not buf:
                break
            buf = rest + buf
            n = (len(buf) // 2) // FR
            if n == 0:
                rest = buf
                continue
            used = n * FR * 2
            x = np.frombuffer(buf[:used], "<i2").astype(np.float32).reshape(n, FR) / 32768.0
            rest = buf[used:]
            sp = np.abs(np.fft.rfft(x * win, axis=1))[:, lo:hi]
            e = np.sqrt((sp ** 2).mean(1)) + 1e-9
            db.extend((20 * np.log10(e)).tolist())
    finally:
        try:
            p.kill()
        except Exception:
            pass
        try:
            p.stdout.close()
        except Exception:
            pass
        p.wait()
    if len(db) < 50:
        return []
    d = np.array(db, np.float32)
    blk = 100                                                     # 2 giay
    nb = max(1, len(d) // blk)
    bg = np.array([np.percentile(d[i * blk:(i + 1) * blk if i < nb - 1 else len(d)], 20) for i in range(nb)])
    k = np.ones(3) / 3.0                                          # lam tron nen giua cac khoi
    bg = np.convolve(np.pad(bg, 1, mode="edge"), k, mode="valid")
    bgf = np.repeat(bg, blk)[:len(d)]
    if len(bgf) < len(d):
        bgf = np.pad(bgf, (0, len(d) - len(bgf)), mode="edge")
    peak = np.percentile(d, 95)
    thr = np.maximum(bgf + 9.0, peak - 38.0)
    flag = d > thr
    segs, s = [], None
    for i, f in enumerate(flag):
        if f and s is None:
            s = i
        elif not f and s is not None:
            segs.append([s, i])
            s = None
    if s is not None:
        segs.append([s, len(flag)])
    merged = []
    for a, b in segs:                                             # noi cac khoang nghi ngan (<=0.4 s), bo doan qua ngan
        if merged and a - merged[-1][1] <= 20:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(a * 0.02, b * 0.02) for a, b in merged if (b - a) >= 15]


def find_gaps(speech, entries, min_len=0.7, tol=0.3, cover=0.25, hole=1.2):
    """Doan co tieng noi ma khong co sub: (1) gan nhu khong co sub trung thoi gian (< `cover` cua doan), hoac (2) trong doan co tieng van con 1 khoang LIEN TUC >= `hole` giay
    khong sub nao phu (vd. chi bat duoc dau cau, mat doan sau) -> tra ve chinh khoang ho do de quet lai dung cho."""
    gaps = []
    cov = sorted((e["start"] - tol, e["end"] + tol) for e in entries)
    for a, b in speech:
        if b - a < min_len:
            continue
        ov, left, pos = 0.0, [], a                      # left = cac khoang trong [a, b] khong co sub phu
        for lo, hi in cov:
            if hi <= pos:
                continue
            if lo >= b:
                break
            if lo > pos:
                left.append((pos, min(lo, b)))
            ov += min(hi, b) - max(lo, pos)
            pos = max(pos, min(hi, b))
            if pos >= b:
                break
        if pos < b:
            left.append((pos, b))
        if ov < cover * (b - a):
            gaps.append((a, b))
        else:
            gaps.extend((x, y) for x, y in left if y - x >= hole)
    return gaps


def merge_windows(gaps, pad=0.6, join=1.0, limit=None):
    w = []
    for a, b in gaps:
        a, b = max(0.0, a - pad), b + pad
        if limit:
            b = min(b, limit)
        if w and a - w[-1][1] <= join:
            w[-1][1] = max(w[-1][1], b)
        else:
            w.append([a, b])
    return [tuple(x) for x in w]


# =============================================================== toan bo
def fmt_t(sec):
    sec = max(0.0, sec)
    return "%02d:%02d:%05.2f" % (int(sec // 3600), int(sec % 3600 // 60), sec % 60)


def _dup(e, entries, thr=0.88):
    """Dong moi co trung dong da co khong: da phu >= 50% thoi gian cua no, hoac cung chu o ngay canh."""
    dur = max(1e-6, e["end"] - e["start"])
    cov = 0.0
    for o in entries:
        lo, hi = max(o["start"], e["start"]), min(o["end"], e["end"])
        if hi > lo:
            cov += hi - lo
        if o["end"] >= e["start"] - 0.5 and o["start"] <= e["end"] + 0.5 and sim(o["text"], e["text"]) >= thr:
            return True
    return cov >= 0.5 * dur


def scan_stats_line(st, secs):
    """Dong thong ke de nguoi dung / nguoi ho tro biet thoi gian tieu o dau (OCR hay doc hinh)."""
    n = int(st.get("ocr", 0))
    avg = (st.get("ocr_sec", 0.0) / n) if n else 0.0
    t = "Thống kê quét: %d khung hình, %d đoạn chữ đổi; OCR %d lần (TB %.2f giây/lần)" % (st.get("frames", 0), st.get("segs", 0), n, avg)
    if st.get("loop_sec"):                                     # tach rieng: do khung hinh (giai ma + mat na) va cho OCR (cong don cac luong / doan quet song song)
        t += "; dò khung hình %d giây (trong đó chờ OCR %d giây), OCR %d giây cộng dồn các luồng" % (st["loop_sec"], st.get("wait_sec", 0), st.get("ocr_sec", 0.0))
    if st.get("skip_cov"):
        t += "; bỏ qua OCR %d đoạn chữ đã có câu tương ứng trong SRT" % st["skip_cov"]
    if st.get("skip_noise"):
        t += "; bỏ qua %d đoạn cực ngắn do nền nhiễu" % st["skip_noise"]
    if st.get("skip_gate"):
        t += "; bỏ %d mảnh nhiễu" % st["skip_gate"]
    if st.get("slices", 1) > 1:
        t += "; quét song song %d đoạn video" % st["slices"]
    return t + "; tổng %d giây." % int(secs)


def fmt_eta(sec):
    """Giay -> 'khoang 7 phut' / 'khoang 1 gio 20 phut' / 'duoi 1 phut'."""
    if sec < 60:
        return "dưới 1 phút"
    m = int(round(sec / 60.0))
    if m < 60:
        return "khoảng %d phút" % m
    h, m = divmod(m, 60)
    return "khoảng %d giờ%s" % (h, (" %d phút" % m) if m else "")


class Eta:
    """Uoc luong thoi gian con lai tu toc do GAN DAY (cua so ~60 giay dong ho that): video 2 gio bat dau cham/nhanh khong deu van uoc luong sat."""

    def __init__(self, total, window=60.0):
        self.total, self.window, self.s = float(total), window, collections.deque()
        self.t0 = time.time()

    def update(self, t):
        now = time.time()
        self.s.append((now, t))
        while len(self.s) > 2 and now - self.s[0][0] > self.window:
            self.s.popleft()

    def left(self):
        """-> giay con lai, hoac None neu chua du du lieu (moi chay <12 giay / chua tien duoc)."""
        if len(self.s) < 2 or self.s[-1][0] - self.t0 < 12.0:
            return None
        (w0, t0), (w1, t1) = self.s[0], self.s[-1]
        if w1 - w0 < 4.0 or t1 - t0 <= 1e-6:
            return None
        return max(0.0, (self.total - t1) * (w1 - w0) / (t1 - t0))


def extract(video, opts=None, log=lambda s: None, progress=lambda pct, text: None, cancel=lambda: False, out_dir=None):
    """Quet chu cung cua 1 video. Tra ve dict(srt, report, entries, gaps_left, low, found_out, seconds, info).
    SRT luu canh video (hoac out_dir neu duoc truyen vao, dung cho test) voi ten = ten video; quet lai thi ghi de thanh 1 ban."""
    t00 = time.time()
    p = dict(DEFAULTS)
    p.update({k: v for k, v in (opts or {}).items() if v is not None})
    info = probe(video, cancel)
    try:
        p["fps"] = max(3.0, min(30.0, float(p["fps"])))             # nguoi dung nhap tu do (3-30 khung/giay)
    except Exception:
        p["fps"] = 10.0
    vfps = float(info.get("fps") or 0)
    if 5.0 <= vfps < p["fps"] - 0.5:                                # video chi co vfps khung/giay: quet nhieu hon chi doc lai cung mot hinh
        log("Video chỉ có %g khung/giây nên quét %g khung/giây (quét nhiều hơn cũng chỉ đọc lại cùng một hình)." % (vfps, vfps))
        p["fps"] = vfps
    dur = info["duration"]
    name = os.path.basename(video)
    log("Video: %s — %dx%d, %.1f phút, %s" % (name, info["w"], info["h"], dur / 60.0, "có tiếng" if info["has_audio"] else "không có tiếng"))
    bk = get_backend()                                             # bao loi thieu OCR som, truoc khi doc video
    note = getattr(bk, "NOTE", "")
    if note:
        log(note)
    with LIVE_LOCK:
        LIVE["ocr"], LIVE["sec"] = 0, 0.0
    do_cov = bool(p["coverage"]) and info["has_audio"] and dur > 1.0

    speech_box = {}

    def audio_job():
        try:
            speech_box["v"] = speech_segments(video, cancel)
        except Cancelled:
            pass
        except Exception as e:                  # noqa
            speech_box["err"] = e
    ta = None
    if do_cov:
        ta = threading.Thread(target=audio_job, daemon=True)
        ta.start()

    eta, last_p = Eta(dur), [0.0]

    def on_time(t):
        if dur <= 0:
            return
        eta.update(t)
        now = time.time()
        if now - last_p[0] < 0.3:                                  # khong bao tien do moi khung hinh (hang tram lan/giay)
            return
        last_p[0] = now
        left = eta.left()
        with LIVE_LOCK:
            nocr, socr = LIVE["ocr"], LIVE["sec"]
        live = ("  ·  OCR %d lần (TB %.2f giây)" % (nocr, socr / nocr)) if nocr >= 5 else ""
        progress(min(70.0, 70.0 * t / dur), "Quét chữ %s / %s%s%s" % (fmt_t(t)[:8], fmt_t(dur)[:8], ("  ·  còn %s (riêng bước quét)" % fmt_eta(left)) if left is not None else "", live))
    stats = {}
    t_scan = time.time()
    log("Quét vùng chữ %s ở %g khung/giây…" % (tuple(round(x, 2) for x in p["region"]), p["fps"]))
    segs = scan_all(video, info, p, on_time=on_time, cancel=cancel, stats=stats, skip_noise=do_cov)
    entries = finalize(segs, p["merge_gap"], p["fps"])
    if not entries and p["outline"]:                                # khong thay gi: co the chu khong co vien den -> thu lai che do khong can vien
        log("Chưa thấy chữ nào — thử lại cho chữ không có viền đen…")
        p["outline"] = False
        eta = Eta(dur)
        segs = scan_all(video, info, p, on_time=on_time, cancel=cancel, stats=stats, skip_noise=do_cov)
        entries = finalize(segs, p["merge_gap"], p["fps"])
    log("Lượt 1: %d dòng chữ (từ %d đoạn)." % (len(entries), len(segs)))
    stats_line = scan_stats_line(stats, time.time() - t_scan)
    log(stats_line)

    gaps_left, found_out, rescued = [], [], 0
    if ta is not None:
        progress(71, "Phân tích tiếng thoại…")
        while ta.is_alive():
            ta.join(0.2)
            if cancel():
                raise Cancelled("Đã dừng")
        speech = speech_box.get("v")
        if speech is None:
            log("Không phân tích được âm thanh (%s) — bỏ qua bước đối chiếu." % speech_box.get("err", "?"))
        else:
            tot = sum(b - a for a, b in speech)
            gaps = find_gaps(speech, entries)
            log("Tiếng thoại: %d đoạn (%.0f giây); %d đoạn có tiếng mà chưa thấy sub." % (len(speech), tot, len(gaps)))
            miss = sum(b - a for a, b in gaps)
            if p.get("auto_region", True) and tot >= 8 and miss > 0.65 * tot:        # hau het tieng noi khong co sub: nhieu kha nang SAI VUNG -> do lai vung sub
                progress(71, "Hầu hết đoạn có tiếng chưa thấy sub — dò lại vùng sub…")
                log("Chỉ %d%% thời gian có tiếng có sub — dò lại vị trí sub trên khung hình…" % int(100 * (1 - miss / tot)))
                reg, hits = autodetect_region(video, info, 24, cancel)
                if reg and abs((reg[1] + reg[3]) / 2 - (p["region"][1] + p["region"][3]) / 2) > 0.07:
                    log("Thấy chữ lặp lại ở vùng %s — quét lại vùng đó…" % (reg,))
                    p2 = dict(p, region=reg)
                    eta = Eta(dur)
                    segs2 = scan_all(video, info, p2, on_time=on_time, cancel=cancel, stats=stats, skip_noise=do_cov)
                    ent2 = finalize(segs2, p["merge_gap"], p["fps"])
                    if len(ent2) > len(entries):
                        entries, p["region"] = ent2, reg
                        gaps = find_gaps(speech, entries)
                        log("Vùng mới cho %d dòng (tốt hơn) — dùng vùng này." % len(entries))
            if gaps and p["rescan"]:
                wins = merge_windows(gaps, limit=dur)
                x0, y0, x1, y1 = p["region"]
                wide = (0.0, max(0.0, y0 - 0.12), 1.0, min(1.0, y1 + 0.04))
                rescued = rescan_all(video, info, p, wins, wide, entries, cancel, log, lambda k, n, a: progress(72 + 20.0 * k / max(1, n), "Quét lại kỹ đoạn có tiếng %d/%d (%s)…" % (k + 1, n, fmt_t(a)[:8])))
                entries.sort(key=lambda e: e["start"])
                log("Quét lại kỹ: tìm thêm %d dòng." % rescued)
                gaps = find_gaps(speech, entries)
            gaps_left = gaps
            # chu nhin thay NGOAI vung sub o cac cho van chua co sub (chi dua vao bao cao, khong dua vao SRT)
            t_out = time.time()
            for k, (a, b) in enumerate(gaps_left[:25]):
                if cancel():
                    raise Cancelled("Đã dừng")
                if time.time() - t_out > 150:                         # chi de ghi chu vao bao cao: khong dung ca chuc phut cho viec phu
                    break
                progress(92 + 5.0 * k / max(1, min(25, len(gaps_left))), "Kiểm tra chữ ngoài vùng sub %d/%d…" % (k + 1, min(25, len(gaps_left))))
                x0, y0, x1, y1 = p["region"]
                for tt in (a + 0.3 * (b - a), a + 0.7 * (b - a)):
                    g = full_frame(video, tt, cancel)
                    if g is None:
                        continue
                    gs = fit_width(g, 1600)                        # toa do o OCR tinh theo anh da thu nho -> H, W cung lay tu anh do
                    try:
                        items = get_backend().ocr(gs)
                    except Cancelled:
                        raise
                    except Exception:           # noqa
                        items = []
                    H, W = gs.shape
                    outside = [i for i in items if i["score"] >= 0.75 and len(_norm(i["text"])) >= 2 and
                               not ((i["box"][1] + i["box"][3]) / 2 >= y0 * H and (i["box"][0] + i["box"][2]) / 2 >= x0 * W and (i["box"][0] + i["box"][2]) / 2 <= x1 * W)]
                    if outside:
                        txt, _ = assemble(outside, 0.75)
                        if txt:
                            found_out.append((tt, txt.replace("\n", " / ")))
                            break
    elif p["coverage"] and not info["has_audio"]:
        log("Video không có âm thanh — bỏ qua bước đối chiếu tiếng thoại.")

    # Lam sach truoc khi ghi: dong tim them o luot quet lai chi duoc nam o cho CHUA co dong nao, gop dong trung, khong de chong gio (2.5.11)
    entries, ghost_drop, ghost_cut = CF.clip_rescued(entries)
    entries, fx = CF.fix_cues(entries)
    fxmsg = CF.describe(fx, ghost_drop, ghost_cut)
    if fxmsg:
        log(fxmsg)
    rescued = sum(1 for e in entries if e.get("rescued"))                    # dem lai sau khi bo dong ma
    progress(97, "Ghi tệp SRT…")
    speed = SV.clamp_speed(p.get("speed") or 1.0)
    if SV.active(speed):                                           # moc thoi gian ve video DA DOI TOC DO (giam/tang) -> SRT khop video do, doc TTS theo no
        SV.scale_entries(entries, speed)
        gaps_left = [(a / speed, b / speed) for a, b in gaps_left]
        found_out = [(t / speed, tx) for t, tx in found_out]
        log("Đã quy mọi mốc thời gian về video tốc độ %s (SRT khớp video đã đổi tốc độ)." % SV.tag(speed))
    dst = out_srt_path(video)                                      # LUON canh video, ten = ten video goc (du co doi toc do hay khong)
    if out_dir:
        dst = os.path.join(out_dir, os.path.basename(dst))
    bak = None                                                     # quet lai -> ghi de thanh 1 ban duy nhat (khong giu ban cu)
    rows = [dict(start=e["start"], end=e["end"], text=e["text"], keep_lines=True) for e in entries]
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    srtio.write_srt(rows, dst)
    low = [e for e in entries if e["conf"] < 0.75 or e.get("rescued")]
    rep = report_text(name, dict(info, duration=info["duration"] / speed) if SV.active(speed) else info, p, entries, gaps_left, low, found_out, rescued, time.time() - t00, bak,
                      speed=speed, extra=stats_line)
    rp = os.path.splitext(dst)[0] + ".kiểm tra sub.txt"
    try:
        with open(rp, "w", encoding="utf-8-sig", newline="") as f:
            f.write(rep.replace("\n", "\r\n"))
    except OSError:
        rp = ""
    progress(100, "Xong")
    checked = bool(ta is not None and speech_box.get("v") is not None)
    complete = bool(entries) and checked and not gaps_left
    if complete:
        summary = "Đã lấy đủ sub: %d dòng, mọi đoạn có tiếng đều có chữ. Đã lưu: %s" % (len(entries), dst)
    elif not entries:
        summary = "Không tìm thấy chữ nào trong vùng đã chọn — kiểm tra lại vùng sub (kéo khung) rồi quét lại."
    elif checked:
        summary = "Đã lưu %d dòng: %s. Còn %d đoạn có tiếng mà chưa thấy sub — xem báo cáo để kiểm tra." % (len(entries), dst, len(gaps_left))
    else:
        summary = "Đã quét xong và lưu %d dòng: %s (chưa đối chiếu được với tiếng thoại)." % (len(entries), dst)
    return dict(srt=dst, report=rp, entries=len(entries), gaps_left=gaps_left, low=len(low), found_out=found_out, rescued=rescued, seconds=time.time() - t00,
                info=info, speech=checked, complete=complete, summary=summary, speed=speed, stats=stats_line)


def report_text(name, info, p, entries, gaps, low, found_out, rescued, secs, bak=None, speed=1.0, extra=""):
    L = ["BÁO CÁO KIỂM TRA SUB — %s" % name, "=" * 60, "",
         "Thời lượng video : %s    Vùng quét: %s    Tốc độ lấy mẫu: %g khung/giây" % (fmt_t(info["duration"])[:8], tuple(round(x, 2) for x in p["region"]), p["fps"]),
         "Số dòng sub      : %d  (trong đó %d dòng tìm thêm ở lượt quét lại kỹ)" % (len(entries), rescued),
         "Thời gian xử lý  : %.0f giây" % secs]
    if SV.active(speed):
        L.append("Tốc độ video     : %s — MỌI mốc giờ trong SRT và báo cáo này là mốc của video đã đổi tốc độ (không phải video gốc)." % SV.tag(speed))
    if extra:
        L.append(extra)
    L += ["", "1) ĐOẠN CÓ TIẾNG MÀ KHÔNG THẤY SUB (%d đoạn)" % len(gaps),
          "   Có thể là lời thoại bị sót, hoặc chỉ là nhạc/tiếng động/nhân vật nói mà phim không có sub. Hãy tua tới các mốc này để nghe và xem."]
    for a, b in gaps[:300]:
        L.append("   %s → %s  (%.1f giây)" % (fmt_t(a)[:11], fmt_t(b)[:11], b - a))
    if len(gaps) > 300:
        L.append("   … và %d đoạn nữa" % (len(gaps) - 300))
    if len(gaps) >= 8 and len(gaps) > 0.2 * max(1, len(entries)):
        L.append("   ⚠ Có khá nhiều đoạn như vậy: có thể bạn đang chọn SAI VÙNG sub hoặc sub có màu tối. Thử kéo lại khung vùng chữ rồi quét lại.")
    L += ["", "2) CHỮ NHÌN THẤY NGOÀI VÙNG SUB Ở NHỮNG CHỖ ĐÓ (%d chỗ, KHÔNG đưa vào SRT)" % len(found_out)]
    for t, tx in found_out[:100]:
        L.append("   %s  %s" % (fmt_t(t)[:11], tx[:120]))
    L += ["", "3) DÒNG CẦN XEM LẠI (độ tin cậy thấp hoặc tìm thêm ở lượt quét lại: %d dòng)" % len(low)]
    for e in low[:400]:
        L.append("   %s  [%s%.0f%%]  %s" % (fmt_t(e["start"])[:11], "tìm thêm · " if e.get("rescued") else "", e["conf"] * 100, e["text"].replace("\n", " / ")[:120]))
    L += ["", "Ghi chú: OCR không thể bảo đảm tuyệt đối 100%. Cách kiểm nhanh nhất: mở video bằng trình phát cùng tệp SRT, tua tới các mốc ở mục 1 và 3."]
    return "\n".join(L) + "\n"


def autodetect_region(video, info=None, samples=30, cancel=None, progress=None):
    """Tu do vung sub: OCR toan khung tai 'samples' thoi diem, tim dai ngang co chu xuat hien dai dien nhat (chu nam gan giua, lap lai nhieu khung).
    -> (region, soKhungCoChu) hoac (None, 0)."""
    info = info or probe(video, cancel)
    dur = info["duration"]
    if dur <= 1:
        return None, 0
    b = get_backend()
    ys, hs = [], []
    for k in range(samples):
        if cancel and cancel():
            raise Cancelled("Đã dừng")
        if progress:
            progress(100.0 * k / samples, "Dò vùng sub %d/%d…" % (k + 1, samples))
        t = dur * (0.04 + 0.92 * (k + 0.5) / samples)
        g = full_frame(video, t, cancel)
        if g is None:
            continue
        H, W = g.shape
        try:
            items = b.ocr(g)
        except Cancelled:
            raise
        except Exception:                       # noqa
            continue
        for i in items:
            if i["score"] < 0.7 or len(_norm(i["text"])) < 2:
                continue
            cx = (i["box"][0] + i["box"][2]) / 2 / W
            if 0.2 <= cx <= 0.8:                                   # chu nam gan giua theo chieu ngang
                ys.append(((i["box"][1] + i["box"][3]) / 2) / H)
                hs.append((i["box"][3] - i["box"][1]) / H)
    if len(ys) < 3:
        return None, 0
    ys = np.array(ys)
    hist, edges = np.histogram(ys, bins=40, range=(0, 1))
    k = int(np.argmax(hist + np.roll(hist, 1) * 0.5 + np.roll(hist, -1) * 0.5))
    center = (edges[k] + edges[k + 1]) / 2
    sel = ys[np.abs(ys - center) < 0.06]
    hh = float(np.median(hs)) if hs else 0.06
    y0 = max(0.0, float(sel.min()) - max(0.04, hh * 1.2))
    y1 = min(1.0, float(sel.max()) + max(0.04, hh * 1.2))
    if y1 - y0 < 0.12:
        mid = (y0 + y1) / 2
        y0, y1 = max(0.0, mid - 0.07), min(1.0, mid + 0.07)
    return (0.0, round(y0, 3), 1.0, round(y1, 3)), int(len(sel))


# =============================================================== tu kiem tra OCR (tren may nguoi dung)
def _cjk_font():
    for f in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/System/Library/Fonts/PingFang.ttc"):
        if os.path.isfile(f):
            return f
    return None


def ocr_selftest(backend=None):
    """Ve chu len anh roi cho OCR doc lai de biet thu vien nhan dang co chay duoc tren may nay khong. -> [(ten, ok, chi tiet)]."""
    from PIL import Image, ImageDraw, ImageFont
    b = backend or get_backend()
    out = []
    cases = [("chữ Latin", "Hello world 2024", None, 0.8)]
    f = _cjk_font()
    if f:
        cases.append(("chữ Hán", "师叔还请告知", f, 0.6))
        cases.append(("chữ Hán 2 dòng", "你好吗\n我很好谢谢", f, 0.6))
    else:
        out.append(("chữ Hán", True, "bỏ qua (máy không có phông chữ Hán để vẽ thử)"))
    for name, text, font_path, need in cases:
        try:
            font = ImageFont.truetype(font_path, 54) if font_path else ImageFont.load_default()
            if not font_path:
                try:
                    font = ImageFont.truetype("arial.ttf", 54)
                except Exception:
                    try:
                        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 54)
                    except Exception:
                        font = ImageFont.load_default()
            lines = text.split("\n")
            img = Image.new("L", (900, 40 + 80 * len(lines)), 40)
            d = ImageDraw.Draw(img)
            for k, ln in enumerate(lines):
                d.text((30, 20 + 80 * k), ln, fill=255, font=font, stroke_width=2, stroke_fill=0)
            arr = np.array(img)
            t, c = assemble(b.ocr(arr), 0.3)
            s = sim(t, text.replace("\n", ""))
            out.append((name, s >= need, "đọc ra %r (giống %.0f%%)" % (t.replace("\n", " / "), s * 100)))
        except Exception as e:                  # noqa
            out.append((name, False, "%s: %s" % (type(e).__name__, str(e)[:160])))
    return out
