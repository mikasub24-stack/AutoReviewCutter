# -*- coding: utf-8 -*-
"""SmartCut - loi: phan tich video (cat canh + cham diem khung dep) va chon doan de ghep du thoi luong dich, can bang giua video dai/ngan."""
import os, re, sys, json, math, subprocess, hashlib, time, threading, socket
import numpy as np

FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
NOWIN = 0x08000000 if os.name == "nt" else 0
FPS = 4                      # tan so lay mau de phan tich
AW, AH = 160, 90


FFMPEG_FINDER = [None]        # Auto Studio gan ham tim ffmpeg DUNG CHUNG vao day (khong tai them ban rieng)


def ffmpeg():
    f = FFMPEG_FINDER[0]
    if f is not None:
        try:
            p = f()
        except Exception:
            p = None
        if p:
            return p
    for n in ("ffmpeg.exe", "ffmpeg"):
        p = os.path.join(APP_DIR, n)
        if os.path.isfile(p):
            return p
    return "ffmpeg"


CHILDREN = set()             # cac tien trinh ffmpeg dang chay (de nut Dung tat duoc ngay)
_CL = threading.Lock()
STOP_EPOCH = [0]             # tang 1 moi lan bam Dung: viec bat dau TRUOC do ma ffmpeg bi tat giua chung thi bo ket qua (viec bat dau SAU khong anh huong)


def popen(args, **kw):
    kw.setdefault("creationflags", NOWIN)
    p = subprocess.Popen(args, **kw)
    with _CL:
        for x in [x for x in CHILDREN if x.poll() is not None]:
            CHILDREN.discard(x)
        CHILDREN.add(p)
    return p


def kill_children():
    """Nut Dung: danh dau da dung va tat NGAY moi tien trinh con dang chay. Tra ve so tien trinh da tat."""
    STOP_EPOCH[0] += 1
    with _CL:
        ps = list(CHILDREN)
    n = 0
    for p in ps:
        try:
            if p.poll() is None:
                p.kill()
                n += 1
        except Exception:
            pass
    return n


# ------------------------------------------------------------------ GIAI MA MOT LAN cho nhieu buoc phan tich
# Truoc day moi video bi giai ma 4 LAN RIENG (do net/canh, nguoi, khuon mat, hieu hinh anh) - tren video dai day la phan ton nhieu thoi gian nhat.
# Nay MOT tien trinh ffmpeg giai ma 1 lan roi tach thanh nhieu dau ra (split), moi dau ra dung DUNG bo loc cu cua buoc do (crop -> fps -> scale -> dinh dang diem anh)
# nen tung byte khung hinh moi buoc nhan duoc khong doi so voi giai ma rieng. Cac dau ra di qua socket 127.0.0.1 (chay duoc ca Windows lan Linux).
_TAPS = threading.local()


def stats_spec(info):
    """(bo loc sau crop, dinh dang diem anh) cua buoc do net/canh."""
    return "fps=%d,scale=%d:%d:flags=fast_bilinear" % (FPS, AW, AH), "rgb24"


class _Tap:
    """Dau ra cua ffmpeg dung chung, dung nhu mot tien trinh con (stdout.read / kill / wait / returncode) de cac ham phan tich khong phai doi cach doc."""
    def __init__(self, group, key, conn):
        self.group, self.key, self.conn = group, key, conn
        self.stdout = conn.makefile("rb", buffering=1 << 20)
        self._rel = False
        self._lk = threading.Lock()

    @property
    def returncode(self):
        return self.group.proc.returncode

    def wait(self, timeout=None):
        return self.group.proc.wait(timeout)

    def poll(self):
        return self.group.proc.poll()

    def kill(self):
        self.release()

    def release(self):
        """Buoc phan tich nay khong doc nua (xong / loi / bi dung): doc bo phan con lai de ffmpeg khong bi ket ghi, het ca nhom thi tat ffmpeg."""
        with self._lk:
            if self._rel:
                return
            self._rel = True
        stdout, conn = self.stdout, self.conn

        def drain():
            try:
                while stdout.read(1 << 20):
                    pass
            except Exception:
                pass
            try:
                stdout.close()
                conn.close()
            except Exception:
                pass
        threading.Thread(target=drain, daemon=True).start()
        self.group._released(self)


class SharedDecode:
    """specs: {khoa: (bo loc sau crop, dinh dang diem anh)}. start() mo ffmpeg + cac dau ra; tap(khoa) tra dau ra cho tung buoc."""
    def __init__(self, path, info, specs, hw=None):
        self.path, self.info, self.specs = path, info or {}, dict(specs)
        self.hw = hw_on() if hw is None else hw
        self.proc, self.taps, self._lk = None, {}, threading.Lock()

    def start(self, wait=60.0):
        keys = list(self.specs)
        if len(keys) < 2:
            raise RuntimeError("can it nhat 2 buoc de giai ma chung")
        servers = {}
        try:
            for k in keys:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.bind(("127.0.0.1", 0))
                s.listen(1)
                servers[k] = s
            crop = _crop_vf(self.info)
            n = len(keys)
            graph = "[0:v]%ssplit=%d%s;" % (crop, n, "".join("[s%d]" % i for i in range(n)))
            graph += ";".join("[s%d]%s[o%d]" % (i, self.specs[k][0], i) for i, k in enumerate(keys))
            cmd = [ffmpeg(), "-v", "error"] + hw_args(self.hw) + ["-i", self.path, "-an", "-sn", "-filter_complex", graph]
            for i, k in enumerate(keys):
                cmd += ["-map", "[o%d]" % i, "-pix_fmt", self.specs[k][1], "-f", "rawvideo", "tcp://127.0.0.1:%d" % servers[k].getsockname()[1]]
            self.proc = popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            t0 = time.time()
            for k in keys:
                s = servers[k]
                s.settimeout(0.3)
                while True:
                    try:
                        conn, _ = s.accept()
                        break
                    except socket.timeout:
                        if self.proc.poll() is not None:
                            raise RuntimeError("ffmpeg thoat truoc khi ket noi cac dau ra (ma %s)" % self.proc.returncode)
                        if time.time() - t0 > wait:
                            raise RuntimeError("ffmpeg khong ket noi cac dau ra sau %d giay" % int(wait))
                conn.settimeout(None)
                self.taps[k] = _Tap(self, k, conn)
        except BaseException:
            self.close()
            raise
        finally:
            for s in servers.values():
                try:
                    s.close()
                except Exception:
                    pass
        return self

    def tap(self, key):
        return self.taps.get(key)

    def _released(self, tap):
        with self._lk:
            alive = [t for t in self.taps.values() if not t._rel]
        if not alive and self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.kill()                       # khong con buoc nao can khung hinh (huy / loi het): tat ffmpeg, dung giai ma uong cong
            except Exception:
                pass

    def close(self):
        for t in list(self.taps.values()):
            t.release()
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass


def use_taps(group, keys):
    """Goi o dau luong cua mot buoc phan tich: dat dau ra chung cho luong nay (open_stream se lay)."""
    _TAPS.taps = {k: group.tap(k) for k in keys if group.tap(k) is not None}


def drop_taps():
    """Goi o cuoi luong (finally): tra lai moi dau ra chua dung (ham phan tich tra ket qua tu cache ma khong mo luong nao)."""
    for t in list((getattr(_TAPS, "taps", None) or {}).values()):
        t.release()
    _TAPS.taps = {}


def open_stream(cmd, key=None):
    """Mo luong khung hinh cho mot buoc phan tich: lan DAU, neu luong nay duoc cap dau ra chung thi dung (khong giai ma lai); khong thi (hoac thu lai sau khi GPU loi) chay ffmpeg rieng nhu truoc."""
    taps = getattr(_TAPS, "taps", None)
    if key and taps and key in taps:
        return taps.pop(key)
    return popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def run(args, **kw):
    inp = kw.pop("input", None)
    timeout = kw.pop("timeout", None)
    ep = STOP_EPOCH[0]
    p = popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL, **kw)
    try:
        out, err = p.communicate(inp, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise
    if STOP_EPOCH[0] != ep:
        raise RuntimeError("Đã dừng")
    return subprocess.CompletedProcess(args, p.returncode, out, err)


HW = {"bad": False, "why": ""}


def hw_on():
    """Giai ma video bang GPU (d3d11va / dxva2 / cuda do ffmpeg tu chon): giai ma la buoc ton nhieu thoi gian nhat khi phan tich video dai. Chi bat tren Windows
    (dat AS_HWACCEL=1 / 0 de ep bat / tat). Loi thi tu chay lai bang CPU (xem with_hw)."""
    v = os.environ.get("AS_HWACCEL", "")
    if v == "0" or HW["bad"]:
        return False
    return os.name == "nt" or v == "1"


class HwFail(Exception):
    """Giai ma GPU loi (ffmpeg thoat != 0 hoac khong ra khung nao) -> chay lai bang CPU."""


def hw_args(hw):
    return ["-hwaccel", "auto"] if hw else []


def with_hw(attempt):
    """attempt(hw: bool) -> ket qua; ham tu raise HwFail khi hw=True ma ffmpeg loi. Thu GPU truoc, loi thi chay lai bang CPU va tu bay gio khong thu GPU nua."""
    if hw_on():
        try:
            return attempt(True)
        except HwFail as e:
            HW["bad"] = True
            HW["why"] = str(e)[:200]
    return attempt(False)


def duration(path):
    r = run([ffmpeg(), "-hide_banner", "-i", path])
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", (r.stderr or b"").decode("utf-8", "ignore"))
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def _lap_var(g):
    g = g.astype(np.float32)
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def detect_crop(path, dur):
    """Tim vien den co dinh (letterbox / pillarbox). Tra ve dict(W, H, crop=(w,h,x,y) hoac None).
    Lay gia tri GIUA (median) cua nhieu diem mau de mot khung sang/chu tran vien khong lam hong ket qua; chi nhan vien doi xung hai ben."""
    W = H = 0
    rects = []
    for f in (0.08, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92):
        t = max(0.0, (dur or 0) * f - 1.0)
        r = run([ffmpeg(), "-hide_banner", "-v", "info", "-ss", "%.2f" % t, "-i", path, "-t", "2.0", "-an", "-sn", "-vf", "fps=3,showinfo,cropdetect=limit=24:round=2", "-f", "null", "-"])
        txt = (r.stderr or b"").decode("utf-8", "ignore")
        m = re.search(r"\bs:(\d+)x(\d+)", txt)
        if m:
            W, H = int(m.group(1)), int(m.group(2))
        c = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", txt)
        if c:
            w, h, x, y = map(int, c[-1])
            if w >= 16 and h >= 16:
                rects.append((x, y, x + w, y + h))
    if not W or not H or len(rects) < 3:
        return dict(W=W, H=H, crop=None)
    x0, y0, x1, y1 = [int(np.median([r[i] for r in rects])) for i in range(4)]
    l, r_, t, b = x0, W - x1, y0, H - y1
    if abs(t - b) > 0.04 * H or min(t, b) < 0.03 * H:           # khong phai vien tren/duoi doi xung -> bo
        y0, y1 = 0, H
    if abs(l - r_) > 0.04 * W or min(l, r_) < 0.03 * W:
        x0, x1 = 0, W
    w, h = (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2
    if w >= 0.97 * W and h >= 0.97 * H:
        return dict(W=W, H=H, crop=None)
    if w * h < 0.12 * W * H:
        return dict(W=W, H=H, crop=None)
    return dict(W=W, H=H, crop=(w, h, x0, y0))


def _crop_vf(info):
    c = info.get("crop") if info else None
    return "crop=%d:%d:%d:%d," % tuple(c) if c else ""


def _inserted_ui(grey, light):
    """Find a flat, text-rich inset (booking page, app or document over footage).
    Require parallel edges and several rows/columns of ink, not just a subtitle.
    Analyses the existing 160x90 sample; no extra OCR or video pass.
    """
    h, w = light.shape
    # A vertical edge is witnessed at many heights, even when the footage
    # behind the overlay moves. Use three-pixel bands to tolerate video compression.
    ps = np.pad(np.cumsum(light, axis=1, dtype=np.int16), ((0, 0), (1, 0)))
    left = ps[:, 3:-3] - ps[:, :-6]
    right = ps[:, 6:] - ps[:, 3:-3]
    rising = (right == 3) & (left <= 1)
    falling = (left == 3) & (right <= 1)
    rise, fall = rising.sum(axis=0), falling.sum(axis=0)
    limit = max(7, round(.16 * h))
    left_cols = sorted(np.flatnonzero(rise >= limit), key=lambda i: -rise[i])[:6]
    right_cols = sorted(np.flatnonzero(fall >= limit), key=lambda i: -fall[i])[:6]
    for a in left_cols:
        for b in right_cols:
            width = b - a
            if width < .23 * w:
                continue
            x0, x1 = a + 3, b + 3
            # White rows must occupy the same rectangle; close brief card dividers.
            filled = ps[:, x1] - ps[:, x0] >= .60 * width
            inside = np.convolve(filled, np.ones(5, dtype=np.int16), mode="same") >= 3
            starts = np.flatnonzero(np.diff(np.r_[False, inside, False].astype(np.int8)) == 1)
            ends = np.flatnonzero(np.diff(np.r_[False, inside, False].astype(np.int8)) == -1)
            for y0, y1 in zip(starts, ends):
                height = y1 - y0
                if height < .28 * h or height * width < .105 * h * w:
                    continue
                if min(rising[y0:y1, a].sum(), falling[y0:y1, b].sum()) < .36 * height:
                    continue
                inset = grey[y0 + 2:y1 - 2, x0 + 2:x1 - 2]
                ink = inset < 191
                if not .008 <= ink.mean() <= .27:
                    continue
                # Multiple lines of dark text/buttons, spread across the panel.
                changes = ink[:, 1:] != ink[:, :-1]
                rows = np.flatnonzero(changes.sum(axis=1) >= 4)
                if len(rows) < max(5, height * .10) or rows[-1] - rows[0] < .35 * height:
                    continue
                cols = np.flatnonzero(changes.sum(axis=0) >= 2)
                if len(cols) >= 12 and cols[-1] - cols[0] >= .42 * width:
                    return True
    return False


def screen_flags(rgb, grey):
    """High-precision browser chrome and title-card cues at the existing analysis size.
    A static image, bright beach, or bottom subtitles alone aren't enough to reject it."""
    n,h,w=grey.shape
    if h<40 or w<80:return np.zeros(n,bool)
    x0,x1=round(.025*w),round(.74*w)
    cap=max(7,round(.134*h))
    top=grey[:,:cap,x0:x1].astype(np.int16)
    tcol=rgb[:,:cap,x0:x1]
    neutral=(tcol.max(axis=3)-tcol.min(axis=3)<23).mean(axis=(1,2))>=.86
    dark_strip=(top[:,:max(5,round(.111*h))]<98).mean(axis=(1,2))>=.78
    lateral=np.abs(np.diff(top,axis=2))
    row_static=(lateral<6).mean(axis=2)
    lines=(np.abs(np.diff(top,axis=1))>=12).mean(axis=2)
    header=(lines>=.48).sum(axis=1)>=2
    tab_rows=(lateral>=13).mean(axis=2)
    ui_header=neutral & dark_strip & header & ((row_static>.89).sum(axis=1)>=2) & ((tab_rows>.045).sum(axis=1)>=2)
    body=grey[:,round(.17*h):round(.82*h),round(.02*w):round(.94*w)].astype(np.int16)
    bright=(body>=199).mean(axis=(1,2)); dark=(body<=35).mean(axis=(1,2))
    panel=(bright>=.29) | (dark>=.46)
    # A mostly black, flat slide with bright glyphs around the centre, not a
    # dim outdoor scene or a normal subtitle running along the bottom.
    full=grey[:,round(.11*h):round(.90*h),round(.05*w):round(.95*w)].astype(np.int16)
    central=full[:,round(.15*full.shape[1]):round(.77*full.shape[1])]
    ink=(central>144).mean(axis=(1,2))
    grad=np.abs(np.diff(full,axis=2))
    title=((full<31).mean(axis=(1,2))>=.83) & ((grad<5).mean(axis=(1,2))>=.87) & (ink>=.004) & (ink<=.125)
    flagged = (ui_header & panel) | title
    # Inset web UI can have no browser chrome and sit on a moving shot.
    light = (grey >= 199) & ((rgb.max(axis=3) - rgb.min(axis=3)) < 40)
    for i in np.flatnonzero(~flagged & (light.mean(axis=(1, 2)) >= .10)):
        flagged[i] = _inserted_ui(grey[i], light[i])
    return flagged


def screen_mask(d):
    n=len(d["mean"])
    a=d.get("screen")
    return np.asarray(a,dtype=bool) if a is not None and len(a)==n else np.zeros(n,bool)


NEW_KEYS = ("mfrac", "dark", "dflat", "flat", "edge", "pal", "sat", "screen", "scene_motion")


def _akey(path):
    return hashlib.md5(("%s|%d|%d|v6" % (path, os.path.getsize(path), int(os.path.getmtime(path)))).encode()).hexdigest()[:16]


def cached_analysis(path):
    """Ket qua phan tich da luu (hoac None). Dung de biet truoc video nay da phan tich chua."""
    cf = os.path.join(os.path.expanduser("~"), "SmartCutData", "cache", _akey(path) + ".json")
    try:
        d = json.load(open(cf, encoding="utf-8"))
        for k in ("sharp", "mean", "std", "diff", "hist") + NEW_KEYS:
            d[k] = np.array(d[k], np.float32)
        return d
    except Exception:
        return None


def analyze(path, progress=lambda f: None, cancel=lambda: False, info=None):
    """Tra ve dict: dur, sharp, mean, std, diff, hist, kem dac trung moi: mfrac (ti le diem anh doi), dark, dflat (den + phang), flat, edge, pal (so muc xam), sat (mau sac); crop.
    info = ket qua detect_crop da co (de nhieu buoc dung chung, khoi do lai)."""
    dur = duration(path)
    d = cached_analysis(path)
    if d is not None:
        return d
    cdir = os.path.join(os.path.expanduser("~"), "SmartCutData", "cache")
    cf = os.path.join(cdir, _akey(path) + ".json")
    ep = STOP_EPOCH[0]
    if info is None:
        info = detect_crop(path, dur)
    fsz = AW * AH * 3

    def attempt(hw):
        vf, pix = stats_spec(info)
        cmd = [ffmpeg(), "-v", "error"] + hw_args(hw) + ["-i", path, "-an", "-sn", "-vf", _crop_vf(info) + vf, "-pix_fmt", pix, "-f", "rawvideo", "-"]
        p = open_stream(cmd, "stats")
        acc = {k: [] for k in ("sharp", "mean", "std", "diff", "hist") + NEW_KEYS}
        prev = None
        prevh = None
        n = 0
        while True:
            buf = p.stdout.read(fsz * 120)
            if not buf:
                break
            k = len(buf) // fsz
            if k == 0:
                break
            rgb = np.frombuffer(buf[:k * fsz], np.uint8).reshape(k, AH, AW, 3)
            g = ((rgb[..., 0].astype(np.uint16) * 77 + rgb[..., 1].astype(np.uint16) * 150 + rgb[..., 2].astype(np.uint16) * 29) >> 8).astype(np.uint8)
            acc["screen"].extend(screen_flags(rgb,g).tolist())
            gf = g.astype(np.float32)
            lap = gf[:, 1:-1, 1:-1] * 4 - gf[:, :-2, 1:-1] - gf[:, 2:, 1:-1] - gf[:, 1:-1, :-2] - gf[:, 1:-1, 2:]
            acc["sharp"].extend(lap.reshape(k, -1).var(axis=1).tolist())
            acc["mean"].extend(gf.reshape(k, -1).mean(axis=1).tolist())
            acc["std"].extend(gf.reshape(k, -1).std(axis=1).tolist())
            g16 = g.astype(np.int16)
            pv = np.concatenate([g16[:1] if prev is None else prev[None], g16[:-1]], axis=0)
            ad = np.abs(g16 - pv)
            if prev is None:
                ad[0] = 0
            acc["diff"].extend(ad.reshape(k, -1).mean(axis=1).tolist())
            acc["mfrac"].extend((ad > 14).reshape(k, -1).mean(axis=1).tolist())
            shot=ad[:, round(.14*AH):round(.80*AH), round(.10*AW):round(.90*AW)]
            acc["scene_motion"].extend((shot>14).mean(axis=(1,2)).tolist())
            prev = g16[-1]
            grad = np.maximum(np.abs(np.diff(gf, axis=2))[:, :-1, :], np.abs(np.diff(gf, axis=1))[:, :, :-1])
            dk = gf < 26
            acc["dark"].extend(dk.reshape(k, -1).mean(axis=1).tolist())
            acc["dflat"].extend((dk[:, :-1, :-1] & (grad <= 2)).reshape(k, -1).mean(axis=1).tolist())
            acc["flat"].extend((grad <= 2).reshape(k, -1).mean(axis=1).tolist())
            acc["edge"].extend((grad > 40).reshape(k, -1).mean(axis=1).tolist())
            mx = rgb.max(axis=3).astype(np.int16) - rgb.min(axis=3)
            acc["sat"].extend((mx.reshape(k, -1).mean(axis=1) / 255.0).tolist())
            for i in range(k):
                fr = g[i].ravel()
                h = np.bincount(fr >> 3, minlength=32).astype(np.float32); h /= h.sum()
                acc["hist"].append(0.0 if prevh is None else float(np.abs(h - prevh).sum() / 2))
                prevh = h
                cnt = np.sort(np.bincount(fr, minlength=256))[::-1]
                acc["pal"].append(int(np.searchsorted(np.cumsum(cnt) / cnt.sum(), 0.90) + 1))
            n += k
            if dur:
                progress(min(0.99, n / FPS / dur))
            if cancel():
                p.kill(); raise RuntimeError("Đã dừng")
        p.wait()
        if STOP_EPOCH[0] != ep:
            raise RuntimeError("Đã dừng")                          # bi tat giua chung: KHONG luu ket qua cat dut vao cache
        if hw and (p.returncode != 0 or n < 2):
            raise HwFail("ffmpeg giai ma GPU loi (ma %s, %d khung)" % (p.returncode, n))
        return acc, n

    acc, n = with_hw(attempt)
    if n < 2:
        raise RuntimeError("Không đọc được video: " + os.path.basename(path))
    d = {k: np.array(v, np.float32) for k, v in acc.items()}
    d["dur"] = dur or n / FPS
    d["crop"] = list(info["crop"]) if info.get("crop") else None
    d["src_wh"] = [info.get("W", 0), info.get("H", 0)]
    try:
        os.makedirs(cdir, exist_ok=True)
        json.dump({k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in d.items()}, open(cf, "w", encoding="utf-8"))
    except Exception:
        pass
    progress(1.0)
    return d


class _Detectors:
    """Bo nhan dien nguoi cua OpenCV 4 (khuon mat chinh dien + nua nguoi + dang di bo HOG). Khong can tai them gi.
    OpenCV 5 da bo cac bo nhan dien nay -> build.bat cai ban 4.x."""
    def __init__(self):
        import cv2
        self.cv2 = cv2
        if not hasattr(cv2, "CascadeClassifier"):
            raise RuntimeError("OpenCV khong co CascadeClassifier (can opencv-python-headless 4.x)")
        hc = cv2.data.haarcascades

        def load(n):
            c = cv2.CascadeClassifier(os.path.join(hc, n))
            return None if c.empty() else c
        self.face = load("haarcascade_frontalface_default.xml")
        self.prof = load("haarcascade_profileface.xml")
        self.upper = load("haarcascade_upperbody.xml")
        self.hog = None
        try:
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        except Exception:
            self.hog = None
        if not (self.face or self.upper or self.hog):
            raise RuntimeError("Khong nap duoc bo nhan dien nguoi cua OpenCV")

    def find(self, g):
        """g: anh xam uint8. -> (co nguoi 0/1, ti le dien tich lon nhat cua khung nguoi, ti le dien tich lon nhat cua KHUON MAT that (khong nhan 3))"""
        cv2 = self.cv2
        h, w = g.shape[:2]
        area = float(w * h)
        ms = max(18, int(0.05 * min(w, h)))
        e = cv2.equalizeHist(g)
        best = 0.0
        fbest = 0.0                                                  # khuon mat to nhat (dien tich that, de nhan ra canh mat to kieu selfie)
        if self.face is not None:
            for (x, y, fw, fh) in self.face.detectMultiScale(e, 1.15, 5, minSize=(ms, ms)):
                best = max(best, fw * fh * 3.0 / area)               # khuon mat ~ 1/3 than nguoi
                fbest = max(fbest, fw * fh / area)
        if best <= 0 and self.hog is not None:
            try:
                rects, wts = self.hog.detectMultiScale(g, winStride=(8, 8), padding=(8, 8), scale=1.05)
                for (x, y, rw, rh), wt in zip(rects, np.ravel(wts)):
                    if wt >= 0.6:
                        best = max(best, rw * rh / area)
            except Exception:
                pass
        if best <= 0:
            for c, mn in ((self.upper, ms * 2), (self.prof, ms)):
                if c is None:
                    continue
                for (x, y, rw, rh) in c.detectMultiScale(e, 1.1, 4, minSize=(mn, mn)):
                    best = max(best, rw * rh / area)
                if best > 0:
                    break
        return (1 if best > 0 else 0), float(min(best, 1.0)), float(min(fbest, 1.0))


_DET = {}


def get_detectors():
    """Tra ve bo nhan dien nguoi hoac None neu may khong co (khong bao gio nem loi)."""
    if "d" not in _DET:
        try:
            _DET["d"] = _Detectors()
        except Exception as e:
            _DET["d"] = None
            _DET["err"] = str(e)
    return _DET["d"]


def have_people_detector():
    return get_detectors() is not None


PPL_STEP = 2.0          # giay giua 2 khung tim nguoi


def ppl_spec(info):
    """(bo loc sau crop, dinh dang diem anh, rong, cao) cua buoc tim nguoi: khung xam, canh dai 320."""
    info = info or {}
    c = info.get("crop")
    W, H = (c[0], c[1]) if c else (info.get("W") or 1280, info.get("H") or 720)
    sc = 320.0 / max(W, H)
    sw, sh = max(32, int(round(W * sc / 2)) * 2), max(32, int(round(H * sc / 2)) * 2)
    return "fps=1/%g,scale=%d:%d" % (PPL_STEP, sw, sh), "gray", sw, sh


def detect_people(path, dur, crop_info=None, progress=lambda f: None, cancel=lambda: False, detectors=None):
    """Cu moi PPL_STEP giay lay 1 khung, tim nguoi (mat / nua nguoi / toan than). Tra ve dict(p=[0/1 moi giay], a=[ti le dien tich]) hoac None neu khong co OpenCV.
    Ket qua luu cache canh file phan tich."""
    key = hashlib.md5(("%s|%d|%d|p3" % (path, os.path.getsize(path), int(os.path.getmtime(path)))).encode()).hexdigest()[:16]
    cdir = os.path.join(os.path.expanduser("~"), "SmartCutData", "cache")
    cf = os.path.join(cdir, key + "_ppl.json")
    try:
        d = json.load(open(cf, encoding="utf-8"))
        return dict(p=np.array(d["p"], np.float32), a=np.array(d["a"], np.float32), f=np.array(d.get("f", []), np.float32), step=float(d.get("step", PPL_STEP)))
    except Exception:
        pass
    det = detectors or get_detectors()
    if det is None:
        return None
    ep = STOP_EPOCH[0]
    info = crop_info if crop_info is not None else detect_crop(path, dur)
    vf, pix, sw, sh = ppl_spec(info)
    fsz = sw * sh

    def attempt(hw):
        cmd = [ffmpeg(), "-v", "error"] + hw_args(hw) + ["-i", path, "-an", "-sn", "-vf", _crop_vf(info) + vf, "-pix_fmt", pix, "-f", "rawvideo", "-"]
        pr = open_stream(cmd, "ppl")
        ps, as_, fs = [], [], []
        while True:
            buf = pr.stdout.read(fsz)
            if len(buf) < fsz:
                break
            g = np.frombuffer(buf, np.uint8).reshape(sh, sw)
            try:
                r = det.find(g)
                p, a, f = (r[0], r[1], r[2] if len(r) > 2 else 0.0)
            except Exception:
                p, a, f = 0, 0.0, 0.0
            ps.append(p); as_.append(a); fs.append(f)
            if dur:
                progress(min(0.99, len(ps) * PPL_STEP / max(dur, 1.0)))
            if cancel():
                pr.kill(); raise RuntimeError("Đã dừng")
        pr.wait()
        if STOP_EPOCH[0] != ep:
            raise RuntimeError("Đã dừng")
        if hw and (pr.returncode != 0 or not ps):
            raise HwFail("ffmpeg giai ma GPU loi (ma %s, %d khung)" % (pr.returncode, len(ps)))
        return ps, as_, fs

    ps, as_, fs = with_hw(attempt)
    out = dict(p=np.array(ps, np.float32), a=np.array(as_, np.float32), f=np.array(fs, np.float32), step=PPL_STEP)
    try:
        os.makedirs(cdir, exist_ok=True)
        json.dump(dict(p=out["p"].tolist(), a=out["a"].tolist(), f=out["f"].tolist(), step=PPL_STEP), open(cf, "w", encoding="utf-8"))
    except Exception:
        pass
    progress(1.0)
    return out


def scenes_of(d, sens=1.0):
    """Danh sach (bat dau, ket thuc) giay cua tung canh, dua tren thay doi histogram / khung hinh."""
    n = len(d["hist"])
    h = d["hist"]
    thr = max(0.30, float(np.median(h) + 5 * (np.median(np.abs(h - np.median(h))) + 1e-3))) / max(sens, 0.2)
    cuts = [0]
    for i in range(1, n):
        if (h[i] > thr or d["diff"][i] > 38) and i - cuts[-1] >= 2:
            cuts.append(i)
    cuts.append(n)
    return [(a / FPS, b / FPS) for a, b in zip(cuts[:-1], cuts[1:]) if b > a]


def _rank01(x):
    if len(x) < 2:
        return np.ones(len(x), np.float32)
    o = np.argsort(np.argsort(x))
    return (o / (len(x) - 1)).astype(np.float32)


STILL = 0.004          # ti le diem anh doi (>14/255) trung binh duoi muc nay = canh tinh
LIGHT_MEAN, LIGHT_FLAT, LIGHT_SAT = 224, 0.64, 0.09   # trang trang phang: sang TB, ti le diem phang, do bao hoa mau toi da (xem frame_flags)


def frame_flags(d):
    """Co cho tung khung (4 khung/giay): (den hoan toan, do hoa / chu tren nen den / nen tron it mau).
    Vi du man hinh 'like comment share + subscribe' tren nen den: nen den phang >= 77%, chi ~6 muc xam."""
    n = len(d["mean"])
    black = d["mean"] < 14
    tc = d.get("textcard")                                     # the chu tren nen mau / mo / chuyen mau (textcard.py doc chu)
    cards = np.asarray(tc, bool) if tc is not None and len(tc) == n else np.zeros(n, bool)
    if not all(k in d and len(d[k]) == n for k in ("dflat", "pal", "flat")):
        return black, screen_mask(d) | cards
    dflat, pal, flat = d["dflat"], d["pal"], d["flat"]
    black = black | (dflat >= 0.88)
    gfx = ((dflat >= 0.45) & (pal <= 24)) | (dflat >= 0.80) | ((pal <= 6) & (flat >= 0.80))
    sat = d.get("sat")
    if sat is not None and len(sat) == n:
        # Trang trang phang: quang cao / mockup app dien thoai / infographic / slide nen trang (chu, the, khung may tren nen trang).
        # Chi dung cac so da luu trong cache (khong phan tich lai video): sang TB >= 224, >= 64% diem anh phang, gan nhu khong mau.
        # Canh that (bai bien, troi nhieu may, tuyet co nguoi) it khi vua sang vua phang vua xam nhu the.
        gfx = gfx | ((d["mean"] >= LIGHT_MEAN) & (flat >= LIGHT_FLAT) & (np.asarray(sat) <= LIGHT_SAT))
    return black, gfx | screen_mask(d) | cards


def quality(d):
    """Diem 0..1 cho tung mau: net, du sang, tuong phan, chuyen dong vua phai; khung den/chay sang = 0."""
    sharp = _rank01(d["sharp"])
    m = d["mean"]
    expo = 1 - np.clip(np.abs(m - 125) / 125, 0, 1)
    con = np.clip(d["std"] / 45.0, 0, 1)
    mo = d["diff"]
    med = float(np.median(mo)) + 1e-3
    motion = np.exp(-((np.log((mo + 0.5) / (med + 0.5))) ** 2) / 2.0)          # gan muc chuyen dong dien hinh cua video
    q = 0.42 * sharp + 0.22 * expo + 0.18 * con + 0.18 * motion
    q[(m < 14) | (m > 242)] = 0.0
    q[d["diff"] > 38] *= 0.2                                                 # khung ngay cho cat canh
    bl, gf = frame_flags(d)
    q[bl | gf] = 0.0                                                         # nen den / chu / do hoa: khong bao gio chon
    if "mfrac" in d and len(d["mfrac"]) == len(q):
        k = 5
        mf = np.convolve(np.pad(d["mfrac"], (k // 2, k // 2), mode="edge"), np.ones(k) / k, mode="valid")
        q[mf < STILL] *= 0.4                                                 # canh tinh: ha diem de uu tien canh co chuyen dong
    return q


def make_window_filter(d):
    """Compile a gate shared by first-pass, emergency fill and manual nudge."""
    black,gfx=frame_flags(d)
    forbidden=np.r_[0,np.cumsum(black|gfx)]
    motion=d.get("scene_motion",d.get("mfrac"))
    n=len(black)
    active=np.r_[0,np.cumsum(np.asarray(motion)>=STILL)] if motion is not None and len(motion)==n else None
    def check(a,b):
        lo=max(0,min(n,int(math.floor(a*FPS+1e-7))))
        hi=max(lo,min(n,int(math.ceil(b*FPS-1e-7))))
        if hi<=lo or forbidden[hi]!=forbidden[lo]:return False
        if active is None:return True
        # Exclude the first diff: it could be a cut INTO a still image.
        inner=min(hi,lo+1)
        frames=hi-inner
        return frames>0 and active[hi]-active[inner]>=max(2,math.ceil(frames*.34))
    return check


def candidates(d, L, margin=0.35, step=0.5, sens=1.0, min_len=None, gap=2.5):
    """Moi canh cho 1+ cua so dai L giay (khong vuot ranh gioi canh), moi cua so kem diem. min_len < L cho phep canh ngan."""
    q = quality(d)
    allowed=make_window_filter(d)
    out = []
    for s, e in scenes_of(d, sens):
        a, b = s + margin, e - margin
        if s <= 0.01:
            a = s + 0.1
        if b - a < L - 1e-6:
            if min_len and b - a >= min_len and allowed(a,b):
                out.append(dict(start=a, end=b, score=float(q[int(a * FPS):max(int(a * FPS) + 1, int(b * FPS))].mean()), scene=(s, e), short=True))
            continue
        nslot = max(1, int((b - a) // (L * gap)))
        edges = np.linspace(a, b, nslot + 1)
        for k in range(nslot):
            lo, hi = edges[k], edges[k + 1]
            best = None
            t = lo
            while t + L <= hi + 1e-6:
                i0, i1 = int(round(t * FPS)), int(round((t + L) * FPS))
                seg = q[i0:i1]
                if len(seg) and allowed(t,t+L):
                    sc = float(seg.mean() - 0.5 * (seg.min() == 0))
                    if best is None or sc > best["score"]:
                        best = dict(start=t, end=t + L, score=sc, scene=(s, e), short=False)
                t += step
            if best:
                out.append(best)
    return out


def allocate(durs, cands, K, balance=0.5):
    """Chia K canh cho cac video: can bang (balance 0 = deu nhau, 1 = ti le theo do dai), moi video it nhat 1 neu du, khong vuot so canh kha dung."""
    n = len(durs)
    cap = [len(c) for c in cands]
    w = np.array([max(d, 1.0) ** balance for d in durs], np.float64)
    q = [0] * n
    if K >= n:
        q = [1 if cap[i] > 0 else 0 for i in range(n)]
    left = K - sum(q)
    active = [i for i in range(n) if q[i] < cap[i]]
    while left > 0 and active:
        tw = sum(w[i] for i in active)
        quota = {i: left * w[i] / tw for i in active}
        add = {i: min(int(quota[i]), cap[i] - q[i]) for i in active}
        if sum(add.values()) == 0:                       # chia not theo phan du lon nhat
            i = max(active, key=lambda i: quota[i] - 0)
            add[i] = 1
        for i, a in add.items():
            q[i] += a; left -= a
        active = [i for i in active if q[i] < cap[i]]
    return q, left


def pick(cands, quota, dur):
    """Chon quota canh trong 1 video: chia dong thoi gian thanh quota doan deu nhau, lay canh dep nhat moi doan (phan bo deu), thieu thi bo sung canh diem cao nhat."""
    if quota <= 0 or not cands:
        return []
    if quota >= len(cands):
        return sorted(cands, key=lambda c: c["start"])
    chosen = []
    bins = np.linspace(0, dur, quota + 1)
    left = list(cands)
    for k in range(quota):
        inb = [c for c in left if bins[k] <= (c["start"] + c["end"]) / 2 < bins[k + 1] or (k == quota - 1 and (c["start"] + c["end"]) / 2 >= bins[k])]
        if inb:
            c = max(inb, key=lambda c: c["score"]); chosen.append(c); left.remove(c)
    while len(chosen) < quota and left:
        c = max(left, key=lambda c: c["score"]); chosen.append(c); left.remove(c)
    return sorted(chosen, key=lambda c: c["start"])


def _plan_once(analyses, target, L, balance, margin, sens, banned, allow_short):
    K = max(1, int(round(target / L)))
    Le = target / K
    durs = [d["dur"] for d in analyses]
    for gap in (2.5, 1.6, 1.0):
        cands = []
        for vi, d in enumerate(analyses):
            cs = [c for c in candidates(d, Le, margin, 0.5, sens, min_len=(Le * 0.6 if allow_short else None), gap=gap) if (vi, round(c["start"], 1)) not in banned]
            cands.append(cs)
        good = [[c for c in cs if c["score"] >= 0.2] for cs in cands]            # bo canh toi/mo/chay sang neu van du so luong
        if sum(len(g) for g in good) >= K and all(len(g) > 0 for g in good):
            cands = good
        q, left = allocate(durs, cands, K, balance)
        if left == 0:
            break
    clips = []
    for vi, d in enumerate(analyses):
        for c in pick(cands[vi], q[vi], d["dur"]):
            clips.append(dict(v=vi, start=c["start"], end=c["end"], score=c["score"], short=c.get("short", False)))
    info = dict(K=K, Le=Le, quota=q, avail=[len(c) for c in cands], missing=left, total=float(sum(c["end"] - c["start"] for c in clips)), gap=gap)
    return clips, info


def plan(analyses, target, L, balance=0.5, margin=0.35, sens=1.0, banned=(), allow_short=False):
    """analyses: list dict analyze(). Tra ve (clips, info). clips: list dict(v, start, end, score).
    Thieu canh -> tu noi long dan: lay nhieu doan hon trong cung mot canh dai (cach nhau >= 1.6L roi >= 1.0L).
    Van thieu -> thu doi do dai moi canh (L x 0.85, 1.2, 0.7, 1.5, 0.5, 2: gan do dai nguoi dung chon nhat truoc) de DU DUNG thoi luong dich:
    video nhieu canh ngan thi canh ngan hon se du, video it canh dai thi canh dai hon se du. info['L_req'] = do dai nguoi dung chon, info['Le'] = do dai thuc dung,
    info['L_auto'] = True neu da doi do dai."""
    clips, info = _plan_once(analyses, target, L, balance, margin, sens, banned, allow_short)
    info["L_req"], info["L_auto"] = L, False
    if info["missing"] > 0:
        best = (info["missing"] * info["Le"], clips, info)
        for mul in (0.85, 1.2, 0.7, 1.5, 0.5, 2.0):
            L2 = L * mul
            if L2 < 1.0 or L2 > target:
                continue
            c2, i2 = _plan_once(analyses, target, L2, balance, margin, sens, banned, allow_short)
            i2["L_req"], i2["L_auto"] = L, True
            short = i2["missing"] * i2["Le"]
            if short < best[0] - 1e-6:
                best = (short, c2, i2)
            if i2["missing"] == 0:
                break
        clips, info = best[1], best[2]
    return clips, info


def export_clip(src, start, length, dst, aspect="keep", copy=False, height=1080):
    vf = []
    if aspect == "16:9":
        vf = ["scale=-2:%d:force_original_aspect_ratio=increase" % height, "crop=ceil(%d*16/9/2)*2:%d" % (height, height)]
    elif aspect == "9:16":
        vf = ["scale=-2:%d:force_original_aspect_ratio=increase" % 1920, "crop=1080:1920"]
    cmd = [ffmpeg(), "-y", "-v", "error", "-ss", "%.3f" % start, "-i", src, "-t", "%.3f" % length]
    if copy and not vf:
        cmd += ["-c", "copy"]
    else:
        if vf:
            cmd += ["-vf", ",".join(vf)]
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-movflags", "+faststart", dst]
    r = run(cmd)
    if r.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError("ffmpeg lỗi: " + (r.stderr or b"").decode("utf-8", "ignore")[-200:])


def thumb(src, t, dst, w=320):
    run([ffmpeg(), "-y", "-v", "error", "-ss", "%.2f" % t, "-i", src, "-frames:v", "1", "-vf", "scale=%d:-2" % w, dst])
    return os.path.exists(dst)
