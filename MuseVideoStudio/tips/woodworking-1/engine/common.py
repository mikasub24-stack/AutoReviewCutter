"""Timeline, motion helpers and the actors (pen hand, saw, carrying hand)."""
import hashlib
import math
import os
import wave

import numpy as np

from scene import Camera, ribbon, mat, merge, W, H
import props

VO_DIR = os.environ.get("VO_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vo"))
FPS = 30


def tip_scene(name):
    """The scene of a segment: a hand-built trick module, or a trick Muse wrote (tipgen)."""
    import importlib
    import script
    if script.GEN is not None and name.startswith("tip"):
        import tipgen
        return tipgen.build_n(int(name[3:]))
    return importlib.import_module(name).build()


def vo_path(text):
    return os.path.join(VO_DIR, hashlib.sha1(text.encode()).hexdigest()[:12] + ".wav")


def _wav_seconds(path):
    """Length of a RIFF wav (PCM or float) without extra libraries."""
    with open(path, "rb") as fh:
        head = fh.read(12)
        assert head[:4] == b"RIFF"
        rate, block = 24000, 4
        while True:
            h = fh.read(8)
            if len(h) < 8:
                return 0.0
            tag, size = h[:4], int.from_bytes(h[4:], "little")
            if tag == b"fmt ":
                f = fh.read(size)
                rate = int.from_bytes(f[4:8], "little")
                block = int.from_bytes(f[12:14], "little")
            elif tag == b"data":
                return size / block / rate
            else:
                fh.seek(size + (size & 1), 1)


def vo_duration(text):
    p = vo_path(text)
    if os.path.exists(p):
        return _wav_seconds(p)
    return len(text.split()) / 2.7  # estimate until recorded


# ------------------------------------------------------------------ easing
def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


def ease(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ease5(x):
    x = clamp01(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def back_out(x, k=1.6):
    x = clamp01(x) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def seg(t, a, b, fn=ease):
    return fn((t - a) / max(b - a, 1e-6))


def lerp(a, b, u):
    return np.asarray(a, float) * (1 - u) + np.asarray(b, float) * u


def pulse(t, a, b, fade=0.25):
    """1 inside [a, b] with soft edges."""
    return min(seg(t, a, a + fade), 1 - seg(t, b - fade, b))


# ------------------------------------------------------------------ schedule
STEP_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


class Beat:
    def __init__(self, key, label, t0, lines, t1, step):
        self.key, self.label, self.t0, self.t1, self.lines, self.step = key, label, t0, t1, lines, step

    def at(self, i, frac=0.0):
        """Time of line i (optionally a fraction of the way through it)."""
        start, dur, _ = self.lines[min(i, len(self.lines) - 1)]
        return start + dur * frac

    def end(self, i=-1):
        start, dur, _ = self.lines[i]
        return start + dur

    @property
    def dur(self):
        return self.t1 - self.t0


class Schedule:
    """Lay the narration of one tip on a clock; `minimum` stretches beats for slow actions."""

    def __init__(self, data, minimum=None, lead=0.9):
        minimum = minimum or {}
        self.data = data
        self.beats = {}
        t = lead
        for key, label, texts in data["beats"]:
            lines = []
            cur = t + 0.15
            step = None
            for text in texts:
                words = text.split()
                if words[0] == "Step" and step is None:
                    step = STEP_WORDS.get(words[1].strip(",.").lower())
                d = vo_duration(text)
                lines.append((cur, d, text))
                cur += d + 0.28
            t1 = max(cur + 0.15, t + minimum.get(key, 0.0))
            self.beats[key] = Beat(key, label, t, lines, t1, step)
            t = t1
        self.total = t + 0.7

    def __getitem__(self, k):
        return self.beats[k]

    def voice(self):
        return [(s, text) for b in self.beats.values() for s, _, text in b.lines]


# ------------------------------------------------------------------ camera
class CamTrack:
    def __init__(self, first):
        self.keys = [(0.0, first)]

    def to(self, t_start, t_end, cam):
        """Hold the previous framing until t_start, then glide to `cam`."""
        self.keys.append((t_start, self.keys[-1][1]))
        self.keys.append((max(t_end, t_start + 0.01), cam))
        return self

    def cut(self, t, cam):
        self.keys.append((t, self.keys[-1][1]))
        self.keys.append((t + 1e-4, cam))
        return self

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            c = ks[0][1]
        elif t >= ks[-1][0]:
            c = ks[-1][1]
        else:
            for (t0, a), (t1, b) in zip(ks, ks[1:]):
                if t0 <= t <= t1:
                    c = a.lerp(b, ease5((t - t0) / max(t1 - t0, 1e-6)))
                    break
        # a slow breathing move keeps every shot alive
        out = Camera(c.target, c.dist * (1 + 0.012 * math.sin(t * 0.37)), c.tilt + 0.35 * math.sin(t * 0.29),
                     c.azim + 0.8 * math.sin(t * 0.21), c.fov, c.shift, c.roll)
        return out


# ------------------------------------------------------------------ actors
class Path:
    """Where a hand-held thing is over time, with natural entries, hops and exits."""

    def __init__(self, away=(20.0, -22.0, 9.0), hop=2.6, enter=0.55):
        self.segs = []
        self.away = np.array(away, float)
        self.hop = hop
        self.enter = enter

    def add(self, t0, t1, fn):
        self.segs.append((t0, max(t1, t0 + 1e-3), fn))
        self.segs.sort(key=lambda s: s[0])

    def state(self, t):
        """(position, segment index or None) or (None, None) when out of shot."""
        s = self.segs
        if not s:
            return None, None
        e = self.enter
        for i, (t0, t1, fn) in enumerate(s):
            if t0 <= t <= t1:
                return np.array(fn((t - t0) / (t1 - t0)), float), i
        if t < s[0][0]:
            if t < s[0][0] - e:
                return None, None
            u = ease_out((t - (s[0][0] - e)) / e)
            return lerp(np.array(s[0][2](0.0)) + self.away, s[0][2](0.0), u), None
        if t > s[-1][1]:
            if t > s[-1][1] + e:
                return None, None
            u = ease((t - s[-1][1]) / e)
            return lerp(s[-1][2](1.0), np.array(s[-1][2](1.0)) + self.away, u), None
        for i in range(len(s) - 1):
            a, b = s[i][1], s[i + 1][0]
            if a < t < b:
                p, q = np.array(s[i][2](1.0), float), np.array(s[i + 1][2](0.0), float)
                if b - a > 2.6 * e:
                    if t < a + e:
                        return lerp(p, p + self.away, ease((t - a) / e)), None
                    if t > b - e:
                        return lerp(q + self.away, q, ease_out((t - (b - e)) / e)), None
                    return None, None
                u = ease((t - a) / (b - a))
                pos = lerp(p, q, u)
                dist = np.linalg.norm(q[:2] - p[:2])
                pos[2] += math.sin(math.pi * u) * min(self.hop, 0.6 + dist * 0.25)
                return pos, None
        return None, None


def polyline_at(pts, u):
    pts = np.asarray(pts, float)
    d = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    total = d.sum()
    if total <= 0:
        return pts[0]
    s = clamp01(u) * total
    acc = 0.0
    for i, l in enumerate(d):
        if acc + l >= s or i == len(d) - 1:
            return lerp(pts[i], pts[i + 1], clamp01((s - acc) / max(l, 1e-9)))
        acc += l
    return pts[-1]


def polyline_part(pts, u):
    """The first fraction u of a polyline."""
    pts = np.asarray(pts, float)
    if u >= 1:
        return pts
    d = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = u * d.sum()
    acc = 0.0
    out = [pts[0]]
    for i, l in enumerate(d):
        if acc + l >= s:
            out.append(lerp(pts[i], pts[i + 1], (s - acc) / max(l, 1e-9)))
            break
        out.append(pts[i + 1])
        acc += l
    return np.array(out)


class Pen:
    """The writing hand. Strokes leave ink; points and taps leave nothing."""

    def __init__(self, sfx, yaw=2.35, away=(22.0, -20.0, 10.0)):
        self.path = Path(away=away)
        self.ink = []  # (t0, t1, pts, width, material, visible_until, attach)
        self.dots = []  # (t_press, point, radius, material, visible_until, attach)
        self.sfx = sfx
        self.yaw = yaw

    def draw(self, t0, t1, pts, z, width=0.14, ink="graphite", until=1e9, attach=None, surface=None):
        if surface is not None:          # nét vẽ ôm theo mặt cong (ống tròn): chia nhỏ, mỗi điểm một độ cao
            dense = []
            for a, b in zip(pts[:-1], pts[1:]):
                for k in range(16):
                    u = k / 16.0
                    dense.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
            dense.append(tuple(pts[-1][:2]))
            p3 = [(x, y, surface(x, y)) for x, y in dense]
        else:
            p3 = [(p[0], p[1], z) for p in pts]
        self.path.add(t0, t1, lambda u, p3=p3: polyline_at(p3, ease(u) * 0.3 + u * 0.7))
        self.ink.append((t0, t1, p3, width, ink, until, attach))
        length = float(np.sum(np.linalg.norm(np.diff(np.array(p3), axis=0), axis=1)))
        self.sfx.append((t0, "scratch", t1 - t0, min(1.0, 0.5 + length / 30)))

    def dot(self, t0, t1, center, z, r=0.34, ink="red_ink", until=1e9, attach=None):
        """A marked point: the pen comes straight down, presses once and lifts. No stroke."""
        x, y = float(center[0]), float(center[1])
        t_press = t0 + (t1 - t0) * 0.42

        def fn(u):
            down = min(1.0, max(0.0, (u - 0.05) / 0.33))
            up = min(1.0, max(0.0, (u - 0.72) / 0.28))
            h = 1.7 * (1 - ease(down)) + 2.2 * ease(up)
            return (x, y, z + h)

        self.path.add(t0, t1, fn)
        self.dots.append((t_press, (x, y, z), r, ink, until, attach))
        self.sfx.append((t_press, "tap", 0.55))

    def cross(self, t0, t1, center, z, r=1.3, width=0.2, ink="red_ink", **kw):
        """The X that marks a piece to throw away."""
        x, y = center
        mid = (t0 + t1) / 2
        self.draw(t0, mid - 0.05, [(x - r, y + r), (x + r, y - r)], z, width=width, ink=ink, **kw)
        self.draw(mid + 0.05, t1, [(x + r, y + r), (x - r, y - r)], z, width=width, ink=ink, **kw)

    def point(self, t0, t1, pts, z, hover=0.0):
        p3 = [(p[0], p[1], z + hover) for p in pts]
        if len(p3) == 1:
            self.path.add(t0, t1, lambda u, p=p3[0]: (p[0], p[1], p[2] + 0.35 * abs(math.sin(u * math.pi * 3))))
        else:
            self.path.add(t0, t1, lambda u, p3=p3: polyline_at(p3, ease(u)))

    def marks(self, t, xform=None):
        """Ink drawn so far; `xform(attach, mesh)` moves marks with their piece."""
        out = []
        for t0, t1, p3, width, ink, until, attach in self.ink:
            if t < t0 or t >= until:
                continue
            u = clamp01((t - t0) / (t1 - t0))
            u = ease(u) * 0.3 + u * 0.7
            part = polyline_part(p3, u)
            m = ribbon(part, width, mat(ink), z=None, obj=950)
            if m is None:
                continue
            if attach is not None and xform is not None:
                m = xform(attach, m)
            if m is not None:
                out.append(m)
        for t_press, (x, y, z), r, ink, until, attach in self.dots:
            if t < t_press or t >= until:
                continue
            grow = 0.6 + 0.4 * clamp01((t - t_press) / 0.18)          # the ink spreads under the nib
            m = props.disc((x, y, z + 0.012), r * grow, mat(ink), obj=950)
            if attach is not None and xform is not None:
                m = xform(attach, m)
            if m is not None:
                out.append(m)
        return out

    def hand(self, t):
        pos, _ = self.path.state(t)
        if pos is None:
            return None
        return props.pen_hand(tuple(pos), yaw=self.yaw)


class Saw:
    """Hand saw making a series of cuts; the kerfs stay behind."""

    def __init__(self, sfx, away=(18.0, -20.0, 12.0)):
        self.path = Path(away=away, hop=5.0, enter=0.6)
        self.cuts = []
        self.sfx = sfx
        self.stop = None                # height of a depth stop above the teeth
        self.style = "wood"             # "hack": cưa sắt cho ống nhựa

    def cut(self, t0, t1, p0, p1, z_top, z_bottom, until=1e9, width=0.25, teeth_room=0.0):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        if d @ np.array([0.55, -0.83]) < 0:
            d = -d
        mid = (p0 + p1) / 2
        rate = 2.3

        def fn(u, mid=mid, d=d):
            dur = t1 - t0
            fade = min(1.0, u * 5) * min(1.0, (1 - u) * 6)
            s = math.sin(u * dur * rate * 2 * math.pi) * 3.6 * fade
            z = z_top + 0.25 + (z_bottom - z_top - 0.25) * ease(u * 1.08)
            return (mid[0] + d[0] * s, mid[1] + d[1] * s, z)

        self.path.add(t0, t1, fn)
        self.cuts.append((t0, t1, p0, p1, d, z_top, until, width))
        self.sfx.append((t0, "saw", t1 - t0, rate))

    def kerfs(self, t):
        out = []
        for t0, t1, p0, p1, d, z, until, width in self.cuts:
            if t < t0 + 0.1 or t >= until:
                continue
            u = clamp01((t - t0 - 0.1) / ((t1 - t0) * 0.55))
            a, b = p0, p1
            if (b - a) @ d < 0:
                a, b = b, a
            q = lerp(b, a, u)
            m = ribbon([(q[0], q[1], z + 0.012), (b[0], b[1], z + 0.012)], width, mat("hole"), obj=951)
            if m is not None:
                out.append(m)
            dst = props.dust(int(t0 * 97) % 1000, lerp(a, b, 0.5), 1.3, z, n=50, age=(t - t0) / (t1 - t0),
                             material="glue_white" if self.style == "hack" else "dust")
            if dst is not None:
                out.append(dst)
        return out

    def mesh(self, t):
        pos, _ = self.path.state(t)
        if pos is None:
            return None
        # keep the blade aligned with the nearest cut
        best = min(self.cuts, key=lambda c: max(c[0] - t, t - c[1], 0))
        d = best[4]
        if self.style == "hack":
            return props.hacksaw((pos[0], pos[1]), d, pos[2])
        return props.saw((pos[0], pos[1]), d, pos[2], stop=self.stop)


class Carry:
    """The hand that picks pieces up and puts them where they belong."""

    def __init__(self, yaw=2.35, away=(24.0, -20.0, 14.0)):
        self.path = Path(away=away, hop=4.0, enter=0.5)
        self.yaws = []
        self.yaw = yaw

    def hold(self, t0, t1, track, dz=0.6, offset=(0.0, 0.0), pose="grab", yaw=None):
        """Follow a piece Track between t0 and t1."""

        def fn(u):
            st = track.at(t0 + u * (t1 - t0))
            return (st[0] + offset[0], st[1] + offset[1], st[2] + dz)

        self.path.add(t0, t1, fn)
        self.yaws.append((t0, t1, pose, self.yaw if yaw is None else yaw))

    def press(self, t0, t1, pts, pose="flat", yaw=None):
        """Touch or push along points (x, y, z)."""
        self.path.add(t0, t1, lambda u, p=pts: polyline_at(p, ease(u)) if len(p) > 1 else p[0])
        self.yaws.append((t0, t1, pose, self.yaw if yaw is None else yaw))

    def mesh(self, t):
        pos, _ = self.path.state(t)
        if pos is None:
            return None
        best = min(self.yaws, key=lambda c: max(c[0] - t, t - c[1], 0))
        _, _, pose, yaw = best
        return props.placed_hand(pose, tuple(pos), yaw=yaw)


class Track:
    """Keyframed pose of a piece: x, y, z, rz, rx."""

    def __init__(self, x=0.0, y=0.0, z=0.0, rz=0.0, rx=0.0):
        self.keys = [(0.0, np.array([x, y, z, rz, rx], float), "ease")]

    def to(self, t0, t1, x=None, y=None, z=None, rz=None, rx=None, lift=0.0, how="ease"):
        prev = self.keys[-1][1]
        new = prev.copy()
        for i, v in enumerate((x, y, z, rz, rx)):
            if v is not None:
                new[i] = v
        self.keys.append((max(t0, self.keys[-1][0]), prev, "hold"))
        self.keys.append((t1, new, how if lift == 0 else ("lift", lift)))
        return self

    def at(self, t):
        ks = self.keys
        if t >= ks[-1][0]:
            return ks[-1][1]
        for (t0, a, _), (t1, b, how) in zip(ks, ks[1:]):
            if t0 <= t <= t1:
                u = (t - t0) / max(t1 - t0, 1e-6)
                if how == "hold":
                    return a
                if isinstance(how, tuple):
                    v = a + (b - a) * ease5(u)
                    v[2] += math.sin(math.pi * clamp01(u)) * how[1]
                    return v
                if how == "snap":
                    return a + (b - a) * back_out(u, 1.2)
                return a + (b - a) * ease5(u)
        return ks[0][1]
