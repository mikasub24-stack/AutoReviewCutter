"""Ve 2D (2.6.27) voi Tk THAT: hinh moi, o chuyen mau, but ve tay bang chuot that tren khung xem, hoan tac, thoat bang Esc / Xong.
Cuoi file: xuat MP4 that bang ffmpeg co hinh chuyen mau + net ve tay. Bo qua neu may khong co man hinh / Tk."""
import math, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["AUTOSTUDIO_SHAPES_DIR"] = tempfile.mkdtemp(prefix="d2dreal-shapes-")
try:
    import tkinter as tk
    from PIL import Image
    ROOT = tk.Tk()
    ROOT.withdraw()
    ROOT.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False
FF = shutil.which("ffmpeg")


@unittest.skipUnless(HAVE_TK, "can Tk that va man hinh")
class DrawTk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import edit_tab, edit_shapes
        cls.T, cls.S = edit_tab, edit_shapes
        cls.d = Path(tempfile.mkdtemp(prefix="d2dtk-"))
        Image.new("RGB", (640, 360), (60, 120, 200)).save(cls.d / "pic.png")
        cls.png = cls.d / "pic.png"
        cls.root = tk.Tk()
        cls.root.geometry("1420x900+10+10")
        cls.root.configure(bg=edit_tab.BG)
        cls.page = edit_tab.Page(cls.root, SimpleNamespace())
        cls.page.pack(fill="both", expand=True)
        cls.root.update_idletasks()
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        pg = self.page
        if pg.pen:
            pg.stop_pen()
        pg.p["clips"] = [dict(path=str(self.png), **{"in": 0., "out": 6.}, max=3600., audio=False)]
        pg.p["audio"], pg.p["layers"] = [], []
        pg.undo, pg.redo = [], []
        pg.sel, pg.t = ("clips", 0), 1.
        pg.pen_color.set("Đỏ")
        pg.pen_lw.set("0.8")
        pg.inspect()
        self.root.update()

    def stroke(self, pts):
        """Keo chuot THAT tren khung xem qua cac diem pixel cua canvas."""
        pg = self.page
        c = pg.preview
        (x, y), rest = pts[0], pts[1:]
        c.event_generate("<ButtonPress-1>", x=x, y=y)
        for x, y in rest:
            c.event_generate("<B1-Motion>", x=x, y=y)
        c.event_generate("<ButtonRelease-1>", x=pts[-1][0], y=pts[-1][1])
        self.root.update()

    def canvas_pts(self, fracs):
        gx, gy, gw, gh = self.page.geom()
        return [(round(gx + fx * gw), round(gy + fy * gh)) for fx, fy in fracs]

    # ---- hinh co san + chuyen mau ----

    def test_menu_lists_all_shapes_and_the_pen(self):
        S = self.S
        self.assertGreaterEqual(len(S.SHAPES), 22)
        pg = self.page
        for _, t in S.SHAPES:
            n0 = len(pg.p["layers"])
            pg.add_shape(t)
            self.assertEqual(len(pg.p["layers"]), n0 + 1, t)
            lay = pg.p["layers"][-1]
            self.assertEqual(lay["shape"]["t"], t)
            self.assertTrue(Path(lay["path"]).is_file(), t)
            self.assertTrue(.02 <= lay["w"] <= 1 and .02 <= lay["h"] <= 1)
        self.assertTrue(hasattr(pg, "start_pen"))

    def test_gradient_rows_show_for_fill_shapes_and_hide_for_strokes(self):
        pg = self.page
        pg.add_shape("heart")
        pg.refresh()
        self.root.update()
        for k in ("shp_t", "shp_fill", "shp_fill2", "shp_gdir", "shp_line", "shp_lw"):
            self.assertTrue(pg.inspect_rows[k].winfo_manager(), k)
        pg.add_shape("check")
        pg.refresh()
        self.root.update()
        self.assertFalse(pg.inspect_rows["shp_fill2"].winfo_manager())
        self.assertFalse(pg.inspect_rows["shp_gdir"].winfo_manager())
        self.assertTrue(pg.inspect_rows["shp_fill"].winfo_manager())

    def test_choosing_a_second_colour_applies_a_gradient_and_redraws_the_png(self):
        pg = self.page
        pg.add_shape("round")
        pg.undo.clear()
        lay = pg.p["layers"][-1]
        before = Image.open(lay["path"]).convert("RGBA")
        pg.fields["shp_fill"].set("Đỏ")
        pg.fields["shp_fill2"].set("Xanh dương")
        pg.fields["shp_gdir"].set("Dọc")
        self.assertTrue(pg.apply())
        lay = pg.p["layers"][-1]
        self.assertEqual((lay["shape"]["fill"], lay["shape"]["fill2"], lay["shape"]["gdir"]), ("#e53935", "#1e88e5", "v"))
        im = Image.open(lay["path"]).convert("RGBA")
        self.assertNotEqual(im.tobytes(), before.tobytes())
        top, bot = im.getpixel((im.width // 2, 4)), im.getpixel((im.width // 2, im.height - 5))
        self.assertGreater(top[0], top[2] + 60)
        self.assertGreater(bot[2], bot[0] + 60)
        self.assertEqual(len(pg.undo), 1)
        pg.do_undo()
        self.assertNotIn("fill2", pg.p["layers"][-1]["shape"])

    def test_second_colour_without_fill_is_refused_with_a_message(self):
        pg = self.page
        pg.add_shape("star")
        pg.fields["shp_fill"].set("Không")
        pg.fields["shp_line"].set("Trắng")
        pg.fields["shp_lw"].set("2")
        pg.fields["shp_fill2"].set("Xanh lá")
        shown = []
        old = self.T.messagebox.showerror
        self.T.messagebox.showerror = lambda *a, **k: shown.append(a[1] if len(a) > 1 else k.get("message"))      # khong mo hop thoai that (se treo)
        try:
            self.assertFalse(pg.apply())
        finally:
            self.T.messagebox.showerror = old
        self.assertEqual(len(shown), 1)
        self.assertIn("Màu nền", shown[0])
        self.assertNotIn("fill2", pg.p["layers"][-1]["shape"])

    # ---- but ve tay ----

    def test_pen_mode_shows_the_bar_and_esc_or_done_leaves_it(self):
        pg = self.page
        pg.start_pen()
        self.root.update()
        self.assertTrue(pg.pen)
        self.assertTrue(pg.penbar.winfo_manager())
        self.assertEqual(str(pg.preview.cget("cursor")), "pencil")
        pg.preview.event_generate("<KeyPress>", keysym="Escape")
        self.root.update()
        self.assertFalse(pg.pen)
        self.assertFalse(pg.penbar.winfo_manager())
        pg.start_pen()
        pg.stop_pen()
        self.assertFalse(pg.penbar.winfo_manager())

    def test_dragging_with_the_pen_adds_one_free_layer_where_the_mouse_went(self):
        pg = self.page
        pg.start_pen()
        fr = [(0.2 + 0.4 * i / 40, 0.3 + 0.3 * math.sin(i / 40 * 3.14)) for i in range(41)]
        self.stroke(self.canvas_pts(fr))
        self.assertEqual(len(pg.p["layers"]), 1)
        lay = pg.p["layers"][0]
        self.assertEqual((lay["kind"], lay["shape"]["t"]), ("image", "free"))
        self.assertEqual(lay["shape"]["fill"], "#e53935")
        self.assertEqual(lay["shape"]["lw"], 0.8)
        self.assertTrue(Path(lay["path"]).is_file())
        self.assertAlmostEqual(lay["x"], 0.4, delta=0.03)
        self.assertGreater(lay["w"], 0.35)
        self.assertEqual((lay["start"], lay["end"]), (1.0, 6.0))
        self.assertEqual(pg.sel, ("layers", 0))
        self.assertEqual(len(pg.undo), 1)
        self.assertTrue(pg.pen, "van o che do ve de ve tiep")
        pg.do_undo()
        self.assertEqual(pg.p["layers"], [])

    def test_two_strokes_make_two_layers_and_use_the_chosen_colour_and_width(self):
        pg = self.page
        pg.start_pen()
        self.stroke(self.canvas_pts([(0.2, 0.2), (0.3, 0.25), (0.4, 0.2)]))
        pg.pen_color.set("Xanh lá")
        pg.pen_lw.set("3")
        self.stroke(self.canvas_pts([(0.2, 0.6), (0.5, 0.7), (0.8, 0.6)]))
        a, b = pg.p["layers"]
        self.assertEqual((a["shape"]["fill"], a["shape"]["lw"]), ("#e53935", 0.8))
        self.assertEqual((b["shape"]["fill"], b["shape"]["lw"]), ("#43a047", 3.0))
        self.assertGreater(b["h"], a["h"] * 0.5)
        self.assertEqual(len(pg.undo), 2)

    def test_a_click_draws_a_dot_and_tiny_wiggle_does_not_crash(self):
        pg = self.page
        pg.start_pen()
        (x, y), = self.canvas_pts([(0.5, 0.5)])
        pg.preview.event_generate("<ButtonPress-1>", x=x, y=y)
        pg.preview.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()
        self.assertEqual(len(pg.p["layers"]), 1)
        lay = pg.p["layers"][0]
        self.assertLess(lay["w"], .06)
        im = Image.open(lay["path"]).convert("RGBA")
        self.assertEqual(im.getpixel((im.width // 2, im.height // 2))[3], 255)

    def test_while_drawing_clicking_a_layer_does_not_select_or_move_it(self):
        pg = self.page
        pg.add_shape("rect")
        pg.sel = ("clips", 0)
        pg.refresh()
        self.root.update()
        before = dict(pg.p["layers"][0])
        pg.start_pen()
        self.stroke(self.canvas_pts([(0.45, 0.45), (0.5, 0.5), (0.55, 0.52)]))
        self.assertEqual(len(pg.p["layers"]), 2)
        for k in ("x", "y", "w", "h", "start", "end"):
            self.assertEqual(pg.p["layers"][0][k], before[k], k)

    def test_pen_stroke_is_editable_afterwards_colour_and_width_but_not_shape(self):
        pg = self.page
        pg.start_pen()
        self.stroke(self.canvas_pts([(0.2, 0.3), (0.4, 0.6), (0.6, 0.3), (0.8, 0.6)]))
        pts0 = pg.p["layers"][0]["shape"]["pts"]
        pg.stop_pen()
        pg.sel = ("layers", 0)
        pg.refresh()
        self.root.update()
        self.assertTrue(pg.inspect_rows["shp_fill"].winfo_manager())
        self.assertTrue(pg.inspect_rows["shp_lw"].winfo_manager())
        for k in ("shp_t", "shp_line", "shp_fill2", "shp_gdir", "shp_rad"):
            self.assertFalse(pg.inspect_rows[k].winfo_manager(), k)
        pg.fields["shp_fill"].set("Vàng")
        pg.fields["shp_lw"].set("2.5")
        self.assertTrue(pg.apply())
        sh = pg.p["layers"][0]["shape"]
        self.assertEqual((sh["t"], sh["fill"], sh["lw"]), ("free", "#fdd835", 2.5))
        self.assertEqual(sh["pts"], pts0)
        im = Image.open(pg.p["layers"][0]["path"]).convert("RGBA")
        self.assertTrue(any(im.getpixel((x, y))[:3] == (253, 216, 53) and im.getpixel((x, y))[3] == 255 for x in range(0, im.width, 3) for y in range(0, im.height, 3)))

    def test_preview_draws_the_stroke_in_the_frame(self):
        pg = self.page
        pg.start_pen()
        self.stroke(self.canvas_pts([(0.2, 0.5), (0.5, 0.5), (0.8, 0.5)]))
        pg.stop_pen()
        pg.draw(request=False)
        self.root.update()
        self.assertEqual(len(pg.p["layers"]), 1)
        self.assertTrue(any(i == 0 for i, _ in getattr(pg, "boxes", [])))

    def test_pen_is_blocked_while_exporting(self):
        pg = self.page
        pg.rendering = True
        try:
            pg.start_pen()
            self.assertFalse(pg.pen)
        finally:
            pg.rendering = False


@unittest.skipUnless(HAVE_TK and FF, "can Tk that va ffmpeg")
class DrawExport(unittest.TestCase):
    def test_gradient_shape_and_pen_stroke_appear_in_the_exported_video(self):
        import edit_render as R, edit_shapes as S
        d = Path(tempfile.mkdtemp(prefix="d2dexp-"))
        R.SIZES["640 × 360"] = (640, 360)
        try:
            Image.new("RGB", (640, 360), (20, 40, 90)).save(d / "bg.png")
            grad = S.normalize({"t": "rect", "fill": "#ff0000", "fill2": "#00ff00", "gdir": "h", "lw": 0})
            pts = [(0.15 + 0.7 * i / 60, 0.8) for i in range(61)]
            free, g = S.fit_stroke(pts, 640, 360, "#ffffff", 2.5)
            layers = [dict(kind="image", path="/gone.png", shape=grad, start=0, end=3, x=.5, y=.35, w=.5, h=.3),
                      dict(kind="image", path="/gone.png", shape=free, start=0, end=3, **g)]
            clip = dict(path=str(d / "bg.png"), **{"in": 0., "out": 3.}, max=3., audio=False)
            p = dict(clips=[clip], audio=[], size="640 × 360", fps=25, source_gain=0, layers=layers)
            out = d / "o.mp4"
            R.render(FF, p, out, auto=False)
            png = d / "o.png"
            subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1", "-i", str(out), "-frames:v", "1", str(png)], check=True)
            im = Image.open(png).convert("RGB")
            left, right = im.getpixel((200, 126)), im.getpixel((440, 126))             # hop x .25..75% => 160..480
            self.assertGreater(left[0], 170)
            self.assertLess(left[1], 90)
            self.assertGreater(right[1], 170)
            self.assertLess(right[0], 90)
            self.assertTrue(all(abs(a - b) < 30 for a, b in zip(im.getpixel((20, 20)), (20, 40, 90))))      # nen giu nguyen
            white = [im.getpixel((x, 288)) for x in range(110, 540, 4)]
            self.assertGreater(sum(1 for c in white if min(c) > 220), 80, "net ve tay nam o y = .8 khung")
            self.assertTrue(all(abs(a - b) < 30 for a, b in zip(im.getpixel((320, 330)), (20, 40, 90))))
        finally:
            R.SIZES.pop("640 × 360", None)
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
