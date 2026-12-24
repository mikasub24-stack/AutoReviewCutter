"""Cong cu clip 2.6.37 (tab Edit): cat khung, giam on, chong rung, xoa nen mau, kho am thanh, chu chay doc / lat / to mau."""
import os, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import numpy as np
import edit_render as R
import edit_sfx as S

FF = shutil.which("ffmpeg")


class Filters(unittest.TestCase):
    def test_crop(self):
        self.assertEqual(R.crop_filter({}), "")
        self.assertEqual(R.crop_filter(dict(crop=[0, 0, 0, 0])), "")
        f = R.crop_filter(dict(crop=[.1, .2, .1, 0]))
        self.assertTrue(f.startswith("crop=") and f.endswith(","), f)
        self.assertEqual(R.clip_crop(dict(crop=[.9, 0, 0, 0]))[0], .45)
        im = Image.new("RGB", (200, 100))
        self.assertEqual(R.crop_image(im, dict(crop=[.25, .1, .25, .1])).size, (100, 80))

    def test_flags(self):
        self.assertEqual(R.denoise_chain({}), "")
        self.assertIn("afftdn", R.denoise_chain(dict(dn=True)))
        self.assertEqual(R.stab_filter({}), "")
        self.assertIn("deshake", R.stab_filter(dict(stab=True)))
        self.assertEqual(R.stab_filter(dict(stab=True, gap=True)), "")

    def test_chroma(self):
        self.assertEqual(R.chroma_filter({}), "")
        self.assertIn("chromakey=0x00FF00", R.chroma_filter(dict(ck="Xanh lá")))
        im = Image.new("RGB", (40, 20), (0, 255, 0))
        im.paste((200, 30, 40), (20, 0, 40, 20))
        a = np.asarray(R.chroma_key(im.convert("RGBA"), dict(ck="Xanh lá")))[:, :, 3]
        self.assertLess(a[:, :20].max(), 10)
        self.assertGreater(a[:, 20:].min(), 245)

    def test_marquee_and_new_anims(self):
        o = dict(text="Xin chào", size=.05, x=.5, y=.5, start=0, end=4)
        (x0, y0), (x1, y1) = R.marquee_xy(o, 160, 90, 320, 180, 20, "Chạy dọc lên")
        self.assertGreater(y0, 180)
        self.assertLess(y1, 0)
        self.assertEqual(x0, x1)
        for k in ("Lật từng chữ", "Nhòe từng từ", "Tô màu chạy", "Chạy dọc xuống"):
            self.assertTrue(k in R.TEXT_ENTER or k in R.TEXT_LOOP, k)


class Sfx(unittest.TestCase):
    def test_all_sounds(self):
        self.assertGreaterEqual(len(S.SOUNDS), 20)
        for key, name, _ in S.SOUNDS:
            p = S.path(key)
            with wave.open(p) as w:
                self.assertEqual((w.getnchannels(), w.getframerate()), (2, 48000), name)
                n = w.getnframes()
                self.assertGreater(n, 1000, name)
                data = np.frombuffer(w.readframes(n), dtype="<i2")
            self.assertGreater(np.abs(data).max(), 20000, name)
            self.assertLessEqual(np.abs(data).max(), 32767, name)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Separate(unittest.TestCase):
    def test_two_stems_add_back_to_the_source(self):
        import edit_separate as SEP
        if not SEP.available():
            self.skipTest("thieu mo hinh")
        d = Path(tempfile.mkdtemp(prefix="sep-"))
        try:
            src = d / "mix.wav"
            subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=220:d=30", "-f", "lavfi", "-i", "anoisesrc=d=30:a=0.05",
                            "-filter_complex", "[0][1]amix=inputs=2,aformat=channel_layouts=stereo", str(src)], check=True)
            got = SEP.separate(FF, src, d / "v.wav", d / "m.wav")
            self.assertAlmostEqual(got, 30., delta=.05)
            rd = lambda p: np.frombuffer(wave.open(str(p)).readframes(10 ** 8), "<i2").reshape(-1, 2) / 32767.
            v, m = rd(d / "v.wav"), rd(d / "m.wav")
            o = np.frombuffer(subprocess.run([FF, "-loglevel", "error", "-i", str(src), "-ac", "2", "-ar", "44100", "-f", "f32le", "-"],
                                             capture_output=True, check=True).stdout, "<f4").reshape(-1, 2)
            n = min(len(o), len(v))
            self.assertEqual(len(v), len(o))
            self.assertLess(np.abs(v[:n] + m[:n] - o[:n]).max(), 1e-3)     # giong + nhac = tieng goc (khong mat doan noi)
        finally:
            shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="clip-tools-"))
        R.SIZES["320 × 180"] = (320, 180)
        im = Image.new("RGB", (320, 180), (20, 40, 200))
        im.paste((250, 220, 20), (0, 0, 64, 180))
        cls.src = cls.d / "src.png"
        im.save(cls.src)
        cls.vid = cls.d / "v.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=2:r=25", "-f", "lavfi", "-i",
                        "sine=f=440:d=2", "-shortest", "-pix_fmt", "yuv420p", str(cls.vid)], check=True)
        cls.green = cls.d / "g.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x00FF00:s=160x90:d=2:r=25", "-vf",
                        "drawbox=x=60:y=30:w=40:h=30:c=red:t=fill", "-pix_fmt", "yuv420p", str(cls.green)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("320 × 180", None)

    def frame(self, video, at=1.):
        png = self.d / ("f%d.png" % abs(hash((str(video), at))))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "%.3f" % at, "-i", str(video), "-frames:v", "1", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB")).astype(int)

    def render(self, name, clip, layers=()):
        p = dict(clips=[clip], audio=[], size="320 × 180", fps=25, source_gain=1., layers=list(layers))
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def test_reverse_plays_backwards_with_sound(self):
        out = self.d / "rev.mkv"
        R.reverse_file(FF, self.vid, out, .2, 1.8, audio=True, piece=.5)
        info = R.probe(FF, out)
        self.assertAlmostEqual(info["dur"], 1.6, delta=.15)
        self.assertTrue(info["audio"])
        first = self.frame(out, .02)
        src_end = self.frame(self.vid, 1.76)
        src_start = self.frame(self.vid, .22)
        self.assertLess(np.abs(first - src_end).mean(), np.abs(first - src_start).mean())    # khung dau ban nguoc = khung cuoi doan goc

    def test_crop_removes_left_band(self):
        c = dict(path=str(self.src), **{"in": 0., "out": 2.}, max=2., audio=False, crop=[.25, 0, 0, 0], zoom=1.)
        f = self.frame(self.render("crop", c))
        self.assertLess(f[:, 100:220, 0].mean(), 120)          # dai vang ben trai da bi cat

    def test_stab_and_denoise_export(self):
        c = dict(path=str(self.vid), **{"in": 0., "out": 2.}, max=2., audio=True, stab=True, dn=True)
        out = self.render("stab", c)
        self.assertGreater(out.stat().st_size, 1000)

    def test_chroma_overlay(self):
        c = dict(path=str(self.src), **{"in": 0., "out": 2.}, max=2., audio=False)
        lay = dict(kind="video", path=str(self.green), start=0, end=2, x=.5, y=.5, w=.5, h=.5, **{"in": 0.}, max=2., audio=False, gain=0., ck="Xanh lá", ck_sim=.14)
        f = self.frame(self.render("ck", c, [lay]))
        g = f[60:70, 100:110]
        self.assertLess(g[:, :, 1].mean(), 150)                 # nen xanh la da bi xoa: thay nen xanh duong cua video chinh


if __name__ == "__main__":
    unittest.main()
