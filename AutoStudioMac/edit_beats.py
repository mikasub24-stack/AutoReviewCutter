# -*- coding: utf-8 -*-
"""Tu do nhip nhac (kieu CapCut «Nhịp»): chi dung numpy + ffmpeg, khong can mo hinh.

Cach lam: cuong do «bat dau am» (pho tang them theo tung khung 23 ms) -> nhip do bang tu tuong quan -> chon chuoi nhip deu nhat bang quy hoach dong."""
import os
import subprocess

RATE = 22050
HOP = 512
WIN = 2048
BPM_LOW, BPM_HIGH = 60.0, 190.0
LAG = 0.019             # do tre do cach chia khung (do tren tieng go nhip biet truoc moc)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def decode(ff, path, start=0.0, seconds=None):
    """Doan am thanh mono float32 22050 Hz cua tep (bat dau tu `start` giay trong tep goc)."""
    import numpy as np
    cmd = [ff, "-hide_banner", "-nostdin", "-v", "error"]
    if start > 0.001:
        cmd += ["-ss", "%.4f" % start]
    if seconds is not None:
        cmd += ["-t", "%.4f" % seconds]
    cmd += ["-i", os.fspath(path), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    run = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN, timeout=900)
    if run.returncode != 0:
        raise RuntimeError("Không đọc được âm thanh: " + run.stderr.decode("utf-8", "replace").strip()[-200:])
    return np.frombuffer(run.stdout, dtype=np.float32)


def onset_envelope(y):
    """Cuong do bat dau am theo khung (chuan hoa do lech 1)."""
    import numpy as np
    if len(y) < WIN * 2:
        return np.zeros(0)
    pad = np.concatenate([np.zeros(WIN // 2, np.float32), y, np.zeros(WIN // 2, np.float32)])
    frames = 1 + (len(pad) - WIN) // HOP
    window = np.hanning(WIN).astype(np.float32)
    flux = np.zeros(frames)
    previous = None
    for first in range(0, frames, 1024):                       # tung khoi: nhac dai van nhe RAM
        count = min(1024, frames - first)
        block = np.stack([pad[(first + i) * HOP:(first + i) * HOP + WIN] for i in range(count)]) * window
        mag = np.log1p(30.0 * np.abs(np.fft.rfft(block, axis=1)).astype(np.float32))
        before = mag[:1] if previous is None else previous
        diff = np.diff(np.concatenate([before, mag]), axis=0)
        flux[first:first + count] = np.maximum(diff, 0).mean(axis=1)
        previous = mag[-1:]
    trend = np.convolve(flux, np.ones(31) / 31.0, mode="same")   # bo phan nen thay doi cham
    out = np.maximum(flux - trend, 0.0)
    std = out.std()
    return out / std if std > 1e-9 else np.zeros_like(out)


def tempo_period(env):
    """So khung cua mot nhip (None neu khong thay nhip)."""
    import numpy as np
    per = 60.0 * RATE / HOP                                      # so khung trong mot phut
    lo, hi = int(per / BPM_HIGH), int(per / BPM_LOW) + 1
    if len(env) < hi * 3 or not env.any():
        return None
    x = env - env.mean()
    size = 1 << int(np.ceil(np.log2(len(x) * 2)))
    spec = np.fft.rfft(x, size)
    corr = np.fft.irfft(spec * np.conj(spec), size)[:hi + 2]
    lags = np.arange(lo, hi + 1)
    weight = np.exp(-0.5 * (np.log2(per / lags / 120.0) / 0.9) ** 2)     # uu tien quanh 120 nhip / phut
    score = corr[lags] * weight
    best = int(np.argmax(score))
    if score[best] <= 0:
        return None
    lag = float(lags[best])
    a, b, c = corr[int(lag) - 1], corr[int(lag)], corr[int(lag) + 1]     # noi suy parabol cho nhip do le
    den = a - 2 * b + c
    if abs(den) > 1e-12:
        lag += float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))
    return lag


def track(env, period, tight=100.0):
    """Chuoi khung nhip deu va trung cac cho bat dau am manh."""
    import numpy as np
    n = len(env)
    low, high = max(1, int(round(period / 2))), int(round(period * 2))
    gaps = np.arange(low, high + 1)
    penalty = -tight * np.log(gaps / period) ** 2
    score = env.copy()
    back = np.full(n, -1, dtype=np.int64)
    for t in range(low, n):
        usable = gaps <= t
        prev = score[t - gaps[usable]] + penalty[usable]
        k = int(np.argmax(prev))
        if prev[k] > 0:
            score[t] = env[t] + prev[k]
            back[t] = t - gaps[usable][k]
    tail = max(0, n - int(round(period)))
    t = tail + int(np.argmax(score[tail:]))
    beats = []
    while t >= 0:
        beats.append(t)
        t = back[t]
    return beats[::-1]


def beats(y):
    """(danh sach giay cac nhip, nhip / phut). ([], 0) neu khong thay nhip."""
    import numpy as np
    env = onset_envelope(y)
    period = tempo_period(env)
    if period is None:
        return [], 0.0
    found = track(env, period)
    floor = 0.25 * np.median(env[found]) if found else 0.0
    loud = [i for i, t in enumerate(found) if env[max(0, t - 2):t + 3].max() > floor]
    if not loud:
        return [], 0.0
    found = found[loud[0]:loud[-1] + 1]                        # bo nhip «ao» o doan im lang dau / cuoi
    return [t * HOP / RATE + LAG for t in found], 60.0 * RATE / HOP / period


def thin(times, every=1):
    """Giu moi nhip thu `every` (1, 2, 4)."""
    return list(times[::max(1, int(every))])
