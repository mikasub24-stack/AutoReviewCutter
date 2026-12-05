# -*- coding: utf-8 -*-
"""Xem co tieng: tron theo cua so (start, span) phai GIONG phan tuong ung cua ban tron ca bai, va khong ton them thoi gian khi dat vach xa."""
import os, shutil, subprocess, sys, tempfile, time, unittest, wave
from array import array
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, mix window tests would be skipped")


def run(*a):
    subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)


def samples(path):
    with wave.open(str(path)) as w:
        assert w.getframerate() == 44100 and w.getnchannels() == 2
        a = array("h");a.frombytes(w.readframes(w.getnframes()))
    return a


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class MixWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="mw-"))
        run("-f", "lavfi", "-i", "color=c=black:s=64x36:r=5:d=30", "-f", "lavfi", "-i", "sine=frequency=300:duration=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.d / "v.mp4"))
        run("-f", "lavfi", "-i", "sine=frequency=700:duration=2", str(cls.d / "voice.wav"))
        cls.p = {"clips": [dict(path=str(cls.d / "v.mp4"), **{"in": 0., "out": 30.}, audio=True)], "layers": [], "size": "1280 × 720", "fps": 30, "source_gain": .25,
                 "audio": [dict(kind="audio", path=str(cls.d / "voice.wav"), start=s, end=s + 2.0, raw=2.0, gain=1., speed=1., pitch=False) for s in (3.0, 9.0, 11.5, 20.0)]}
        cls.full = cls.d / "full.wav"
        R.mix_audio(FF, cls.p, str(cls.full), 0., 30.)
        cls.fs = samples(cls.full)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def window(self, start, span):
        out = self.d / ("w%s.wav" % start)
        end = R.mix_audio(FF, self.p, str(out), start, span)
        self.assertAlmostEqual(end, start + span, places=3)
        w = samples(out)
        self.assertAlmostEqual(len(w) / 2 / 44100, span, delta=0.05)
        ref = self.fs[int(start * 44100) * 2: int(start * 44100) * 2 + len(w)]
        n = min(len(ref), len(w))
        diff = max(abs(a - b) for a, b in zip(ref[:n:7], w[:n:7]))
        return w, diff

    def test_window_matches_full_mix(self):
        for start, span in ((8.0, 6.0), (10.0, 4.0), (19.2, 5.0), (0.0, 5.0)):      # (10, 4): cat giua cau giong 9-11 va 11.5
            w, diff = self.window(start, span)
            self.assertLess(diff, 1500, (start, span, diff))
            self.assertGreater(max(abs(x) for x in w), 500)                          # co tieng that

    def test_partial_voice_is_trimmed_not_shifted(self):
        w, _ = self.window(10.0, 1.5)             # cau 9-11 con 1 giay: tieng 700 Hz phai co o ~1 giay dau
        first = w[: 44100 * 2 // 2]
        rest = w[44100 * 2 * 11 // 10:]
        self.assertGreater(max(abs(x) for x in first), 2000)
        self.assertLess(max(abs(x) for x in rest) , max(abs(x) for x in first))

    def test_far_start_not_slower(self):
        t0 = time.time();R.mix_audio(FF, self.p, str(self.d / "n.wav"), 0., 8.);near = time.time() - t0
        t0 = time.time();R.mix_audio(FF, self.p, str(self.d / "f.wav"), 21., 8.);far = time.time() - t0
        self.assertLess(far, near * 3 + 2.0)


if __name__ == "__main__":
    unittest.main()
