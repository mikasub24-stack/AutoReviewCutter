"""Khung hinh chinh (keyframe) kieu CapCut, 2.6.39: gia tri giua cac diem, ban xuat ffmpeg di dung theo diem (clip, anh chong, chu)."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import numpy as np
import edit_keyframes as KF
import edit_render as R

FF = shutil.which("ffmpeg")


class Values(unittest.TestCase):
    def test_linear_between_points_and_flat_outside(self):
        o = dict(kind="image", x=.5, kf=[dict(t=1., x=.2, y=.5, w=.2, h=.2), dict(t=3., x=.8, y=.5, w=.4, h=.4)])
        self.assertAlmostEqual(KF.value(o, "x", 0), .2)
        self.assertAlmostEqual(KF.value(o, "x", 2), .5)
        self.assertAlmostEqual(KF.value(o, "w", 2.5), .35)
        self.assertAlmostEqual(KF.value(o, "x", 9), .8)

    def test_expression_matches_value(self):
        o = dict(kind="image", kf=[dict(t=.5, x=.1, y=0, w=.2, h=.2), dict(t=1.5, x=.9, y=0, w=.2, h=.2), dict(t=2., x=.3, y=0, w=.2, h=.2)])
        e = KF.expr(o, "x", "T")
        py = e.replace("if(", "_if(").replace("lte(", "_lte(")
        for T in (0., .5, .9, 1.5, 1.7, 2., 3.):
            got = eval(py, {"_if": lambda c, a, b: a if c else b, "_lte": lambda a, b: a <= b, "T": T})
            self.assertAlmostEqual(got, KF.value(o, "x", T), places=5)

    def test_set_remove_shift(self):
        o = {}
        KF.set_key(o, 1., dict(x=.1)); KF.set_key(o, 2., dict(x=.2)); KF.set_key(o, 1.005, dict(x=.3))
        self.assertEqual([p["t"] for p in KF.points(o)], [1.005, 2.])
        KF.shift(o, 1.5)
        self.assertEqual([round(p["t"], 3) for p in KF.points(o)], [0., .5])
        KF.remove_key(o, 0.); KF.remove_key(o, .5)
        self.assertNotIn("kf", o)

    def test_cut_clip_keeps_points_in_place(self):
        c = dict(path="a.mp4", **{"in": 0., "out": 4.}, max=4., kf=[dict(t=1., zoom=1., ox=0, oy=0), dict(t=3., zoom=2., ox=0, oy=0)])
        clips, _, _ = R.cut_clip([c], 0, 2., "split", 25)
        self.assertEqual([p["t"] for p in KF.points(clips[1])], [0., 1.])
        self.assertEqual([p["t"] for p in KF.points(c)], [1., 3.])

    def test_text_becomes_one_ass_line_per_span(self):
        o = dict(kind="text", text="Chữ", start=0., end=3., x=.5, y=.5, size=.06, font="Be Vietnam Pro",
                 kf=[dict(t=0., x=.2, y=.5, size=.06), dict(t=2., x=.8, y=.5, size=.12)])
        ev = R.kf_text_events([o], 320, 180)
        self.assertEqual([(e["start"], e["end"]) for e in ev], [(0., 2.), (2., 3.)])
        ass = R.make_ass([o], 320, 180)
        self.assertIn(r"\move(64,90,256,90", ass)
        self.assertIn(r"\fscx100\fscy100\t(0,2000,\fscx200\fscy200)", ass)


@unittest.skipUnless(FF, "can ffmpeg")
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="kf-"))
        R.SIZES["320 × 180"] = (320, 180)
        bg = Image.new("RGB", (320, 180), (20, 30, 120))
        bg.paste((240, 220, 30), (150, 80, 170, 100))
        cls.bg = cls.d / "bg.png"; bg.save(cls.bg)
        sq = Image.new("RGB", (40, 40), (230, 30, 30)); cls.sq = cls.d / "sq.png"; sq.save(cls.sq)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("320 × 180", None)

    def frame(self, video, at):
        png = self.d / ("f%d.png" % abs(hash((str(video), at))))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "%.3f" % at, "-i", str(video), "-frames:v", "1", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB")).astype(int)

    def render(self, name, clips, layers=()):
        p = dict(clips=clips, audio=[], size="320 × 180", fps=25, source_gain=0, layers=list(layers))
        out = self.d / (name + ".mp4"); R.render(FF, p, out, auto=False); return out

    def test_clip_zoom_follows_points(self):
        c = dict(path=str(self.bg), **{"in": 0., "out": 2.}, max=3600., audio=False,
                 kf=[dict(t=0., zoom=1., ox=0., oy=0.), dict(t=2., zoom=3., ox=0., oy=0.)])
        out = self.render("zoom", [c])
        yellow = lambda f: int(((f[:, :, 0] > 180) & (f[:, :, 2] < 90)).sum())
        a, b = yellow(self.frame(out, .05)), yellow(self.frame(out, 1.9))
        self.assertGreater(b, a * 4)                            # o vang giua khung to dan theo diem (x3 -> dien tich ~x9)

    def test_overlay_moves_between_points(self):
        c = dict(path=str(self.bg), **{"in": 0., "out": 2.}, max=3600., audio=False)
        lay = dict(kind="image", path=str(self.sq), start=0., end=2., x=.5, y=.5, w=.1, h=.18,
                   kf=[dict(t=0., x=.2, y=.5, w=.1, h=.18), dict(t=2., x=.8, y=.5, w=.1, h=.18)])
        out = self.render("move", [c], [lay])
        def cx(f):
            m = (f[:, :, 0] > 180) & (f[:, :, 1] < 90) & (f[:, :, 2] < 90)
            return np.nonzero(m)[1].mean() / 320.
        self.assertAlmostEqual(cx(self.frame(out, .04)), .2, delta=.05)
        self.assertAlmostEqual(cx(self.frame(out, 1.0)), .5, delta=.05)
        self.assertAlmostEqual(cx(self.frame(out, 1.92)), .78, delta=.05)


if __name__ == "__main__":
    unittest.main()
