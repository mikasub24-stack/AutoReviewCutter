"""Soundtrack: narration, bench sounds synthesised here, and a light music bed made here.

python audio.py OUT.wav          (needs the narration wavs and builds every segment for its timing)
"""
import importlib
import math
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import vo_path
from script import EXTRA
import farm

SR = 48000


# ------------------------------------------------------------------ helpers
def db(x):
    return 10 ** (x / 20)


def fir_lowpass(cut, taps=127):
    n = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * cut / SR * n) * np.blackman(taps)
    return h / h.sum()


def fftconv(x, h):
    n = len(x) + len(h) - 1
    size = 1 << int(math.ceil(math.log2(n)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)[:n]
    d = (len(h) - 1) // 2
    return y[d:d + len(x)]


def band(x, lo, hi):
    """Zero-phase band limit by FFT with soft edges."""
    n = len(x)
    if n < 16:
        return x
    size = 1 << int(math.ceil(math.log2(n * 2)))
    X = np.fft.rfft(x, size)
    f = np.fft.rfftfreq(size, 1 / SR)
    g = np.ones_like(f)
    if lo > 0:
        g *= np.clip((f - lo * 0.7) / (lo * 0.6), 0, 1)
    if hi < SR / 2:
        g *= np.clip((hi * 1.3 - f) / (hi * 0.6), 0, 1)
    return np.fft.irfft(X * g, size)[:n]


def noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def env(n, attack=0.005, release=0.05):
    e = np.ones(n)
    a, r = min(n, int(attack * SR)), min(n, int(release * SR))
    if a:
        e[:a] *= np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def secs(n):
    return np.arange(n) / SR


def damped(freq, decay, dur, phase=0.0):
    t = secs(int(dur * SR))
    return np.sin(2 * np.pi * freq * t + phase) * np.exp(-t / decay)


def add(buf, at, x, gain=1.0, pan=0.0):
    i = int(round(at * SR))
    if i >= buf.shape[0] or i + len(x) <= 0:
        return
    s = max(0, -i)
    e = min(len(x), buf.shape[0] - i)
    buf[i + s:i + e, 0] += x[s:e] * gain * math.sqrt(0.5 * (1 - pan)) * 1.414
    buf[i + s:i + e, 1] += x[s:e] * gain * math.sqrt(0.5 * (1 + pan)) * 1.414


# ------------------------------------------------------------------ bench sounds
def knock(f0, decay, dur, seed, click=0.5):
    x = damped(f0, decay, dur) + 0.6 * damped(f0 * 2.31, decay * 0.55, dur) + 0.3 * damped(f0 * 3.9, decay * 0.3, dur)
    c = band(noise(int(0.012 * SR), seed), 1500, 7000) * np.exp(-secs(int(0.012 * SR)) / 0.003)
    x[:len(c)] += c * click
    return x * env(len(x), 0.001, 0.03)


def s_scratch(dur, level=1.0, seed=1):
    n = max(1, int(dur * SR))
    x = band(noise(n, seed), 2200, 6500)
    wob = band(noise(n, seed + 1), 0, 40)
    wob = 0.65 + 0.35 * wob / (np.abs(wob).max() + 1e-9)
    return x * wob * env(n, 0.03, 0.05) * 0.035 * level


def s_saw(dur, rate=2.3, seed=2):
    n = int(dur * SR)
    t = secs(n)
    stroke = np.sin(2 * np.pi * rate * t)
    speed = np.abs(np.cos(2 * np.pi * rate * t))
    teeth = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * np.cumsum(speed * 190) / SR))
    body = band(noise(n, seed), 500, 5200)
    push = np.where(np.cos(2 * np.pi * rate * t) > 0, 1.0, 0.62)
    x = body * teeth * speed ** 0.7 * push
    x += 0.35 * band(noise(n, seed + 3), 180, 600) * speed * (0.5 + 0.5 * stroke ** 2)
    return x * env(n, 0.08, 0.12) * 0.11


def s_whoosh(level=1.0, seed=3, dur=0.55):
    n = int(dur * SR)
    u = np.linspace(0, 1, n)
    x = noise(n, seed)
    lo = band(x, 150, 900)
    mid = band(x, 700, 3000)
    hi = band(x, 2400, 7000)
    w = lambda c: np.exp(-((u - c) / 0.2) ** 2)
    return (lo * w(0.3) + mid * w(0.52) * 0.8 + hi * w(0.7) * 0.45) * env(n, 0.05, 0.1) * 0.13 * level


def s_tap(level=1.0, seed=4):
    return knock(215, 0.05, 0.22, seed) * 0.17 * level


def s_crack(level=1.0, seed=5):
    n = int(0.16 * SR)
    x = band(noise(n, seed), 700, 8000) * np.exp(-secs(n) / 0.025)
    x[:n] += damped(130, 0.05, 0.16) * 0.8
    return x * 0.2 * level


def s_snap(level=1.0, seed=6):
    x = knock(640, 0.035, 0.2, seed, click=1.0)
    return x * 0.2 * level


def s_ding(level=1.0):
    d = 1.3
    x = (damped(1046.5, 0.42, d) + 0.55 * damped(1568, 0.3, d) + 0.3 * damped(2093, 0.22, d)
         + 0.12 * damped(3136, 0.12, d))
    return x * env(len(x), 0.004, 0.2) * 0.12 * level


def s_squeeze(dur, seed=7):
    n = int(dur * SR)
    t = secs(n)
    x = band(noise(n, seed), 250, 1500)
    wob = band(noise(n, seed + 1), 0, 14)
    wob = np.clip(wob / (np.abs(wob).max() + 1e-9) * 1.6 + 0.4, 0, 1)
    x = x * wob + 0.25 * np.sin(2 * np.pi * np.cumsum(170 + 90 * wob) / SR) * wob ** 3
    return x * env(n, 0.06, 0.15) * 0.09


def s_nail(level=1.0, seed=8):
    x = knock(330, 0.03, 0.2, seed, click=0.8)
    x += 0.55 * damped(2350, 0.035, 0.2) + 0.3 * damped(3700, 0.02, 0.2)
    return x * 0.13 * level


def s_slide(dur, seed=9):
    n = int(dur * SR)
    u = np.linspace(0, 1, n)
    x = band(noise(n, seed), 250, 1900)
    return x * np.sin(np.pi * u) ** 0.6 * (0.8 + 0.2 * np.sin(2 * np.pi * 17 * u * dur)) * 0.055


def s_jigsaw(dur, seed=10):
    n = int(dur * SR)
    t = secs(n)
    f = 92 * (1 - 0.25 * np.exp(-t / 0.18))
    ph = 2 * np.pi * np.cumsum(f) / SR
    motor = sum(np.sin(k * ph) / k ** 0.8 for k in range(1, 14))
    cut = band(noise(n, seed), 900, 4800) * (0.5 + 0.5 * np.abs(np.sin(ph / 2)))
    return (band(motor, 0, 2600) * 0.028 + cut * 0.055) * env(n, 0.15, 0.22)


def s_drill(dur, seed=11):
    n = int(dur * SR)
    t = secs(n)
    f = 310 * np.clip(t / 0.22, 0.15, 1) * (1 - 0.18 * np.clip((t - dur + 0.3) / 0.3, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph + k) / k for k in (1, 2, 3, 5, 7)) * 0.035
    x += band(noise(n, seed), 1200, 5000) * 0.018
    return x * env(n, 0.05, 0.12)


def s_sand(dur, seed=12, pace=1.0):
    n = int(dur * SR)
    t = secs(n)
    m = np.abs(np.sin(2 * np.pi * 2.07 * pace * t))
    x = band(noise(n, seed), 1300, 6800) * (0.18 + 0.82 * m ** 0.8)
    return x * env(n, 0.1, 0.2) * 0.055


def s_clamp(level=1.0, seed=13):
    out = np.zeros(int(0.6 * SR))
    for i in range(6):
        c = knock(900 + 60 * i, 0.012, 0.06, seed + i, click=1.0) * (0.6 + 0.08 * i)
        a = int((0.02 + 0.072 * i) * SR)
        out[a:a + len(c)] += c
    return out * 0.085 * level


def s_zip(dur, seed=14):
    n = int(dur * SR)
    u = np.linspace(0, 1, n)
    ticks = (np.sin(2 * np.pi * np.cumsum(55 + 90 * np.sin(np.pi * u)) / SR) > 0.86).astype(float)
    x = band(noise(n, seed), 2000, 7000) * (0.25 + ticks)
    return x * np.sin(np.pi * u) ** 0.5 * 0.055


def s_roll(dur, seed=15):
    n = int(dur * SR)
    t = secs(n)
    x = band(noise(n, seed), 120, 900) * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * t))
    ring = sum(np.sin(2 * np.pi * f * t) for f in (1900, 2870)) * np.clip(band(noise(n, seed + 1), 0, 20) * 9, 0, 1)
    return (x * 0.05 + ring * 0.003) * env(n, 0.1, 0.2)


def s_creak(dur, seed=16):
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    out = np.zeros(n)
    at = 0.05
    while at < dur - 0.1:
        k = knock(rng.uniform(380, 820), 0.008, 0.04, int(rng.integers(1 << 30)), click=0.4) * rng.uniform(0.4, 1.0)
        a = int(at * SR)
        out[a:a + len(k)] += k[:max(0, n - a)]
        at += rng.uniform(0.02, 0.11)
    return out * env(n, 0.05, 0.1) * 0.07


def s_chisel(level=1.0, seed=17):
    x = knock(290, 0.035, 0.34, seed, click=0.9) * 0.16
    n = int(0.22 * SR)
    scrape = band(noise(n, seed + 1), 1500, 5500) * np.sin(np.linspace(0, np.pi, n)) * 0.07
    x[int(0.07 * SR):int(0.07 * SR) + n] += scrape
    return x * level


def s_mallet(level=1.0, seed=18):
    return knock(148, 0.075, 0.35, seed, click=0.35) * 0.27 * level


_water = {}


def water_sample(name):
    """A real CC0 recording from assets/water, brought to the mix rate."""
    if name not in _water:
        x, sr = load_wav(os.path.join(os.path.dirname(HERE), "assets", "water", name + ".wav"))
        if sr != SR:
            x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x)
            x = band(x, 0, sr * 0.47)
        _water[name] = x
    return _water[name]


def s_water(dur, level=1.0, seed=1, leak=False):
    """Running water for `dur` seconds; a leak is the same stream, thinned to the hiss of a jet."""
    src = water_sample("stream")
    n = max(1, int(dur * SR))
    start = int(np.random.default_rng(seed).integers(0, len(src) - SR))
    x = np.tile(src, int(math.ceil((start + n) / len(src))) + 1)[start:start + n]
    x = band(x, 1400 if leak else 350, 11000)
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9)
    return x * env(n, 0.12, 0.3) * 0.022 * level


def s_drip(level=1.0, seed=1):
    src = water_sample("drip")
    k = 1.0 + 0.07 * (np.random.default_rng(seed).uniform() * 2 - 1)      # no two drops alike
    return np.interp(np.arange(int(len(src) / k)) * k, np.arange(len(src)), src) * 0.2 * level


def sound(kind, args, seed):
    a = args[0] if args else 1.0
    if kind == "scratch":
        return s_scratch(args[0], args[1] if len(args) > 1 else 1.0, seed)
    if kind == "saw":
        return s_saw(args[0], args[1] if len(args) > 1 else 2.3, seed)
    fn = {"whoosh": s_whoosh, "tap": s_tap, "crack": s_crack, "snap": s_snap, "nail": s_nail, "clamp": s_clamp,
          "chisel": s_chisel, "mallet": s_mallet}.get(kind)
    if fn:
        return fn(a, seed)
    if kind == "ding":
        return s_ding(a)
    if kind == "drip":
        return s_drip(a, seed)
    if kind in ("water", "leak"):
        return s_water(max(0.3, a), args[1] if len(args) > 1 else 1.0, seed, kind == "leak")
    timed = {"squeeze": s_squeeze, "slide": s_slide, "jigsaw": s_jigsaw, "drill": s_drill, "sand": s_sand,
             "zip": s_zip, "roll": s_roll, "creak": s_creak}
    if kind in timed:
        return timed[kind](max(0.2, a), seed)
    raise ValueError("no sound for " + kind)


# ------------------------------------------------------------------ voice
def load_wav(path):
    """Read a PCM or float RIFF wav as mono float."""
    with open(path, "rb") as f:
        b = f.read()
    i = 12
    fmt = sr = bits = ch = None
    while i + 8 <= len(b):
        tag, size = b[i:i + 4], int.from_bytes(b[i + 4:i + 8], "little")
        body = b[i + 8:i + 8 + size]
        if tag == b"fmt ":
            fmt = int.from_bytes(body[0:2], "little")
            ch = int.from_bytes(body[2:4], "little")
            sr = int.from_bytes(body[4:8], "little")
            bits = int.from_bytes(body[14:16], "little")
        elif tag == b"data":
            if fmt == 3:
                x = np.frombuffer(body, "<f4").astype(float)
            else:
                x = np.frombuffer(body, "<i%d" % (bits // 8)).astype(float) / (1 << (bits - 1))
            return x.reshape(-1, ch).mean(axis=1), sr
        i += 8 + size + (size & 1)
    raise ValueError("no data in " + path)


def voice_line(text):
    x, sr = load_wav(vo_path(text))
    if sr != SR:
        r = SR // sr
        assert r * sr == SR, sr
        up = np.zeros(len(x) * r)
        up[::r] = x * r
        x = fftconv(up, fir_lowpass(sr * 0.47, 191))
    x = band(x, 75, 14000)
    # level on the voiced parts only, then a gentle squeeze of the peaks
    w = int(0.03 * SR)
    frames = x[:len(x) // w * w].reshape(-1, w)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    loud = rms[rms > rms.max() * 0.12]
    x = x * (db(-19) / (np.sqrt((loud ** 2).mean()) + 1e-9))
    th = db(-9)
    over = np.abs(x) > th
    x[over] = np.sign(x[over]) * (th + (1 - th) * np.tanh((np.abs(x[over]) - th) / (1 - th)))
    # presence
    x = x + 0.18 * band(x, 2500, 7000)
    return x * env(len(x), 0.008, 0.03)


# ------------------------------------------------------------------ music
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def pluck(f, dur=0.9, bright=1.0):
    t = secs(int(dur * SR))
    x = np.zeros_like(t)
    for k, amp in ((1, 1.0), (2, 0.42 * bright), (3, 0.2 * bright), (4, 0.09 * bright), (6, 0.04 * bright)):
        x += amp * np.sin(2 * np.pi * f * k * t) * np.exp(-t * (3.2 + 2.2 * k))
    return x * env(len(x), 0.004, 0.08)


def pad(freqs, dur):
    t = secs(int(dur * SR))
    x = np.zeros_like(t)
    for f in freqs:
        for det, ph in ((-0.22, 0.0), (0.23, 1.7)):
            x += np.sin(2 * np.pi * (f + det) * t + ph) + 0.22 * np.sin(2 * np.pi * 2 * (f + det) * t + ph * 2)
    return x / len(freqs) * env(len(x), 0.7, 0.9)


def bass(f, dur):
    t = secs(int(dur * SR))
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t)
    return x * np.exp(-t / (dur * 0.8)) * env(len(x), 0.012, 0.08)


def kick():
    t = secs(int(0.22 * SR))
    f = 48 + 70 * np.exp(-t / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.07)


def shaker(seed, dur=0.09):
    n = int(dur * SR)
    return band(noise(n, seed), 5000, 12000) * np.exp(-secs(n) / 0.025)


PROGRESSIONS = [  # chords as (root midi, third, fifth, extra) intervals
    [(48, (0, 4, 7, 14)), (45, (0, 3, 7, 10)), (41, (0, 4, 7, 11)), (43, (0, 4, 7, 9))],     # C Am F G
    [(43, (0, 4, 7, 11)), (40, (0, 3, 7, 10)), (48, (0, 4, 7, 11)), (50, (0, 5, 7, 10))],    # G Em C D
    [(41, (0, 4, 7, 11)), (43, (0, 4, 7, 9)), (40, (0, 3, 7, 10)), (45, (0, 3, 7, 10))],     # F G Em Am
    [(50, (0, 3, 7, 10)), (43, (0, 4, 7, 10)), (48, (0, 4, 7, 11)), (45, (0, 3, 7, 10))],    # Dm G C Am
]
ARPS = [(0, 1, 2, 3, 2, 1, 2, 1), (0, 2, 1, 3, 0, 2, 3, 2), (3, 2, 0, 1, 2, 3, 1, 0), (0, 1, 3, 2, 1, 3, 2, 1)]


def music_section(buf, t0, t1, style, seed, energy=1.0):
    """Lay a soft bed from t0 to t1; `style` picks the chords and picking pattern."""
    prog = PROGRESSIONS[style % len(PROGRESSIONS)]
    arp = ARPS[(style // len(PROGRESSIONS) + style) % len(ARPS)]
    beat = 60.0 / (88 if energy < 1.2 else 104)
    bar = beat * 4
    cache = {}

    def note(midi, bright=1.0):
        if (midi, bright) not in cache:
            cache[(midi, bright)] = pluck(hz(midi), 1.0, bright)
        return cache[(midi, bright)]

    k = 0
    t = t0
    kk = kick()
    shk = [shaker(seed + i) for i in range(4)]
    while t < t1 - 0.3:
        root, iv = prog[k % len(prog)]
        length = min(bar, t1 - t)
        add(buf, t, pad([hz(root + 12 + i) for i in iv[:3]], length + 0.5), 0.030)
        add(buf, t, bass(hz(root - 12), beat * 1.8), 0.075)
        if length > beat * 2.5:
            add(buf, t + beat * 2.5, bass(hz(root - 12 + 7), beat * 1.2), 0.050)
        for j in range(8):
            at = t + j * beat / 2
            if at >= t1 - 0.2:
                break
            if k % 8 >= 4 and j % 2 == 1 and energy < 1.2:
                continue                                   # breathe: thinner second half
            midi = root + 24 + iv[arp[j] % len(iv)]
            add(buf, at, note(midi), 0.050 * (1.0 if j % 2 == 0 else 0.7), pan=0.35 * math.sin(j * 1.3))
        for j in range(8):
            at = t + j * beat / 2
            if at >= t1 - 0.2:
                break
            add(buf, at, shk[j % 4], 0.010 * (1.0 if j % 2 else 0.6) * energy, pan=0.4)
            if j in (0, 4) or (energy > 1.2 and j in (2, 6)):
                add(buf, at, kk, 0.075 * energy)
        t += bar
        k += 1


# ------------------------------------------------------------------ mix
def limit(x, ceiling, release=0.12):
    """Look-ahead peak limiter on 1 ms blocks."""
    w = SR // 1000
    n = len(x) // w + 1
    pad = np.zeros((n * w, x.shape[1]))
    pad[:len(x)] = x
    peak = np.abs(pad).reshape(n, w, -1).max(axis=(1, 2))
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    ahead = need.copy()
    for d in range(1, 6):
        ahead[:-d] = np.minimum(ahead[:-d], need[d:])
    g = np.empty(n)
    v, k = 1.0, 1 - math.exp(-0.001 / release)
    for i, a in enumerate(ahead):
        v = a if a < v else v + (a - v) * k
        g[i] = v
    gain = np.interp(np.arange(len(x)), np.arange(n) * w + w / 2, g)
    return np.clip(x * gain[:, None], -ceiling, ceiling)


def timeline():
    """Segment start times and, for each, its voice lines and sounds (in film time)."""
    t = 0.0
    out = []
    scenes = {}
    for name in farm.SEGS:
        sc = farm.scene(name)
        scenes[name] = sc
        n = farm.nframes(name)
        out.append((name, t, n / farm.FPS, sc))
        t += n / farm.FPS
    return out, t


def hook_sounds(hook):
    """The bench sounds that happen inside each clip of the cold open."""
    import hook as H
    out = []
    for key, clips in H.CLIPS.items():
        b = hook.S[key]
        t0 = 0.0 if key == "h1" else b.t0
        t1 = b.t1 if key != "h3" else hook.total
        step = (t1 - t0) / len(clips)
        for i, (n, beat, off) in enumerate(clips):
            sc = hook.scene(n)
            a = H.clip_start(sc, beat, off)
            for item in sc.sfx:
                at, kind = item[0], item[1]
                args = list(item[2:])
                if kind in ("ding", "whoosh"):
                    continue
                dur = args[0] if kind in ("scratch", "saw", "jigsaw", "drill", "sand", "creak", "squeeze", "slide", "water", "leak") else 0.3
                lo, hi = max(at, a), min(at + dur, a + step)
                if hi - lo < 0.08:
                    continue
                if kind in ("scratch", "saw", "jigsaw", "drill", "sand", "creak", "squeeze", "slide", "water", "leak"):
                    args[0] = hi - lo
                elif not (a <= at < a + step):
                    continue
                out.append((t0 + i * step + lo - a, kind, *args))
    return out


def extra_voice(name, sc, warp):
    """Advice lines that fill the longer actions, placed after the scripted narration of their beat."""
    out = []
    if not name.startswith("tip"):
        return out
    n = int(name[3:])
    for (tip, key), text in EXTRA.items():
        if tip != n:
            continue
        b = sc.S[key]
        spoken = max((warp.to_film(at) + d for at, d, _ in b.lines), default=warp.to_film(b.t0))
        x = voice_line(text)
        room = warp.to_film(b.t1) - spoken - len(x) / SR
        if room < 0.5:
            print("NO ROOM for extra line", name, key, "short by %.2f s" % (0.5 - room), flush=True)
            continue
        out.append((spoken + max(0.35, min(room / 2, 1.6)), x))
    return out


def main(out_path):
    segs, total = timeline()
    n = int((total + 0.05) * SR)
    voice = np.zeros((n, 2))
    fx = np.zeros((n, 2))
    music = np.zeros((n, 2))
    seed = 100
    lines = 0
    for idx, (name, start, dur, sc) in enumerate(segs):
        warp = farm.warp(name)
        for at, text in sc.S.voice():
            add(voice, start + warp.to_film(at), voice_line(text), 1.0)
            lines += 1
        for at, x in extra_voice(name, sc, warp):
            add(voice, start + at, x, 1.0)
            lines += 1
        items = list(sc.sfx)
        if name == "hook":
            items += hook_sounds(sc)
        for item in items:
            seed += 1
            at, kind, args = item[0], item[1], list(item[2:])
            film = warp.to_film(at)
            if film > dur:
                continue
            f = warp.factor(at)
            if kind in ("scratch", "saw", "jigsaw", "drill", "sand", "creak", "squeeze", "slide", "zip", "roll", "water", "leak"):
                args[0] = warp.to_film(at + args[0]) - film
            if kind == "saw" and len(args) > 1:
                args[1] /= f                      # strokes slow down with the picture
            x = s_sand(max(0.2, args[0]), seed, 1.0 / f) if kind == "sand" else sound(kind, args, seed)
            add(fx, start + film, x, 1.0, pan=float(np.random.default_rng(seed).uniform(-0.3, 0.3)))
        if idx:
            add(fx, start - 0.32, s_whoosh(1.25, seed + 7, 0.65), 1.0)
        energy = 1.35 if name in ("hook", "outro") else 1.0
        music_section(music, start, start + dur, idx, 500 + idx * 7, energy)
        print("sound", name, "at %.1f" % start, flush=True)

    # duck the music under the narration
    w = int(0.05 * SR)
    mono = np.abs(voice.mean(axis=1))
    frames = mono[:n // w * w].reshape(-1, w).max(axis=1)
    gate = (frames > 0.02).astype(float)
    g = np.empty_like(gate)
    v = 0.0
    for i, x in enumerate(gate):
        v += (x - v) * (0.6 if x > v else 0.09)        # fast down, slow back up
        g[i] = v
    duck = np.interp(np.arange(n), np.arange(len(g)) * w + w / 2, g)
    music *= (1.0 - 0.62 * duck)[:, None]
    fx *= (1.0 - 0.28 * duck)[:, None]
    mix = (voice + fx * 1.45 + music * 0.9) * db(4.5)
    fade = np.ones(n)
    k = int(1.2 * SR)
    fade[-k:] = np.linspace(1, 0, k)
    mix *= fade[:, None]
    peak = np.abs(mix).max()
    print("lines", lines, "seconds %.1f" % total, "peak %.2f" % peak)
    mix = limit(mix, db(-2.0))
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(out_path, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())
    # separate stems let the levels be checked
    np.savez_compressed(out_path + ".levels.npz",
                        voice=np.float32(np.sqrt((voice[:n // SR * SR, 0].reshape(-1, SR) ** 2).mean(axis=1))),
                        music=np.float32(np.sqrt((music[:n // SR * SR, 0].reshape(-1, SR) ** 2).mean(axis=1))),
                        fx=np.float32(np.sqrt((fx[:n // SR * SR, 0].reshape(-1, SR) ** 2).mean(axis=1))))
    print("done")


if __name__ == "__main__":
    main(sys.argv[1])
