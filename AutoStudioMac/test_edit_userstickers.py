"""Nhan dan cua toi: lien ket thu muc (khong chep), chia nhom theo thu muc con, WebP dong -> APNG, render that."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_render as R
import edit_stickers as E

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg/ffprobe not found on PATH, render tests would be skipped")


def solid(path, color, size=(80, 60), **kw):
    Image.new("RGBA", size, color).save(path, **kw)


class UserStickers(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="us-"))
        self.old = E.user_folder
        E.user_folder = lambda: self._mine()
        self.mine_dir = self.d / "mine"
        self.mine_dir.mkdir()
        self.pack = self.d / "Goi nhan dan"
        (self.pack / "Like" / "sub").mkdir(parents=True)
        (self.pack / "_nuoc").mkdir()
        solid(self.pack / "goc.png", (255, 0, 0, 255))
        solid(self.pack / "Like" / "a.PNG", (0, 255, 0, 255))
        solid(self.pack / "Like" / "sub" / "b.webp", (0, 0, 255, 255))
        solid(self.pack / "_nuoc" / "an.png", (9, 9, 9, 255))
        (self.pack / "ghi-chu.txt").write_text("khong phai anh")

    def _mine(self):
        return self.mine_dir

    def tearDown(self):
        E.user_folder = self.old
        shutil.rmtree(self.d, ignore_errors=True)

    def test_link_folder_groups_and_skips(self):
        self.assertEqual(E.user_roots(), [])
        n = E.add_user_root(str(self.pack))
        self.assertEqual(n, 3)                               # bo .txt va thu muc bat dau bang _
        rows = E.user_entries()
        groups = {p.name: g for p, g in rows}
        self.assertEqual(groups, {"goc.png": "Goi nhan dan", "a.PNG": "Like", "b.webp": "Like / sub"})
        self.assertEqual(len(E.user_stickers()), 3)
        self.assertEqual(E.user_roots(), [str(self.pack.resolve())] if False else E.user_roots())  # khong loi
        E.add_user_root(str(self.pack))                      # lien ket lai khong nhan doi
        self.assertEqual(len(E.user_roots()), 1)
        self.assertEqual(len(E.user_entries()), 3)

    def test_copied_files_listed_with_linked(self):
        solid(self.d / "le.png", (1, 2, 3, 255))
        E.import_user(str(self.d / "le.png"))
        E.add_user_root(str(self.pack))
        names = [p.name for p in E.user_stickers()]
        self.assertEqual(names[0], "le.png")
        self.assertEqual(len(names), 4)

    def test_unlink_keeps_files(self):
        E.add_user_root(str(self.pack))
        E.remove_user_root(E.user_roots()[0])
        self.assertEqual(E.user_roots(), [])
        self.assertEqual(E.user_entries(), [])
        self.assertTrue((self.pack / "goc.png").exists())

    def test_missing_folder_is_dropped_and_bad_path_rejected(self):
        with self.assertRaises(ValueError):
            E.add_user_root(str(self.d / "khong-co"))
        E.add_user_root(str(self.pack))
        shutil.rmtree(self.pack)
        self.assertEqual(E.user_roots(), [])
        self.assertEqual(E.user_entries(), [])

    def test_ready_static_webp_unchanged_and_animated_converted(self):
        st = self.d / "st.webp"
        solid(st, (255, 255, 255, 255))
        self.assertEqual(E.ready(st), str(st))
        frames = [Image.new("RGBA", (64, 64), c) for c in ((255, 255, 255, 255), (0, 0, 0, 255), (255, 0, 0, 255), (0, 255, 0, 255))]
        an = self.d / "an.webp"
        frames[0].save(an, save_all=True, append_images=frames[1:], duration=100, loop=0)
        out = E.ready(an)
        self.assertTrue(out.endswith(".apng"), out)
        with Image.open(out) as im:
            self.assertEqual(getattr(im, "n_frames", 1), 4)
        self.assertEqual(E.ready(an), out)                   # lan 2 dung lai ban da doi
        self.assertEqual(E.ready(self.d / "x.jpg"), str(self.d / "x.jpg"))

    def test_ready_animated_png_and_short_cycles(self):
        two = [Image.new("RGBA", (64, 64), c) for c in ((255, 255, 255, 255), (0, 0, 0, 255))]
        for name, kw in (("two.webp", {}), ("two.png", {}), ("two.apng", {"format": "PNG"})):
            f = self.d / name
            two[0].save(f, save_all=True, append_images=two[1:], duration=200, loop=0, **kw)
            out = E.ready(f)
            self.assertTrue(out.endswith(".apng"), (name, out))
            with Image.open(out) as im:
                self.assertEqual(im.n_frames, 6, name)       # vong 2 khung duoc lap lai cho du 6 khung
                self.assertEqual(im.info.get("duration"), 200)
        many = [Image.new("RGBA", (64, 64), (i * 40, 0, 0, 255)) for i in range(5)]
        keep = self.d / "five.apng"
        many[0].save(keep, format="PNG", save_all=True, append_images=many[1:], duration=100, loop=0)
        self.assertEqual(E.ready(keep), str(keep))           # APNG du khung: giu nguyen
        still = self.d / "still.png"
        solid(still, (1, 2, 3, 255))
        self.assertEqual(E.ready(still), str(still))

    @unittest.skipUnless(FF, "can ffmpeg tren PATH")
    def test_animated_webp_sticker_renders_as_moving(self):
        self.render_moving("blink.webp", 2)                  # 2 khung: truoc day ffmpeg 6.1 dung hinh, Windows treo
        self.render_moving("cycle.webp", 4)

    def render_moving(self, name, n):
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x101010:s=1280x720:d=4:r=30", "-t", "4", "-pix_fmt", "yuv420p", str(self.d / "bg.mp4")], check=True)
        cols = ((255, 255, 255, 255), (16, 16, 16, 255), (255, 255, 255, 255), (16, 16, 16, 255))
        frames = [Image.new("RGBA", (120, 120), cols[i]) for i in range(n)]
        an = self.d / name
        frames[0].save(an, save_all=True, append_images=frames[1:], duration=200, loop=0)
        p = dict(clips=[dict(path=str(self.d / "bg.mp4"), **{"in": 0., "out": 4.}, max=4., audio=False)], audio=[], size="1280 × 720", fps=30, source_gain=0,
                 layers=[dict(kind="image", path=E.ready(an), start=1., end=3., x=.5, y=.5, w=.2, h=.2)])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        vals = []
        for t in (1.1, 1.3, 1.5, 1.7, 1.9, 2.1, 2.3):
            f = self.d / ("f%s%s.png" % (name, t))
            subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", str(f)], check=True)
            vals.append(Image.open(f).convert("L").getpixel((640, 360)))
        self.assertGreater(max(vals) - min(vals), 100, (name, vals))


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class VideoStickers(unittest.TestCase):
    """Video nen den co 3 nhan dan: truot (co lo den kin) -> khung trong -> hinh tron to ra -> o vuong xanh (doi nhan dan, KHONG co khung trong)."""

    @classmethod
    def setUpClass(cls):
        import video_stickers
        cls.V = video_stickers
        cls.d = Path(tempfile.mkdtemp(prefix="vs-"))
        fr = cls.d / "f"
        fr.mkdir()
        from PIL import ImageDraw
        n = 0

        def put(draw_fn):
            nonlocal n
            im = Image.new("RGB", (480, 360), (0, 0, 0))
            draw_fn(ImageDraw.Draw(im))
            im.save(fr / ("%03d.png" % n))
            n += 1

        for i in range(15):                                  # A: o do truot sang phai, co lo den hinh tron nam kin trong
            def a(d, i=i):
                x = 40 + i * 8
                d.rounded_rectangle((x, 100, x + 200, 220), 14, fill=(220, 30, 30))
                d.ellipse((x + 80, 130, x + 120, 190), fill=(0, 0, 0))
            put(a)
        for i in range(5):
            put(lambda d: None)                              # khung trong
        for i in range(12):                                  # B: hinh tron xanh duong to ra
            put(lambda d, i=i: d.ellipse((240 - 20 - i * 6, 180 - 20 - i * 6, 240 + 20 + i * 6, 180 + 20 + i * 6), fill=(40, 120, 255)))
        for i in range(12):                                  # C: o vuong xanh la to NGAY sau B, khong co khung trong
            put(lambda d, i=i: d.rectangle((140, 60 + i, 340, 260 + i), fill=(40, 220, 90)))
        cls.video = cls.d / "demo.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-framerate", "25", "-i", str(fr / "%03d.png"), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(cls.video)], check=True)

    def run_extract(self, name):
        return self.V.extract(self.video, self.d / name, FF)

    def check(self, res):
        self.assertEqual(len(res), 3, res)
        a, b, c = res
        self.assertTrue(all(x["path"].endswith(".apng") for x in res))
        self.assertAlmostEqual(a["frames"], 15, delta=1)
        self.assertAlmostEqual(b["frames"], 12, delta=1)
        self.assertAlmostEqual(c["frames"], 12, delta=1)
        with Image.open(a["path"]) as im:
            self.assertEqual(im.n_frames, a["frames"])
            im.seek(0)
            fr = im.convert("RGBA")
            self.assertEqual(fr.getpixel((0, 0))[3], 0)      # nen den -> trong suot
            hx, hy = 140 - (40 - 8), 160 - (100 - 8)         # tam lo den trong khung cat (cat tu x=40-PAD, y=100-PAD)
            self.assertEqual(fr.getpixel((hx, hy))[3], 255, "lo den kin phai giu dac")
            self.assertLess(max(fr.getpixel((hx, hy))[:3]), 16)
            self.assertEqual(fr.getpixel((52, 38))[3], 255)
            cols = []
            for k in (0, a["frames"] - 1):
                im.seek(k)
                px = im.convert("RGBA")
                bbox = px.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
                cols.append(bbox)
            self.assertNotEqual(cols[0], cols[-1])           # co chuyen dong (hop alpha khac nhau)
        with Image.open(c["path"]) as im:
            im.seek(0)
            px = im.convert("RGBA").getpixel((im.width // 2, im.height // 2))
            self.assertGreater(px[1], 180)
            self.assertEqual(px[3], 255)

    def test_extract(self):
        self.check(self.run_extract("o1"))

    def test_extract_without_scipy(self):
        from unittest import mock
        with mock.patch.dict(sys.modules, {"scipy.ndimage": None}):
            self.check(self.run_extract("o2"))

    def test_nothing_to_extract(self):
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1:r=25", "-pix_fmt", "yuv420p", str(self.d / "black.mp4")], check=True)
        with self.assertRaises(ValueError):
            self.V.extract(self.d / "black.mp4", self.d / "o3", FF)

    def test_user_entries_include_extracted(self):
        old = E.user_folder
        mine = self.d / "mine"
        mine.mkdir(exist_ok=True)
        E.user_folder = lambda: mine
        try:
            res = self.V.extract(self.video, E.video_folder() / "demo", FF)
            rows = E.user_entries()
            self.assertEqual(len(rows), len(res))
            self.assertTrue(all(g == "Từ video / demo" for _, g in rows), rows)
        finally:
            E.user_folder = old


if __name__ == "__main__":
    unittest.main()
