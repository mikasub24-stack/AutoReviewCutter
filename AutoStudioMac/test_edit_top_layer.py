# -*- coding: utf-8 -*-
"""Thu tu chong lop khop 1:1 giua khung xem va ban xuat: anh / video «trên phụ đề» (top=True) chong SAU lop chu (ASS); mac dinh duoi chu.
Kem: tien trinh con an tren Windows (hidewin) va kiem tra tuong thich sau khi giai nen ban cap nhat."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R
import hidewin
from selfupdate import core as U

FF = shutil.which("ffmpeg")


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class TopLayer(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="top-"))
        R.SIZES.setdefault("640 × 360", (640, 360))
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=2:r=30", "-pix_fmt", "yuv420p", str(self.d / "bg.mp4")], check=True)
        Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(self.d / "logo.png")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def graph(self, top):
        img = dict(kind="image", path=str(self.d / "logo.png"), start=0, end=2, x=.5, y=.5, w=.2, h=.2)
        if top:
            img["top"] = True
        txt = dict(kind="text", text="Phụ đề", start=0, end=2, x=.5, y=.5, size=.06, font="Arial", look=R.LOOKS[0])
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 2.}, max=2., audio=False)], audio=[], layers=[img, txt],
                 size="640 × 360", fps=30, source_gain=0)
        R.build(FF, p, self.d, "cpu", self.d / "o.mp4")
        g = (self.d / "graph.txt").read_text(encoding="utf-8")
        return g.index("ass="), g.index("overlay=x=")

    def test_default_image_is_under_the_subtitles(self):
        ass, ov = self.graph(False)
        self.assertLess(ov, ass)

    def test_top_image_is_over_the_subtitles(self):
        ass, ov = self.graph(True)
        self.assertGreater(ov, ass)


class HiddenProcesses(unittest.TestCase):
    def test_flags(self):
        self.assertEqual(hidewin.flags_for(0), hidewin.CREATE_NO_WINDOW)
        self.assertEqual(hidewin.flags_for(None), hidewin.CREATE_NO_WINDOW)
        self.assertEqual(hidewin.flags_for(0x200), 0x200 | hidewin.CREATE_NO_WINDOW)
        self.assertEqual(hidewin.flags_for(hidewin.CREATE_NEW_CONSOLE), hidewin.CREATE_NEW_CONSOLE)     # nguoi goi muon console rieng: giu
        self.assertEqual(hidewin.flags_for(hidewin.DETACHED_PROCESS), hidewin.DETACHED_PROCESS)

    @unittest.skipUnless(os.name == "nt", "chi Windows")
    def test_installed_on_windows_hides_console_children(self):
        src = Path(os.path.dirname(os.path.abspath(__file__)), "app.py").read_text(encoding="utf-8")
        self.assertIn("hidewin.install()", src[:600])                 # app.py va ngay dau, truoc moi tien trinh con
        hidewin.install()
        self.assertTrue(getattr(subprocess.Popen.__init__, "_hidewin", False))
        r = subprocess.run(["cmd", "/c", "exit", "0"], capture_output=True)
        self.assertEqual(r.returncode, 0)


class UpdateCompat(unittest.TestCase):
    def test_compat_checks(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(U.UpdateError):
                U.check_compat(d, windows=True, machine="AMD64", release="10")
            Path(d, U.exe_name()).write_bytes(b"x" * 4096)
            os.makedirs(os.path.join(d, "_internal"))
            with self.assertRaises(U.UpdateError):                                   # thieu python3xx.dll
                U.check_compat(d, windows=True, machine="AMD64", release="10")
            Path(d, "_internal", "python311.dll").write_bytes(b"x")
            self.assertTrue(U.check_compat(d, windows=True, machine="AMD64", release="10"))
            with self.assertRaises(U.UpdateError):
                U.check_compat(d, windows=True, machine="x86", release="10")
            with self.assertRaises(U.UpdateError):
                U.check_compat(d, windows=True, machine="AMD64", release="7")


if __name__ == "__main__":
    unittest.main()
