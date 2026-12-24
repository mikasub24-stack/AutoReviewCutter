"""Xoa nen nguoi (2.6.39): mo hinh chay ra mat na dung kich thuoc; video chong co mat na thi ban xuat chi con phan nguoi (alphamerge)."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import numpy as np
import edit_render as R

FF = shutil.which("ffmpeg")


class Model(unittest.TestCase):
    def test_mask_and_png(self):
        import edit_bgremove as B
        if not B.available():
            self.skipTest("thieu mo hinh")
        d = Path(tempfile.mkdtemp(prefix="bg-"))
        try:
            im = Image.new("RGB", (200, 120), (60, 120, 200)); im.save(d / "a.png")
            m = B.mask_array(np.asarray(im))
            self.assertEqual(m.shape, (320, 320))
            self.assertTrue(0 <= m.min() <= m.max() <= 1)
            B.remove_image(d / "a.png", d / "b.png")
            out = Image.open(d / "b.png")
            self.assertEqual((out.mode, out.size), ("RGBA", (200, 120)))
        finally:
            shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(FF, "can ffmpeg")
class Export(unittest.TestCase):
    def test_overlay_mask_hides_the_background(self):
        d = Path(tempfile.mkdtemp(prefix="bgx-"))
        R.SIZES["320 × 180"] = (320, 180)
        try:
            Image.new("RGB", (320, 180), (20, 30, 200)).save(d / "bg.png")
            subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=160x90:d=2:r=25", "-pix_fmt", "yuv420p", str(d / "v.mp4")], check=True)
            subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=128x72:d=2:r=25", "-vf",
                            "drawbox=x=0:y=0:w=64:h=72:color=white:t=fill", "-pix_fmt", "yuv420p", str(d / "m.mp4")], check=True)
            for kf in (None, [dict(t=0., x=.5, y=.5, w=.5, h=.5), dict(t=2., x=.5, y=.5, w=.5, h=.5)]):
                lay = dict(kind="video", path=str(d / "v.mp4"), start=0, end=2, x=.5, y=.5, w=.5, h=.5, **{"in": 0.}, max=2., audio=False, gain=0.,
                           bgmask=str(d / "m.mp4"), bgmask_in=0.)
                if kf:
                    lay["kf"] = kf
                c = dict(path=str(d / "bg.png"), **{"in": 0., "out": 2.}, max=3600., audio=False)
                p = dict(clips=[c], audio=[], layers=[lay], size="320 × 180", fps=25, source_gain=0)
                out = d / ("o%d.mp4" % bool(kf)); R.render(FF, p, out, auto=False)
                subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1", "-i", str(out), "-frames:v", "1", str(d / "f.png")], check=True)
                f = np.asarray(Image.open(d / "f.png").convert("RGB")).astype(int)
                left, right = f[80:100, 100:140], f[80:100, 180:220]
                self.assertGreater(left[:, :, 0].mean(), 150, kf)        # nua trai mat na trang: con video do
                self.assertLess(right[:, :, 0].mean(), 90, kf)           # nua phai mat na den: thay nen xanh phia sau
        finally:
            R.SIZES.pop("320 × 180", None)
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
