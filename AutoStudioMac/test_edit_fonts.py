"""Font dam / vua trong Edit: file tinh co du dau tieng Viet va libass chon dung do dam khi xuat."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH")

try:
    import fontTools  # noqa: F401
    HAS_FT = True
except ImportError:
    HAS_FT = False

NEW = ("Montserrat Bold", "Montserrat ExtraBold", "Oswald Bold", "Barlow Bold", "Paytone One", "Baloo 2 ExtraBold", "Grandstander ExtraBold")
TEXT = "Xin chào các bạn ếữặỗờƠơƯưĐđẳẵ ẤẬỆỔỜỨỰ"


class FontFiles(unittest.TestCase):
    def test_registered_and_present(self):
        have = R.bundled_fonts()
        for n in ("Montserrat", "Nunito", "Oswald", "Anton", "Bangers") + NEW:
            self.assertIn(n, have, n)

    @unittest.skipUnless(HAS_FT, "can fonttools")
    def test_vietnamese_coverage(self):
        from fontTools.ttLib import TTFont
        for n in ("Montserrat", "Montserrat Bold", "Montserrat ExtraBold", "Oswald", "Oswald Bold", "Barlow Bold", "Anton", "Bangers", "Nunito", "Paytone One", "Baloo 2 ExtraBold", "Grandstander ExtraBold"):
            cmap = TTFont(str(R.bundled_fonts()[n])).getBestCmap()
            miss = [c for c in set(TEXT) if c != " " and ord(c) not in cmap]
            if n == "Bangers":
                continue                                           # Bangers la font trang tri, khong bat buoc du dau
            self.assertEqual(miss, [], n)

    @unittest.skipUnless(HAS_FT, "can fonttools")
    def test_static_files_are_not_variable_and_weights_match(self):
        from fontTools.ttLib import TTFont
        want = {"Montserrat": 400, "Montserrat Bold": 700, "Montserrat ExtraBold": 800, "Oswald Bold": 700, "Nunito": 400, "Baloo 2 ExtraBold": 800, "Grandstander ExtraBold": 800}
        for n, w in want.items():
            f = TTFont(str(R.bundled_fonts()[n]))
            self.assertNotIn("fvar", f, n)
            self.assertEqual(f["OS/2"].usWeightClass, w, n)
            self.assertEqual(f["name"].getDebugName(1), n, n)

    @unittest.skipUnless(HAS_FT, "can fonttools")
    def test_barlow_bold_is_a_real_static_bold(self):
        from fontTools.ttLib import TTFont
        f = TTFont(str(R.bundled_fonts()["Barlow Bold"]))
        self.assertNotIn("fvar", f)
        self.assertEqual(f["OS/2"].usWeightClass, 700)
        self.assertEqual((f["name"].getDebugName(1), f["name"].getDebugName(2)), ("Barlow", "Bold"))
        reg = TTFont(str(R.bundled_fonts()["Barlow"]))
        self.assertGreater(f["hmtx"]["a"][0] * reg["head"].unitsPerEm, 0)
        self.assertNotEqual(f["hmtx"]["m"][0] / f["head"].unitsPerEm, reg["hmtx"]["m"][0] / reg["head"].unitsPerEm)   # chữ đậm rộng hơn chữ thường


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Weights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="fw-"))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1280x360:d=2:r=30", "-pix_fmt", "yuv420p", str(cls.d / "bg.mp4")], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def ink(self, font, text="HELLO"):
        R.SIZES["1280 × 360"] = (1280, 360)
        layer = dict(kind="text", text=text, font=font, font_file="@" + font, look="Chữ thường", start=0., end=2., x=.5, y=.5, size=.5)
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 2.}, max=2., audio=False)], audio=[], size="1280 × 360", fps=30, source_gain=0, layers=[layer])
        name = font.replace(" ", "_")
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        png = self.d / (name + ".png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1", "-i", str(out), "-frames:v", "1", str(png)], check=True)
        return sum(1 for v in Image.open(png).convert("L").getdata() if v > 160)

    def test_weights_render_heavier(self):
        reg, bold, xbold = self.ink("Montserrat"), self.ink("Montserrat Bold"), self.ink("Montserrat ExtraBold")
        self.assertGreater(reg, 500, "chu phai hien ra")
        self.assertGreater(bold, reg * 1.12)
        self.assertGreater(xbold, bold * 1.05)
        osw, oswb = self.ink("Oswald"), self.ink("Oswald Bold")
        self.assertGreater(oswb, osw * 1.12)

    def test_vietnamese_text_renders_with_new_fonts(self):
        for n in NEW:
            self.assertGreater(self.ink(n, "Xin chào Việt Nam ếữặ"), 500, n)


if __name__ == "__main__":
    unittest.main()
