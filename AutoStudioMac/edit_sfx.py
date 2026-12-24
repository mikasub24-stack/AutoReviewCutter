# -*- coding: utf-8 -*-
"""Kho tieng dong cho tab Edit (kieu CapCut «Hiệu ứng âm thanh»): moi tieng do code nay tong hop (numpy), khong lay file cua ai.
Ghi WAV 48 kHz stereo vao ~/AutoStudioData/edit_sfx lan dau dung; ten hien tieng Viet."""
import math, os, wave

SR = 48000


def _np():
    import numpy as np
    return np


def _t(sec):
    np = _np()
    return np.arange(int(SR * sec)) / SR


def _env(n, a=.005, r=.2, total=None):
    np = _np()
    total = total or n / SR
    t = np.arange(n) / SR
    up = np.clip(t / max(1e-4, a), 0, 1)
    down = np.clip((total - t) / max(1e-4, r), 0, 1)
    return up * down


def _noise(sec, seed=1):
    np = _np()
    return np.random.default_rng(seed).uniform(-1, 1, int(SR * sec))


def _lowpass(x, k):
    """Loc thong thap mot cuc (k 0..1: nho = toi)."""
    np = _np()
    y = np.empty_like(x)
    acc = 0.
    for i, v in enumerate(x):
        acc += k * (v - acc)
        y[i] = acc
    return y


def _sweep(f0, f1, sec, shape="sin"):
    np = _np()
    t = _t(sec)
    f = f0 * (f1 / f0) ** (t / sec) if f0 > 0 and f1 > 0 else f0 + (f1 - f0) * t / sec
    ph = 2 * math.pi * np.cumsum(f) / SR
    return np.sin(ph) if shape == "sin" else np.sign(np.sin(ph)) * .6


def _tone(f, sec, harm=(1.,), decay=4.):
    np = _np()
    t = _t(sec)
    y = sum(a * np.sin(2 * math.pi * f * (k + 1) * t) for k, a in enumerate(harm))
    return y * np.exp(-decay * t)


def _whoosh():
    np = _np()
    n = _noise(.7, 3)
    t = _t(.7)
    k = .02 + .25 * np.sin(np.pi * t / .7) ** 2
    y = np.empty_like(n); acc = 0.
    for i, v in enumerate(n):
        acc += k[i] * (v - acc); y[i] = acc
    return y * np.sin(np.pi * t / .7) ** 1.5 * 2.2


def _pop():
    return _sweep(900, 180, .09) * _env(int(SR * .09), .001, .06)


def _ding():
    return _tone(1318.5, 1.6, (1., .35, .12), 3.)


def _click():
    np = _np()
    return _noise(.03, 5) * np.exp(-_t(.03) * 260)


def _boom():
    np = _np()
    t = _t(1.4)
    return (np.sin(2 * math.pi * np.cumsum(60 * np.exp(-t * 2.5) + 30) / SR) * np.exp(-t * 2.8) * 1.2
            + _lowpass(_noise(1.4, 7), .05) * np.exp(-t * 4) * 1.5)


def _riser():
    np = _np()
    t = _t(2.)
    return (_sweep(200, 1600, 2.) * .5 + _lowpass(_noise(2., 9), .15) * .6) * (t / 2.) ** 2


def _drop():
    np = _np()
    return _sweep(1200, 60, .9) * np.exp(-_t(.9) * 1.5)


def _shutter():
    np = _np()
    a = _noise(.05, 11) * np.exp(-_t(.05) * 120)
    b = _noise(.06, 12) * np.exp(-_t(.06) * 90)
    return np.concatenate([a, np.zeros(int(SR * .07)), b])


def _typing():
    np = _np()
    out = np.zeros(int(SR * 1.6))
    rng = np.random.default_rng(13)
    pos = 0.
    while pos < 1.5:
        k = _noise(.025, int(pos * 1000) + 1) * np.exp(-_t(.025) * 300) * rng.uniform(.5, 1)
        i = int(pos * SR); out[i:i + len(k)] += k[:len(out) - i]
        pos += rng.uniform(.07, .16)
    return out


def _applause():
    np = _np()
    out = np.zeros(int(SR * 2.5))
    rng = np.random.default_rng(17)
    for _ in range(260):
        p = rng.uniform(0, 2.4)
        k = _noise(.02, int(p * 9973)) * np.exp(-_t(.02) * 200) * rng.uniform(.2, .6)
        i = int(p * SR); out[i:i + len(k)] += k[:len(out) - i]
    return out * _env(len(out), .3, .8)


def _heartbeat():
    np = _np()
    out = np.zeros(int(SR * 1.8))
    for st in (.0, .22, .9, 1.12):
        b = _tone(55, .25, (1., .4), 14.)
        i = int(st * SR); out[i:i + len(b)] += b[:len(out) - i]
    return out * 1.6


def _laser():
    return _sweep(2400, 300, .35, "sq") * _env(int(SR * .35), .001, .2)


def _coin():
    np = _np()
    a = _tone(988, .08, (1., .3), 2.)
    b = _tone(1319, .5, (1., .3), 6.)
    return np.concatenate([a, b])


def _notify():
    np = _np()
    return np.concatenate([_tone(880, .18, (1., .2), 8.), _tone(1175, .45, (1., .2), 6.)])


def _swipe():
    np = _np()
    return _lowpass(_noise(.3, 19), .35) * np.sin(np.pi * _t(.3) / .3) ** 2 * 1.6


def _bell():
    return _tone(523.25, 2.4, (1., .6, .3, .15), 1.6)


def _glitch():
    np = _np()
    rng = np.random.default_rng(23)
    parts = []
    for _ in range(14):
        d = rng.uniform(.015, .05)
        parts.append(_sweep(rng.uniform(200, 3000), rng.uniform(200, 3000), d, "sq") * .5 if rng.random() < .5 else _noise(d, int(d * 1e6)) * .5)
        parts.append(np.zeros(int(SR * rng.uniform(0, .02))))
    return np.concatenate(parts)


def _buzzer():
    return _sweep(150, 140, .7, "sq") * _env(int(SR * .7), .01, .1)


def _magic():
    np = _np()
    out = np.zeros(int(SR * 1.5))
    rng = np.random.default_rng(29)
    for k in range(18):
        f = rng.uniform(1500, 4200)
        b = _tone(f, .4, (1.,), 9.) * .4
        i = int(k * .06 * SR); out[i:i + len(b)] += b[:len(out) - i]
    return out


def _drum():
    np = _np()
    t = _t(.5)
    return np.sin(2 * math.pi * np.cumsum(120 * np.exp(-t * 20) + 50) / SR) * np.exp(-t * 9) * 1.4


def _wrong():
    np = _np()
    return np.concatenate([_tone(311, .25, (1., .5), 3.), _tone(233, .6, (1., .5), 3.)])


def _correct():
    np = _np()
    return np.concatenate([_tone(784, .14, (1., .2), 5.), _tone(1047, .5, (1., .2), 4.)])


SOUNDS = (("whoosh", "Vút qua", _whoosh), ("swipe", "Quẹt", _swipe), ("pop", "Bụp", _pop), ("click", "Tách", _click),
          ("ding", "Ding", _ding), ("bell", "Chuông", _bell), ("notify", "Thông báo", _notify), ("coin", "Đồng xu", _coin),
          ("correct", "Đúng rồi", _correct), ("wrong", "Sai rồi", _wrong), ("buzzer", "Còi sai", _buzzer),
          ("boom", "Bùm", _boom), ("drum", "Trống", _drum), ("drop", "Rơi xuống", _drop), ("riser", "Dồn dập lên", _riser),
          ("laser", "Tia laser", _laser), ("glitch", "Nhiễu", _glitch), ("magic", "Phép thuật", _magic),
          ("shutter", "Chụp ảnh", _shutter), ("typing", "Gõ phím", _typing), ("applause", "Vỗ tay", _applause),
          ("heartbeat", "Nhịp tim", _heartbeat))
NAMES = tuple(n for _, n, _ in SOUNDS)
ID_OF = {n: k for k, n, _ in SOUNDS}


def folder():
    d = os.path.join(os.path.expanduser("~"), "AutoStudioData", "edit_sfx")
    os.makedirs(d, exist_ok=True)
    return d


def render(key):
    np = _np()
    fn = dict((k, f) for k, _, f in SOUNDS)[key]
    y = np.asarray(fn(), dtype=np.float64)
    peak = float(np.max(np.abs(y))) or 1.
    y = y / peak * .89
    fade = min(len(y), int(SR * .004))
    if fade:
        y[-fade:] *= np.linspace(1, 0, fade)
    return y


def path(key_or_name):
    """Duong dan WAV cua tieng dong (tao lan dau)."""
    key = ID_OF.get(key_or_name, key_or_name)
    p = os.path.join(folder(), "sfx_%s_v1.wav" % key)
    if not os.path.isfile(p) or os.path.getsize(p) < 200:
        np = _np()
        y = render(key)
        pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
        st = np.repeat(pcm[:, None], 2, axis=1).tobytes()
        tmp = p + ".tmp"
        with wave.open(tmp, "wb") as w:
            w.setparams((2, 2, SR, 0, "NONE", "not compressed"))
            w.writeframes(st)
        os.replace(tmp, p)
    return p


def seconds(key_or_name):
    with wave.open(path(key_or_name)) as w:
        return w.getnframes() / float(w.getframerate())
