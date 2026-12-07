# -*- coding: utf-8 -*-
"""Xu ly audio bang ffmpeg: giai ma ve PCM, cat lang dau/cuoi, doi toc do, ghi mp3/wav. Co the tat ngay cac tien trinh ffmpeg dang chay."""
import os, queue, shutil, subprocess, sys, tempfile, threading, time, wave
from concurrent.futures import Future, ThreadPoolExecutor
import numpy as np

import appinfo
FROZEN, APP_DIR = appinfo.FROZEN, appinfo.APP_DIR
NOWIN = 0x08000000 if os.name == "nt" else 0
SR = 24000                      # tan so mau cua file ghep (giong noi: du dung)
_CH = set()
_L = threading.Lock()


def ffmpeg():
    """ffmpeg canh chuong trinh -> thu muc tools dung chung (~/AutoStudioData/tools, tai 1 lan) -> PATH."""
    import tools
    return tools.find_ffmpeg(APP_DIR) or "ffmpeg"


def have_ffmpeg():
    import tools
    p = tools.find_ffmpeg(APP_DIR)
    return bool(p) and tools.works(p)


def _popen(args, **kw):
    kw.setdefault("creationflags", NOWIN)
    p = subprocess.Popen(args, **kw)
    with _L:
        for x in [x for x in _CH if x.poll() is not None]:
            _CH.discard(x)
        _CH.add(p)
    return p


def kill_all():
    with _L:
        ps = list(_CH)
    for p in ps:
        try:
            p.kill()
        except Exception:
            pass


class FFError(RuntimeError):
    pass


def _run(args, data=None, cancel=lambda: False):
    """Chay ffmpeg. cancel() = True thi tat CHINH tien trinh nay (tac vu khac dang chay cung luc khong bi anh huong)."""
    p = _popen(args, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    box = {}

    def comm():
        try:
            box["r"] = p.communicate(data)
        except Exception as e:
            box["e"] = e
    t = threading.Thread(target=comm, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.1)
        if cancel():
            try:
                p.kill()
            except Exception:
                pass
            t.join(5)
            raise FFError("Đã dừng")
    if "e" in box:
        raise FFError("ffmpeg lỗi: %s" % box["e"])
    out, err = box["r"]
    if cancel():
        raise FFError("Đã dừng")
    if p.returncode != 0:
        raise FFError("ffmpeg lỗi: " + (err or b"").decode("utf-8", "ignore")[-300:])
    return out


TRIM = ("silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03,areverse,"
        "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.03,areverse")


def decode(path, trim=True, af=None, cancel=lambda: False):
    """File audio bat ky -> numpy int16 mono SR Hz. trim: cat lang dau/cuoi (de khop thoi gian chinh xac)."""
    chain = ["aresample=%d" % SR]
    if trim:
        chain.append(TRIM)
    if af:
        chain.append(af)
    out = _run([ffmpeg(), "-v", "error", "-i", path, "-vn", "-af", ",".join(chain), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], cancel=cancel)
    return np.frombuffer(out, dtype="<i2").copy()


def filter_pcm(arr, af, cancel=lambda: False):
    """Ap bo loc ffmpeg (vd 'atempo=1.2') len mang PCM."""
    out = _run([ffmpeg(), "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", af, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
               data=np.asarray(arr, "<i2").tobytes(), cancel=cancel)
    return np.frombuffer(out, dtype="<i2").copy()


def pitch_af(semitones):
    """Bo loc ffmpeg doi CAO DO giong +-semitones ban cung, GIU NGUYEN do dai (API CapCut khong co cao do nen xu ly cuc bo). None neu ~0."""
    s = max(-12.0, min(12.0, float(semitones or 0.0)))
    if abs(s) < 0.05:
        return None
    f = 2.0 ** (s / 12.0)
    return "asetrate=%d,aresample=%d,atempo=%.6f" % (int(round(SR * f)), SR, 1.0 / f)


def speed_af(rate):
    """Bo loc ffmpeg TANG/GIAM TOC bang cach lay mau lai: giong NHANH HON va CAO HON cung ty le (rate=1.2 -> do dai /1.2, cao do x1.2 ~ +3.2 ban cung).
    Day chinh la CapCut khi chinh toc do clip va BAT 'Thay doi cao do am thanh'. None neu ~1.0."""
    f = max(0.5, min(2.5, float(rate or 1.0)))
    if abs(f - 1.0) < 0.005:
        return None
    return "asetrate=%d,aresample=%d" % (int(round(SR * f)), SR)


def tts_speed_af(rate, link=False):
    """Local voice rate follows the TTS UI (0.5–2.5x), regardless of the provider."""
    rate = max(0.5, min(2.5, float(rate)))
    if abs(rate - 1.0) < .005:
        return None
    if link:
        return speed_af(rate)
    if rate > 2.0:
        # Keep each stage <= 2 to avoid sample skipping at larger factors.
        return "atempo=2.0,atempo=%.6f" % (rate / 2.0)
    return "atempo=%.6f" % rate


def join_af(*afs):
    """Noi nhieu bo loc ffmpeg thanh 1 chuoi (bo qua None). None neu khong co."""
    s = ",".join(a for a in afs if a)
    return s or None


def tempo(arr, r, cancel=lambda: False):
    """Tang toc do r lan (1.0 < r <= 2.0) giu nguyen cao do giong."""
    r = float(min(2.0, max(0.5, r)))
    if abs(r - 1.0) < 0.01:
        return arr
    return filter_pcm(arr, "atempo=%.4f" % r, cancel)


def write_wav(path, arr):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.asarray(arr, "<i2").tobytes())


def encode(arr, out_path, fmt="mp3", cancel=lambda: False):
    """PCM -> file. fmt: mp3 | wav | m4a."""
    arr = np.asarray(arr, "<i2")
    if fmt == "wav":
        write_wav(out_path, arr)
        return out_path
    codec = ["-c:a", "libmp3lame", "-q:a", "3", "-compression_level", "7"] if fmt == "mp3" else ["-c:a", "aac", "-b:a", "128k"]
    _run([ffmpeg(), "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", *codec, out_path], data=arr.tobytes(), cancel=cancel)
    return out_path


def encode_timeline(arr, out_path, fmt="mp3", cancel=lambda: False):
    """PCM -> file DAI da xep dung moc thoi gian (file ghep theo SRT, nhieu doan im lang xen giua cac cau). fmt: wav | mp3 | m4a.
    LY DO KHAC encode(): mp3 VBR (-q:a) co doan im lang rat nho nen kich thuoc file KHONG ty le voi thoi gian; trinh dung / CapCut tua toi vi tri bang uoc luong theo kich thuoc hoac bang TOC (1/256 file)
    se roi vao cho khac -> tieng bi keo SOM / TRE hang giay so voi song am (song am ve dung vi giai ma tuan tu tu dau) va so voi phu de. Nen:
      wav -> PCM, thoi gian = so mau / tan so: chinh xac tuyet doi o moi trinh phat (nang hon: ~2.9 MB / phut o 24 kHz).
      mp3 -> CBR 128k, 44.1 kHz, KHONG ghi Xing/Info (khong co TOC de hieu sai), khong ID3: kich thuoc file ty le DUNG voi thoi gian nen tua theo kich thuoc cung dung.
      m4a -> AAC CBR 128k trong mp4 (bang thoi gian chinh xac tung mau)."""
    arr = np.asarray(arr, "<i2")
    if fmt == "wav":
        write_wav(out_path, arr)
        return out_path
    if fmt == "mp3":
        codec = ["-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-write_xing", "0", "-id3v2_version", "0"]
    else:
        codec = ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    _run([ffmpeg(), "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", *codec, out_path], data=arr.tobytes(), cancel=cancel)
    return out_path


def seconds(arr):
    return len(arr) / float(SR)


def silence(sec):
    return np.zeros(int(round(max(0.0, sec) * SR)), "<i2")


def probe_duration(path):
    """Thoi luong (giay) cua file audio, 0 neu khong doc duoc."""
    try:
        p = subprocess.run([ffmpeg(), "-hide_banner", "-i", path], capture_output=True, creationflags=NOWIN, timeout=30)
        import re
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", (p.stderr or b"").decode("utf-8", "ignore"))
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    except Exception:
        return 0.0


# ------------------------------------------------------------------ xu ly HANG LOAT: mot ffmpeg lam nhieu file mot luc, nhieu tien trinh song song
CPU = max(1, min(8, os.cpu_count() or 2))
_CMD_LIMIT = 24000                      # gioi han do dai dong lenh (Windows ~32k ky tu)


def trim_pcm(a, thr_db=-48.0, keep=0.03):
    """Cat lang dau/cuoi ngay trong numpy (nguong -48 dB, giu lai 30 ms moi dau) - thay cho bo loc silenceremove cua ffmpeg."""
    a = np.asarray(a)
    if a.size == 0:
        return a
    thr = 32768.0 * (10.0 ** (thr_db / 20.0))
    idx = np.flatnonzero(np.abs(a.astype(np.int32)) >= thr)
    if idx.size == 0:
        return a[:0]
    k = int(round(keep * SR))
    return a[max(0, int(idx[0]) - k): min(a.size, int(idx[-1]) + 1 + k)]


def _chunks(items, cost, maxn=32):
    """Chia thanh cac nhom: moi nhom <= maxn muc va dong lenh khong qua dai. cost(item) = so ky tu muc do chiem trong dong lenh."""
    out, cur, n = [], [], 0
    for it in items:
        c = cost(it)
        if cur and (len(cur) >= maxn or n + c > _CMD_LIMIT):
            out.append(cur)
            cur, n = [], 0
        cur.append(it)
        n += c
    if cur:
        out.append(cur)
    return out


def _pool_map(fn, groups, workers, cancel):
    """Chay fn(nhom) song song, tra ket qua theo thu tu nhom."""
    if not groups:
        return []
    if len(groups) == 1 or workers <= 1:
        out = []
        for g in groups:
            if cancel():
                raise FFError("Đã dừng")
            out.append(fn(g))
        return out
    ex = ThreadPoolExecutor(max_workers=min(workers, len(groups)))
    try:
        futs = [ex.submit(fn, g) for g in groups]
        return [f.result() for f in futs]
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def decode_many(paths, trim=True, af=None, cancel=lambda: False):
    """Nhieu file audio -> list[mang int16 | Exception] cung thu tu. Mot ffmpeg giai ma ca nhom file (nhanh hon khoi dong ffmpeg cho tung file nhieu lan).
    Loi o ca nhom -> tu quay lai giai ma tung file de biet chinh xac file nao hong."""
    paths = list(paths)
    if not paths:
        return []

    def one_group(grp):
        td = tempfile.mkdtemp(prefix="asd_")
        try:
            cmd = [ffmpeg(), "-v", "error", "-nostdin", "-y"]
            for p in grp:
                cmd += ["-i", p]
            outs = []
            for i in range(len(grp)):
                o = os.path.join(td, "%d.pcm" % i)
                outs.append(o)
                cmd += ["-map", "%d:a:0" % i, "-vn", "-ac", "1", "-ar", str(SR)]
                if af:
                    cmd += ["-af", af]
                cmd += ["-f", "s16le", o]
            try:
                _run(cmd, cancel=cancel)
                res = []
                for o in outs:
                    a = np.fromfile(o, dtype="<i2")
                    res.append(trim_pcm(a) if trim else a)
                return res
            except FFError as e:
                if cancel() or "Đã dừng" in str(e):
                    raise
            res = []                                                   # nhom hong: thu tung file
            for p in grp:
                try:
                    a = decode(p, trim=False, af=af, cancel=cancel)
                    res.append(trim_pcm(a) if trim else a)
                except FFError as e:
                    if cancel() or "Đã dừng" in str(e):
                        raise
                    res.append(e)
            return res
        finally:
            shutil.rmtree(td, ignore_errors=True)
    groups = _chunks(paths, lambda p: 2 * len(p) + 90)
    out = []
    for g in _pool_map(one_group, groups, CPU, cancel):
        out += g
    return out


def tempo_many(items, cancel=lambda: False):
    """items = [(mang, ty_le)] -> list[mang] da doi toc do (atempo) cung thu tu. Moi nhom nhieu muc chay chung trong mot ffmpeg."""
    items = list(items)
    if not items:
        return []

    def one_group(grp):
        td = tempfile.mkdtemp(prefix="ast_")
        try:
            cmd = [ffmpeg(), "-v", "error", "-nostdin", "-y"]
            for i, (arr, r) in enumerate(grp):
                f = os.path.join(td, "i%d.raw" % i)
                np.asarray(arr, "<i2").tofile(f)
                cmd += ["-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", f]
            outs = []
            for i, (arr, r) in enumerate(grp):
                o = os.path.join(td, "o%d.raw" % i)
                outs.append(o)
                r = float(min(2.0, max(0.5, r)))
                cmd += ["-map", "%d:a:0" % i, "-af", "atempo=%.4f" % r, "-ac", "1", "-ar", str(SR), "-f", "s16le", o]
            try:
                _run(cmd, cancel=cancel)
                return [np.fromfile(o, dtype="<i2") for o in outs]
            except FFError as e:
                if cancel() or "Đã dừng" in str(e):
                    raise
            return [tempo(arr, r, cancel) for arr, r in grp]
        finally:
            shutil.rmtree(td, ignore_errors=True)
    out = []
    for g in _pool_map(one_group, _chunks(items, lambda it: 160, 24), CPU, cancel):
        out += g
    return out


def encode_many(items, fmt="mp3", cancel=lambda: False, progress=None):
    """items = [(mang, duong_dan)] -> ghi tung file (mp3 | wav | m4a). wav ghi truc tiep; mp3/m4a: mot ffmpeg ghi ca nhom."""
    items = list(items)
    if fmt == "wav":
        for i, (arr, path) in enumerate(items):
            if cancel():
                raise FFError("Đã dừng")
            write_wav(path, arr)
            if progress:
                progress(i + 1, len(items))
        return
    codec = ["-c:a", "libmp3lame", "-q:a", "3", "-compression_level", "7"] if fmt == "mp3" else ["-c:a", "aac", "-b:a", "128k"]
    done = [0]
    lock = threading.Lock()

    def one_group(grp):
        td = tempfile.mkdtemp(prefix="ase_")
        try:
            cmd = [ffmpeg(), "-v", "error", "-nostdin", "-y"]
            for i, (arr, path) in enumerate(grp):
                f = os.path.join(td, "i%d.raw" % i)
                np.asarray(arr, "<i2").tofile(f)
                cmd += ["-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", f]
            for i, (arr, path) in enumerate(grp):
                cmd += ["-map", "%d:a:0" % i] + codec + [path]
            try:
                _run(cmd, cancel=cancel)
            except FFError as e:
                if cancel() or "Đã dừng" in str(e):
                    raise
                for arr, path in grp:
                    encode(arr, path, fmt, cancel)
        finally:
            shutil.rmtree(td, ignore_errors=True)
        with lock:
            done[0] += len(grp)
            if progress:
                progress(done[0], len(items))
    _pool_map(one_group, _chunks(items, lambda it: 2 * len(it[1]) + 140, 24), CPU, cancel)


class Decoder:
    """Ong giai ma chay NGAM trong luc dang tai: submit(duong_dan) -> Future[mang]. Cac luong lay nhieu file trong hang doi roi giai ma chung."""

    def __init__(self, trim=True, af=None, cancel=lambda: False, workers=None, batch=24):
        self.trim, self.af, self.cancel, self.batch = trim, af, cancel, batch
        self.q = queue.Queue()
        n = workers or max(1, min(6, CPU))
        self.ths = [threading.Thread(target=self._work, daemon=True) for _ in range(n)]
        for t in self.ths:
            t.start()

    def submit(self, path):
        f = Future()
        self.q.put((path, f))
        return f

    def _work(self):
        while True:
            it = self.q.get()
            if it is None:
                return
            grp, end = [it], False
            t_end = time.time() + 0.06                         # doi chut de gom them cho dang tai ve
            while len(grp) < self.batch:
                try:
                    nx = self.q.get(timeout=max(0.0, t_end - time.time())) if time.time() < t_end else self.q.get_nowait()
                except queue.Empty:
                    break
                if nx is None:
                    end = True
                    break
                grp.append(nx)
            try:
                res = decode_many([p for p, _ in grp], self.trim, self.af, self.cancel)
                for (p, f), r in zip(grp, res):
                    if isinstance(r, Exception):
                        f.set_exception(r)
                    else:
                        f.set_result(r)
            except BaseException as e:
                for p, f in grp:
                    if not f.done():
                        f.set_exception(e)
            if end:
                return

    def close(self):
        for _ in self.ths:
            self.q.put(None)
        for t in self.ths:
            t.join(2)
