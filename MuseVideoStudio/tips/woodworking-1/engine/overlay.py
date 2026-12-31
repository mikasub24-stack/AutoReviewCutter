"""On-screen text and graphics, drawn over the rendered frame."""
import math
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from look import LOOK
from scene import VERT, W, H, ZOOM
FONT_DIR = os.environ.get("FONT_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts"))
ACCENT = LOOK["accent"]
INK = (22, 24, 30)
WHITE = (255, 255, 255)
GREEN = (38, 168, 86)
RED = (220, 58, 48)
SS = 2


@lru_cache(maxsize=None)
def font(size, weight="Bold"):
    name = "InterDisplay-%s.otf" % weight if size >= 40 else "Inter-%s.otf" % weight
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def _tw(text, f):
    return f.getlength(text)


def _shadowed(img, blur=10, offset=6, alpha=110):
    pad = blur * 3
    base = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    mask = img.split()[3].point(lambda v: v * alpha // 255)
    sh.paste((0, 0, 0, 255), (pad, pad + offset), mask)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(sh)
    base.alpha_composite(img, (pad, pad))
    return base, pad


def _rrect(w, h, r, fill, outline=None, width=0):
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], r * SS, fill=fill, outline=outline, width=width * SS)
    return img.resize((w, h), Image.LANCZOS)


@lru_cache(maxsize=256)
def pill_sprite(text, style="dark", size=36):
    f = font(size, "Bold")
    w = int(_tw(text, f)) + int(size * 1.3)
    h = int(size * 1.75)
    bg, fg = {"dark": ((22, 24, 30, 232), WHITE), "accent": ((*ACCENT, 255), INK), "light": ((255, 255, 255, 240), INK),
              "green": ((*GREEN, 255), WHITE), "red": ((*RED, 255), WHITE)}[style]
    img = _rrect(w, h, h // 2, bg)
    d = ImageDraw.Draw(img)
    d.text((w / 2, h / 2), text, font=f, fill=fg, anchor="mm")
    return _shadowed(img, 8, 4, 90)


@lru_cache(maxsize=64)
def tip_sprite(text, width=660):
    """A short piece of advice as a small card: «TIP» and the sentence, wrapped."""
    f, head = font(30, "Bold"), font(28, "Black")
    lines, line = [], ""
    for w in text.split():
        probe = (line + " " + w).strip()
        if line and _tw(probe, f) > width:
            lines.append(line)
            line = w
        else:
            line = probe
    lines.append(line)
    wide = int(max(_tw(t, f) for t in lines))
    W_, H_ = wide + 136, 40 + 40 * len(lines)
    img = _rrect(W_, H_, 22, (255, 255, 255, 244))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([16, 18, 96, 62], 14, fill=(*ACCENT, 255))
    d.text((56, 40), "TIP", font=head, fill=INK, anchor="mm")
    for i, t in enumerate(lines):
        d.text((114, 40 + 40 * i), t, font=f, fill=INK, anchor="lm")
    return _shadowed(img, 8, 4, 90)


@lru_cache(maxsize=64)
def chip_sprite(step, label):
    f1 = font(30, "ExtraBold")
    f2 = font(46, "Bold")
    tag = "STEP %d" % step if step else "TIP"
    tw1 = int(_tw(tag, f1)) + 44
    w = tw1 + int(_tw(label, f2)) + 64
    h = 88
    img = _rrect(w, h, 18, (22, 24, 30, 235))
    left = _rrect(tw1, h, 18, (*ACCENT, 255))
    img.paste(left, (0, 0), left)
    d = ImageDraw.Draw(img)
    d.rectangle([tw1 - 20, 0, tw1, h - 1], fill=(*ACCENT, 255))
    d.text((tw1 / 2, h / 2), tag, font=f1, fill=INK, anchor="mm")
    d.text((tw1 + 30, h / 2), label, font=f2, fill=WHITE, anchor="lm")
    return _shadowed(img, 12, 6, 110)


@lru_cache(maxsize=32)
def card_sprite(n, title):
    f1 = font(118, "Black")
    f2 = font(64, "ExtraBold")
    f3 = font(30, "ExtraBold")
    w = 190 + int(max(_tw(title, f2), 300)) + 60
    if n == 0:                                  # no number: title only
        w = int(_tw(title, f2)) + 80
        h = 132
        img = _rrect(w, h, 26, (22, 24, 30, 240))
        d = ImageDraw.Draw(img)
        d.text((40, h / 2), title, font=f2, fill=WHITE, anchor="lm")
        return _shadowed(img, 18, 10, 130)
    h = 176
    img = _rrect(w, h, 26, (22, 24, 30, 240))
    badge = _rrect(150, 150, 20, (*ACCENT, 255))
    img.paste(badge, (13, 13), badge)
    d = ImageDraw.Draw(img)
    d.text((88, 90), str(n), font=f1, fill=INK, anchor="mm")
    d.text((194, 52), "%s %d OF %d" % (_unit(), n, _count()), font=f3, fill=ACCENT, anchor="lm")
    d.text((192, 112), title, font=f2, fill=WHITE, anchor="lm")
    return _shadowed(img, 18, 10, 130)


@lru_cache(maxsize=32)
def tools_sprite(tools):
    if VERT:                                      # stacked: the tag, then the tools three to a row
        f, head = font(42, "SemiBold"), font(34, "ExtraBold")
        rows = [tools[i:i + 3] for i in range(0, len(tools), 3)]
        widths = [[int(_tw(t, f)) + 52 for t in row] for row in rows]
        w = max(max(sum(r) + 14 * (len(r) - 1) for r in widths), 260)
        img = Image.new("RGBA", (w, 96 + 98 * len(rows)), (0, 0, 0, 0))
        lab = _rrect(260, 80, 16, (*ACCENT, 255))
        img.paste(lab, ((w - 260) // 2, 0), lab)
        d = ImageDraw.Draw(img)
        d.text((w / 2, 40), "YOU NEED", font=head, fill=INK, anchor="mm")
        for k, (row, ws) in enumerate(zip(rows, widths)):
            x = (w - sum(ws) - 14 * (len(ws) - 1)) // 2
            for t, tw in zip(row, ws):
                c = _rrect(tw, 84, 16, (255, 255, 255, 242))
                img.paste(c, (x, 96 + 98 * k), c)
                d.text((x + tw / 2, 96 + 98 * k + 42), t, font=f, fill=INK, anchor="mm")
                x += tw + 14
        return _shadowed(img, 10, 5, 95)
    f = font(32, "SemiBold")
    head = font(26, "ExtraBold")
    widths = [int(_tw(t, f)) + 44 for t in tools]
    w = sum(widths) + 12 * (len(tools) - 1) + 230
    img = Image.new("RGBA", (w, 66), (0, 0, 0, 0))
    lab = _rrect(214, 66, 14, (*ACCENT, 255))
    img.paste(lab, (0, 0), lab)
    d = ImageDraw.Draw(img)
    d.text((107, 33), "YOU NEED", font=head, fill=INK, anchor="mm")
    x = 228
    for t, tw in zip(tools, widths):
        c = _rrect(tw, 66, 14, (255, 255, 255, 242))
        img.paste(c, (x, 0), c)
        d.text((x + tw / 2, 33), t, font=f, fill=INK, anchor="mm")
        x += tw + 12
    return _shadowed(img, 10, 5, 95)


@lru_cache(maxsize=16)
def badge_sprite(kind, size=132):
    img = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size * 4
    col = GREEN if kind == "check" else RED
    d.ellipse([0, 0, s - 1, s - 1], fill=(*col, 255), outline=WHITE, width=s // 20)
    wdt = s // 9
    if kind == "check":
        d.line([(s * 0.27, s * 0.53), (s * 0.44, s * 0.70), (s * 0.74, s * 0.34)], fill=WHITE, width=wdt, joint="curve")
    else:
        d.line([(s * 0.32, s * 0.32), (s * 0.68, s * 0.68)], fill=WHITE, width=wdt)
        d.line([(s * 0.68, s * 0.32), (s * 0.32, s * 0.68)], fill=WHITE, width=wdt)
    img = img.resize((size, size), Image.LANCZOS)
    return _shadowed(img, 10, 6, 110)


@lru_cache(maxsize=32)
def num_sprite(text, size=62):
    img = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size * 4
    d.ellipse([0, 0, s - 1, s - 1], fill=(*ACCENT, 255), outline=(*INK, 255), width=s // 18)
    img = img.resize((size, size), Image.LANCZOS)
    ImageDraw.Draw(img).text((size / 2, size / 2), text, font=font(int(size * 0.55), "Black"), fill=INK, anchor="mm")
    return _shadowed(img, 7, 4, 100)


@lru_cache(maxsize=64)
def big_sprite(text, size, color):
    f = font(size, "Black")
    lines = text.split("\n")
    w = int(max(_tw(t, f) for t in lines)) + 40
    lh = int(size * 1.12)
    h = lh * len(lines) + 30
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, t in enumerate(lines):
        d.text((w / 2, 15 + lh * i + lh / 2), t, font=f, fill=color, anchor="mm", stroke_width=max(3, size // 14),
               stroke_fill=INK)
    return _shadowed(img, 16, 10, 140)


def _paste(canvas, sprite_pad, cx, cy, alpha=1.0, scale=1.0, anchor="mm"):
    sprite, pad = sprite_pad
    if alpha <= 0.01:
        return
    s = sprite
    if abs(scale - 1.0) > 0.004:
        s = s.resize((max(1, int(s.width * scale)), max(1, int(s.height * scale))), Image.BILINEAR)
        pad = int(pad * scale)
    if alpha < 0.995:
        a = s.split()[3].point(lambda v: int(v * alpha))
        s = s.copy()
        s.putalpha(a)
    w, h = s.width - 2 * pad, s.height - 2 * pad
    x = cx - (w / 2 if anchor[0] == "m" else (w if anchor[0] == "r" else 0))
    y = cy - (h / 2 if anchor[1] == "m" else (h if anchor[1] == "b" else 0))
    X, Y = int(round(x - pad)), int(round(y - pad))
    # alpha_composite needs a non-negative destination
    sx, sy = max(0, -X), max(0, -Y)
    X, Y = max(0, X), max(0, Y)
    if sx >= s.width or sy >= s.height or X >= canvas.width or Y >= canvas.height:
        return
    canvas.alpha_composite(s, (X, Y), (sx, sy))


def _line(canvas, pts, color, width, alpha=1.0, dash=None):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = width * 3
    x0, y0 = int(min(xs) - pad), int(min(ys) - pad)
    x1, y1 = int(max(xs) + pad), int(max(ys) + pad)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, canvas.width), min(y1, canvas.height)
    if x1 <= x0 or y1 <= y0:
        return
    img = Image.new("RGBA", ((x1 - x0) * SS, (y1 - y0) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    q = [((p[0] - x0) * SS, (p[1] - y0) * SS) for p in pts]
    col = (*color, int(255 * alpha))
    if dash:
        for a, b in zip(q, q[1:]):
            L = math.dist(a, b)
            n = int(L // (dash * SS)) + 1
            for i in range(0, n, 2):
                u0, u1 = i / n, min(1, (i + 1) / n)
                d.line([(a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0),
                        (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)], fill=col, width=width * SS)
    else:
        d.line(q, fill=col, width=width * SS, joint="curve")
    img = img.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    canvas.alpha_composite(img, (x0, y0))


def _screen(p):
    """A point given on the wide frame, moved to the same place on the tall one, kept clear of the Shorts buttons."""
    if not VERT:
        return p
    dx, dy = p[0] - 960, p[1] - 540
    return (min(880.0, max(200.0, W / 2 - dy * ZOOM)), min(1420.0, max(300.0, H / 2 + dx * ZOOM)))


def _fit(sprite_w, limit=1000):
    return min(1.0, limit / max(1, sprite_w)) if VERT else 1.0


def _unit():
    import script
    return (script.GEN or {}).get("unit") or "TRICK"


def _count():
    import script
    return len(script.TIPS)


def draw(frame, overlays, cam):
    """Composite overlay items on an RGB uint8 frame (in place) and return it."""
    if not overlays:
        return frame
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    order = {"ring": 0, "dim": 1, "arrow": 1, "seg": 1, "tip": 2, "pill": 2, "num": 2, "badge": 3, "chip": 4, "card": 5,
             "tools": 5, "big": 6, "bar": 7, "panel": 8, "wipe": 9}
    for it in sorted(overlays, key=lambda o: order.get(o[0], 5)):
        kind = it[0]
        if kind == "pill":
            _, p, text, style, a = it
            x, y = cam.project(p) if len(p) == 3 else _screen(p)
            sp = pill_sprite(text, style)
            if VERT:                                      # keep labels inside the tall frame
                half = (sp[0].width - 2 * sp[1]) / 2
                x = min(W - 24 - half, max(24 + half, x))
                y = min(1440.0, max(300.0, y))
            else:                                         # a label aimed past the edge is pulled back in
                half = (sp[0].width - 2 * sp[1]) / 2
                x = min(W - 24 - half, max(24 + half, x))
                y = min(H - 60.0, max(64.0, y))
            _paste(canvas, sp, x, y, a, 0.85 + 0.15 * a)
        elif kind == "tip":                              # góc trên phải, khỏi đè nhãn bước
            _, text, a = it
            _paste(canvas, tip_sprite(text), W - 44 + (1 - _ease(a)) * 120, 44, a, 1.0, "rt")
        elif kind == "dim":
            _, p0, p1, text, a, off = it
            if a <= 0.01:
                continue
            q0, q1 = np.array(cam.project(p0)), np.array(cam.project(p1))
            d = q1 - q0
            n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
            r0, r1 = q0 + n * off, q1 + n * off
            mid = (r0 + r1) / 2
            g0, g1 = mid + (r0 - mid) * a, mid + (r1 - mid) * a
            for u, v in ((q0, r0), (q1, r1)):
                _line(canvas, [u + (v - u) * 0.12, v + (v - u) * 0.12], INK, 3, a * 0.8)
            _line(canvas, [g0, g1], (255, 255, 255), 11, a)
            _line(canvas, [g0, g1], INK, 5, a)
            t = d / (np.linalg.norm(d) + 1e-9)
            for end, s in ((g0, 1), (g1, -1)):
                _line(canvas, [end + (t * s + n * 0.55) * 20, end, end + (t * s - n * 0.55) * 20], INK, 5, a)
            _paste(canvas, pill_sprite(text, "accent", 34), mid[0], mid[1], a)
        elif kind == "seg":
            _, pts, color, width, a, dash = it
            if a <= 0.01:
                continue
            q = [cam.project(p) for p in pts]
            _line(canvas, q, color, width, a, dash)
        elif kind == "arrow":
            _, p0, p1, bend, a = it
            if a <= 0.01:
                continue
            q0, q1 = np.array(cam.project(p0)), np.array(cam.project(p1))
            d = q1 - q0
            n = np.array([-d[1], d[0]])
            c = (q0 + q1) / 2 + n * bend
            us = np.linspace(0, a, 30)
            pts = [(1 - u) ** 2 * q0 + 2 * (1 - u) * u * c + u * u * q1 for u in us]
            _line(canvas, pts, (255, 255, 255), 16, 0.95)
            _line(canvas, pts, ACCENT, 9, 1.0)
            tip = pts[-1]
            t = pts[-1] - pts[-2]
            t = t / (np.linalg.norm(t) + 1e-9)
            nn = np.array([-t[1], t[0]])
            _line(canvas, [tip - t * 30 + nn * 20, tip + t * 4, tip - t * 30 - nn * 20], ACCENT, 10, 1.0)
        elif kind == "ring":
            _, p, r, a = it
            x, y = cam.project(p)
            rr = r * (1.6 - 0.6 * a)
            pts = [(x + rr * math.cos(t), y + rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)]
            _line(canvas, pts, WHITE, 12, a)
            _line(canvas, pts, ACCENT, 7, a)
        elif kind == "badge":
            _, p, k, a = it
            x, y = cam.project(p) if len(p) == 3 else _screen(p)
            _paste(canvas, badge_sprite(k), x, y, min(1, a * 2), 0.6 + 0.4 * _overshoot(a))
        elif kind == "num":
            _, p, text, a = it
            x, y = cam.project(p)
            _paste(canvas, num_sprite(text), x, y, a, 0.7 + 0.3 * _overshoot(a))
        elif kind == "chip":
            _, step, label, a = it
            sp = chip_sprite(step, label)
            _paste(canvas, sp, (36 if VERT else 56) - (1 - _ease(a)) * 140, 1500 if VERT else H - 52, a, _fit(sp[0].width, 960), "lb")
        elif kind == "card":
            _, n, title, a, mode = it
            if VERT:                               # a Short stands alone: no "2 of 10", and the hook is drawn apart
                if mode != "big":
                    _paste(canvas, card_sprite(0, title), 36 - (1 - _ease(a)) * 120, 150, a, 0.62, "lt")
            elif mode == "big":
                _paste(canvas, card_sprite(n, title), W / 2, H * 0.17, a, 1.0 + 0.25 * (1 - _overshoot(a)))
            else:
                _paste(canvas, card_sprite(n, title), 48 - (1 - _ease(a)) * 120, 44, a, 0.55, "lt")
        elif kind == "tools":
            _, tools, a = it[:3]
            sp = tools_sprite(tuple(tools))
            bottom = it[3] if len(it) > 3 else (1500 if VERT else H - 60)
            _paste(canvas, sp, W / 2, bottom + (1 - _ease(a)) * 90, a, _fit(sp[0].width, 1040), "mb")
        elif kind == "big":
            _, text, y, size, color, a, sc = it
            sp = big_sprite(text, size, color)
            _paste(canvas, sp, W / 2, y, a, sc * _fit(sp[0].width, 1000))
        elif kind == "bar":
            if VERT:
                continue
            _, n, frac = it
            d = ImageDraw.Draw(canvas)
            x0, x1, gap = W - 56 - 10 * 44, W - 56, 8
            for i in range(10):
                xa = x0 + i * 44
                d.rounded_rectangle([xa, 36, xa + 44 - gap, 47], 5, fill=(22, 24, 30, 90))
                f = 1.0 if i < n - 1 else (frac if i == n - 1 else 0.0)
                if f > 0:
                    d.rounded_rectangle([xa, 36, xa + max(11, (44 - gap) * f), 47], 5, fill=(*ACCENT, 255))
        elif kind == "panel":
            _, a = it
            d = ImageDraw.Draw(canvas)
            d.rectangle([0, 0, W, H], fill=(14, 16, 22, int(255 * a)))
        elif kind == "wipe":
            _, phase, n = it
            # a slanted panel sweeps across and carries the next number
            d = ImageDraw.Draw(canvas)
            slant = 320
            span = W + slant * 2
            if phase < 0.5:
                u = _ease(phase * 2)
                xl, xr = -slant * 2, -slant + span * u
            else:
                u = _ease((phase - 0.5) * 2)
                xl, xr = -slant * 2 + span * u, W + slant * 2
            d.polygon([(xl + slant, -10), (xr + slant, -10), (xr, H + 10), (xl, H + 10)], fill=(22, 24, 30, 255))
            d.polygon([(xr + slant, -10), (xr + slant + 60, -10), (xr + 60, H + 10), (xr, H + 10)], fill=(*ACCENT, 255))
            d.polygon([(xl + slant - 60, -10), (xl + slant, -10), (xl, H + 10), (xl - 60, H + 10)], fill=(*ACCENT, 255))
            a = 1 - min(1, abs(phase - 0.5) * 3.2)
            if n and a > 0:
                _paste(canvas, big_sprite(str(n), 420, ACCENT), W / 2, H / 2, a, 0.85 + 0.15 * a)
    arr = np.asarray(canvas)
    alpha = arr[..., 3]
    rows = np.flatnonzero(alpha.any(axis=1))
    if len(rows) == 0:
        return frame
    cols = np.flatnonzero(alpha.any(axis=0))
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    a = alpha[y0:y1, x0:x1].astype(np.uint16)[..., None]
    fg = arr[y0:y1, x0:x1, :3].astype(np.uint16)
    bg = frame[y0:y1, x0:x1].astype(np.uint16)
    frame[y0:y1, x0:x1] = ((fg * a + bg * (255 - a) + 127) // 255).astype(np.uint8)
    return frame


def _ease(x):
    x = 0 if x < 0 else (1 if x > 1 else x)
    return x * x * (3 - 2 * x)


def _overshoot(x):
    x = (0 if x < 0 else (1 if x > 1 else x)) - 1
    return 1 + 2.7 * x ** 3 + 1.7 * x ** 2
