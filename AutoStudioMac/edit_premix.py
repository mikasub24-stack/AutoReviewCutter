"""Tron SAN hang tram / hang nghin lop giong thanh MOT file WAV truoc khi xuat video.

Ban dung «Tao giong, tu can -> Edit» co moi cau mot lop giong (vd 4675 cau). Mot lenh ffmpeg khong mo noi ngan dau vao
(dong lenh qua dai tren Windows, qua nhieu tep mo cung luc), nen truoc kia Edit chan o 32 lop. Gio:
  * moi lop giong qua DUNG bo loc cua Edit (toc do, cao do, hieu ung giong…) roi cong don vao mot WAV stereo 48 kHz,
  * ket qua la mot lop giong duy nhat (bat dau 0, het ban dung) -> lenh xuat khong doi.
Giai ma theo nhom (mot ffmpeg cho nhieu tep) va song song; bo nho chi la vai chuc MB vi day dan phan da xong xuong dia.
Khong import tkinter. Giong ngan khong chong nhau nen cong thang = cung ket qua voi amix(normalize=0) cua duong xuat thuong."""
import os
import shutil
import subprocess
import tempfile
import threading
import time
import struct
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import edit_adjust
import edit_render as R

SR = 48000
DIRECT_MAX = 32               # <= so nay lop thi xuat truc tiep nhu cu (giu nguyen ket qua); nhieu hon thi tron san
GROUP = 12                    # so tep giai ma trong mot lan chay ffmpeg
BATCH = 96                    # so cau cong don moi dot truoc khi day xuong dia
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def needed(p, opts=None):
    return (not (opts and opts.get("audio") == "Không âm thanh")) and len(p.get("audio", [])) > DIRECT_MAX


def _stopped(cancel):
    if cancel and cancel.is_set():
        raise InterruptedError("Đã dừng xuất.")


def _run(cmd, cancel):
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN)
    box = {}
    t = threading.Thread(target=lambda: box.setdefault("err", p.stderr.read()), daemon=True)
    t.start()
    while p.poll() is None:
        time.sleep(.05)
        if cancel and cancel.is_set():
            p.kill()
            p.wait()
            t.join(2)
            p.stderr.close()
            raise InterruptedError("Đã dừng xuất.")
    t.join(5)
    try:
        p.stderr.close()
    except Exception:
        pass
    return p.returncode, (box.get("err") or b"").decode("utf-8", "replace")


def _decode_group(ff, paths, chain, td, cancel):
    """Nhieu tep -> list[mang float32 phang (xen ke L,R) | None neu tep hong], qua bo loc `chain`, stereo 48 kHz."""
    cmd = [ff, "-v", "error", "-nostdin", "-y"]
    outs = []
    for i, pth in enumerate(paths):
        cmd += ["-i", pth]
    for i in range(len(paths)):
        o = os.path.join(td, "g%s_%d.pcm" % (uuid.uuid4().hex[:8], i))
        outs.append(o)
        cmd += ["-map", "%d:a:0" % i, "-vn", "-af", chain, "-ac", "2", "-ar", str(SR), "-f", "s16le", o]
    rc, _ = _run(cmd, cancel)
    res = []
    if rc == 0:
        for o in outs:
            try:
                res.append(np.fromfile(o, dtype="<i2").astype(np.float32))
            finally:
                try:
                    os.remove(o)
                except OSError:
                    pass
        return res
    for o in outs:
        try:
            os.remove(o)
        except OSError:
            pass
    for pth in paths:                                         # ca nhom loi -> thu tung tep de biet tep nao hong
        o = os.path.join(td, "one_%s.pcm" % uuid.uuid4().hex[:8])
        rc, _ = _run([ff, "-v", "error", "-nostdin", "-y", "-i", pth, "-map", "0:a:0", "-vn", "-af", chain, "-ac", "2", "-ar", str(SR), "-f", "s16le", o], cancel)
        if rc == 0 and os.path.isfile(o):
            res.append(np.fromfile(o, dtype="<i2").astype(np.float32))
        else:
            res.append(None)
        try:
            os.remove(o)
        except OSError:
            pass
    return res


WAV_BIG = 3_800_000_000       # tu ngan nay tro len ghi RF64: tep WAV thuong chi toi 4 GB (~6,2 gio stereo 48 kHz)


class _Wav64:
    """WAV RF64 (kich thuoc 64 bit) cho ban tron voice dai hon ~6 gio; ffmpeg doc RF64 binh thuong. Cung giao dien `wave` du dung o day."""

    def __init__(self, path):
        self.f, self.n = open(path, "wb"), 0
        self.f.write(self.header(0))

    @staticmethod
    def header(n):
        h = b"RF64" + struct.pack("<I", 0xFFFFFFFF) + b"WAVE"
        h += b"ds64" + struct.pack("<IQQQI", 28, 72 + n, n, n // 4, 0)
        h += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 2, SR, SR * 4, 4, 16)
        return h + b"data" + struct.pack("<I", 0xFFFFFFFF)

    def writeframesraw(self, data):
        self.f.write(data)
        self.n += len(data)

    def close(self):
        if self.f.closed:
            return
        self.f.seek(0)
        self.f.write(self.header(self.n))
        self.f.close()


class _Mix:
    """Cong don (float32, xen ke L/R) theo gio bat dau; day phan da xong xuong WAV."""

    def __init__(self, wav):
        self.w, self.buf, self.base = wav, np.zeros(0, np.float32), 0

    def add(self, start, x):                                 # start, x tinh theo mau xen ke (frame * 2)
        if start < self.base:
            x = x[self.base - start:]
            start = self.base
        if not len(x):
            return
        need = start - self.base + len(x)
        if need > len(self.buf):
            self.buf = np.concatenate([self.buf, np.zeros(need - len(self.buf), np.float32)])
        self.buf[start - self.base:need] += x

    def flush(self, upto):
        n = upto - self.base
        if n <= 0:
            return
        take = min(n, len(self.buf))
        if take:
            self.w.writeframesraw(np.clip(np.rint(self.buf[:take]), -32768, 32767).astype("<i2").tobytes())
        if n > take:
            self.w.writeframesraw(bytes((n - take) * 2))
        self.buf = self.buf[take:]
        self.base = upto


def premix(ff, layers, dur, out_wav, cancel=None, notify=lambda s: None):
    """layers: cac lop {path,start,end,speed,pitch,semitones,voice_fx,gain} cua Edit -> ghi `out_wav` (stereo 48 kHz s16) dai dung `dur` giay."""
    ff = str(ff)
    total = int(round(float(dur) * SR))
    need = total * 4
    try:
        free = shutil.disk_usage(os.path.dirname(os.path.abspath(out_wav))).free
        if free < need * 1.05 + (100 << 20):
            raise OSError("Không đủ chỗ trống ổ đĩa để trộn sẵn giọng: cần khoảng %.1f GB, còn %.1f GB." % (need / 2 ** 30, free / 2 ** 30))
    except FileNotFoundError:
        pass
    items = []
    for a in layers:
        st = R.clamp(a.get("start", 0), 0, dur)
        te = R.clamp(a["end"], st, dur) - st
        if te > 0 and (R.clamp(a.get("gain", 1), 0, R.VOICE_GAIN_MAX) > 0 or R.KF.keyed(a, "gain")):     # lop tat tieng (am luong 0) khong can giai ma
            items.append((st, te, a))
    items.sort(key=lambda x: x[0])
    part = str(out_wav) + ".part"
    if need >= WAV_BIG:
        w = _Wav64(part)
    else:
        w = wave.open(part, "wb")
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
    mix = _Mix(w)
    pool = ThreadPoolExecutor(max_workers=max(1, min(8, os.cpu_count() or 2)))
    td = tempfile.mkdtemp(prefix="premix_", dir=os.path.dirname(os.path.abspath(out_wav)))
    try:
        for b in range(0, len(items), BATCH):
            _stopped(cancel)
            chunk = items[b:b + BATCH]
            groups = {}
            for k, (st, te, a) in enumerate(chunk):          # cung bo loc -> chung mot lan chay ffmpeg
                groups.setdefault(R.voice_filters(a), []).append(k)
            jobs = []
            for chain, ks in groups.items():
                for g in range(0, len(ks), GROUP):
                    sub = ks[g:g + GROUP]
                    jobs.append((sub, pool.submit(_decode_group, ff, [chunk[k][2]["path"] for k in sub], chain, td, cancel)))
            decoded = {}
            for sub, fut in jobs:
                for k, arr in zip(sub, fut.result()):
                    decoded[k] = arr
            for k, (st, te, a) in enumerate(chunk):
                arr = decoded[k]
                if arr is None:
                    raise ValueError("Không đọc được file giọng: " + Path(a["path"]).name)
                arr = arr[:int(round(te * SR)) * 2]
                curve = R.KF.gain_curve(a, len(arr) // 2, SR)               # am luong theo diem (keyframe)
                if curve is None:
                    arr = arr * np.float32(R.clamp(a.get("gain", 1), 0, R.VOICE_GAIN_MAX))
                else:
                    arr = (arr.reshape(-1, 2) * np.clip(curve, 0, R.VOICE_GAIN_MAX)[:, None]).reshape(-1)
                env = edit_adjust.fade_curve(a, len(arr) // 2, SR, te)         # mo dan vao / ra cua lop (tinh theo ca lop)
                if env is not None:
                    arr = (arr.reshape(-1, 2) * env[:, None]).reshape(-1)
                mix.add(int(round(st * SR)) * 2, arr)
            nxt = items[b + BATCH][0] if b + BATCH < len(items) else None
            mix.flush((int(round(nxt * SR)) if nxt is not None else total) * 2)
            notify("Đang trộn %d câu giọng… %d%%" % (len(items), int(100 * min(len(items), b + BATCH) / max(1, len(items)))))
        mix.flush(total * 2)
        w.close()
        os.replace(part, out_wav)
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        try:
            w.close()
        except Exception:
            pass
        try:
            os.remove(part)
        except OSError:
            pass
        raise
    finally:
        shutil.rmtree(td, ignore_errors=True)
    pool.shutdown(wait=True)
    return out_wav


def premixed_project(ff, p, folder, cancel=None, notify=lambda s: None):
    """Ban sao cua `p` ma toan bo lop giong da gop thanh MOT lop (xem dau tep)."""
    dur = R.length(p)
    wav = Path(folder) / "voices.wav"
    premix(ff, p["audio"], dur, wav, cancel, notify)
    q = dict(p)
    q["audio"] = [dict(kind="audio", path=str(wav), start=0., end=dur, raw=dur, gain=1., speed=1., pitch=False, _export_pcm48=True)]
    return q
