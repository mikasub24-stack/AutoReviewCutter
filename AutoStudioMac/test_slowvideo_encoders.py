# -*- coding: utf-8 -*-
"""Lay sub -> xuat video doi toc do: thu card do hoa roi ve CPU, giam toc mac dinh van khong nen lai."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subvoice import ffmpeg_dl as fd, slowvideo as S
from subvoice.videoinfo import probe

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, slowvideo tests would be skipped")


def run(*a):
    subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)


class Order(unittest.TestCase):
    def test_gpu_first_then_cpu(self):
        os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)
        names = [n for n, _ in S.encoders()]
        if sys.platform == "darwin":
            self.assertEqual(names, [S.CPU_ENCODER[0]])
        else:
            self.assertEqual(names[-1], S.CPU_ENCODER[0])
            self.assertGreaterEqual(len(names), 2)
            self.assertIn("NVIDIA NVENC", names[0])

    def test_cpu_only_switch(self):
        os.environ["AUTOSTUDIO_CPU_ONLY"] = "1"
        try:
            self.assertEqual([n for n, _ in S.encoders()], [S.CPU_ENCODER[0]])
        finally:
            os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fd._FOUND["path"] = FF                      # ffmpeg tren PATH (find_ffmpeg chi tim ban cai cua chuong trinh)
        cls.d = Path(tempfile.mkdtemp(prefix="sv-"))
        cls.src = cls.d / "goc.mp4"
        run("-f", "lavfi", "-i", "testsrc2=s=320x180:d=4:r=25", "-f", "lavfi", "-i", "sine=frequency=400:duration=4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.src))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def go(self, speed, **kw):
        logs = []
        dst = S.slow_video(str(self.src), speed, log=logs.append, **kw)
        self.assertTrue(os.path.isfile(dst))
        return dst, logs, probe(dst)

    def test_speed_up_falls_back_to_cpu_when_gpu_missing(self):
        old = S.GPU_ENCODERS
        S.GPU_ENCODERS = (("GPU gia", ["-c:v", "h264_khong_co"]),)
        try:
            dst, logs, info = self.go(2.0)
        finally:
            S.GPU_ENCODERS = old
        self.assertAlmostEqual(info["duration"], 2.0, delta=0.3)
        self.assertTrue(info["has_audio"])
        self.assertTrue(any("GPU gia" in x for x in logs), logs)
        self.assertTrue(any("Không dùng được GPU gia" in x for x in logs), logs)
        self.assertTrue(any("CPU (x264)" in x for x in logs), logs)

    def test_speed_up_with_real_encoder_list(self):
        # danh sach that (NVENC/QSV/AMF/CPU): may khong co card -> tung cai loi roi CPU van ra dung video
        os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)
        dst, logs, info = self.go(2.0)
        self.assertAlmostEqual(info["duration"], 2.0, delta=0.3)
        self.assertTrue(info["has_audio"])

    def test_fixed_fps_reencodes(self):
        os.environ["AUTOSTUDIO_CPU_ONLY"] = "1"
        try:
            dst, logs, info = self.go(0.5, fps=30)
        finally:
            os.environ.pop("AUTOSTUDIO_CPU_ONLY", None)
        self.assertAlmostEqual(info["duration"], 8.0, delta=0.5)
        self.assertAlmostEqual(info["fps"], 30.0, delta=1.0)
        self.assertFalse(any("rất nhanh" in x for x in logs), logs)

    def test_slow_down_default_still_copies(self):
        dst, logs, info = self.go(0.5)
        self.assertAlmostEqual(info["duration"], 8.0, delta=0.5)
        self.assertTrue(any("rất nhanh" in x for x in logs), logs)
        self.assertFalse(any("nén lại" in x for x in logs), logs)


if __name__ == "__main__":
    unittest.main()
