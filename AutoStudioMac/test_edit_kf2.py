# -*- coding: utf-8 -*-
"""Khung hinh chinh cho am luong, do mo, xoay: gop diem, bo diem theo nhom, va ban xuat ffmpeg that (khong can man hinh)."""
import array, shutil, subprocess, tempfile, unittest
from pathlib import Path
import edit_render as core
import edit_keyframes as KF

FF = shutil.which("ffmpeg")


class Points(unittest.TestCase):
    def test_merge_and_remove_by_group(self):
        o = {"kind": "video", "x": .5, "y": .5, "w": .3, "h": .3}
        KF.set_key(o, 1., {"gain": .5})
        self.assertFalse(KF.visual(o))                       # chi co am luong: khong doi cach dung hinh
        KF.set_key(o, 1.001, KF.snapshot(o))
        self.assertEqual(len(o["kf"]), 1)
        self.assertEqual(o["kf"][0]["gain"], .5)
        KF.remove_key(o, 1., ("gain",))
        self.assertTrue(KF.visual(o))
        self.assertFalse(KF.keyed(o, "gain"))
        KF.remove_key(o, 1.)
        self.assertNotIn("kf", o)

    def test_text_rotation_lives_in_txs(self):
        o = {"kind": "text", "x": .5, "y": .5, "size": .05, "txs": {"rot": 10, "ls": 2},
             "kf": [{"t": 0, "rot": 0, "opacity": 0}, {"t": 2, "rot": 40, "opacity": 1}]}
        d = KF.apply_layer(o, 1.)
        self.assertEqual((d["txs"]["rot"], d["txs"]["ls"], d["opacity"]), (20, 2, .5))
        self.assertNotIn("rot", d)


@unittest.skipUnless(FF, "can ffmpeg")
class Export(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        run = lambda *a: subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)
        run("-f", "lavfi", "-i", "color=c=black:s=320x180:r=30:d=2", "-pix_fmt", "yuv420p", str(self.d / "nen.mp4"))
        run("-f", "lavfi", "-i", "color=c=white:s=200x40", "-frames:v", "1", str(self.d / "thanh.png"))
        run("-f", "lavfi", "-i", "sine=f=440:d=2", "-ac", "2", str(self.d / "nhac.wav"))
        self.p = {"clips": [{"path": str(self.d / "nen.mp4"), "in": 0., "out": 2., "max": 2., "audio": False}],
                  "audio": [{"kind": "audio", "path": str(self.d / "nhac.wav"), "start": 0., "end": 2., "raw": 2., "gain": 0.,
                             "kf": [{"t": 0, "gain": 0.}, {"t": 2, "gain": 1.}]}],
                  "layers": [{"kind": "image", "path": str(self.d / "thanh.png"), "start": 0., "end": 2., "x": .5, "y": .5, "w": .5, "h": .5,
                              "kf": [{"t": 0, "opacity": 0., "rot": 0}, {"t": 1.5, "opacity": 1., "rot": 90}]}],
                  "size": "1280 × 720", "fps": 30}

    def frame(self, video, t):
        raw = subprocess.run([FF, "-loglevel", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", "scale=128:72,format=gray",
                              "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        return lambda x, y: raw[y * 128 + x]

    def test_fade_rotate_and_volume(self):
        out = self.d / "ra.mp4"
        core.render(FF, self.p, out, auto=False, opts=None)
        start, end = self.frame(out, 0.), self.frame(out, 1.8)
        self.assertLess(start(64, 36), 40)                   # do mo 0 luc dau
        self.assertGreater(end(64, 36), 200)                 # ro han
        self.assertGreater(end(64, 14), 200)                 # thanh ngang da xoay 90 do: dai theo chieu doc
        self.assertLess(end(40, 36), 40)                     # va khong con vet cu theo chieu ngang
        raw = subprocess.run([FF, "-loglevel", "error", "-i", str(out), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        pcm = array.array("h", raw)
        loud = lambda t: max(abs(v) for v in pcm[int(t * 8000):int(t * 8000) + 800])
        self.assertLess(loud(.05), loud(1.7) / 5)


if __name__ == "__main__":
    unittest.main()
