# -*- coding: utf-8 -*-
"""Nhac nen MIEN BAN QUYEN, TU TONG HOP bang ma (khong dung bai hat hay file nhac nao) cho SmartCut 'theo loi review'.

Bon mau hop the loai tin tuc / review / ke chuyen. Moi mau dai 16 o nhip va LAP LIEN MACH (duoi am cuon ve dau ban) nen
ghep vao video dai bao nhieu cung khong giat. Am luong chuan hoa vua phai de khi dat 10-15 % trong CapCut thi nam duoi giong doc.
Chi can numpy (da co trong Auto Studio)."""
import os
import wave
import numpy as np

RATE = 44100
TAU = 2 * np.pi

# ten hien tren giao dien -> ma
KINDS = ("news", "invest", "brief", "warm")
LABELS = {
    "news": "Bản tin — nhịp đều, nghiêm túc",
    "invest": "Điều tra — trầm, hồi hộp nhẹ",
    "brief": "Thời sự nhẹ — sáng, nhanh",
    "warm": "Ấm áp — kể chuyện",
}
STYLES = {
    # bpm, 16 hop am (moi hop = 1 o nhip 4 phach), seed
    "news":   dict(bpm=100, bars="Am F C G Am F C G Am F G Em F G Am Am", seed=5),
    "invest": dict(bpm=70, bars="Dm Bb Gm A Dm Bb Gm A Dm Gm Bb A Dm Bb A Dm", seed=17),
    "brief":  dict(bpm=112, bars="C G Am F C G F G C Am F G C G F C", seed=29),
    "warm":   dict(bpm=78, bars="C Am F G C Am F G Am F C G Am F G C", seed=41),
}


def _hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


# hop am: bass (MIDI) + cac not giua (MIDI)
CH = {
    "C": (36, (60, 64, 67)), "Am": (33, (57, 60, 64)), "F": (41, (57, 60, 65)), "G": (43, (59, 62, 67)), "Em": (40, (59, 62, 64)),
    "Dm": (38, (57, 62, 65)), "Bb": (34, (58, 62, 65)), "Gm": (31, (55, 58, 62)), "A": (33, (57, 61, 64)),
}


def pick(seed):
    """Chon mau theo ma (ten project / ten audio) - cung ma luon ra cung mau, khac ma ra mau khac."""
    h = 2166136261
    for ch in str(seed or ""):
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return KINDS[h % len(KINDS)]


def loop_seconds(kind):
    st = STYLES[kind]
    return len(st["bars"].split()) * 4 * 60.0 / st["bpm"]


def render(kind, rate=RATE):
    """-> (L, R) float32 trong [-1, 1], dai dung 16 o nhip, lap lien mach."""
    st = STYLES.get(kind)
    if not st:
        raise ValueError("Mẫu nhạc nền không có: %s" % kind)
    beat = 60.0 / st["bpm"]
    bars = st["bars"].split()
    n = int(round(len(bars) * 4 * beat * rate))
    L, R = np.zeros(n, np.float32), np.zeros(n, np.float32)
    rng = np.random.RandomState(st["seed"])

    def put(t0, sig, gain=1.0, pan=0.0):
        a = (pan + 1.0) * np.pi / 4.0
        gl, gr = gain * np.cos(a) * 1.414, gain * np.sin(a) * 1.414
        i0 = int(round(t0 * rate)) % n
        sig = sig.astype(np.float32)
        k = min(len(sig), n - i0)
        L[i0:i0 + k] += sig[:k] * gl
        R[i0:i0 + k] += sig[:k] * gr
        pos, rest = k, len(sig) - k
        while rest > 0:                                  # duoi am cuon ve dau ban -> lap lien mach
            m = min(rest, n)
            L[:m] += sig[pos:pos + m] * gl
            R[:m] += sig[pos:pos + m] * gr
            pos += m
            rest -= m

    def tt(dur):
        return np.arange(int(dur * rate), dtype=np.float64) / rate

    def pad(t0, midi, dur, gain, pan, att=0.6, rel=0.8):
        t = tt(dur)
        f = _hz(midi)
        env = np.minimum(1.0, t / att) * np.minimum(1.0, np.maximum(0.0, (dur - t) / rel))
        s = (np.sin(TAU * f * 1.0013 * t) + np.sin(TAU * f * 0.9987 * t) + 0.28 * np.sin(TAU * 2 * f * t)) * 0.5
        put(t0, env * s, gain, pan)

    def pluck(t0, midi, gain, pan, decay=4.0):
        t = tt(min(2.0, 7.0 / decay))
        f = _hz(midi)
        env = np.minimum(1.0, t / 0.004) * np.exp(-t * decay)
        s = np.sin(TAU * f * t) + 0.35 * np.sin(TAU * 2 * f * t) * np.exp(-t * 3) + 0.12 * np.sin(TAU * 3 * f * t) * np.exp(-t * 5)
        put(t0, env * s, gain, pan)

    def bell(t0, midi, gain, pan, decay=1.5):
        t = tt(decay * 2.6)
        f = _hz(midi)
        env = np.minimum(1.0, t / 0.006) * np.exp(-t * decay)
        put(t0, env * np.sin(TAU * f * t + 1.3 * np.exp(-t * 5) * np.sin(TAU * f * 2 * t)), gain, pan)

    def bass(t0, midi, dur, gain):
        t = tt(dur)
        f = _hz(midi)
        env = np.minimum(1.0, t / 0.01) * np.exp(-t * 3.2) * np.minimum(1.0, np.maximum(0.0, (dur - t) / 0.05))
        put(t0, env * (np.sin(TAU * f * t) + 0.3 * np.sin(TAU * 2 * f * t)), gain, 0.0)

    def tick(t0, gain, pan, decay=70.0):
        t = tt(0.07)
        z = rng.uniform(-1, 1, len(t))
        z = np.diff(np.concatenate([[0.0], z]))               # loc cao: tieng 'ts' nhe
        put(t0, z * np.exp(-t * decay), gain, pan)

    def heart(t0, gain):
        t = tt(0.32)
        ph = TAU * (46.0 * t + (95.0 - 46.0) * (1 - np.exp(-t * 18.0)) / 18.0)
        put(t0, np.sin(ph) * np.exp(-t * 11.0) * np.minimum(1.0, t / 0.003), gain, 0.0)

    for bi, ch in enumerate(bars):
        b, tones = CH[ch]
        t0 = bi * 4 * beat
        for k, m in enumerate(tones):                              # nen hop am keo dai ca o nhip
            pad(t0, m, 4 * beat + 0.5, 0.20, (-0.35, 0.0, 0.35)[k], att=0.5 if kind != "invest" else 1.2)
        if kind == "news":
            for q in (0, 2):
                bass(t0 + q * beat, b, 1.7 * beat, 0.55)
            arp = [tones[0], tones[1], tones[2], tones[1]] * 2
            for j in range(8):                                     # not chay deu 8 nua phach, rat nho: tao 'nhip' cho ban tin
                pluck(t0 + j * beat / 2, arp[j] + (12 if j % 4 == 2 else 0), 0.16, (-0.3, 0.3)[j % 2], 5.0)
            for j in range(1, 8, 2):
                tick(t0 + j * beat / 2, 0.10, 0.35)
        elif kind == "invest":
            bass(t0, b, 3.8 * beat, 0.6)
            heart(t0, 0.50)
            heart(t0 + 0.55 * beat, 0.30)
            heart(t0 + 2 * beat, 0.50)
            heart(t0 + 2.55 * beat, 0.30)
            if bi % 2 == 0:
                bell(t0 + (1.5 if bi % 4 == 0 else 2.5) * beat, tones[2] + 12, 0.16, -0.4 if bi % 4 == 0 else 0.4, 1.1)
        elif kind == "brief":
            for q in range(4):
                bass(t0 + q * beat, b, 0.9 * beat, 0.45)
            pat = (0, 1, 2, 1, 2, 1, 2, 1, 0, 2, 1, 2, 1, 2, 1, 2)
            for j in range(16):                                    # 16 not nho nhanh, sang
                pluck(t0 + j * beat / 4, tones[pat[j]] + 12, 0.11, (-0.4, 0.4)[j % 2], 7.0)
            for j in range(2, 16, 4):
                tick(t0 + j * beat / 4, 0.09, 0.3)
        else:                                                       # warm
            bass(t0, b, 2.0 * beat, 0.5)
            bass(t0 + 2 * beat, b + 7, 1.8 * beat, 0.35)
            for j, q in enumerate((0, 1, 2, 3)):
                pluck(t0 + q * beat, tones[(0, 2, 1, 2)[j]] + 12, 0.17, (-0.3, 0.3)[j % 2], 3.2)
            if bi % 2 == 1:
                bell(t0 + 3 * beat, tones[2] + 24, 0.10, 0.2, 1.8)

    # chuan hoa: RMS ~ -15 dBFS, dinh khong qua 0.9 (giu du khoang thoai mai de dat 10-15 % duoi giong doc)
    X = np.stack([L, R]).astype(np.float64)
    X -= X.mean(axis=1, keepdims=True)
    rms = float(np.sqrt((X ** 2).mean()) + 1e-12)
    X *= (10 ** (-15 / 20.0)) / rms
    pk = float(np.abs(X).max())
    if pk > 0.9:
        X *= 0.9 / pk
    return X[0].astype(np.float32), X[1].astype(np.float32)


def make_file(kind, out_dir, rate=RATE):
    """Ghi WAV 16-bit stereo vao out_dir (da co thi dung lai) -> duong dan."""
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, "AS_nhacnen_%s_v1.wav" % kind)
    if os.path.isfile(p) and os.path.getsize(p) > 100000:
        return p
    L, R = render(kind, rate)
    pcm = (np.clip(np.stack([L, R], axis=1), -1, 1) * 32767.0).astype("<i2")
    tmp = p + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    os.replace(tmp, p)
    return p


def tiles(total, loop_len, min_tail=0.25):
    """Cac doan lap lien nhau phu [0, total]: [(t_bat_dau, do_dai)], doan cuoi cat ngan cho vua het."""
    out, t = [], 0.0
    while t < total - 1e-6:
        L = min(loop_len, total - t)
        if L < min_tail and out:
            break
        out.append((t, L))
        t += L
    return out
