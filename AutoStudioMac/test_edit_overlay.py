# -*- coding: utf-8 -*-
"""Video chong (hinh trong hinh), tron tieng xem thu va kiem tra tep xuat."""
import os, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")


def run(*a):
    subprocess.run([FF, "-y", "-loglevel", "error", *a], check=True)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Overlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="ov-"))
        R.SIZES["640 × 360"] = (640, 360)
        run("-f", "lavfi", "-i", "color=c=black:s=640x360:d=4:r=30", "-pix_fmt", "yuv420p", str(cls.d / "bg.mp4"))
        run("-f", "lavfi", "-i", "color=c=red:s=320x180:d=3:r=30", "-f", "lavfi", "-i", "sine=frequency=500:duration=3",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", "-shortest", str(cls.d / "pip.mp4"))
        run("-f", "lavfi", "-i", "sine=frequency=300:duration=2", str(cls.d / "voice.wav"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def project(self, layers=(), audio=()):
        return dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 4.}, max=4., audio=False)], audio=list(audio),
                    size="640 × 360", fps=30, source_gain=0, layers=list(layers))

    def pip(self, **kw):
        return dict(kind="video", path=str(self.d / "pip.mp4"), start=1., end=3., x=.5, y=.5, w=.5, h=.5, **{"in": 0.}, max=3., audio=True, gain=0., **kw)

    def frame_red(self, video, t):
        png = self.d / ("f%s.png" % str(t).replace(".", "_"))
        run("-ss", str(t), "-i", str(video), "-frames:v", "1", str(png))
        r, g, b = Image.open(png).convert("RGB").getpixel((320, 180))
        return r > 150 and g < 90 and b < 90

    def test_video_overlay_only_inside_its_window(self):
        out = self.d / "pip_out.mp4"
        R.render(FF, self.project([self.pip()]), out, auto=False)
        self.assertFalse(self.frame_red(out, .4))          # truoc start: chi co nen den
        self.assertTrue(self.frame_red(out, 2.0))          # trong khoang: video do o giua
        self.assertFalse(self.frame_red(out, 3.6))         # sau end: het
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], 4., delta=.2)

    def test_video_overlay_sound_only_when_gain_positive(self):
        quiet = self.d / "pip_quiet.mp4"
        loud = self.d / "pip_loud.mp4"
        R.render(FF, self.project([self.pip()]), quiet, auto=False)
        R.render(FF, self.project([dict(self.pip(), gain=1.)]), loud, auto=False)
        self.assertEqual(R.check_output(FF, self.project([self.pip()]), quiet), [])        # khong ky vong tieng: on
        self.assertEqual(R.check_output(FF, self.project([dict(self.pip(), gain=1.)]), loud), [])
        self.assertTrue(R.expected_audible(self.project([dict(self.pip(), gain=1.)])))
        self.assertFalse(R.expected_audible(self.project([self.pip()])))

    def test_several_overlays_at_same_place(self):
        layers = [self.pip(), dict(self.pip(), start=1.5, end=3.5), dict(kind="image", path=str(self.d / "dot.png"), start=0., end=4., x=.5, y=.5, w=.1, h=.1)]
        Image.new("RGBA", (50, 50), (0, 255, 0, 255)).save(self.d / "dot.png")
        out = self.d / "many.mp4"
        R.render(FF, self.project(layers), out, auto=False)
        self.assertEqual(R.check_output(FF, self.project(layers), out), [])

    def test_mix_audio_window_and_silence(self):
        voice = dict(kind="audio", path=str(self.d / "voice.wav"), start=1., end=3., raw=2., gain=1, speed=1., pitch=False)
        p = self.project(audio=[voice])
        wav = self.d / "mix.wav"
        end = R.mix_audio(FF, p, wav, start=0., span=10.)
        self.assertAlmostEqual(end, 4., delta=.01)
        with wave.open(str(wav)) as w:
            self.assertAlmostEqual(w.getnframes() / w.getframerate(), 4., delta=.15)
            self.assertEqual(w.getnchannels(), 2)
        part = self.d / "mix_part.wav"
        R.mix_audio(FF, p, part, start=2., span=1.)         # tu giay 2, dai 1 giay: van con tieng giong (1..3)
        with wave.open(str(part)) as w:
            data = w.readframes(w.getnframes())
            self.assertAlmostEqual(w.getnframes() / w.getframerate(), 1., delta=.15)
        self.assertGreater(max(abs(int.from_bytes(data[i:i + 2], "little", signed=True)) for i in range(0, len(data), 400)), 1000)
        with self.assertRaises(ValueError):
            R.mix_audio(FF, self.project(), self.d / "none.wav")                       # khong co tieng nao

    def test_check_output_catches_missing_and_silent_audio(self):
        voice = dict(kind="audio", path=str(self.d / "voice.wav"), start=0., end=2., raw=2., gain=1, speed=1., pitch=False)
        p = self.project(audio=[voice])
        no_audio = self.d / "noaudio.mp4"
        run("-i", str(self.d / "bg.mp4"), "-an", "-c:v", "copy", str(no_audio))
        self.assertTrue(any("âm thanh" in x for x in R.check_output(FF, p, no_audio)))
        silent = self.d / "silent.mp4"
        run("-i", str(self.d / "bg.mp4"), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "copy", "-c:a", "aac", str(silent))
        self.assertTrue(any("im lặng" in x for x in R.check_output(FF, p, silent)))
        short = self.d / "short.mp4"
        run("-i", str(self.d / "bg.mp4"), "-t", "1", "-c:v", "libx264", str(short))
        self.assertTrue(any("Thời lượng" in x for x in R.check_output(FF, self.project(), short)))
        self.assertTrue(R.check_output(FF, p, self.d / "missing.mp4"))


if __name__ == "__main__":
    unittest.main()
