"""Lam dep da: chi vung mau da sang / hong len, mau khac giu nguyen; ban xuat va khung xem cung huong."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import numpy as np
import edit_render as R

FF = shutil.which("ffmpeg")
SKIN, BLUE = (190, 140, 115), (40, 90, 200)


def picture():
    im = Image.new("RGB", (320, 180), BLUE)
    ImageDraw.Draw(im).rectangle((0, 0, 159, 179), fill=SKIN)
    return im


class Preview(unittest.TestCase):
    def test_only_skin_changes(self):
        im = picture()
        self.assertIs(R.skin_preview(im, {}), im)
        a = np.asarray(R.skin_preview(im, {"skw": 80, "skr": 40})).astype(int)
        self.assertGreater(a[90, 60, 0], SKIN[0] + 15)
        self.assertGreater(a[90, 60, 1], SKIN[1] + 10)
        self.assertLess(np.abs(a[90, 250] - BLUE).max(), 3)
        self.assertEqual(R.skin_filter({"gap": True, "sm": 50}), "")
        self.assertIn("bilateral", R.skin_filter({"sm": 50}))
        self.assertNotIn("lutrgb", R.skin_filter({"sm": 50}))


@unittest.skipUnless(FF, "can ffmpeg")
class Export(unittest.TestCase):
    def test_export_whitens_skin_only(self):
        d = Path(tempfile.mkdtemp(prefix="skin-"))
        R.SIZES["320 × 180"] = (320, 180)
        try:
            picture().save(d / "a.png")
            shots = []
            for n, extra in enumerate(({}, {"skw": 80, "skr": 40, "sm": 30})):
                c = dict(path=str(d / "a.png"), **{"in": 0., "out": 1.}, max=3600., audio=False, **extra)
                p = dict(clips=[c, dict(c)], audio=[], layers=[], size="320 × 180", fps=25, source_gain=0)        # hai clip: nhan trong do thi khong duoc trung
                out = d / ("o%d.mp4" % n)
                R.render(FF, p, out, auto=False)
                subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1.4", "-i", str(out), "-frames:v", "1", str(d / "f.png")], check=True)
                shots.append(np.asarray(Image.open(d / "f.png").convert("RGB")).astype(int))
            plain, pretty = shots
            self.assertGreater(pretty[90, 60, 0] - plain[90, 60, 0], 15)       # da sang len
            self.assertLess(np.abs(pretty[90, 250] - plain[90, 250]).max(), 6)  # mau xanh giu nguyen
        finally:
            R.SIZES.pop("320 × 180", None)
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
