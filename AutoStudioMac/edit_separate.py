# -*- coding: utf-8 -*-
"""Tach giong / tach nhac (kieu CapCut «Tách giọng nói»): mo hinh Spleeter 2 stems (Deezer, giay phep MIT; ban ONNX cua sherpa-onnx, Apache-2.0)
chay bang onnxruntime: may co card (DirectML / CUDA) thi chay card, khong co thi CPU. Xu ly tung doan ~20 giay noi mem voi nhau
nen bai dai van it RAM (hop may 4 GB). Ket qua: hai tep WAV 44,1 kHz stereo (giong, nhac)."""
import os, subprocess, sys
from pathlib import Path

SR = 44100
NFFT, HOP = 4096, 1024
BINS = 1024
SPLIT = 512                         # so khung moi lat cua mo hinh
CHUNK = SPLIT * HOP                 # ~11,9 giay moi lat
OVER = 4 * HOP                      # doan chong mi giua hai lat (noi mem)


def model_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return Path(base) / "edit_assets" / "sep"


def available():
    d = model_dir()
    return (d / "vocals.fp16.onnx").is_file() and (d / "accompaniment.fp16.onnx").is_file()


def providers():
    """Uu tien card: DirectML (moi card tren Windows) / CUDA, roi CPU."""
    import onnxruntime as ort
    have = set(ort.get_available_providers())
    out = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in have]
    return out + ["CPUExecutionProvider"]


_SESS = {}


def _sessions(prefer_gpu=True):
    import onnxruntime as ort
    key = bool(prefer_gpu)
    if key not in _SESS:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) - 1))
        opts.enable_mem_pattern = False                    # DirectML can tat; tiet kiem RAM
        prov = providers() if prefer_gpu else ["CPUExecutionProvider"]
        d = model_dir()
        made = []
        for name in ("vocals", "accompaniment"):
            try:
                made.append(ort.InferenceSession(str(d / ("%s.fp16.onnx" % name)), sess_options=opts, providers=prov))
            except Exception:
                made.append(ort.InferenceSession(str(d / ("%s.fp16.onnx" % name)), sess_options=opts, providers=["CPUExecutionProvider"]))
        _SESS[key] = tuple(made)
    return _SESS[key]


def device_name(prefer_gpu=True):
    try:
        s = _sessions(prefer_gpu)[0]
        p = s.get_providers()[0]
    except Exception:
        return "CPU"
    return {"CUDAExecutionProvider": "card NVIDIA", "DmlExecutionProvider": "card màn hình"}.get(p, "CPU")


def _window():
    import numpy as np
    return np.hanning(NFFT + 1)[:-1].astype(np.float32)


def _stft(x, win):
    """x (n,) -> (frames, NFFT/2+1) complex64, center=False."""
    import numpy as np
    n = len(x)
    frames = max(1, 1 + (n - NFFT) // HOP) if n >= NFFT else 1
    if n < NFFT:
        x = np.pad(x, (0, NFFT - n))
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(frames)[:, None]
    return np.fft.rfft(x[idx] * win, axis=1).astype(np.complex64)


def _istft(spec, win, length):
    import numpy as np
    frames = spec.shape[0]
    out = np.zeros(HOP * (frames - 1) + NFFT, dtype=np.float32)
    norm = np.zeros_like(out)
    sig = np.fft.irfft(spec, n=NFFT, axis=1).astype(np.float32) * win
    w2 = win * win
    for i in range(frames):
        a = i * HOP
        out[a:a + NFFT] += sig[i]
        norm[a:a + NFFT] += w2
    out /= np.maximum(norm, 1e-8)
    if len(out) < length:
        out = np.pad(out, (0, length - len(out)))
    return out[:length]


def separate_block(block, sess):
    """block (n, 2) float32 -> (giong (n,2), nhac (n,2))."""
    import numpy as np
    win = _window()
    n = len(block)
    pad = NFFT
    x = np.pad(block, ((pad, pad + NFFT), (0, 0)))          # dem hai dau de khung dau / cuoi du cua so
    specs = [_stft(x[:, c], win) for c in range(2)]
    frames = specs[0].shape[0]
    mag = np.stack([np.abs(s[:, :BINS]) for s in specs])    # (2, frames, 1024)
    extra = (-frames) % SPLIT
    if extra:
        mag = np.pad(mag, ((0, 0), (0, extra), (0, 0)))
    mag = mag.reshape(2, -1, SPLIT, BINS).astype(np.float32)
    v = sess[0].run(None, {sess[0].get_inputs()[0].name: mag})[0]
    a = sess[1].run(None, {sess[1].get_inputs()[0].name: mag})[0]
    v = v.reshape(2, -1, BINS)[:, :frames]
    a = a.reshape(2, -1, BINS)[:, :frames]
    tot = v * v + a * a + 1e-10
    outs = []
    for m in ((v * v + 5e-11) / tot, (a * a + 5e-11) / tot):
        chans = []
        for c in range(2):
            full = np.empty(specs[c].shape, dtype=np.float32)
            full[:, :BINS] = m[c]
            full[:, BINS:] = m[c][:, -64:].mean(axis=1, keepdims=True)      # tan so cao (>11 kHz) theo trung binh dai tren cung: giong + nhac = tieng goc
            chans.append(_istft(specs[c] * full, win, len(x))[pad:pad + n])
        outs.append(np.stack(chans, axis=1))
    return outs[0], outs[1]


def _decode(ff, src, start=None, dur=None, af=""):
    cmd = [str(ff), "-hide_banner", "-nostdin", "-loglevel", "error"]
    if start:
        cmd += ["-ss", "%.3f" % start]
    if dur:
        cmd += ["-t", "%.3f" % dur]
    cmd += ["-i", str(src), "-vn", "-ac", "2", "-ar", str(SR)]
    if af:
        cmd += ["-af", af]
    cmd += ["-f", "f32le", "-"]
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class _writer:
    """WAV 16-bit ghi qua ffmpeg: qua 4 GB (~6,5 gio) tu chuyen sang RF64, nen video dai 12 gio van ra mot tep (WAV thuong dung o 4 GB)."""
    FAIL = "Không ghi được tệp tiếng — kiểm tra ổ đĩa còn trống."

    def __init__(self, ff, path):
        self.proc = subprocess.Popen([str(ff), "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0",
                                      "-c:a", "pcm_s16le", "-rf64", "auto", "-f", "wav", str(path)],
                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def writeframes(self, data):
        try:
            self.proc.stdin.write(data)
        except (OSError, ValueError):
            raise ValueError(self.FAIL)

    def close(self):
        """Dong tep; True neu ghi tron ven."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            return self.proc.wait(timeout=600) == 0
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return False


def _pcm(x):
    import numpy as np
    return (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()


def separate(ff, src, vocals_out, music_out, start=None, dur=None, af="", progress=lambda f: None, cancel=lambda: False, prefer_gpu=True, total=None):
    """Tach `src` (doan start..start+dur, qua bo loc `af` neu co) thanh hai WAV. Tra ve so giay da xu ly."""
    import numpy as np
    if not available():
        raise ValueError("Thiếu mô hình tách giọng trong bản cài.")
    sess = _sessions(prefer_gpu)
    proc = _decode(ff, src, start, dur, af)
    wv, wm = _writer(ff, str(vocals_out) + ".part"), _writer(ff, str(music_out) + ".part")
    step = CHUNK * 2                                     # ~24 giay moi lan chay mo hinh
    fade = np.linspace(0, 1, OVER, dtype=np.float32)[:, None]
    prev_tail = None                                     # (giong, nhac) cua doan chong mi cuoi lat truoc
    carry = np.zeros((0, 2), dtype=np.float32)
    done = 0
    want = total or dur
    ok = False
    try:
        while True:
            if cancel():
                raise InterruptedError("Đã dừng tách giọng.")
            raw = proc.stdout.read((step - len(carry)) * 8)
            new = np.frombuffer(raw, dtype="<f4").reshape(-1, 2) if raw else np.zeros((0, 2), dtype=np.float32)
            block = np.concatenate([carry, new]) if len(carry) else new
            last = len(raw) < (step - len(carry)) * 8
            if not len(block):
                break
            v, m = separate_block(block, sess)
            if prev_tail is not None:                    # noi mem phan chong mi voi lat truoc
                k = min(OVER, len(v))
                v[:k] = prev_tail[0][:k] * (1 - fade[:k]) + v[:k] * fade[:k]
                m[:k] = prev_tail[1][:k] * (1 - fade[:k]) + m[:k] * fade[:k]
            if last:
                wv.writeframes(_pcm(v)); wm.writeframes(_pcm(m))
                done += len(v)
                break
            keep = len(v) - OVER
            wv.writeframes(_pcm(v[:keep])); wm.writeframes(_pcm(m[:keep]))
            done += keep
            prev_tail = (v[keep:].copy(), m[keep:].copy())
            carry = block[keep:].copy()
            if want:
                progress(min(.99, done / SR / want))
        proc.wait(timeout=30)
        if proc.returncode not in (0, None) and not done:
            err = proc.stderr.read().decode("utf-8", "replace").strip().splitlines()
            raise ValueError((err or ["Không đọc được tiếng."])[-1][:200])
        ok = True
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        saved = [wv.close(), wm.close()]
        if not ok:                                       # dung / loi giua chung: khong de lai tep do dang (video dai co the ca GB)
            for p in (vocals_out, music_out):
                Path(str(p) + ".part").unlink(missing_ok=True)
    if not done:
        for p in (vocals_out, music_out):
            Path(str(p) + ".part").unlink(missing_ok=True)
        raise ValueError("Tệp không có tiếng để tách.")
    if not all(saved):
        for p in (vocals_out, music_out):
            Path(str(p) + ".part").unlink(missing_ok=True)
        raise ValueError(_writer.FAIL)
    os.replace(str(vocals_out) + ".part", vocals_out)
    os.replace(str(music_out) + ".part", music_out)
    progress(1.)
    return done / SR
