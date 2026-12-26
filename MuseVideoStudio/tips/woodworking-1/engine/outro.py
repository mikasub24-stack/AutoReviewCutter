"""Closing card: the ten results side by side, then the question to the viewer."""
import importlib

import numpy as np
from PIL import Image, ImageDraw

from scene import render, W, H
import overlay
from common import tip_scene, Schedule, seg, clamp01
from film import setup
from script import OUTRO, TIPS

RESULTS = [("result", 6.0), ("result", 3.0), ("result", 6.0), ("spin", 7.0), ("result", 4.0), ("result", 6.0),
           ("result", 3.2), ("result", 4.5), ("result", 2.0), ("result", 2.0)]
TITLE = "10 WOODWORKING TRICKS"
from script import GEN  # noqa: E402
if GEN is not None:
    RESULTS = [("result", 2.6)] * len(TIPS)
    TITLE = str(GEN.get("outroTitle") or TITLE)
TW, TH = 344, 194


class Outro:
    def __init__(self):
        setup()
        data = {"beats": [(k, None, [text]) for k, text in OUTRO]}
        self.S = Schedule(data, minimum={"z1": 4.6, "z2": 7.0}, lead=0.5)
        self.total = self.S.total + 0.8
        self.sfx = [(0.6 + 0.2 * i, "tap", 0.5) for i in range(len(RESULTS))] + [(self.S["z2"].t0, "ding", 0.8)]
        self.thumbs = None
        grad = np.linspace(0, 1, H)[:, None, None]
        self.bg = Image.fromarray((np.array([34, 36, 46]) * (1 - grad) + np.array([14, 15, 20]) * grad)
                                  .repeat(W, axis=1).astype(np.uint8)).convert("RGBA")

    def _make_thumbs(self):
        self.thumbs = []
        mask = Image.new("L", (TW, TH), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, TW - 1, TH - 1], 18, fill=255)
        for i, (beat, off) in enumerate(RESULTS):
            sc = tip_scene("tip%02d" % (i + 1))
            objs, cam, _ = sc.frame(sc.S[beat].t0 + off)
            im = Image.fromarray(render(objs, cam, sc.light)).crop((230, 130, 1690, 953)).resize((TW, TH), Image.LANCZOS)
            im = im.convert("RGBA")
            im.putalpha(mask)
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([0, 0, TW - 1, TH - 1], 18, outline=(255, 255, 255, 70), width=3)
            d.rounded_rectangle([10, 10, 66 if i >= 9 else 56, 56], 12, fill=(*overlay.ACCENT, 255))
            d.text(((66 if i >= 9 else 56) / 2 + 5, 33), str(i + 1), font=overlay.font(30, "Black"), fill=overlay.INK,
                   anchor="mm")
            self.thumbs.append(im)

    def image(self, t):
        if self.thumbs is None:
            self._make_thumbs()
        canvas = self.bg.copy()
        d = ImageDraw.Draw(canvas)
        a = seg(t, 0.2, 0.7)
        d.text((W / 2, 150), TITLE, font=overlay.font(72, "Black"),
               fill=(255, 255, 255, int(255 * a)), anchor="mm")
        gap = 22
        cols = min(5, len(self.thumbs))
        x0 = (W - cols * TW - (cols - 1) * gap) // 2
        for i, im in enumerate(self.thumbs):
            t0 = 0.6 + 0.2 * i
            u = clamp01((t - t0) / 0.45)
            if u <= 0:
                continue
            k = 1 + 2.7 * (u - 1) ** 3 + 1.7 * (u - 1) ** 2          # overshoot
            s = 0.6 + 0.4 * k
            sp = im.resize((max(1, int(TW * s)), max(1, int(TH * s))), Image.BILINEAR)
            row_n = min(cols, len(self.thumbs) - (i // cols) * cols)          # a short last row sits centred
            cx = x0 + (cols - row_n) * (TW + gap) // 2 + (i % cols) * (TW + gap) + TW // 2
            cy = 330 + (i // cols) * (TH + gap)
            canvas.alpha_composite(sp, (cx - sp.width // 2, cy - sp.height // 2))
        z2 = self.S["z2"]
        a = seg(t, z2.t0 + 0.1, z2.t0 + 0.6)
        if a > 0:
            y = 830 + (1 - a) * 40
            d.text((W / 2, y), "Which one will you try first?", font=overlay.font(84, "Black"),
                   fill=(*overlay.ACCENT, int(255 * a)), anchor="mm")
        a = seg(t, z2.t0 + 1.4, z2.t0 + 1.9)
        if a > 0:
            d.text((W / 2, 930), "Save this for your next project", font=overlay.font(44, "Bold"),
                   fill=(225, 228, 236, int(235 * a)), anchor="mm")
        out = canvas.convert("RGB")
        fade = seg(t, self.total - 0.6, self.total - 0.05)
        if fade > 0:
            out = Image.blend(out, Image.new("RGB", out.size, (0, 0, 0)), fade)
        return np.asarray(out).copy()


def build():
    return Outro()
