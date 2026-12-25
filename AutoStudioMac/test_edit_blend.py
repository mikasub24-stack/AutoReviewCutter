# -*- coding: utf-8 -*-
"""Che do hoa tron cua lop anh / video chong: cong thuc khung xem = bo loc blend cua ffmpeg, va video xuat dung nhu tinh."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import edit_blend as B
import edit_render as R

FF = shutil.which("ffmpeg")
W, H = 1920, 1080


def frame(path, t):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3).astype(int)


class Pure(unittest.TestCase):
    def test_unknown_mode_is_normal(self):
        self.assertEqual(B.get({"blend": "xyz"}), "")
        self.assertEqual(B.get({}), "")
        self.assertEqual(B.get({"blend": "screen"}), "screen")

    def test_paste_respects_alpha_and_frame_edges(self):
        dst = Image.new("RGB", (8, 8), (200, 100, 50))
        pic = Image.new("RGBA", (6, 6), (40, 180, 220, 128))
        B.paste(dst, pic, (5, -2), "multiply")
        self.assertEqual(dst.getpixel((0, 0)), (200, 100, 50))
        want = [round(a * (1 - 128 / 255) + (a * b // 255) * 128 / 255) for a, b in zip((200, 100, 50), (40, 180, 220))]
        self.assertEqual(list(dst.getpixel((7, 0))), want)
        B.paste(dst, pic, (20, 20), "multiply")          # nam ngoai khung: khong lam gi


@unittest.skipUnless(FF, "can ffmpeg")
class SameAsFfmpeg(unittest.TestCase):
    def test_every_mode_matches_the_blend_filter(self):
        rng = np.random.default_rng(1)
        a = rng.integers(0, 256, (64, 64, 3), np.uint8)
        b = rng.integers(0, 256, (64, 64, 3), np.uint8)
        a[0, :, :] = 0
        a[1, :, :] = 255
        b[:, 0, :] = 0
        b[:, 1, :] = 255
        with tempfile.TemporaryDirectory() as d:
            Image.fromarray(a).save(Path(d, "a.png"))
            Image.fromarray(b).save(Path(d, "b.png"))
            for mode, _ in B.MODES[1:]:
                first, second = ("b", "a") if mode in B.LAYER_FIRST else ("a", "b")
                raw = subprocess.run([FF, "-v", "error", "-i", first + ".png", "-i", second + ".png", "-filter_complex",
                                      "[0:v]format=gbrp[x];[1:v]format=gbrp[y];[x][y]blend=all_mode=%s,format=rgb24" % mode,
                                      "-frames:v", "1", "-f", "rawvideo", "-"], cwd=d, capture_output=True, check=True).stdout
                got = np.frombuffer(raw, np.uint8).reshape(64, 64, 3).astype(int)
                self.assertLessEqual(int(np.abs(got - B.mix(a, b, mode).astype(int)).max()), 1, mode)

    def export(self, d, layer, window=None):
        Image.new("RGB", (W, H), (200, 100, 50)).save(Path(d, "base.png"))
        Image.new("RGBA", (200, 200), (40, 180, 220, 255)).save(Path(d, "top.png"))
        p = dict(clips=[{"path": str(Path(d, "base.png")), "in": 0., "out": 3., "max": 3.}], audio=[],
                 layers=[dict(layer, path=str(Path(d, "top.png")))], size="1920x1080" if "1920x1080" in R.SIZES else next(k for k, v in R.SIZES.items() if v == (W, H)), fps=30, source_gain=0)
        out = Path(d, "o.mp4")
        kw = {"window": window} if window else {}
        cmd = R.build(FF, p, Path(d), "cpu", out, {"audio": "Không âm thanh"}, part="video", **kw)
        cmd = cmd[0] if isinstance(cmd, tuple) else cmd
        subprocess.run(cmd, cwd=d, check=True, capture_output=True)
        return out

    def check(self, got, alpha, mode):
        base = np.array((200, 100, 50))
        top = np.array((40, 180, 220))
        mixed = B.mix(base.reshape(1, 1, 3).astype(np.uint8), top.reshape(1, 1, 3).astype(np.uint8), mode)[0, 0]
        want = base * (1 - alpha) + mixed * alpha
        self.assertLessEqual(int(np.abs(got[H // 2, W // 2] - want).max()), 6, (mode, got[H // 2, W // 2], want))
        self.assertLessEqual(int(np.abs(got[20, 20] - base).max()), 6, (mode, "ngoai lop", got[20, 20]))

    def test_export_applies_the_mode_only_under_the_layer(self):
        layer = dict(kind="image", start=.5, end=2.5, x=.5, y=.5, w=.3, h=.3, opacity=.6, blend="multiply")
        with tempfile.TemporaryDirectory() as d:
            out = self.export(d, layer)
            self.check(frame(out, 1.0), .6, "multiply")
            self.assertLessEqual(int(np.abs(frame(out, 2.8)[H // 2, W // 2] - (200, 100, 50)).max()), 6)

    def test_export_keyframed_and_animated_layers(self):
        keys = dict(kind="image", start=0., end=3., x=.5, y=.5, w=.3, h=.3, blend="screen", kf=[{"t": 0., "x": .5, "y": .5, "w": .3, "h": .3}, {"t": 2., "x": .5, "y": .5, "w": .5, "h": .5}])
        anim = dict(kind="image", start=0., end=3., x=.5, y=.5, w=.3, h=.3, blend="burn", anim_loop="Nhịp đập")
        for layer in (keys, anim):
            with tempfile.TemporaryDirectory() as d:
                self.check(frame(self.export(d, layer), 1.5), 1., layer["blend"])

    def test_export_window_keeps_timing(self):
        layer = dict(kind="image", start=1.5, end=2.5, x=.5, y=.5, w=.3, h=.3, blend="difference")
        with tempfile.TemporaryDirectory() as d:
            out = self.export(d, layer, window=(1.0, 3.0))
            self.assertLessEqual(int(np.abs(frame(out, .2)[H // 2, W // 2] - (200, 100, 50)).max()), 6)
            self.check(frame(out, 1.0), 1., "difference")


if __name__ == "__main__":
    unittest.main()
