# -*- coding: utf-8 -*-
"""Timeline cua Edit kieu CapCut: dai hinh thu nho tren clip video, song am tren audio, hinh xem truoc cho anh / nhan dan.
Phan tinh toan nam o day (khong dung Tk) de kiem thu duoc; edit_tab.draw_timeline chi ve ket qua."""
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

RULER = 13
WEIGHTS = (1.5, 1.0, .8, 1.0, 1.3)          # Video, Anh/logo, Che mo, Chu/SRT, Am thanh
MINS = (30, 17, 15, 17, 26)
PEAK_RATE = 20.0                              # diem bien do / giay (50 ms mot diem)
THUMB_H = 64
BUCKET = .5                                   # giay: cac khung gan nhau dung chung mot hinh thu nho
MAX_THUMBS = 900


def lane_layout(height, audio_rows=1, image_rows=1):
    """[(y, cao)] cho 5 hang, chia deu phan con lai theo ti le; hang video va am thanh cao hon de thay hinh / song am.
    audio_rows > 1 (cac cau giong chong nhau xep nhieu hang) thi hang am thanh cao them cho vua."""
    mins = list(MINS)
    mins[4] += 12 * (max(1, int(audio_rows)) - 1)
    mins[1] += 11 * (max(1, int(image_rows)) - 1)
    avail = max(sum(mins), int(height) - RULER - 1)
    extra = avail - sum(mins)
    total = sum(WEIGHTS)
    hs = [mins[i] + int(extra * WEIGHTS[i] / total) for i in range(5)]
    hs[0] += avail - sum(hs)
    out, y = [], RULER
    for h in hs:
        out.append((y, h))
        y += h
    return out


def min_height(audio_rows=1, image_rows=1):
    """Chieu cao canvas toi thieu de du cho cac hang (khong tinh phan gian ra)."""
    mins = list(MINS)
    mins[4] += 12 * (max(1, int(audio_rows)) - 1)
    mins[1] += 11 * (max(1, int(image_rows)) - 1)
    return RULER + 1 + sum(mins)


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


class Store:
    """Kho hinh thu nho / bien do am thanh, nap bang luong nen (ffmpeg); `notify()` goi (tu luong nen) khi co du lieu moi de ve lai."""

    def __init__(self, ff, notify=lambda: None):
        self.ff, self.notify = ff, notify
        self.thumbs, self.pics, self.peaks_ = {}, {}, {}
        self.pending, self.failed = set(), set()
        self.jobs = queue.Queue()
        self.lock = threading.Lock()
        self.thread = None
        self.last_notify = 0.

    # ----- lay du lieu (khong chan): None neu chua co, dong thoi xep hang nap
    def thumb(self, path, t, picture=False, height=THUMB_H):
        key = ("p", path) if picture else ("t", path, math.floor(max(0., t) / BUCKET) * BUCKET, int(height))
        return self._get(self.pics if picture else self.thumbs, key, ("pic" if picture else "thumb", key))

    def peaks(self, path):
        return self._get(self.peaks_, path, ("peaks", path))

    def _get(self, bag, key, job):
        with self.lock:
            if key in bag:
                return bag[key]
            if key in self.failed or key in self.pending:
                return None
            self.pending.add(key)
        self.jobs.put((job, key))
        self._ensure()
        return None

    def _ensure(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self):
        while True:
            try:
                (kind, arg), key = self.jobs.get(timeout=3)
            except queue.Empty:
                return
            try:
                if kind == "thumb":
                    res, bag = self._load_thumb(arg), self.thumbs
                elif kind == "pic":
                    res, bag = self._load_picture(arg[1]), self.pics
                else:
                    res, bag = self._load_peaks(arg), self.peaks_
            except Exception:
                res, bag = None, None
            with self.lock:
                self.pending.discard(key)
                if res is None:
                    self.failed.add(key)
                else:
                    if len(bag) > MAX_THUMBS:
                        for k in list(bag)[:MAX_THUMBS // 2]:
                            bag.pop(k, None)
                    bag[key] = res
            now = time.monotonic()
            if res is not None and (now - self.last_notify > .2 or self.jobs.empty()):
                self.last_notify = now
                try:
                    self.notify()
                except Exception:
                    pass

    # ----- nap that (chay trong luong nen; kiem thu goi truc tiep)
    def _load_thumb(self, key):
        _, path, t, height = key
        for at in (t, max(0., t - BUCKET)):                  # sat cuoi video co the khong ra khung: lui 0,5 giay thu lai
            p = R.shell(self.ff, ["-v", "error", "-ss", "%.2f" % at, "-i", path, "-frames:v", "1", "-vf", "scale=-2:%d" % height,
                                  "-c:v", "mjpeg", "-q:v", "5", "-f", "image2pipe", "-"], timeout=12)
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


def compose_strip(store, path, picture, s0, spp, width, height, dur=None, base=(27, 42, 74)):
    """Dai hinh thu nho rong `width` px, cao `height` px: tile i ung voi giay nguon s0 + (tam tile)*spp (spp = giay moi px). Chua nap xong thi to mau nen."""
    width, height = max(1, int(width)), max(1, int(height))
    strip = Image.new("RGB", (width, height), base)
    tile_w = max(24, int(height * 16 / 9))
    for i in range((width + tile_w - 1) // tile_w):
        t = s0 + (i * tile_w + tile_w / 2) * spp
        if dur:
            t = min(t, max(0., dur - .15))
        im = store.thumb(path, t, picture)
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
