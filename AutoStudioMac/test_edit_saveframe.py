# -*- coding: utf-8 -*-
"""Luu khung hinh thanh anh: dung do phan giai du an, dung thoi diem, co chu / lop chong; khong can man hinh."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
import edit_render as core

FF = shutil.which("ffmpeg")


@unittest.skipUnless(FF, "can ffmpeg")
class SaveFrame(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        for name, color in (("do.mp4", "red"), ("xanh.mp4", "blue")):
            subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=%s:s=320x180:r=30:d=2" % color,
                            "-pix_fmt", "yuv420p", str(self.d / name)], check=True)
        clip = lambda n: {"path": str(self.d / n), "in": 0., "out": 2., "max": 2., "audio": False}
        self.p = {"clips": [clip("do.mp4"), clip("xanh.mp4")], "audio": [], "layers": [], "size": next(iter(core.SIZES)), "fps": 30}

    def pixel(self, path, x, y):
        raw = subprocess.run([FF, "-loglevel", "error", "-i", str(path), "-vf", "format=rgb24,crop=1:1:%d:%d" % (x, y),
                              "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        return tuple(raw[:3])

    def test_moment_and_size(self):
        w, h = core.SIZES[self.p["size"]]
        for t, name, red in ((.5, "a.png", True), (2.5, "b.jpg", False), (99., "c.png", False)):
            out = core.save_frame(FF, self.p, t, self.d / name)
            r, g, b = self.pixel(out, w // 2, h // 2)
            self.assertEqual(r > 200 and b < 60, red, (t, r, g, b))
            self.assertEqual(b > 200 and r < 60, not red, (t, r, g, b))
            self.pixel(out, w - 1, h - 1)                       # anh dung kich thuoc du an

    def test_refuses_source_and_other_types(self):
        with self.assertRaises(ValueError):
            core.save_frame(FF, self.p, 0, self.d / "x.gif")
        with self.assertRaises(ValueError):
            core.save_frame(FF, {**self.p, "clips": []}, 0, self.d / "x.png")


if __name__ == "__main__":
    unittest.main()
