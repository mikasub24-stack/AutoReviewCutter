"""Nhạc nền căng thẳng cho truyện chiến tranh của Muse: TỰ SOẠN VÀ TỔNG HỢP bằng mã (numpy/scipy), không dùng mẫu âm thanh hay bản nhạc của ai,
nên không dính bản quyền. Chạy: python3 make_war_music.py <thư mục ra>  → war_tension_1..3.wav (sau đó mã hóa mp3 bằng ffmpeg)."""
import sys, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
rng = np.random.default_rng(20261211)
TAU = 2 * np.pi

def n_of(sec): return int(sec * SR)
def tt(sec): return np.arange(n_of(sec)) / SR
def midi(m): return 440.0 * 2 ** ((m - 69) / 12)
def lp(x, fc, order=2): return sosfilt(butter(order, min(fc, SR * .45) / (SR / 2), 'low', output='sos'), x)
def hp(x, fc, order=2): return sosfilt(butter(order, fc / (SR / 2), 'high', output='sos'), x)
def bp(x, lo, hi): return sosfilt(butter(2, [lo / (SR / 2), min(hi, SR * .45) / (SR / 2)], 'band', output='sos'), x)
def adsr(n, a, d, s, r):
    e = np.ones(n); a, d, r = int(a * SR), int(d * SR), int(r * SR)
    a = min(a, n); e[:a] = np.linspace(0, 1, a) if a else 1
    d = min(d, n - a); e[a:a + d] = np.linspace(1, s, d) if d else 1
    e[a + d:] = s
    r = min(r, n); e[n - r:] *= np.linspace(1, 0, r) if r else 1
    return e

class Mix:
    def __init__(self, sec): self.L = np.zeros(n_of(sec)); self.R = np.zeros(n_of(sec))
    def add(self, start, x, gain=1., pan=0.):
        i = n_of(start)
        if i >= len(self.L): return
        x = x[:len(self.L) - i]
        a = (pan + 1) * np.pi / 4
        self.L[i:i + len(x)] += x * gain * np.cos(a) * 1.414; self.R[i:i + len(x)] += x * gain * np.sin(a) * 1.414

def saw(f, sec, detune=(0, 6, -6)):
    t = tt(sec); y = 0
    for c in detune:
        ff = f * 2 ** (c / 1200); y = y + (2 * ((t * ff) % 1) - 1)
    return y / len(detune)

def pad(f, sec, bright=4., a=3., r=4.):
    y = lp(saw(f, sec), f * bright, 2) * adsr(n_of(sec), a, .1, 1., r)
    return y + .25 * np.sin(TAU * f * tt(sec)) * adsr(n_of(sec), a, .1, 1., r)

def sub(f, sec, a=2., r=3.):
    t = tt(sec); return (np.sin(TAU * f * t) + .3 * np.sin(TAU * 2 * f * t)) * adsr(len(t), a, .1, 1., r)

def string(f, sec, vib=5.2, a=1.4, r=2.5):
    t = tt(sec); y = 0
    ph = TAU * f * t + .004 * f / vib * np.sin(TAU * vib * t) * 0 + 6 * .004 * np.sin(TAU * vib * t)
    for h in range(1, 9): y = y + np.sin(h * ph + h) / h
    return lp(y, 3500) * adsr(len(t), a, .2, .8, r)

def heart(vel=1.):
    t = tt(.8)
    def thump(t0, v):
        x = np.zeros_like(t); i = n_of(t0); tau = tt(.3)
        ph = 38 * tau + 45 * (1 - np.exp(-28 * tau)) / 28
        x[i:i + len(tau)] += np.sin(TAU * ph) * np.exp(-tau * 14) * v
        return x
    return thump(0, 1.0 * vel) + thump(.27, .6 * vel)

def taiko(vel=1.):
    t = tt(1.6); ph = 42 * t + 50 * (1 - np.exp(-20 * t)) / 20
    body = np.sin(TAU * ph) * np.exp(-t * 3.2)
    skin = lp(rng.standard_normal(len(t)), 700) * np.exp(-t * 18) * .5
    return (body + skin) * vel

def tick(freq=2300.):
    t = tt(.06); return np.sin(TAU * freq * t) * np.exp(-t * 90)

def roll(sec, peak=.5):
    t = tt(sec); n = hp(rng.standard_normal(len(t)), 1800)
    rate = 14.; gate = (np.sin(TAU * rate * t) > -.2).astype(float); gate = lp(gate, 90, 1)
    return n * gate * (t / sec) ** 1.6 * peak * adsr(len(t), .1, 0, 1., .25)

def riser(sec, lo=300, hi=5000):
    t = tt(sec); n = rng.standard_normal(len(t)); y = np.zeros(len(t)); seg = 12
    edges = np.linspace(0, len(t), seg + 1, dtype=int)
    for k in range(seg):
        f = lo * (hi / lo) ** (k / (seg - 1)); y[edges[k]:edges[k + 1]] = bp(n[edges[k]:edges[k + 1]], f * .7, f * 1.4)[:edges[k + 1] - edges[k]] if edges[k + 1] - edges[k] > 400 else 0
    return lp(y, hi) * (t / sec) ** 2.2

def boom(sec=3.):
    t = tt(sec); ph = 28 * t + 55 * (1 - np.exp(-6 * t)) / 6
    return (np.sin(TAU * ph) * np.exp(-t * 1.5) + lp(rng.standard_normal(len(t)), 260) * np.exp(-t * 4) * .6)

def piano(f, sec=9.):
    t = tt(sec); y = 0
    for h, a, d in ((1, 1., .55), (2, .5, .8), (3, .3, 1.1), (4, .15, 1.5), (5, .08, 2.)):
        y = y + a * np.sin(TAU * f * h * (1 + .0006 * h * h) * t) * np.exp(-t * d)
    hammer = lp(rng.standard_normal(len(t)), 2200) * np.exp(-t * 120) * .15
    return (y + hammer) * np.minimum(1, t / .004)

def reverb(L, R, rt=3.2, wet=.30):
    n = n_of(rt)
    t = np.arange(n) / SR
    outs = []
    for x in (L, R):
        ir = rng.standard_normal(n) * np.exp(-t * 6.9 / rt)
        ir = lp(ir, 4200)
        ir[:n_of(.012)] *= np.linspace(0, 1, n_of(.012))
        ir /= np.sqrt(np.sum(ir ** 2))
        outs.append(fftconvolve(x, ir)[:len(x)])
    return L * (1 - wet) + outs[0] * wet * 1.6, R * (1 - wet) + outs[1] * wet * 1.6

def finish(m, name, outdir, gain=.9):
    L, R = reverb(m.L, m.R)
    n = len(L); fade = n_of(3.0)
    env = np.ones(n); env[:n_of(1.5)] = np.linspace(0, 1, n_of(1.5)); env[-fade:] = np.linspace(1, 0, fade)
    L, R = hp(L * env, 28), hp(R * env, 28)
    peak = max(np.abs(L).max(), np.abs(R).max())
    L, R = L / peak * gain, R / peak * gain
    st = (np.stack([L, R], 1) * 32767).astype('<i2')
    import wave
    with wave.open(f'{outdir}/{name}.wav', 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())

# ---------------------------------------------------------------------------------------------------- bản 1: «Gác đêm» (Rê thứ, 60 nhịp/phút)
def track1(sec=150.):
    m = Mix(sec); D, A, E = 38, 45, 40   # D2, A2, E2 (midi)
    m.add(0, sub(midi(26), sec, 6, 8), .55); m.add(0, sub(midi(33), sec, 8, 8), .28, -.2)           # D1 + A1 kéo dài suốt bài
    chords = [(50, 53, 57, 63), (46, 50, 53, 57), (43, 46, 50), (45, 49, 52, 58)]                # Dm(b9), Bb, Gm, A7b9
    for k in range(9):
        for j, p in enumerate(chords[k % 4]): m.add(k * 16.5, pad(midi(p), 19, 3.5, 4, 5), .13, -.4 + .27 * j)
    for k, beat in enumerate(range(18, 140, 2)):                                                 # nhịp tim tăng dần rồi lùi
        v = .22 + .55 * min(1, k / 36) * (1 - max(0, (beat - 118) / 22))
        m.add(beat, heart(1.), v, 0)
    for st, p in ((14, 75), (30, 74), (45, 75), (61, 77), (78, 75), (92, 74), (108, 79), (122, 77)):   # dây cao lạc điệu: Mib5 → Rê5
        m.add(st, string(midi(p), 11), .10, rng.uniform(-.7, .7))
    for st in (60, 120):
        m.add(st - 14, riser(14), .22, 0); m.add(st, boom(), .65, 0)
    for s in np.arange(96, 126, 1.0): m.add(s, tick(), .16, .35)
    for st in (36, 84, 132): m.add(st, roll(5, .5), .14, .5)
    return m

# ---------------------------------------------------------------------------------------------------- bản 2: «Đồng tro» (La thứ, 84 nhịp/phút)
def track2(sec=150.):
    m = Mix(sec); beat = 60 / 84.
    bar = beat * 4
    pluck = lambda f: lp(saw(f, .5, (0, 8, -8)), 700) * np.exp(-tt(.5) * 7)
    for b in range(int(sec / bar)):
        t0 = b * bar
        amp = .10 + .20 * min(1, b / 20)
        for i in range(8):
            f = midi(33 if i % 4 != 3 else 40)
            m.add(t0 + i * beat / 2, pluck(f), amp * (1.0 if i % 2 == 0 else .6), -.1)
        if b % 2 == 0: m.add(t0, taiko(.8), .30, 0)
        if b % 4 == 2: m.add(t0 + 2 * beat, taiko(.6), .22, 0)
    prog = [(45, 48, 52), (41, 45, 48), (43, 47, 50), (40, 44, 47)]                              # Am, F, G, E
    for k in range(9): 
        for j, p in enumerate(prog[k % 4]): m.add(k * 16, pad(midi(p + 12 * (j > 0)), 20, 5, 4, 5), .14, -.5 + .5 * j)
    for st in (28, 60, 92, 124): m.add(st, roll(6, .6), .18, .4)
    for st in (30, 62, 94, 126): m.add(st, boom(), .5, 0)
    for st, p in ((8, 76), (40, 77), (72, 79), (104, 77)): m.add(st, string(midi(p), 12, 5.5, 2.5, 3), .09, rng.uniform(-.6, .6))
    m.add(0, sub(midi(21), sec, 4, 8), .45)
    return m

# ---------------------------------------------------------------------------------------------------- bản 3: «Tuần đêm» (Đô thăng thứ, 56 nhịp/phút), thưa và lạnh
def track3(sec=150.):
    m = Mix(sec)
    m.add(0, sub(midi(25), sec, 8, 8), .5); m.add(0, sub(midi(32), sec, 10, 8), .22, .2)
    wind = lp(rng.standard_normal(n_of(sec)), 380) * (.55 + .45 * np.sin(TAU * .045 * tt(sec) + 1))
    m.add(0, wind, .12, 0)
    for k, (st, p) in enumerate(((6, 49), (19, 56), (31, 52), (44, 49), (58, 57), (71, 56), (84, 52), (97, 49), (110, 59), (124, 56), (137, 52))):
        m.add(st, piano(midi(p), 11), .34 - .01 * (k % 3), rng.uniform(-.4, .4))
    for st in (22, 52, 82, 112):
        sw = riser(8, 200, 3200)[::-1] * 0 + riser(8, 200, 3200)
        m.add(st, sw, .20, rng.uniform(-.5, .5)); m.add(st + 8, boom(2.5), .25, 0)
    for st in np.arange(40, 140, 2.0): m.add(st + rng.uniform(-.02, .02), tick(1700), .10, -.4)
    for st in (10, 66, 118): m.add(st, string(midi(88), 16, 6, 4, 6), .045, .6)
    for k in range(10): m.add(k * 15, pad(midi(61 + (k % 3)), 22, 3, 8, 8), .09, -.3 + .1 * k % 1)
    m.add(100, roll(8, .6), .12, -.3)
    return m

if __name__ == '__main__':
    out = sys.argv[1]
    for name, f in (('war_tension_1', track1), ('war_tension_2', track2), ('war_tension_3', track3)):
        finish(f(), name, out); print(name, 'xong')
