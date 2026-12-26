# -*- coding: utf-8 -*-
"""Timeline cua Edit kieu CapCut: dai hinh thu nho tren clip video, song am tren audio, hinh xem truoc cho anh / nhan dan.
Phan tinh toan nam o day (khong dung Tk) de kiem thu duoc; edit_tab.draw_timeline chi ve ket qua."""
from bisect import bisect_left, bisect_right
import collections
import copy
import io
import math
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

from PIL import Image, ImageOps

import edit_render as R

RULER = 22                                    # thuoc thoi gian cao nhu CapCut: de bam vao de nhay / luot vach phat
MINS = (60, 30, 24, 30, 42)          # Video, Anh/logo, Che mo, Chu/SRT, Am thanh: cao co dinh kieu CapCut, hang video chi cao hon mot chut
COMPACT_MINS = (30, 22, 19, 22, 30)   # khung timeline thap (man laptop): cac hang co dan lai cho du hien, khong khuat hang video / tieng
COMPACT_STEP = 24
LANE_ORDER = (1, 3, 2, 0, 4)  # Lớp phủ ở trên video chính, tiếng ở dưới; ID của hàng giữ nguyên.
LANE_GAP = 5
SUB_GAP = 4                          # khe giua hai hang con trong cung mot lan
RULER_GAP = 8
TRACK_TOP = RULER + RULER_GAP
TRACK_BOTTOM_GAP = 7
PEAK_RATE = 100.0                             # diem bien do / giay (10 ms mot diem: phong to van thay tung nhip nhu CapCut)
THUMB_H = 64
BUCKET = .5                                   # giay: cac khung gan nhau dung chung mot hinh thu nho
MAX_THUMBS = 3000                              # ~22 KB / hinh: du cho timeline hang nghin doan ma khong nap di nap lai
TRIES, RETRY = 3, 15.0                        # nap loi: toi da so lan, cach nhau (giay)
NOTIFY = .5                                   # giay: ve lai toi da 2 lan / giay khi dang nap


VIDEO_FLOOR = 42                              # hang Video thap nhat (px) khi khung timeline bi keo thap
ROW_STEP = 32                                 # moi hang con them vao mot lan: cao them chung nay (than thanh ~26 px + khe 5 px) -> lop chong nhau tach thanh hang RIENG thoang, de bam / keo / chon (kieu CapCut)
AUDIO_ROW_STEP = 50                           # hang tieng con cao hon de con thay song am
MAX_ROWS = 40                                 # nhu CapCut: chong bao nhieu lop cung moi lop mot hang (khong vua khung thi cuon)


def _lane_mins(audio_rows, image_rows, blur_rows, text_rows, full=1.0):
    """Chieu cao toi thieu tung hang; full = 1 kieu CapCut thoang, 0 = gon (man thap), o giua thi noi suy."""
    f = max(0., min(1., full))
    mins = [int(c + (m - c) * f) for m, c in zip(MINS, COMPACT_MINS)]
    mins[0] = max(mins[0], VIDEO_FLOOR)      # hang Video khong bi ep qua mong khi khung thap (con thay ro hinh), thieu cho thi cuon
    step = int(COMPACT_STEP + (ROW_STEP - COMPACT_STEP) * f)
    mins[1] += step * (max(1, int(image_rows)) - 1)
    mins[2] += step * (max(1, int(blur_rows)) - 1)
    mins[3] += step * (max(1, int(text_rows)) - 1)
    mins[4] += int(COMPACT_STEP + (AUDIO_ROW_STEP - COMPACT_STEP) * f) * (max(1, int(audio_rows)) - 1)
    return mins


def lane_layout(height, audio_rows=1, image_rows=1, blur_rows=1, text_rows=1, *, ruler=RULER):
    """[(y, cao)] cho 5 hang: cao co dinh (khong gian ra theo khung), ca cum nam giua khung nhu CapCut.
    Lop chong nhau xep nhieu hang con (am thanh, anh / video chong, che mo, chu) thi hang do cao them cho moi hang con (ROW_STEP)."""
    rows = (audio_rows, image_rows, blur_rows, text_rows)
    room = int(height) - ruler - RULER_GAP - TRACK_BOTTOM_GAP - LANE_GAP * (len(LANE_ORDER) - 1)
    mins = _lane_mins(*rows)
    if room < sum(mins):                                    # khung thap: co hang lai truoc khi phai cuon
        low = sum(_lane_mins(*rows, full=0.))
        mins = _lane_mins(*rows, full=(room - low) / max(1, sum(mins) - low))
        spare = sum(mins) - room                             # chi thieu vai px: ep hang Video them mot chut de khoi phai cuon
        if 0 < spare <= mins[0] - COMPACT_MINS[0]:
            mins[0] -= spare
    hs = mins
    out, y = [(0, 0)] * len(hs), ruler + RULER_GAP + (max(sum(hs), room) - sum(hs)) // 2
    for i in LANE_ORDER:
        out[i] = y, hs[i]
        y += hs[i] + LANE_GAP
    return out


def min_height(audio_rows=1, image_rows=1, blur_rows=1, text_rows=1, *, ruler=RULER):
    """Chieu cao canvas toi thieu de du cho cac hang (khong tinh phan gian ra)."""
    return ruler + RULER_GAP + TRACK_BOTTOM_GAP + LANE_GAP * (len(LANE_ORDER) - 1) + sum(_lane_mins(audio_rows, image_rows, blur_rows, text_rows))


def stack_rows(spans, max_rows=2):
    """Xep cac doan [(a, b), ...] chong nhau vao toi da max_rows hang (hang dau con trong thi vao hang dau).
    Tra ve (list chi so hang theo thu tu dau vao, so hang da dung). Het hang thi doan vao hang ket thuc som nhat."""
    order = sorted(range(len(spans)), key=lambda i: spans[i][0])
    ends, rows = [], [0] * len(spans)
    for i in order:
        a, b = spans[i]
        for k, e in enumerate(ends):
            if a >= e - 1e-6:
                rows[i] = k
                ends[k] = max(e, b)
                break
        else:
            if len(ends) < max_rows:
                ends.append(b)
                rows[i] = len(ends) - 1
            else:
                k = min(range(len(ends)), key=lambda j: ends[j])
                rows[i] = k
                ends[k] = max(ends[k], b)
    return rows, max(1, len(ends))


def wave_columns(peaks, rate, s0, s1, columns):
    """Bien do lon nhat cho tung cot trong khoang nguon [s0, s1] giay -> list[float] 0..1 (do dai `columns`)."""
    import numpy as np
    n = len(peaks)
    if n == 0 or columns <= 0 or s1 <= s0:
        return [0.] * max(0, columns)
    idx = np.linspace(s0 * rate, s1 * rate, columns + 1)
    a = np.clip(idx[:-1].astype(int), 0, n - 1)
    out = np.maximum.reduceat(peaks, a).astype(float)
    end = min(n, max(int(a[-1]) + 1, int(idx[-1])))
    out[-1] = float(peaks[a[-1]:end].max())            # cot cuoi gom den het khoang
    out = np.where(idx[:-1] >= n, 0., out)              # nam ngoai du lieu: lang
    return out.tolist()


def wave_polygon(values, x0, mid, amp, step=2):
    """Da giac doi xung quanh duong giua: [x, y, x, y, ...] (nua tren di xuoi, nua duoi di nguoc). Bien do nen nhe (^0.6) cho tieng nho van thay."""
    if not values:
        return []
    top, bot = [], []
    for i, v in enumerate(values):
        h = max(1., amp * (max(0., min(1., v)) ** .6))
        x = x0 + i * step
        top += [x, mid - h]
        bot += [x, mid + h]
    pts = top
    for i in range(len(bot) - 2, -1, -2):
        pts += [bot[i], bot[i + 1]]
    return pts


WAVE_FLOOR_DB, WAVE_CEIL_DB = -40., -8.     # duoi -40 dB la phang; tu -8 dB (so voi dinh cua tep) la cham nguong, co dinh cam do nhu CapCut
WAVE_TIP, WAVE_TOP = (255, 140, 46), (236, 58, 48)


def wave_levels(values, gain=1.0):
    """Bien do 0..1 -> do cao cot 0..1 theo thang dB (tieng noi nhin day nhu CapCut); gain = am luong dang dat cho doan do."""
    import numpy as np
    v = np.maximum(np.asarray(values, dtype=float) * max(0., float(gain)), 1e-4)
    return np.clip((20. * np.log10(v) - WAVE_FLOOR_DB) / (WAVE_CEIL_DB - WAVE_FLOOR_DB), 0., 1.)


def wave_image(values, width, height, bg, bar, gain=1.0, volume_line=None, pitch=3):
    """Anh song am: cot manh 1 px cach nhau, cot cham nguong co dinh cam / do, mot vach muc am luong mo ngang qua (volume_line = 0..1 tu duoi len)."""
    import numpy as np
    width, height = max(1, int(width)), max(1, int(height))
    rgb = lambda c: np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.uint8)
    out = np.empty((height, width, 3), dtype=np.uint8)
    out[:] = rgb(bg)
    levels = wave_levels(values, gain)[: (width + pitch - 1) // pitch]
    if len(levels):
        xs = np.arange(len(levels)) * pitch
        tall = np.rint(levels * height).astype(int)
        body = np.arange(height)[:, None] >= (height - tall)[None, :]        # (cao, so cot)
        rows, cols = np.nonzero(body)
        out[rows, xs[cols]] = rgb(bar)
        loud = xs[levels >= .999]
        if len(loud) and height >= 8:
            out[0:3, loud] = WAVE_TIP
            out[0:1, loud] = WAVE_TOP
    if volume_line is not None and height >= 6:
        y = min(height - 1, max(0, int(round((1. - volume_line) * height))))
        out[y] = (out[y].astype(np.uint16) * 2 + np.array([230, 240, 246], dtype=np.uint16)) // 3
    return Image.fromarray(out, "RGB")


def ruler_label(seconds, tick):
    if tick < 1.:
        return f"{seconds:.2f}".rstrip("0").rstrip(".") + "s"
    sec = int(round(seconds))
    h, tail = divmod(sec, 3600)
    m, sec = divmod(tail, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


class Store:
    """Kho hinh thu nho / bien do am thanh, nap bang luong nen (ffmpeg); `notify()` goi (tu luong nen) khi co du lieu moi de ve lai."""

    def __init__(self, ff, notify=lambda: None):
        self.ff, self.notify = ff, notify
        self.thumbs, self.pics, self.peaks_ = {}, {}, {}
        self.rough = {}                        # hinh lay o khung khoa (nhanh, co the lech vai giay): hien ngay, ranh thi thay bang hinh dung
        self.near = {}                         # (tep, cao) -> cac moc giay da co hinh, de hien tam hinh gan nhat
        self.pending, self.failed = set(), set()
        # thu tu uu tien: urgent (khung xem can dung) > view (doan dang thay tren timeline) > grid (luoi tu lieu) > fine (doi hinh tho thanh hinh dung)
        self.lanes = {name: collections.deque() for name in ("urgent", "view", "grid", "fine")}
        self.peak_jobs = queue.Queue()         # song tieng giai ma ca tep (video dai ton hang chuc giay) nen co luong rieng, khong chan hinh thu nho
        self.lock = threading.Lock()
        self.wake = threading.Condition(self.lock)
        self.workers, self.peak_thread = [], None
        self.threads = 3 if (os.cpu_count() or 2) >= 8 else 2
        self.fine_busy = 0
        self.tries, self.failed_at = {}, {}
        self.last_notify = 0.
        try:
            import lowmem
            self.max_thumbs = lowmem.thumb_cap(MAX_THUMBS)           # may RAM 4 GB khong CUDA: kho hinh thu nho nho hon
        except Exception:
            self.max_thumbs = MAX_THUMBS

    # ----- lay du lieu (khong chan): None neu chua co, dong thoi xep hang nap
    def thumb(self, path, t, picture=False, height=THUMB_H):
        """Hinh DUNG tai giay `t` (khung xem, mat na...): uu tien cao nhat."""
        key = ("p", path) if picture else ("t", path, _bucket(t), int(height))
        with self.lock:
            bag = self.pics if picture else self.thumbs
            if key in bag:
                return bag[key]
            self._queue("urgent", "pic" if picture else "thumb", key)
        return None

    def strip_thumb(self, path, t, height=THUMB_H, reach=2., lane="view"):
        """Hinh cho dai tren timeline / luoi tu lieu: co hinh dung thi dung; chua thi hinh khung khoa (nhanh); chua nua thi hinh gan nhat trong `reach` giay."""
        key = ("t", path, _bucket(t), int(height))
        with self.lock:
            im = self.thumbs.get(key)
            if im is not None:
                self.thumbs[key] = self.thumbs.pop(key)            # vua dung: day xuong cuoi de khong bi bo truoc
                return im
            im = self.rough.get(key)
            if im is not None:
                if lane == "view":
                    self._queue("fine", "thumb", key)
                return im
            self._queue(lane, "rough", key)
            times = self.near.get((path, int(height)))
            if times:
                i = bisect_left(times, key[2])
                for at in sorted(times[max(0, i - 1):i + 1], key=lambda v: abs(v - key[2])):
                    if abs(at - key[2]) <= reach:
                        k = ("t", path, at, int(height))
                        return self.thumbs.get(k) or self.rough.get(k)
        return None

    def new_view(self):
        """Sap ve lai timeline: bo cac viec nap con cho cua khung nhin cu (cuon / phong to thi doan DANG THAY duoc nap ngay)."""
        with self.lock:
            for name in ("view", "fine"):
                for job, key in self.lanes[name]:
                    self.pending.discard((name, key))
                self.lanes[name].clear()

    def peek(self, path, t, height=THUMB_H):
        """Hinh thu nho GAN `t` nhat da co san (khong xep hang nap): dung lam hinh tam cho khung xem luc keo vach phat, con khung that thi dang giai ma. None neu chua co."""
        base = _bucket(t)
        with self.lock:
            for k in (base, base - BUCKET, base + BUCKET, base - 2 * BUCKET, base + 2 * BUCKET):
                im = self.thumbs.get(("t", path, k, int(height)))
                if im is not None:
                    return im
        return None

    def peaks(self, path):
        with self.lock:
            if path in self.peaks_:
                return self.peaks_[path]
            if path in self.pending or not self._may_try(path):
                return None
            self.pending.add(path)
        self.peak_jobs.put(path)
        with self.lock:
            if not (self.peak_thread and self.peak_thread.is_alive()):
                self.peak_thread = threading.Thread(target=self._run_peaks, daemon=True)
                self.peak_thread.start()
        return None

    def _may_try(self, key):
        """(dang giu khoa) Loi mot lan (may dang ban, qua gio) khong bo han: thu lai sau, toi da TRIES lan."""
        if key in self.failed:
            if self.tries.get(key, 0) >= TRIES or time.monotonic() - self.failed_at.get(key, 0.) < RETRY:
                return False
            self.failed.discard(key)
        return True

    def _queue(self, lane, job, key):
        """(dang giu khoa) Them viec vao hang `lane` neu chua co, danh thuc / mo luong nen."""
        if (lane, key) in self.pending or not self._may_try(key):
            return
        self.pending.add((lane, key))
        self.lanes[lane].append((job, key))
        self.workers = [w for w in self.workers if w.is_alive()]
        if len(self.workers) < self.threads:
            worker = threading.Thread(target=self._run, daemon=True)
            self.workers.append(worker)
            worker.start()
        self.wake.notify()

    def _next(self):
        """Lay viec ke tiep theo thu tu uu tien; hang «fine» chi mot luong lam (khong chiem het may)."""
        with self.lock:
            while True:
                for name in ("urgent", "view", "grid", "fine"):
                    if self.lanes[name] and not (name == "fine" and self.fine_busy):
                        if name == "fine":
                            self.fine_busy += 1
                        job, key = self.lanes[name].popleft()
                        return name, job, key
                if not self.wake.wait(timeout=3):
                    if not any(self.lanes.values()):
                        self.workers = [w for w in self.workers if w is not threading.current_thread()]
                        return None

    def _fail(self, key):
        self.failed.add(key)
        self.tries[key] = self.tries.get(key, 0) + 1
        self.failed_at[key] = time.monotonic()

    def _keep(self, bag, key, value):
        """(dang giu khoa) Cat hinh vao kho, day thi bo nua cu nhat."""
        cap = self.__dict__.get("max_thumbs") or MAX_THUMBS
        if len(bag) > cap:
            for k in list(bag)[:cap // 2]:
                bag.pop(k, None)
                if k[0] == "t":
                    times = self.near.get((k[1], k[3]))
                    if times and k not in self.thumbs and k not in self.rough:
                        i = bisect_left(times, k[2])
                        if i < len(times) and times[i] == k[2]:
                            times.pop(i)
        bag[key] = value
        if key[0] == "t":
            times = self.near.setdefault((key[1], key[3]), [])
            i = bisect_left(times, key[2])
            if i == len(times) or times[i] != key[2]:
                times.insert(i, key[2])

    def _ping(self, idle):
        now = time.monotonic()
        if now - self.last_notify > NOTIFY or idle:              # gom nhieu hinh roi moi ve lai mot lan: giao dien khong bi ve lien tuc
            self.last_notify = now
            try:
                self.notify()
            except Exception:
                pass

    def _run(self):
        while True:
            got = self._next()
            if got is None:
                return
            lane, job, key = got
            res = None
            try:
                with self.lock:
                    done = key in self.thumbs or (job == "rough" and key in self.rough)
                if not done:
                    if job == "pic":
                        res = self._load_picture(key[1])
                    elif job == "rough":
                        res = self._load_thumb(key, fast=True)
                        if res is None:                          # tep khong co khung khoa dung duoc: lay dung nhu thuong
                            job, res = "thumb", self._load_thumb(key)
                    else:
                        res = self._load_thumb(key)
            except Exception:
                res = None
            with self.lock:
                self.pending.discard((lane, key))
                if lane == "fine":
                    self.fine_busy -= 1
                if not done:
                    if res is None:
                        self._fail(key)
                    elif job == "rough":
                        self._keep(self.rough, key, res)
                    else:
                        self._keep(self.pics if job == "pic" else self.thumbs, key, res)
                        if job == "thumb":
                            self.rough.pop(key, None)
                idle = not (self.lanes["urgent"] or self.lanes["view"] or self.lanes["grid"])
            if res is not None:
                self._ping(idle if lane != "fine" else not self.lanes["fine"])

    def _run_peaks(self):
        while True:
            try:
                path = self.peak_jobs.get(timeout=3)
            except queue.Empty:
                return
            try:
                res = self._load_peaks(path)
            except Exception:
                res = None
            with self.lock:
                self.pending.discard(path)
                if res is None:
                    self._fail(path)
                else:
                    self.peaks_[path] = res
            if res is not None:
                self._ping(True)

    # ----- nap that (chay trong luong nen; kiem thu goi truc tiep)
    def _load_thumb(self, key, fast=False):
        _, path, t, height = key
        quick = ["-noaccurate_seek", "-skip_frame", "nokey"] if fast else []      # chi giai ma dung mot khung khoa: nhanh gap 5-6 lan voi video dai
        for at in (t, max(0., t - BUCKET)):                  # sat cuoi video co the khong ra khung: lui 0,5 giay thu lai
            p = R.shell(self.ff, ["-v", "error", *quick, "-ss", "%.2f" % at, "-i", path, "-an", "-sn", "-dn", "-frames:v", "1", "-vf", "scale=-2:%d" % height,
                                  "-c:v", "png", "-f", "image2pipe", "-"], timeout=30)          # png: video mau "TV range" / 10 bit lam bo ma mjpeg cua ffmpeg moi tu choi
            if p.stdout:
                return Image.open(io.BytesIO(p.stdout)).convert("RGB")
            if at == 0:
                break
        return None

    def _load_picture(self, path):
        with Image.open(path) as im:
            im.seek(0)
            im = ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((THUMB_H * 2, THUMB_H * 2))
            return im.copy()

    def _load_peaks(self, path):
        import numpy as np
        block = int(2000 / PEAK_RATE)
        proc = subprocess.Popen([str(self.ff), "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "2000", "-f", "s16le", "-"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=R.NOWIN)
        out, carry = [], b""
        try:
            while True:
                data = proc.stdout.read(1 << 20)
                if not data:
                    break
                data = carry + data
                usable = (len(data) // 2 // block) * block
                if usable:
                    arr = np.frombuffer(data[:usable * 2], dtype="<i2").astype(np.int32)
                    out.append(np.abs(arr).reshape(-1, block).max(axis=1))
                carry = data[usable * 2:]
            if len(carry) >= 2:
                arr = np.frombuffer(carry[:len(carry) // 2 * 2], dtype="<i2").astype(np.int32)
                out.append(np.array([np.abs(arr).max()]))
        finally:
            proc.stdout.close()
            proc.wait()
        if not out:
            return None
        peaks = np.concatenate(out).astype(np.float32) / 32768.
        top = float(peaks.max())
        return peaks / top if top > .02 else peaks * 0           # chuan hoa theo dinh cua chinh file; file gan nhu im lang giu phang


def _bucket(t):
    return math.floor(max(0., t) / BUCKET) * BUCKET


def compose_strip(store, path, picture, s0, spp, width, height, dur=None, base=(27, 42, 74)):
    """Dai hinh thu nho rong `width` px, cao `height` px: tile i ung voi giay nguon s0 + (tam tile)*spp (spp = giay moi px). Chua nap xong thi to mau nen."""
    width, height = max(1, int(width)), max(1, int(height))
    strip = Image.new("RGB", (width, height), base)
    tile_w = max(24, int(height * 16 / 9))
    for i in range((width + tile_w - 1) // tile_w):
        t = s0 + (i * tile_w + min(tile_w, width - i * tile_w) / 2) * spp      # giua phan o NHIN THAY: doan hep khong lay hinh sau diem cat
        if dur:
            t = min(t, max(0., dur - .15))
        if picture or not hasattr(store, "strip_thumb"):
            im = store.thumb(path, t, picture)
        else:
            im = store.strip_thumb(path, t, reach=max(2., tile_w * spp))
        if im is None:
            continue
        if picture:
            bg = Image.new("RGB", im.size, base)
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        strip.paste(ImageOps.fit(im, (tile_w, height), Image.BILINEAR), (i * tile_w, 0))
    return strip


import re as _re


def parse_pct(text):
    """«Xuất 37% · NVENC» / «Tự căn: Cắt hình 12%» -> 37 / 12 (0..100), khong co % thi None."""
    m = _re.search(r"(\d{1,3})\s*%", str(text or ""))
    return min(100, int(m.group(1))) if m else None


def eta_text(elapsed, pct):
    """Thoi gian con lai uoc tinh tu toc do da chay ('còn ~2 phút 05 giây'); chua du du lieu thi ''."""
    try:
        elapsed, pct = float(elapsed), float(pct)
    except (TypeError, ValueError):
        return ""
    if pct < 2 or pct >= 100 or elapsed < 3:
        return ""
    left = int(round(elapsed / pct * (100 - pct)))
    if left < 60:
        return "còn ~%d giây" % max(1, left)
    if left < 3600:
        return "còn ~%d phút %02d giây" % (left // 60, left % 60)
    return "còn ~%d giờ %02d phút" % (left // 3600, left % 3600 // 60)


def elapsed_text(sec):
    sec = int(max(0, sec))
    return "%d giây" % sec if sec < 60 else "%d phút %02d giây" % (sec // 60, sec % 60) if sec < 3600 else "%d giờ %02d phút" % (sec // 3600, sec % 3600 // 60)


# ---------------------------------------------------------------- keo thanh tren timeline (giong CapCut): vung mep, hit-test, bam diem (snap)
import bisect as _bisect

EDGE_PX = 8          # vung nam o mep trai / phai cua thanh de keo doi thoi diem (thanh hep hon thi chia 3 phan)
MIN_BOX_PX = 12      # thanh it nhat rong bay nhieu pixel khi ve (khong con la que 2 px khong keo duoc)
SNAP_PX = 8          # cach diem bam bao nhieu pixel thi hut vao


def hit_zone(x, x1, x2):
    """Con tro o dau tren thanh [x1, x2] -> 'left' (keo mep trai), 'right' (mep phai) hoac 'move'."""
    width = max(1.0, x2 - x1)
    edge = min(EDGE_PX, max(3.0, width / 3.0))
    if x >= x2 - edge:
        return "right"
    if x <= x1 + edge:
        return "left"
    return "move"


def snap_points(project, playhead=0., exclude=None, main=True, auto=True):
    """Cac moc thoi gian de bam. main («Hut vao doan chinh», P): 0, ranh gioi giua cac doan tren hang Video, het ban dung.
    auto («Tu dong gan», N): vach phat (neu co) va mep cua moi lop / tieng khac. exclude=(nhom, chi so) bo qua chinh thanh dang keo.
    Tat ca hai thi khong co moc nao (keo tu do)."""
    pts = set()
    if main:
        pts.add(0.0)
        pos = 0.0
        for c in project.get("clips", []):
            pos += R.amount(c)
            pts.add(pos)
    if auto:
        for v in project.get("marks") or ():
            try:
                pts.add(float(v))
            except (TypeError, ValueError):
                pass
        if playhead is not None:
            pts.add(float(playhead))
        for group in ("layers", "audio"):
            for i, o in enumerate(project.get(group, [])):
                if exclude == (group, i):
                    continue
                pts.add(float(o.get("start", 0)))
                pts.add(float(o.get("end", 0)))
    return sorted(pts)


def snap(value, points, tol):
    """Moc gan `value` nhat trong khoang `tol` giay; khong co thi tra ve (value, False)."""
    if not points or tol <= 0:
        return value, False
    i = _bisect.bisect_left(points, value)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(points) and abs(points[j] - value) <= tol and (best is None or abs(points[j] - value) < abs(best - value)):
            best = points[j]
    return (best, True) if best is not None else (value, False)


CLIP_DRAG_PX = 5     # bam clip roi di chuot it nhat bay nhieu pixel moi tinh la KEO doi cho (it hon la bam chon / tua, khong doi gi)


def clip_drop_index(amounts, i, centre):
    """Keo clip so `i` (do dai cac clip = `amounts`, giay) sao cho TAM clip nam o `centre` giay tren hang Video -> vi tri moi 0..n-1.
    Clip chi vuot qua clip ben canh khi tam cua no di qua GIUA clip do, tinh tren hang HIEN TAI (clip dang keo van nam o cho cu):
    dat dung cho bam ban dau thi khong doi gi, va sau khi doi cho phai keo nguoc qua giua clip kia (o cho moi) moi doi lai
    → khong nhay qua lai. Keo xa thi vuot qua nhieu clip mot lan."""
    mids = []
    pos = 0.0
    for a in amounts:
        mids.append(pos + a / 2.0)
        pos += a
    j = i
    while j > 0 and centre < mids[j - 1]:
        j -= 1
    while j < len(amounts) - 1 and centre > mids[j + 1]:
        j += 1
    return j


def drag_times(mode, start, end, delta, points=(), tol=0., min_len=.1):
    """Keo thanh [start, end] di `delta` giay theo che do 'move' | 'left' | 'right' -> (start, end, moc_da_bam | None).
    move: giu nguyen do dai, bam theo dau hoac cuoi; left / right: doi mot dau, toi thieu min_len, khong am."""
    length = end - start
    if mode == "move":
        s = max(0.0, start + delta)
        a, hit_a = snap(s, points, tol)
        b, hit_b = snap(s + length, points, tol)
        if hit_a and (not hit_b or abs(a - s) <= abs(b - (s + length))):
            return a, a + length, a
        if hit_b:
            return max(0.0, b - length), b, b
        return s, s + length, None
    if mode == "left":
        s, hit = snap(start + delta, points, tol)
        s = min(max(0.0, s), end - min_len)
        return s, end, (s if hit and s == snap(start + delta, points, tol)[0] else None)
    e, hit = snap(end + delta, points, tol)
    e = max(start + min_len, e)
    return start, e, (e if hit and e == snap(end + delta, points, tol)[0] else None)


def audio_caption(o):
    """Chu tren thanh am thanh: cau doc + ten giong (giong CapCut: «Van ban… · Giong x»); khong co thi ten tep."""
    text = " ".join(str(o.get("label") or "").split())
    voice = " ".join(str(o.get("voice") or "").split()) if text else ""
    if not text:text = os.path.basename(str(o.get("path", "")))
    badge = f"{R.displayed_voice_rate(o):.2f}×  ·  " if o.get("tts_rate") is not None else ""
    return badge + text + ("   ·   " + voice if voice else "")


# ---------------------------------------------------------------- tron am luong theo nhom (video goc / giong / nhac nen / khac) + nhac nen lap lien mach
ROLES = ("voice", "bgm", "other")


def audio_role(o):
    """Lop audio thuoc nhom nao: 'voice' (giong TTS / review), 'bgm' (nhac nen) hoac 'other'."""
    r = o.get("role")
    if r in ROLES:
        return r
    return "voice" if o.get("cue") is not None else "other"


def group_indices(project, role):
    return [i for i, o in enumerate(project.get("audio", [])) if audio_role(o) == role]


def group_gain(project, role):
    """Am luong trung binh cua nhom (None neu nhom rong)."""
    idx = group_indices(project, role)
    if not idx:
        return None
    return sum(float(project["audio"][i].get("gain", 1.)) for i in idx) / len(idx)


def set_group_gain(project, role, gain):
    """Dat chung am luong cho ca nhom; tra ve so lop da doi."""
    g = max(0.0, min(R.VOICE_GAIN_MAX if role == "voice" else 2.0, float(gain)))
    idx = group_indices(project, role)
    for i in idx:
        project["audio"][i]["gain"] = g
    return len(idx)


def bgm_layers(path, loop_len, total, vol, label=None, min_tail=.25):
    """Nhac nen lap lien mach phu [0, total] -> cac lop audio (moi doan lap mot thanh, giong track nhac nen cua CapCut)."""
    loop_len = float(loop_len)
    if loop_len <= 0 or total <= 0:
        return []
    out, t = [], 0.0
    name = label or os.path.basename(str(path))
    while t < total - 1e-6:
        length = min(loop_len, total - t)
        if length < min_tail and out:
            break
        out.append(dict(kind="audio", path=str(path), start=round(t, 3), end=round(t + length, 3), raw=loop_len, gain=max(0.0, min(2.0, float(vol))),
                        speed=1., pitch=False, role="bgm", label=name))
        t += length
    return out


# ---- Khung timeline kieu CapCut: nut an / khoa / tat tieng o dau moi hang, mau hang ----
LANE_NAMES = ("Video", "Ảnh/video", "Che mờ", "Chữ/SRT", "Âm thanh")
LANE_COLOURS = ("#0f7b85", "#a8713c", "#5c4bab", "#a04e3c", "#1c6f9f")      # teal / cam / tim / do gach / xanh duong (CapCut: video chinh xanh ngoc, lop chong cam, chu do, tieng xanh)
VOICE_COLOUR = "#13808c"                                                    # tieng doc (TTS) xanh ngoc nhu CapCut


def lane_of(group, o):
    """Hang timeline cua mot phan tu: clips -> 0, audio -> 4, layers: image/video -> 1, blur -> 2, text -> 3."""
    if group == "clips":
        return 0
    if group == "audio":
        return 4
    k = (o or {}).get("kind")
    return 1 if k in ("image", "video") else 2 if k == "blur" else 3


def lane_buttons(r):
    """Cac nut co o dau hang r, theo thu tu co dinh (an, khoa, tat tieng) de cac hang thang cot voi nhau."""
    return tuple(f for f in ("hide", "lock", "mute") if f in R.LANE_FLAGS.get(r, ()))


def toggle_lane(project, r, flag):
    """Bat / tat mot nut cua hang r trong du an (luu o project['lanes']). Tra ve gia tri moi, hoac None neu hang do khong co nut nay."""
    if flag not in R.LANE_FLAGS.get(r, ()):
        return None
    lanes = project.setdefault("lanes", {})
    row = lanes.setdefault(str(r), {})
    row[flag] = not row.get(flag, False)
    if not row[flag]:
        row.pop(flag)
    if not row:
        lanes.pop(str(r))
    if not lanes:
        project.pop("lanes", None)
    return bool(R.lane_flag(project, r, flag))


def is_locked(project, group, o):
    return R.lane_flag(project, lane_of(group, o), "lock")


def is_hidden(project, group, o):
    return R.lane_flag(project, lane_of(group, o), "hide")


def lane_state(project, r):
    """{'hide': bool, 'lock': bool, 'mute': bool} chi gom nut hang r co."""
    return {f: R.lane_flag(project, r, f) for f in lane_buttons(r)}


def trim_to(o, t, side, min_len=.1):
    """Cat dau / duoi mot lop (khong phai clip) tai vach phat `t`, nhu phim Q / W cua CapCut. side: 'head' (bo phan truoc t) | 'tail' (bo phan sau t).
    Tra ve True neu da cat; False neu t nam ngoai lop hoac se de lai doan ngan hon min_len. Video chong / tieng: doi diem bat dau trong tep nguon (tieng tinh theo toc do) de phan con lai giu nguyen cho."""
    s, e = float(o["start"]), float(o["end"])
    if not (s + min_len <= t <= e - min_len):
        return False
    if side == "head":
        cut = t - s
        if o.get("kind") == "audio":
            o["in"] = round(R.voice_in(o) + cut * R.voice_rate(o), 6)      # tieng: bo phan dau cua tep nguon, phan con lai giu nguyen cho
        elif o.get("kind") == "video":
            o["in"] = round(float(o.get("in", 0)) + cut, 6)
        o["start"] = t
        import edit_keyframes
        edit_keyframes.shift(o, cut)                                       # khung hinh chinh giu dung cho tren timeline
    elif side == "tail":
        o["end"] = t
    else:
        raise ValueError(side)
    return True


def can_cut(o, t, min_len=.1):
    """Vach phat `t` co nam trong lop `o` (cach hai dau it nhat min_len giay) de tach / cat dau / cat duoi khong."""
    return float(o["start"]) + min_len <= t <= float(o["end"]) - min_len


def split_at(o, t, min_len=.1):
    """Tach lop (khong phai clip hinh) tai vach phat `t`, nhu phim S cua CapCut: `o` giu phan truoc, tra ve ban sao la phan sau (chua chen vao danh sach).
    Tieng / video chong: phan sau bat dau tu dung cho da cat trong tep nguon. Khong tach duoc thi tra None va khong sua gi."""
    if not can_cut(o, t, min_len):
        return None
    right = copy.deepcopy(o)
    trim_to(right, t, "head", min_len)
    o["end"] = t
    return right


class Ripple:
    """Remove spans from the timeline clock, keeping the timing of everything else."""
    def __init__(self, spans):
        self.spans=[]
        for a,b in sorted(spans):
            if b-a<=1e-8:continue
            if self.spans and a<=self.spans[-1][1]+1e-8:
                left,right=self.spans[-1]
                self.spans[-1]=(left,max(right,b))
            else:self.spans.append((a,b))
        self.ends=[b for _,b in self.spans]
        self.removed=[0.]
        for a,b in self.spans:self.removed.append(self.removed[-1]+b-a)

    def at(self,t):
        i=bisect_right(self.ends,t)
        partial=max(0.,t-self.spans[i][0]) if i<len(self.spans) else 0.
        return max(0.,t-self.removed[i]-partial)

    def remaining(self,s,e):
        cur=s
        for j in range(bisect_right(self.ends,s),len(self.spans)):
            a,b=self.spans[j]
            if a>=e:break
            if a>cur:yield cur,a
            cur=max(cur,b)
            if cur>=e:return
        if cur<e:yield cur,e

    def tracks(self,project,skip=()):
        """Prepare changed tracks before modifying the project, so locked rows fail atomically."""
        if not self.spans:return {}
        skip=set(skip);first=self.spans[0][0];out={}
        for lane in ("audio","layers"):
            rows=[]
            for i,o in enumerate(project[lane]):
                if (lane,i) in skip:continue
                s,e=float(o["start"]),float(o["end"])
                if e<=first:
                    rows.append(o);continue
                if is_locked(project,lane,o):
                    name=LANE_NAMES[lane_of(lane,o)]
                    raise ValueError(f"Hàng «{name}» đang khóa. Mở khóa hoặc tắt Liên kết trước khi cắt/xóa.")
                kind="audio" if lane=="audio" else o.get("kind")
                if kind not in ("audio","video"):
                    # A continuing text/image/blur layer remains one layer across a joined cut.
                    a,b=self.at(s),self.at(e)
                    if b-a>1e-8:rows.append(dict(o,start=a,end=b))
                    continue
                for a,b in self.remaining(s,e):
                    left,right=self.at(a),self.at(b)
                    if right-left<=1e-8:continue
                    n=dict(o,start=left,end=right)
                    if a>s+1e-8:
                        origin=R.voice_in(o) if kind=="audio" else float(o.get("in",0.))
                        speed=R.voice_rate(o) if kind=="audio" else 1.
                        n["in"]=round(origin+(a-s)*speed,6)
                    rows.append(n)
            out[lane]=rows
        return out


def video_delete_spans(clips,indices):
    indices=set(indices)
    start=0.
    for i,clip in enumerate(clips):
        end=start+R.amount(clip)
        if i in indices:yield start,end
        start=end


def gap_clip(seconds):
    """A main-track hole is stored without an external file."""
    return dict(path="", gap=True, audio=False, **{"in":0., "out":float(seconds)})


def compact_gaps(clips):
    out=[]
    for c in clips:
        if not c.get("gap"):out.append(c);continue
        dur=R.amount(c)
        if dur<.001:continue
        if out and out[-1].get("gap"):out[-1]=gap_clip(R.amount(out[-1])+dur)
        else:out.append(c)
    if out and out[-1].get("gap"):out.pop()
    return out


def move_into_gap(clips,index,wanted):
    """Place one clip without moving neighbours when the main track magnet is off."""
    moving=clips[index];duration=R.amount(moving);starts=[];pos=0.
    for i,c in enumerate(clips):
        if i!=index and not c.get("gap"):starts.append((pos,c))
        pos+=R.amount(c)
    choices=[];end=0.
    for start,c in starts:
        if start-end>=duration-.000001:
            choices.append(R.clamp(wanted,end,max(end,start-duration)))
        end=start+R.amount(c)
    choices.append(max(end,wanted))
    start=min(choices,key=lambda x:abs(x-wanted))
    starts.append((start,moving));starts.sort(key=lambda x:x[0]);result=[];end=0.;new_index=0
    for a,c in starts:
        if a-end>=.001:result.append(gap_clip(a-end))
        if c is moving:new_index=len(result)
        result.append(c);end=a+R.amount(c)
    return result,new_index,start


# Main video lane is sequential: holes are explicit gap clips.
def video_edge(x, left, right, start_visible=True, end_visible=True):
    """Avoid turning a very small zoomed-out clip entirely into trim handles."""
    if right-left < 14:return "move"
    handle=min(8.,(right-left)/3.)
    if start_visible and x-left<=handle:return "left"
    if end_visible and right-x<=handle:return "right"
    return "move"


def resize_main_clip(clips, index, side, seconds, magnet=True, fps=30):
    """Trim/restore source in/out; when magnet is off, don't move neighbours."""
    if not (0<=index<len(clips)) or side not in ("left","right"):raise ValueError("Chọn mép clip Video.")
    old=clips[index]
    if old.get("gap"):raise ValueError("Không thể cắt mép khoảng trống.")
    speed=R.clip_speed(old)
    a,b=float(old.get("in",0)),float(old["out"])
    limit=max(b,float(old.get("max",b) or b))
    d=round(float(seconds)*fps)/fps
    minimum=min(b-a,max(.05,speed/fps))
    adj=index+(-1 if side=="left" else 1)
    gap=R.amount(clips[adj]) if 0<=adj<len(clips) and clips[adj].get("gap") else 0.
    if side=="left":
        if not magnet:
            before=sum(R.amount(c) for c in clips[:index])
            d=max(d,-min(before,gap))
        a1,b1=max(0.,min(b-minimum,a+d*speed)),b
    else:
        if not magnet and index+1<len(clips):d=min(d,gap)
        a1,b1=a,max(a+minimum,min(limit,b+d*speed))
    if abs(a1-a)+abs(b1-b)<1e-8:return clips,index
    updated=dict(old);updated["in"],updated["out"]=round(a1,8),round(b1,8)
    out=list(clips);out[index]=updated
    if not magnet:
        freed=R.amount(old)-R.amount(updated)
        if gap>0:out[adj]=gap_clip(max(0.,gap+freed))
        elif freed>1e-7:out.insert(index if side=="left" else index+1,gap_clip(freed))
        out=compact_gaps(out)
        return out,next(i for i,c in enumerate(out) if c is updated)
    return out,index


def paste_main_clips(clips, copied, at, magnet=True, fps=30):
    """Insert at playhead without touching voice/subtitle tracks; off magnet only fills blank space."""
    pasted=[copy.deepcopy(c) for c in copied if not c.get("gap")]
    if not pasted:raise ValueError("Chưa sao chép clip Video.")
    at=max(0.,round(float(at)*fps)/fps); dur=sum(R.amount(c) for c in pasted)
    out=[];t=0.
    ok=lambda a,b: b-a>=1e-7
    for i,c in enumerate(clips):
        end=t+R.amount(c)
        if at>=end-1e-7:
            out.append(c);t=end;continue
        if c.get("gap") or not magnet and at<=t+1e-7:
            if not magnet and (not c.get("gap") or end-at<dur-1e-7):
                raise ValueError("Vị trí này không đủ chỗ trống. Chọn khoảng trống hoặc bật Hút đoạn chính.")
            if ok(t,at):out.append(gap_clip(at-t))
            j=len(out);out.extend(pasted)
            rem=end-(at+dur if not magnet else at)
            if rem>1e-7:out.append(gap_clip(rem))
            return out+list(clips[i+1:]),j
        if not magnet:raise ValueError("Vị trí này đang có clip. Chọn khoảng trống hoặc bật Hút đoạn chính.")
        if at<=t+1e-7:return out+pasted+list(clips[i:]),len(out)
        speed=R.clip_speed(c); split=float(c.get("in",0))+(at-t)*speed
        a=float(c.get("in",0)); b=float(c["out"])
        if split-a<.05:return out+pasted+list(clips[i:]),len(out)
        left=dict(c);left["out"]=split
        if b-split<.05:return out+[c]+pasted+list(clips[i+1:]),len(out)+1
        right=dict(c);right["in"]=split
        return out+[left]+pasted+[right]+list(clips[i+1:]),len(out)+1
    if at>t+1e-7:out.append(gap_clip(at-t))
    return out+pasted,len(out)


# ---- Thanh cuon ngang o day timeline (CapCut: hien khi phong to, keo de lia di) ----
HBAR_H = 12            # chieu cao dai danh cho thanh cuon duoi cac hang (px)
HBAR_MIN = 28          # con truot khong hep hon the nay (px)


def hbar_geometry(total, span, left, width, min_thumb=HBAR_MIN):
    """Con truot cua thanh cuon ngang: (x trai, rong) trong [0, width]; None khi dang thay het ban dung (khong can thanh cuon).
    Con truot toi sat dau phai dung luc `left` cham muc lia toi da (total - span)."""
    if total <= 0 or span >= total - 1e-6 or width <= 0:
        return None
    w = min(float(width), max(float(min_thumb), width * span / total))
    room = width - w
    maxleft = total - span
    x = 0.0 if maxleft <= 0 else room * min(max(left, 0.0), maxleft) / maxleft
    return x, w


def hbar_left(total, span, width, thumb_x, min_thumb=HBAR_MIN):
    """Nguoc lai: x trai cua con truot (trong [0, width]) -> giay bat dau cua cua so nhin (`left`), luon trong [0, total - span]."""
    g = hbar_geometry(total, span, 0.0, width, min_thumb)
    if g is None:
        return 0.0
    room = width - g[1]
    if room <= 0:
        return 0.0
    return min(max(thumb_x / room, 0.0), 1.0) * (total - span)


# ---- cho trong sau diem cuoi + phim tat (thuan tinh toan, kiem thu khong can Tk) ----
TAIL_FRAC = 0.12      # sau diem cuoi ban dung con chua san ~12% do dai de keo lop ra ngoai / dat vach phat, nhu CapCut
TAIL_MIN = 2.0        # it nhat ngan nay (giay)


def tail_pad(d):
    """Do dai (giay) cho trong ve ben phai diem cuoi `d` cua ban dung."""
    return max(TAIL_MIN, max(0.0, float(d)) * TAIL_FRAC)


def window_total(d):
    """Tong do dai thuoc timeline = ban dung + cho trong phia sau (thanh cuon, phong to, cuon deu tinh tren so nay)."""
    d = max(0.1, float(d))
    return d + tail_pad(d)


CENTRE_SNAP_PX = 7      # keo trong khung xem: cach giua khung bay nhieu pixel thi hut vao giua


def centre_snap(x, y, w, h, tol=CENTRE_SNAP_PX):
    """Tam (x, y) (ti le khung) -> hut ve giua (0,5) khi cach giua <= tol pixel; tra (x, y, (hut_x, hut_y)) de ve vach can giua."""
    sx = abs(x - .5) * w <= tol
    sy = abs(y - .5) * h <= tol
    return (.5 if sx else x), (.5 if sy else y), (sx, sy)


def key_action(keysym, char, state, windows=True, keycode=None):
    """Phim tat trang Edit khong can o dang go chu: 'zoom_in' | 'zoom_out' | 'snap_auto' | 'snap_main' | 'link' | 'to_start' | 'step_left' | 'step_right' (+ '_big' khi giu Shift) | None.
    Z / X (cung + / − , Ctrl + / Ctrl −) phong / thu; N tu dong gan; P hut doan chinh. Xet ca ky tu that (`char`) de khong lech khi bo go tieng Viet
    doi ma phim (keysym), Caps Lock khong anh huong; Ctrl / Alt (Windows) hoac Ctrl / Mod1 (Mac, Linux) chan cac chu cai de khong dung Ctrl+Z, Ctrl+X..."""
    k = (keysym or "").lower()
    ch = (char or "").lower()
    ctrl = bool(state & 0x4)
    alt = bool(state & (0x20000 if windows else 0x8))
    if k in ("equal", "plus", "kp_add") or ch in ("+", "="):
        return None if (windows and alt) else "zoom_in"
    if k in ("minus", "kp_subtract", "underscore") or ch in ("-", "_"):
        return None if (windows and alt) else "zoom_out"
    if ctrl or alt:
        return None
    if k in ("left", "kp_left", "right", "kp_right"):                      # ← → dich vach phat tung khung (Shift: tung giay), giu phim thi chay lien tuc nhu CapCut
        return ("step_" + ("left" if "left" in k else "right")) + ("_big" if state & 0x1 else "")
    # Tk on Windows can report a raw VK without the letter when an IME is active.
    if windows and keycode in (0x5A,0x58) and (k in ("", "??", "nosymbol", "ime_process") or not ch):
        return "zoom_in" if keycode == 0x5A else "zoom_out"
    if k == "z" or ch == "z":
        return "zoom_in"
    if k == "x" or ch == "x":
        return "zoom_out"
    if k == "c" or ch == "c":
        return "to_start"
    if k == "n" or ch == "n":
        return "snap_auto"
    if k == "p" or ch == "p":
        return "snap_main"
    if k in ("asciitilde", "grave", "quoteleft") or ch in ("~", "`"):
        return "link"
    return None
