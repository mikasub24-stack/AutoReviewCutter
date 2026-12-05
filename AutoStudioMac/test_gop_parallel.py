# -*- coding: utf-8 -*-
"""Dung lai hinh sau khi can (gop.render_video): chay nhieu ffmpeg song song nhung ket qua phai GIONG HET chay tuan tu."""
import hashlib, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gop

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, gop tests would be skipped")
US = gop.US


def run(*a):
    subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)


def pcm_md5(path):
    out = subprocess.run([FF, "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return hashlib.md5(out).hexdigest(), len(out)


class Plan(unittest.TestCase):
    def test_workers_by_cpu(self):
        os.environ.pop("AUTOSTUDIO_GOP_WORKERS", None)
        self.assertEqual(gop.plan_workers(1), (1, 1))
        self.assertEqual(gop.plan_workers(2), (1, 1))
        self.assertEqual(gop.plan_workers(3), (1, 1))
        self.assertEqual(gop.plan_workers(4), (2, 1))          # nhu truoc 2.5.73
        self.assertEqual(gop.plan_workers(8), (4, 3))
        self.assertEqual(gop.plan_workers(16), (8, 4))
        self.assertEqual(gop.plan_workers(64), (8, 4))

    def test_env_override(self):
        os.environ["AUTOSTUDIO_GOP_WORKERS"] = "3"
        try:
            self.assertEqual(gop.plan_workers(2), (3, 2))
        finally:
            os.environ.pop("AUTOSTUDIO_GOP_WORKERS", None)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Parallel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="gp-"))
        cls.src = str(cls.d / "src.mp4")
        run("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=30", "-f", "lavfi", "-i", "sine=frequency=440:duration=30",
            "-c:v", "libx264", "-g", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", cls.src)
        items, t, ss = [], 0.0, 0.0
        for k in range(40):                     # nhieu manh ngan, xen lam cham / giu nguyen / khoang trong
            eff = (0.6, 1.0, 0.8, 1.25)[k % 4]
            sd = 0.3 + 0.1 * (k % 3)
            if k % 9 == 8:
                t += 0.4                        # cho trong giua hai manh
            items.append(dict(path=cls.src, ss=int(ss * US), sd=int(sd * US), ts=int(t * US), te=int((t + sd / eff) * US), eff=eff, tone=False, vol=0.8 if k % 5 == 0 else 1.0))
            t += sd / eff
            ss += sd + 0.05
        cls.items = items

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def render(self, name, workers):
        out = self.d / name
        os.environ["AUTOSTUDIO_GOP_WORKERS"] = str(workers)
        try:
            info = gop.render_video(self.items, str(out), 320, 180, 30, {self.src: True})
        finally:
            os.environ.pop("AUTOSTUDIO_GOP_WORKERS", None)
        return out, info

    def test_same_result_sequential_and_parallel(self):
        a, ia = self.render("seq.mp4", 1)
        b, ib = self.render("par.mp4", 4)
        self.assertEqual(ia["frames"], ib["frames"])
        self.assertEqual(ia["dur_us"], ib["dur_us"])
        self.assertTrue(ia["audio"] and ib["audio"])
        self.assertEqual(pcm_md5(a), pcm_md5(b))                # tieng giong het tung mau

    def test_long_pieces_still_stream(self):
        old = gop.PCM_MEM
        gop.PCM_MEM = 20000                                     # ep da so manh di duong ghi thang (khong vao RAM)
        try:
            a, _ = self.render("big_seq.mp4", 1)
            b, _ = self.render("big_par.mp4", 3)
        finally:
            gop.PCM_MEM = old
        self.assertEqual(pcm_md5(a), pcm_md5(b))

    def test_cancel(self):
        stop = {"v": False}
        os.environ["AUTOSTUDIO_GOP_WORKERS"] = "3"
        n = {"c": 0}

        def cancel():
            n["c"] += 1
            return n["c"] > 25
        try:
            with self.assertRaises(Exception):
                gop.render_video(self.items, str(self.d / "cancel.mp4"), 320, 180, 30, {self.src: True}, cancel=cancel)
        finally:
            os.environ.pop("AUTOSTUDIO_GOP_WORKERS", None)
        self.assertFalse((self.d / "cancel.mp4").exists())


if __name__ == "__main__":
    unittest.main()
