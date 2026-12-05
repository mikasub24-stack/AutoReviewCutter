"""Do mo (opacity) cua chu va nhan dan/anh trong Edit: the ASS + ket qua render that."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")


class OpacityHelpers(unittest.TestCase):
    def test_opacity_clamps_and_defaults(self):
        self.assertEqual(R.opacity({}), 1.)
        self.assertEqual(R.opacity({"opacity": .5}), .5)
        self.assertEqual(R.opacity({"opacity": 0}), .1)
        self.assertEqual(R.opacity({"opacity": 7}), 1.)
        for bad in ("x", None, [1]):
            self.assertEqual(R.opacity({"opacity": bad}), 1.)

    def test_ass_alphas(self):
        self.assertIsNone(R.ass_alphas({}))
        self.assertEqual(R.ass_alphas({"opacity": .5}), (128, 128))               # bong khong co san: cung muc voi chu
        fill, shadow = R.ass_alphas({"opacity": .5}, 0x55)
        self.assertEqual(fill, 128)
        self.assertEqual(shadow, 170)                                             # bong vao tu 0x55 (85) roi nhan do ro: 255-(255-85)*.5

    def layer(self, **kw):
        return dict(kind="text", text="Xin chào", font="Arial", look="Bóng đổ", start=0., end=3., x=.5, y=.5, size=.1, **kw)

    def test_ass_has_alpha_tags_only_when_needed(self):
        plain = R.make_ass([self.layer()], 1280, 720)
        self.assertNotIn(r"\1a&H", plain)
        faded = R.make_ass([self.layer(opacity=.5)], 1280, 720)
        self.assertIn(r"\1a&H80&\3a&H80&\4a&H", faded)
        blink = R.make_ass([self.layer(opacity=.5, anim_loop="Nhấp nháy")], 1280, 720)
        self.assertIn(r"\t(", blink)
        self.assertNotIn(r"\alpha&H00&", blink)                                   # nhap nhay tra ve DUNG muc mo, khong ve ro han
        self.assertIn(r"\alpha&H00&", R.make_ass([self.layer(anim_loop="Nhấp nháy")], 1280, 720))   # khong dat do mo: giu hanh vi cu


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class OpacityRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="op-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=3:r=30", "-pix_fmt", "yuv420p", str(cls.d / "bg.mp4")], check=True)
        Image.new("RGBA", (200, 200), (255, 255, 255, 255)).save(cls.d / "sq.png")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def peak(self, layer, name):
        R.SIZES["640 × 360"] = (640, 360)
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 3.}, max=3., audio=False)], audio=[], size="640 × 360", fps=30, source_gain=0, layers=[layer])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        png = self.d / (name + ".png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1.5", "-i", str(out), "-frames:v", "1", str(png)], check=True)
        return max(Image.open(png).convert("L").getdata())

    def test_image_static_and_animated(self):
        base = dict(kind="image", path=str(self.d / "sq.png"), start=0., end=3., x=.5, y=.5, w=.4, h=.4)
        full = self.peak(base, "img_full")
        self.assertGreater(full, 225)
        half = self.peak(dict(base, opacity=.4), "img_40")
        self.assertAlmostEqual(half / full, .4, delta=.07)
        anim = self.peak(dict(base, opacity=.4, anim_in="Phóng to"), "img_40_anim")           # nhanh co hieu ung cung ap do mo
        self.assertAlmostEqual(anim / full, .4, delta=.07)

    def test_text(self):
        t = dict(kind="text", text="HELLO", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look="Chữ thường", start=0., end=3., x=.5, y=.5, size=.3)
        full = self.peak(t, "txt_full")
        self.assertGreater(full, 225)
        half = self.peak(dict(t, opacity=.4), "txt_40")
        self.assertAlmostEqual(half / full, .4, delta=.08)
        self.assertLess(self.peak(dict(t, opacity=.1), "txt_10"), full * .25)


if __name__ == "__main__":
    unittest.main()
