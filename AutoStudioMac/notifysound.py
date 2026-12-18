# -*- coding: utf-8 -*-
"""Am bao «xong» (xuat video xong...). Khong dung tep am thanh di kem: tu tao mot tieng chuong ngan (3 not di len) roi phat bang he dieu hanh.
Moi loi (khong co loa, he dieu hanh khong ho tro...) deu bi nuot: thong bao khong bao gio duoc lam hong ket qua xuat video."""
import math, os, struct, subprocess, sys, tempfile, wave
from pathlib import Path

RATE = 44100
NOTES = ((659.25, 0.00), (880.00, 0.14), (1108.73, 0.28))     # Mi5 -> La5 -> Do#6, moi not cach nhau 0,14 giay
TAIL = 0.45                                                   # not cuoi ngan dan them chung nay


def chime_samples(rate=RATE, volume=0.5):
    """Danh sach mau 16-bit: ba not chuong, moi not tat dan theo ham mu (co them hoa am bac 2 cho tieng sang)."""
    total = NOTES[-1][1] + TAIL + 0.35
    n = int(total * rate)
    mix = [0.0] * n
    for freq, start in NOTES:
        a = int(start * rate)
        length = int((total - start) * rate)
        for i in range(min(length, n - a)):
            t = i / rate
            env = math.exp(-5.5 * t) * min(1.0, t / 0.004)         # vao nhanh 4 ms (khong tieng «tach»), tat dan
            mix[a + i] += env * (math.sin(2 * math.pi * freq * t) + 0.28 * math.sin(4 * math.pi * freq * t))
    peak = max(1e-9, max(abs(v) for v in mix))
    return [int(max(-1.0, min(1.0, v / peak * volume)) * 32767) for v in mix]


def chime_wav_bytes(rate=RATE, volume=0.5):
    return _wav_bytes(chime_samples(rate, volume), rate)


def _wav_bytes(samples, rate):
    import io
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % len(samples), *samples))
    return buf.getvalue()


def chime_path():
    """Tep chuong trong thu muc tam (tao mot lan; hong / thieu thi tao lai)."""
    path = Path(tempfile.gettempdir()) / "AutoStudio_done_chime.wav"
    try:
        if not path.is_file() or path.stat().st_size < 1000:
            data = chime_wav_bytes()
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
    except OSError:
        return None
    return str(path)


def chime(host=None):
    """Phat tieng bao xong (khong chan, khong bao loi). Tra ve True neu da nho he dieu hanh phat."""
    try:
        if sys.platform == "win32":
            import winsound
            path = chime_path()
            if path:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            else:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return True
        path = chime_path()
        if sys.platform == "darwin":
            subprocess.Popen(["afplay", path or "/System/Library/Sounds/Glass.aiff"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        if host is not None:
            host.bell()
            return True
    except Exception:
        pass
    return False
