"""Hinh ve 2D cua Edit (edit_shapes.py): mau, kiem tra o nhap, ve, PNG cho ffmpeg, va xuat THAT bang ffmpeg."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_TMP = tempfile.mkdtemp(prefix="shp-dir-")
os.environ["AUTOSTUDIO_SHAPES_DIR"] = _TMP
import edit_shapes as S
import edit_render as R
from PIL import Image

FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")


def px(im, x, y):
    return im.getpixel((x, y))


class Pure(unittest.TestCase):
    def test_colours(self):
        self.assertEqual(S.color("Đỏ"), "#e53935")
        self.assertEqual(S.color("đỏ"), "#e53935")
        self.assertEqual(S.color("#FFF"), "#ffffff")
        self.assertEqual(S.color("12ab9c"), "#12ab9c")
        for none in ("", "Không", None, "none"):
            self.assertIsNone(S.color(none))
        for bad in ("xanh lam nhat", "#12", "#gggggg", "rgb(1,2,3)"):
            with self.assertRaises(ValueError):
                S.color(bad)
        self.assertEqual(S.color_label("#fdd835"), "Vàng")
        self.assertEqual(S.color_label(None), "Không")

    def test_every_shape_renders_to_exactly_the_box_and_is_visible(self):
        for name, t in S.SHAPES:
            im = S.render(S.new(t), 160, 100, 720)
            self.assertEqual((im.size, im.mode), ((160, 100), "RGBA"), name)
            self.assertGreater(im.getchannel("A").getbbox()[2], 10, name)           # co ve gi do

    def test_rect_ellipse_and_outline(self):
        rect = S.render({"t": "rect", "fill": "#00ff00"}, 80, 40, 720)
        self.assertEqual(px(rect, 0, 0), (0, 255, 0, 255))
        self.assertEqual(px(rect, 79, 39), (0, 255, 0, 255))
        ell = S.render({"t": "ellipse", "fill": "#0000ff", "line": "#ffffff", "lw": 4}, 100, 100, 100)
        self.assertEqual(px(ell, 0, 0)[3], 0)                                            # goc trong suot
        self.assertEqual(px(ell, 50, 50), (0, 0, 255, 255))
        self.assertTrue(all(c >= 250 for c in px(ell, 50, 1)[:3]), px(ell, 50, 1))      # vien trang ngoai cung (cho lech 1 muc do khu rang cua)
        hollow = S.render({"t": "rect", "line": "#ff0000", "lw": 5}, 100, 60, 100)
        self.assertEqual(px(hollow, 50, 30)[3], 0)                                        # chi vien: giua rong
        self.assertEqual(px(hollow, 2, 30)[:3], (255, 0, 0))

    def test_outline_width_follows_the_frame_height_not_the_shape(self):
        thin = S.render({"t": "rect", "line": "#ff0000", "lw": 1}, 400, 200, 1000)       # 1% x 1000 = 10 px
        wide = S.render({"t": "rect", "line": "#ff0000", "lw": 1}, 100, 50, 1000)         # van 10 px du hinh nho hon
        for im in (thin, wide):
            row = [px(im, x, im.height // 2)[3] for x in range(0, 20)]
            self.assertEqual(sum(1 for a in row if a > 200), 10, row)
        half = S.render({"t": "rect", "line": "#ff0000", "lw": 1}, 200, 100, 500)         # khung xem nho (500): 5 px
        self.assertEqual(sum(1 for x in range(20) if px(half, x, 50)[3] > 200), 5)

    def test_arrows_point_the_right_way_and_star_triangle_shapes(self):
        right = S.render(S.new("arrow_r"), 200, 100, 500)
        self.assertGreater(px(right, 195, 50)[3], 200)                                    # mui o ben phai
        self.assertEqual(px(right, 195, 5)[3], 0)
        self.assertGreater(px(right, 5, 50)[3], 200)
        up = S.render(S.new("arrow_u"), 100, 200, 500)
        self.assertGreater(px(up, 50, 4)[3], 200)
        self.assertEqual(px(up, 4, 4)[3], 0)
        left = S.render(S.new("arrow_l"), 200, 100, 500)
        self.assertGreater(px(left, 4, 50)[3], 200)
        down = S.render(S.new("arrow_d"), 100, 200, 500)
        self.assertGreater(px(down, 50, 196)[3], 200)
        tri = S.render(S.new("triangle"), 100, 100, 500)
        self.assertGreater(px(tri, 50, 3)[3], 200)
        self.assertEqual(px(tri, 3, 3)[3], 0)
        star = S.render(S.new("star"), 100, 100, 500)
        self.assertGreater(px(star, 50, 50)[3], 200)
        self.assertEqual(px(star, 3, 96)[3], 0)

    def test_line_thickness_and_colour(self):
        ln = S.render({"t": "line", "fill": "#ffff00", "lw": 2}, 300, 40, 1000)           # 2% x 1000 = 20 px
        col = [px(ln, 150, y)[3] for y in range(40)]
        self.assertEqual(sum(1 for a in col if a > 200), 20, col)
        self.assertEqual(px(ln, 150, 20)[:3], (255, 255, 0))

    def test_field_validation_and_round_trip(self):
        shape = S.new("round")
        values = S.field_values(shape)
        self.assertEqual(values["shp_t"], "Bo góc")
        back = S.apply_fields(shape, {"t": values["shp_t"], "fill": values["shp_fill"], "line": values["shp_line"], "lw": values["shp_lw"], "rad": values["shp_rad"]})
        self.assertEqual(back, shape)
        ok = S.apply_fields(shape, {"t": "Elip", "fill": "Không", "line": "#fff", "lw": "2,5", "rad": ""})
        self.assertEqual((ok["t"], ok.get("fill"), ok["line"], ok["lw"]), ("ellipse", None, "#ffffff", 2.5))
        for bad, msg in (({"t": "Rồng"}, "danh sách"), ({"t": "Elip", "fill": "Đỏ", "lw": "30"}, "Viền dày"), ({"t": "Elip", "fill": "Đỏ", "lw": "abc"}, "số"),
                         ({"t": "Elip", "fill": "Đỏ", "line": "mầu lạ"}, "Màu"), ({"t": "Elip", "fill": "Không", "line": "Không"}, "màu nền"),
                         ({"t": "Elip", "fill": "Không", "line": "Đỏ", "lw": "0"}, "màu nền"), ({"t": "Bo góc", "fill": "Đỏ", "rad": "150"}, "Bo góc")):
            with self.assertRaisesRegex(ValueError, msg):
                S.apply_fields(shape, dict({"t": "Elip", "fill": "Đỏ", "line": "Không", "lw": "1", "rad": "25"}, **bad))
        self.assertEqual(shape, S.new("round"))                                          # khong sua ban cu
        with self.assertRaises(ValueError):
            S.normalize({"t": "xx"})
        self.assertEqual(S.describe(shape), "Hình vẽ: Bo góc")

    def test_png_is_cached_by_content_and_sized_exactly(self):
        a = S.ready(S.new("rect"), 123, 77, 720)
        with Image.open(a) as im:
            self.assertEqual(im.size, (123, 77))
        self.assertEqual(a, S.ready(S.new("rect"), 123, 77, 720))                         # cung noi dung: cung tep
        self.assertNotEqual(a, S.ready(S.new("rect"), 124, 77, 720))
        self.assertNotEqual(a, S.ready({"t": "rect", "fill": "#00ff00", "lw": 1}, 123, 77, 720))
        self.assertTrue(a.startswith(_TMP))

    def test_materialize_resizes_to_the_export_box_and_leaves_other_layers(self):
        shape_layer = dict(kind="image", path="/old.png", shape=S.new("ellipse"), start=0, end=3, x=.5, y=.5, w=.25, h=.2)
        plain = dict(kind="image", path="/logo.png", start=0, end=3, x=.5, y=.5, w=.1, h=.1)
        blur = dict(kind="blur", start=0, end=3, x=.5, y=.5, w=.1, h=.1)
        out = S.materialize([shape_layer, plain, blur], 1280, 720, R.rect)
        ww, hh = R.rect(shape_layer, 1280, 720, False)[2:]
        with Image.open(out[0]["path"]) as im:
            self.assertEqual(im.size, (ww, hh))
        self.assertEqual((ww, hh), (320, 144))
        self.assertIs(out[1], plain)
        self.assertIs(out[2], blur)
        self.assertEqual(shape_layer["path"], "/old.png")                                # ban goc khong bi doi

    def test_preview_and_export_agree_on_proportions(self):
        layer = dict(kind="image", shape={"t": "rect", "line": "#ff0000", "lw": 1.5}, x=.5, y=.5, w=.4, h=.3)
        for fw, fh in ((1920, 1080), (640, 360)):
            ww, hh = R.rect(layer, fw, fh, False)[2:]
            im = S.render(layer["shape"], ww, hh, fh)
            thick = sum(1 for x in range(60) if im.getpixel((x, hh // 2))[3] > 200)
            self.assertAlmostEqual(thick / fh, .015, delta=.003)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="shp-"))
        R.SIZES["640 × 360"] = (640, 360)
        Image.new("RGB", (640, 360), (20, 40, 90)).save(cls.d / "bg.png")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)

    def frame(self, name, layers, at=1.0):
        clip = dict(path=str(self.d / "bg.png"), **{"in": 0., "out": 3.}, max=3., audio=False)
        p = dict(clips=[clip], audio=[], size="640 × 360", fps=25, source_gain=0, layers=layers)
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        png = self.d / (name + ".png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(at), "-i", str(out), "-frames:v", "1", str(png)], check=True)
        return Image.open(png).convert("RGB")

    @staticmethod
    def near(a, b, tol=14):
        return all(abs(x - y) <= tol for x, y in zip(a, b))

    def test_shapes_are_drawn_where_and_how_big_the_layer_says(self):
        layers = [dict(kind="image", path="/gone.png", shape={"t": "rect", "fill": "#00ff00", "lw": 1}, start=0, end=3, x=.25, y=.5, w=.3, h=.4),
                  dict(kind="image", path="/gone.png", shape={"t": "ellipse", "fill": "#ffff00", "lw": 1}, start=0, end=3, x=.75, y=.5, w=.3, h=.4)]
        im = self.frame("two", layers)                                                    # path cu da mat: materialize ve lai tu `shape`
        self.assertTrue(self.near(im.getpixel((160, 180)), (0, 255, 0)), im.getpixel((160, 180)))
        self.assertTrue(self.near(im.getpixel((480, 180)), (255, 255, 0)), im.getpixel((480, 180)))
        self.assertTrue(self.near(im.getpixel((120, 120)), (0, 255, 0)))                  # goc tren trai cua chu nhat (192 x 144 px)
        self.assertTrue(self.near(im.getpixel((385, 110)), (20, 40, 90)))                 # goc tren trai cua hop elip: nen, khong co hinh
        self.assertTrue(self.near(im.getpixel((20, 20)), (20, 40, 90)))

    def test_shape_follows_its_time_window_and_opacity(self):
        layer = dict(kind="image", path="/gone.png", shape={"t": "rect", "fill": "#ffffff", "lw": 1}, start=1.5, end=2.5, x=.5, y=.5, w=.5, h=.5, opacity=.5)
        before = self.frame("before", [layer], at=.5)
        during = self.frame("during", [layer], at=2.0)
        self.assertTrue(self.near(before.getpixel((320, 180)), (20, 40, 90)))
        mid = during.getpixel((320, 180))
        self.assertTrue(self.near(mid, (138, 148, 172), 20), mid)                        # 50% trang tren nen xanh

    def test_arrow_and_outline_on_export(self):
        layers = [dict(kind="image", path="/gone.png", shape={"t": "arrow_r", "fill": "#ff0000", "lw": 1}, start=0, end=3, x=.5, y=.5, w=.5, h=.25),
                  dict(kind="image", path="/gone.png", shape={"t": "rect", "line": "#ffffff", "lw": 2}, start=0, end=3, x=.5, y=.85, w=.5, h=.15)]
        im = self.frame("arrow", layers)
        self.assertTrue(self.near(im.getpixel((420, 180)), (255, 0, 0)))                  # than mui ten
        self.assertTrue(self.near(im.getpixel((470, 180)), (255, 0, 0)))                  # dau mui ten
        self.assertTrue(self.near(im.getpixel((470, 150)), (20, 40, 90), 40))             # ngoai than, ngoai dau: nen
        edge = [im.getpixel((x, 282)) for x in range(160, 480, 8)]                         # hop y .85 x 360 = 306, cao 54 px: mep tren o y 279
        self.assertTrue(any(self.near(c, (255, 255, 255)) for c in edge))                 # co vien trang o mep tren hop
        self.assertTrue(self.near(im.getpixel((320, 306)), (20, 40, 90), 30))             # giua rong

    def test_window_export_of_a_part_draws_the_shape_too(self):
        """Xuat song song / chia doan dung chung build(): hinh ve van hien o khoang giua clip."""
        layer = dict(kind="image", path="/gone.png", shape={"t": "rect", "fill": "#ff00ff", "lw": 1}, start=.5, end=2.8, x=.5, y=.5, w=.4, h=.4)
        clip = dict(path=str(self.d / "bg.png"), **{"in": 0., "out": 3.}, max=3., audio=False)
        p = dict(clips=[clip], audio=[], size="640 × 360", fps=25, source_gain=0, layers=[layer])
        out = self.d / "piece.mp4"
        cmd = R.build(FF, p, self.d, "x264", out, part="video", window=(1.0, 2.0))
        subprocess.run(cmd, cwd=self.d, check=True, capture_output=True)
        png = self.d / "piece.png"
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "0.4", "-i", str(out), "-frames:v", "1", str(png)], check=True)
        with Image.open(png) as im:
            self.assertTrue(self.near(im.convert("RGB").getpixel((320, 180)), (255, 0, 255)))


if __name__ == "__main__":
    unittest.main()
