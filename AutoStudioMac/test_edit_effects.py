"""Kiem tra hieu ung nhan dan (vao / lap / ra) bang render ffmpeg that, doc diem anh tung khung."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not (FF):
    raise RuntimeError("CI: ffmpeg/ffprobe not found on PATH, render tests would be skipped")


def bright_box(png, thr=200):
    im = Image.open(png).convert("L").point(lambda v: 255 if v > thr else 0)
    return im.getbbox()


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Effects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="fx-"))
        d = cls.d
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x101010:s=1280x720:d=5:r=30", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "5",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", str(d / "bg.mp4")], check=True)
        Image.new("RGBA", (200, 200), (255, 255, 255, 255)).save(d / "sq.png")
        frames = []
        for c in ((255, 255, 255, 255), (16, 16, 16, 255)):
            frames.append(Image.new("RGBA", (120, 120), c))
        frames[0].save(d / "blink.gif", save_all=True, append_images=frames[1:], duration=200, loop=0)

    def render(self, name, **anim):
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 5.}, max=5., audio=False)], audio=[], size="1280 × 720", fps=30, source_gain=0,
                 layers=[dict(kind="image", path=str(self.d / "sq.png"), start=1., end=4., x=.5, y=.5, w=.2, h=.2, **anim)])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def frame(self, mp4, t):
        f = self.d / ("f%s_%.2f.png" % (mp4.stem, t))
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(mp4), "-frames:v", "1", str(f)], check=True)
        return f

    def test_static_unchanged(self):
        m = self.render("static")
        self.assertIsNone(bright_box(self.frame(m, .5)))
        b = bright_box(self.frame(m, 2))
        self.assertTrue(b and abs((b[0] + b[2]) / 2 - 640) < 6 and abs((b[1] + b[3]) / 2 - 360) < 6, b)
        self.assertIsNone(bright_box(self.frame(m, 4.5)))

    def test_slide_in_left(self):
        m = self.render("slide", anim_in="Trượt từ trái")
        self.assertIsNone(bright_box(self.frame(m, .5)))
        early = bright_box(self.frame(m, 1.1))
        late = bright_box(self.frame(m, 2.0))
        self.assertTrue(late and abs((late[0] + late[2]) / 2 - 640) < 6, late)
        self.assertTrue(early is None or (early[0] + early[2]) / 2 < 600, early)

    def test_pop_grows(self):
        m = self.render("pop", anim_in="Bật nảy")
        small = bright_box(self.frame(m, 1.08))
        full = bright_box(self.frame(m, 2.0))
        self.assertTrue(full and (full[2] - full[0]) >= 140, full)
        self.assertTrue(small is None or (small[2] - small[0]) < (full[2] - full[0]) * .8, (small, full))

    def test_fade_in_out(self):
        m = self.render("fade", anim_in="Mờ dần", anim_out="Mờ dần")
        a = Image.open(self.frame(m, 1.06)).convert("L").getpixel((640, 360))
        mid = Image.open(self.frame(m, 2.5)).convert("L").getpixel((640, 360))
        z = Image.open(self.frame(m, 3.95)).convert("L").getpixel((640, 360))
        self.assertGreater(mid, 230)
        self.assertLess(a, 190)
        self.assertLess(z, 200)

    def test_pulse_changes_size(self):
        m = self.render("pulse", anim_loop="Nhịp đập")
        w = [(lambda b: b[2] - b[0])(bright_box(self.frame(m, t))) for t in (1.5, 1.65, 1.8, 1.95)]
        self.assertGreater(max(w) - min(w), 6, w)

    def test_wiggle_rotates(self):
        m = self.render("wig", anim_loop="Lắc lư")
        w = [(lambda b: b[2] - b[0])(bright_box(self.frame(m, t))) for t in (1.5, 1.6, 1.7, 1.8, 1.9)]
        self.assertGreater(max(w) - min(w), 4, w)

    def test_bounce_moves_vertically(self):
        m = self.render("bnc", anim_loop="Nảy lên xuống")
        c = [(lambda b: (b[1] + b[3]) / 2)(bright_box(self.frame(m, t))) for t in (1.4, 1.55, 1.7, 1.85)]
        self.assertGreater(max(c) - min(c), 6, c)

    def test_exit_shrink(self):
        m = self.render("shr", anim_out="Thu nhỏ")
        full = bright_box(self.frame(m, 2.5))
        end = bright_box(self.frame(m, 3.93))
        self.assertTrue(end is None or (end[2] - end[0]) < (full[2] - full[0]) * .6, (full, end))

    def test_spin_in_and_drop(self):
        for name, kw in (("spin", dict(anim_in="Xoay vào")), ("drop", dict(anim_in="Rơi từ trên")), ("right", dict(anim_in="Trượt từ phải")), ("bottom", dict(anim_in="Trượt từ dưới")),
                         ("float", dict(anim_loop="Bồng bềnh")), ("slow", dict(anim_loop="Xoay chậm")), ("blink", dict(anim_loop="Nhấp nháy")), ("down", dict(anim_out="Trượt xuống")),
                         ("combo", dict(anim_in="Bật nảy", anim_loop="Lắc lư", anim_out="Mờ dần"))):
            m = self.render(name, **kw)
            self.assertIsNotNone(bright_box(self.frame(m, 2.0)) or bright_box(self.frame(m, 2.2)) or bright_box(self.frame(m, 2.4)), name)

    def test_blink_toggles(self):
        m = self.render("bl2", anim_loop="Nhấp nháy")
        vals = [Image.open(self.frame(m, t)).convert("L").getpixel((640, 360)) for t in (1.9, 2.0, 2.1, 2.2, 2.3, 2.4)]
        self.assertGreater(max(vals) - min(vals), 100, vals)

    def test_gif_sticker_plays(self):
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 5.}, max=5., audio=False)], audio=[], size="1280 × 720", fps=30, source_gain=0,
                 layers=[dict(kind="image", path=str(self.d / "blink.gif"), start=1., end=4., x=.5, y=.5, w=.2, h=.2)])
        out = self.d / "gif.mp4"
        R.render(FF, p, out, auto=False)
        vals = [Image.open(self.frame(out, t)).convert("L").getpixel((640, 360)) for t in (1.1, 1.3, 1.5, 1.7, 2.1, 2.3)]
        self.assertGreater(max(vals) - min(vals), 100, vals)

    def test_jpg_png_webp_layers(self):
        for ext in (".jpg", ".jpeg", ".webp", ".bmp", ".tif"):
            f = self.d / ("pic" + ext)
            Image.new("RGB", (300, 200), (255, 255, 255)).save(f)
            p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 2.}, max=5., audio=False)], audio=[], size="1280 × 720", fps=30, source_gain=0,
                     layers=[dict(kind="image", path=str(f), start=0., end=2., x=.5, y=.5, w=.3, h=.3)])
            out = self.d / ("pic%s.mp4" % ext.strip("."))
            R.render(FF, p, out, auto=False)
            self.assertIsNotNone(bright_box(self.frame(out, 1.0)), ext)

    def render_text(self, name, **anim):
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 5.}, max=5., audio=False)], audio=[], size="1280 × 720", fps=30, source_gain=0,
                 layers=[dict(kind="text", text="HELLO", font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look="Chữ thường", start=1., end=4., x=.5, y=.5, size=.2, **anim)])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        return out

    def test_text_static_and_anims(self):
        m = self.render_text("tstatic")
        base = bright_box(self.frame(m, 2.0))
        self.assertTrue(base and (base[2] - base[0]) > 200, base)
        self.assertIsNone(bright_box(self.frame(m, .5)))
        pop = self.render_text("tpop", anim_in="Bật nảy")
        small = bright_box(self.frame(pop, 1.06))
        full = bright_box(self.frame(pop, 2.0))
        self.assertTrue(small is None or (small[2] - small[0]) < (full[2] - full[0]) * .7, (small, full))
        sl = self.render_text("tslide", anim_in="Trượt từ trái")
        e = bright_box(self.frame(sl, 1.05))
        self.assertTrue(e is None or (e[0] + e[2]) / 2 < 560, e)
        late = bright_box(self.frame(sl, 2.0))
        self.assertTrue(late and abs((late[0] + late[2]) / 2 - 640) < 20, late)
        for name, kw in (("tfade", dict(anim_in="Mờ dần", anim_out="Mờ dần")), ("tzoom", dict(anim_in="Phóng to", anim_out="Thu nhỏ")), ("tspin", dict(anim_in="Xoay vào")),
                         ("tpulse", dict(anim_loop="Nhịp đập")), ("twig", dict(anim_loop="Lắc lư")), ("tslow", dict(anim_loop="Xoay chậm")), ("tblink", dict(anim_loop="Nhấp nháy")),
                         ("tdrop", dict(anim_in="Rơi từ trên")), ("tbottom", dict(anim_in="Trượt từ dưới")), ("tright", dict(anim_in="Trượt từ phải"))):
            mm = self.render_text(name, **kw)
            self.assertTrue(bright_box(self.frame(mm, 2.0)) or bright_box(self.frame(mm, 2.2)) or bright_box(self.frame(mm, 2.4)), name)


if __name__ == "__main__":
    unittest.main()
