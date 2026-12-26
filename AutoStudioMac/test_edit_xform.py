"""Tab Edit: chon ti le khung hinh (menu duoi trinh phat) + keo / co gian hinh clip hang Video trong khung xem, xuat ra dung nhu da xem.
Phan 1: ham tinh toan va bo loc ffmpeg that (can ffmpeg). Phan 2: logic giao dien chay voi Tk gia (fake_tk) trong tien trinh con, giong test_edit_lanes_ui."""
import copy, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"
FF = shutil.which("ffmpeg")
if os.environ.get("AUTOSTUDIO_REQUIRE_FFMPEG") and not FF:
    raise RuntimeError("CI: ffmpeg not found on PATH, render tests would be skipped")

if CHILD:
    import fake_tk  # noqa: F401  (phai nap truoc edit_tab)
    from unittest import mock
    import edit_tab
    edit_tab.ImageTk = mock.MagicMock()
import edit_render as R
from PIL import Image, ImageDraw


class Helpers(unittest.TestCase):
    def test_original_four_sizes_keep_their_order_and_new_ratios_exist(self):
        keys = list(R.SIZES)
        self.assertEqual(keys[:4], ["1920 × 1080", "1080 × 1920", "1080 × 1080", "1280 × 720"])   # tep cu / kiem thu khac dua vao thu tu nay
        for name in ("16:9", "9:16", "1:1", "4:3", "3:4", "4:5", "21:9"):
            self.assertIn(name, [n for n, _ in R.RATIOS])
        for name, key in R.RATIOS:
            self.assertIn(key, R.SIZES)
            w, h = R.SIZES[key]
            self.assertEqual((w % 2, h % 2), (0, 0))                       # canh chan: x264 yuv420p
        self.assertEqual(R.SIZES["1440 × 1080"], (1440, 1080))

    def test_ratio_labels(self):
        self.assertEqual(R.ratio_label("1920 × 1080"), "16:9")
        self.assertEqual(R.ratio_label("1280 × 720"), "16:9 · HD")
        self.assertEqual(R.ratio_label("1080 × 1920"), "9:16")
        self.assertEqual(R.ratio_label("1440 × 1080"), "4:3")
        self.assertEqual(R.ratio_label("2520 × 1080"), "21:9")
        R.SIZES["1600 × 900"] = (1600, 900)
        try:
            self.assertEqual(R.ratio_label("1600 × 900"), "16:9")          # khong co trong menu nhung cung ti le
            R.SIZES["1000 × 400"] = (1000, 400)
            self.assertEqual(R.ratio_label("1000 × 400"), "2.50:1")
        finally:
            R.SIZES.pop("1600 × 900", None)
            R.SIZES.pop("1000 × 400", None)

    def test_defaults_clamps_and_garbage(self):
        self.assertEqual((R.clip_zoom({}), R.clip_shift({})), (1., (0., 0.)))
        self.assertFalse(R.has_xform({}))
        self.assertEqual(R.clip_zoom({"zoom": 99}), R.ZOOM_MAX)
        self.assertEqual(R.clip_zoom({"zoom": 0}), R.ZOOM_MIN)
        self.assertEqual(R.clip_zoom({"zoom": "x"}), 1.)
        self.assertEqual(R.clip_zoom({"zoom": float("nan")}), 1.)
        self.assertEqual(R.clip_shift({"ox": 7, "oy": -7}), (1., -1.))
        self.assertEqual(R.clip_shift({"ox": None, "oy": "?"}), (0., 0.))
        self.assertFalse(R.has_xform({"zoom": 1.0004, "ox": .0002}))
        self.assertTrue(R.has_xform({"zoom": 1.2}))
        self.assertTrue(R.has_xform({"oy": -.1}))
        self.assertFalse(R.has_xform({"gap": True, "zoom": 2.}))           # doan trong khong bi anh huong

    def test_rect_matches_the_centre_and_shift(self):
        self.assertEqual(R.xform_rect(640, 360, 640, 320, {}), (0., 20., 640., 340.))
        x0, y0, x1, y1 = R.xform_rect(640, 360, 640, 320, {"zoom": 2, "ox": .25})
        self.assertAlmostEqual((x0 + x1) / 2, 320 + 160)
        self.assertAlmostEqual(x1 - x0, 1280)
        self.assertAlmostEqual((y0 + y1) / 2, 180)

    def test_split_and_parallel_slices_keep_the_transform(self):
        clips = [dict(path="a.mp4", **{"in": 0., "out": 4.}, max=9., zoom=1.5, ox=.1, oy=-.05)]
        left = R.slice_clips(clips, 0, 2)[0]
        self.assertEqual((left["zoom"], left["ox"], left["oy"]), (1.5, .1, -.05))
        pieces = R.cut_clip(clips, 0, 1.5, "split")[0]
        self.assertTrue(all(c["zoom"] == 1.5 and c["ox"] == .1 for c in pieces))

    def test_filter_text_has_no_unbalanced_quotes_and_uses_frame_size_only(self):
        f = R.xform_filter(1080, 1920, {"zoom": 1.5, "ox": -.2, "oy": .1})
        self.assertEqual(f.count("'") % 2, 0)
        self.assertEqual(f.count("("), f.count(")"))
        self.assertIn("scale=w=", f)
        self.assertIn("crop=", f)
        self.assertIn("pad=w=1080:h=1920", f)


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class FilterRender(unittest.TestCase):
    """Xuat that bang ffmpeg: dien tich hinh phai trung hop do xform_rect tinh (cung cong thuc voi khung xem)."""
    COLORS = {"r": (225, 40, 40), "g": (40, 205, 40), "b": (40, 70, 225), "y": (230, 215, 40), "k": (0, 0, 0)}

    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="xf-"))
        im = Image.new("RGB", (800, 400), cls.COLORS["r"])
        dr = ImageDraw.Draw(im)
        dr.rectangle((400, 0, 799, 199), fill=cls.COLORS["g"])
        dr.rectangle((0, 200, 399, 399), fill=cls.COLORS["b"])
        dr.rectangle((400, 200, 799, 399), fill=cls.COLORS["y"])
        im.save(cls.d / "src.png")
        R.SIZES["640 × 360"] = (640, 360)
        R.SIZES["360 × 640"] = (360, 640)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)
        R.SIZES.pop("640 × 360", None)
        R.SIZES.pop("360 × 640", None)

    def frame(self, name, size, **kw):
        c = dict(path=str(self.d / "src.png"), **{"in": 0., "out": 2.}, max=2., audio=False, **kw)
        p = dict(clips=[c], audio=[], size=size, fps=24, source_gain=0, layers=[])
        out = self.d / (name + ".mp4")
        R.render(FF, p, out, auto=False)
        png = self.d / (name + ".png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(out), "-frames:v", "1", str(png)], check=True)
        return Image.open(png).convert("RGB")

    def nearest(self, px):
        return min(self.COLORS, key=lambda k: sum((a - b) ** 2 for a, b in zip(self.COLORS[k], px)))

    def check(self, name, size, **kw):
        W, H = R.SIZES[size]
        im = self.frame(name, size, **kw)
        self.assertEqual(im.size, (W, H))
        k = min(W / 800, H / 400)
        fw, fh = 800 * k, 400 * k
        x0, y0, x1, y1 = R.xform_rect(W, H, fw, fh, kw)
        bad = total = 0
        for py in range(3, H, 6):
            for px in range(3, W, 6):
                u, v = (px - x0) / (x1 - x0), (py - y0) / (y1 - y0)
                inside = 0 <= u <= 1 and 0 <= v <= 1
                if inside and (abs(u - .5) < .03 or abs(v - .5) < .03 or min(px - x0, x1 - px, py - y0, y1 - py) < 4):
                    continue                                                # sat duong chia mau / mep hinh: bo qua (lam tron 1 px)
                if not inside and min(abs(px - x0), abs(px - x1), abs(py - y0), abs(py - y1)) < 4 and (x0 - 4 <= px <= x1 + 4 and y0 - 4 <= py <= y1 + 4):
                    continue
                want = "k" if not inside else ("r" if u < .5 and v < .5 else "g" if v < .5 else "b" if u < .5 else "y")
                total += 1
                bad += self.nearest(im.getpixel((px, py))) != want
        self.assertGreater(total, 300)
        self.assertLessEqual(bad, total * .004, f"{name}: {bad}/{total} diem sai mau")

    def test_default_unchanged(self):
        self.check("default", "640 × 360")

    def test_zoom_in(self):
        self.check("zoom2", "640 × 360", zoom=2.)
        self.check("zoom4", "640 × 360", zoom=4., ox=-.3, oy=.2)

    def test_zoom_out_and_shift(self):
        self.check("zoom_half", "640 × 360", zoom=.5)
        self.check("shift", "640 × 360", ox=.25)
        self.check("mixed", "640 × 360", zoom=1.5, ox=-.2, oy=.1)
        self.check("small_corner", "640 × 360", zoom=.6, ox=.3, oy=-.2)

    def test_portrait_frame(self):
        self.check("portrait_default", "360 × 640")
        self.check("portrait_zoom", "360 × 640", zoom=1.8, oy=.15)
        self.check("portrait_fill", "360 × 640", zoom=2., ox=0., oy=0.)

    def test_four_by_three_frame_registered_size(self):
        R.SIZES["320 × 240"] = (320, 240)
        try:
            self.check("fourthree", "320 × 240", zoom=1.3, ox=.1)
        finally:
            R.SIZES.pop("320 × 240", None)


if CHILD:
    class Canvas:
        def __init__(self, w=640, h=360):
            self.w, self.h, self.calls, self.n = w, h, [], 0

        def winfo_width(self):
            return self.w

        def winfo_height(self):
            return self.h

        def delete(self, *a):
            self.calls = []

        def bbox(self, *a):
            return (10, 10, 60, 30)

        def configure(self, **k):
            self.cursor = k.get("cursor", getattr(self, "cursor", ""))

        def __getattr__(self, name):
            if name.startswith("create_"):
                def f(*a, **k):
                    self.n += 1
                    self.calls.append((name, a, k))
                    return self.n
                return f
            return mock.MagicMock()

    class Var:
        def __init__(self, v=None):
            self.v = v

        def get(self):
            return self.v

        def set(self, v):
            self.v = v

    def make(size="1920 × 1080", pic=(4, 3)):
        pg = edit_tab.Page.__new__(edit_tab.Page)
        pg.preview = Canvas()
        pg.timeline = Canvas(1000, 240)
        pg.p = {"clips": [dict(path="/x/a.png", **{"in": 0., "out": 6.}, max=6., audio=False),
                          dict(path="/x/b.png", **{"in": 0., "out": 4.}, max=4., audio=False)],
                "audio": [], "layers": [], "size": size, "fps": 30, "source_gain": .25}
        pg.sel, pg.t, pg.drag, pg.undo, pg.redo, pg.dirty, pg.suggestions = ("clips", 0), 1., None, [], [], False, []
        pg.rendering = False
        pg.drag_recorded = False
        pg.snap_link = True
        pg._guides = pg._link = pg._snap_t = None
        pg._group_selection = frozenset()
        pg._asp_cache = {"/x/a.png": pic[0] / pic[1], "/x/b.png": 16 / 9}
        pg.frame = None
        pg.message, pg.res, pg.fps = Var(""), Var(size), Var("30")
        pg.fields = {n: Var("") for n in ("start", "end", "speed", "zoom", "ox", "oy")}
        pg.on_hide = lambda: None
        pg.inspect = lambda: None
        pg.refresh = lambda inspect=True: None
        pg.draw_timeline = lambda: None
        pg.draw = lambda request=True: None
        pg._clip_table = lambda: ([0., 6.], None, None)
        pg.preview.focus_set = lambda: None
        pg._locked = lambda key, say=True: False
        pg._export_lock = lambda say=True: False
        pg.err = lambda e: (_ for _ in ()).throw(e)
        pg._geo = pg.geom()
        return pg

    def ev(x, y, state=0):
        return mock.Mock(x=x, y=y, state=state)

    class Ratio(unittest.TestCase):
        def test_pick_ratio_changes_canvas_with_one_undo_step(self):
            pg = make()
            pg.pick_ratio("1440 × 1080")
            self.assertEqual(pg.p["size"], "1440 × 1080")
            self.assertEqual(len(pg.undo), 1)
            self.assertEqual(pg.undo[0]["size"], "1920 × 1080")
            pg.pick_ratio("1440 × 1080")                                  # chon lai ti le dang dung: khong them buoc hoan tac
            self.assertEqual(len(pg.undo), 1)
            pg.pick_ratio("khong co")
            self.assertEqual(pg.p["size"], "1440 × 1080")

        def test_pick_ratio_is_refused_while_exporting(self):
            pg = make()
            pg._export_lock = lambda say=True: True
            pg.pick_ratio("1080 × 1920")
            self.assertEqual(pg.p["size"], "1920 × 1080")
            self.assertEqual(pg.undo, [])
            self.assertEqual(pg.res.get(), "1920 × 1080")                  # o chon duoc tra ve gia tri cu

        def test_every_menu_entry_is_a_valid_canvas(self):
            for name, key in R.RATIOS:
                pg = make()
                pg.pick_ratio(key)
                self.assertEqual(pg.p["size"], key)
                self.assertEqual(R.ratio_label(key), name)

    class Geometry(unittest.TestCase):
        def test_box_is_the_picture_not_the_frame(self):
            pg = make(pic=(4, 3))
            x, y, w, h = pg.geom()
            geo = pg._xform_geo(x, y, w, h)
            bx0, by0, bx1, by1 = geo["box"]
            self.assertAlmostEqual((bx1 - bx0) / (by1 - by0), 4 / 3, places=2)
            self.assertAlmostEqual(by1 - by0, h, delta=1)                  # hinh 4:3 trong khung 16:9: day chieu cao
            self.assertAlmostEqual((bx0 + bx1) / 2, x + w / 2, delta=1)

        def test_no_box_when_playhead_is_in_another_clip_or_clip_not_selected(self):
            pg = make()
            x, y, w, h = pg.geom()
            pg.t = 7.
            self.assertIsNone(pg._xform_geo(x, y, w, h))
            pg.t, pg.sel = 1., None
            self.assertIsNone(pg._xform_geo(x, y, w, h))
            pg.sel = ("clips", 0)
            self.assertIsNotNone(pg._xform_geo(x, y, w, h))

        def test_the_picture_shape_comes_from_the_frame_when_it_is_not_letterboxed(self):
            pg = make(pic=(16, 9))
            pg.frame = Image.new("RGB", (300, 400))                        # khung that la anh doc: dung ti le cua khung
            x, y, w, h = pg.geom()
            bx0, by0, bx1, by1 = pg._xform_geo(x, y, w, h)["box"]
            self.assertAlmostEqual((bx1 - bx0) / (by1 - by0), 3 / 4, places=2)

    class Dragging(unittest.TestCase):
        def setUp(self):
            self.pg = make(pic=(4, 3))
            self.x, self.y, self.w, self.h = self.pg.geom()
            self.geo = self.pg._xform_geo(self.x, self.y, self.w, self.h)

        def centre(self):
            return self.geo["cx"], self.geo["cy"]

        def test_drag_inside_moves_the_picture_and_is_one_undo_step(self):
            pg = self.pg
            cx, cy = self.centre()
            pg.p_press(ev(cx, cy))
            self.assertEqual(pg.drag[0], "vclip")
            for dx in (20, 60, 90):
                pg.p_motion(ev(cx + dx, cy))
            pg.release(ev(cx + 90, cy))
            c = pg.p["clips"][0]
            self.assertAlmostEqual(c["ox"], 90 / self.w, places=3)
            self.assertNotIn("zoom", c)
            self.assertNotIn("oy", c)
            self.assertEqual(len(pg.undo), 1)
            self.assertTrue(pg.dirty)
            pg.do_undo() if hasattr(pg, "do_undo") and False else None

        def test_click_without_movement_leaves_no_undo_step(self):
            pg = self.pg
            cx, cy = self.centre()
            pg.p_press(ev(cx, cy))
            pg.p_motion(ev(cx + 1, cy))                                    # run tay < 3 px: chua tinh la keo
            pg.release(ev(cx + 1, cy))
            self.assertEqual(pg.undo, [])
            self.assertFalse(pg.dirty)
            self.assertNotIn("ox", pg.p["clips"][0])

        def test_drag_out_and_back_leaves_no_undo_step(self):
            pg = self.pg
            cx, cy = self.centre()
            pg.p_press(ev(cx, cy))
            pg.p_motion(ev(cx + 50, cy + 30))
            pg.p_motion(ev(cx, cy))
            pg.release(ev(cx, cy))
            self.assertEqual(pg.undo, [])
            self.assertNotIn("ox", pg.p["clips"][0])
            self.assertNotIn("oy", pg.p["clips"][0])

        def test_centre_snap_pulls_a_near_centre_drop_to_zero(self):
            pg = self.pg
            cx, cy = self.centre()
            pg.p_press(ev(cx, cy))
            pg.p_motion(ev(cx + 40, cy))
            pg.p_motion(ev(cx + 3, cy + 2))                                # con cach tam vai px: hut ve giua
            pg.release(ev(cx + 3, cy + 2))
            self.assertNotIn("ox", pg.p["clips"][0])
            self.assertNotIn("oy", pg.p["clips"][0])

        def test_corner_drag_scales_gently_around_the_centre(self):
            pg = self.pg
            bx0, by0, bx1, by1 = self.geo["box"]
            pg.p_press(ev(bx1, by1))
            self.assertEqual(pg.drag[0], "vclip")
            self.assertEqual(pg.drag[4], (1, 1))
            d0 = ((bx1 - self.geo["cx"]) ** 2 + (by1 - self.geo["cy"]) ** 2) ** .5
            pg.p_motion(ev(bx1 + 60, by1 + 45))                            # keo them 75 px ra xa tam
            pg.release(ev(bx1 + 60, by1 + 45))
            z = pg.p["clips"][0]["zoom"]
            self.assertGreater(z, 1.05)
            self.assertLess(z, 1 + 75 / d0)                                # nhay vua phai: hinh khong chay theo het quang keo
            self.assertAlmostEqual(z, 1 + .6 * 75 / max(d0, 80.), places=2)
            self.assertNotIn("ox", pg.p["clips"][0])                       # co gian quanh tam: khong lech

        def test_shift_makes_scaling_finer(self):
            pg, pg2 = self.pg, make(pic=(4, 3))
            bx0, by0, bx1, by1 = self.geo["box"]
            for page, state in ((pg, 0), (pg2, 1)):
                page.p_press(ev(bx1, by1))
                page.p_motion(ev(bx1 + 80, by1 + 60, state))
                page.release(ev(bx1 + 80, by1 + 60, state))
            fast, fine = pg.p["clips"][0]["zoom"], pg2.p["clips"][0]["zoom"]
            self.assertGreater(fast - 1, 2.5 * (fine - 1))

        def test_zoom_snaps_back_to_fit_near_100_percent(self):
            pg = self.pg
            bx0, by0, bx1, by1 = self.geo["box"]
            pg.p_press(ev(bx1, by1))
            pg.p_motion(ev(bx1 + 6, by1 + 4))                              # keo hut: ~+1 %
            pg.p_motion(ev(bx1 + 7, by1 + 5))
            pg.release(ev(bx1 + 7, by1 + 5))
            self.assertNotIn("zoom", pg.p["clips"][0])

        def test_zoom_is_clamped_and_picture_always_keeps_a_grabbable_part(self):
            pg = self.pg
            bx0, by0, bx1, by1 = self.geo["box"]
            pg.p_press(ev(bx1, by1))
            pg.p_motion(ev(bx1 + 5000, by1 + 5000))
            pg.release(ev(bx1 + 5000, by1 + 5000))
            self.assertEqual(pg.p["clips"][0]["zoom"], R.ZOOM_MAX)
            pg = make(pic=(4, 3))
            cx, cy = self.centre()
            pg.p_press(ev(cx, cy))
            pg.p_motion(ev(cx + 9000, cy - 9000))
            pg.release(ev(cx + 9000, cy - 9000))
            c = pg.p["clips"][0]
            self.assertLess(c["ox"], 1.01)
            self.assertGreater(c["ox"], .5)                                # ra ngoai khung nhieu nhung chua mat hinh
            geo = pg._xform_geo(self.x, self.y, self.w, self.h)
            bx0, by0, bx1, by1 = geo["box"]
            self.assertLess(bx0, self.x + self.w - 20)                     # con it nhat ~25 % hinh (>= 24 px) trong khung

        def test_press_on_an_unselected_clip_selects_it_and_starts_moving(self):
            pg = self.pg
            pg.sel = None
            x, y = self.x + self.w / 2, self.y + self.h / 2
            pg._xform_geo(self.x, self.y, self.w, self.h)
            pg._clip_index_at = lambda t: 0
            pg.p_press(ev(x, y))
            self.assertEqual(pg.sel, ("clips", 0))
            self.assertEqual(pg.drag[0] if pg.drag else None, "vclip")

        def test_lane_hidden_or_locked_or_exporting_blocks_dragging(self):
            pg = self.pg
            cx, cy = self.centre()
            pg._locked = lambda key, say=True: True
            pg.p_press(ev(cx, cy))
            self.assertIsNone(pg.drag)
            pg = make()
            pg.rendering = True
            pg._export_lock = lambda say=True: True
            pg.p_press(ev(cx, cy))
            self.assertIsNone(pg.drag)

        def test_inspector_fields_follow_the_drag(self):
            pg = self.pg
            bx0, by0, bx1, by1 = self.geo["box"]
            pg.p_press(ev(bx1, by1))
            pg.p_motion(ev(bx1 + 70, by1 + 50))
            self.assertEqual(pg.fields["zoom"].get(), f"{pg.p['clips'][0]['zoom'] * 100:g}")
            pg.release(ev(bx1 + 70, by1 + 50))

    def make_many(n=4, **kw):
        pg = make(pic=(4, 3))
        pg.p["clips"] = [dict(path="/x/%d.png" % i, **{"in": 0., "out": 6.}, max=6., audio=False) for i in range(n)]
        for i in range(n):
            pg._asp_cache["/x/%d.png" % i] = 4 / 3
        pg._clip_table = lambda: ([6. * i for i in range(n)], None, None)
        pg.t, pg.sel = 1., ("clips", 0)
        pg.current = lambda: pg.p["clips"][pg.sel[1]]
        pg.checkpoint = lambda: (pg.undo.append({"clips": copy.deepcopy(pg.p["clips"])}), setattr(pg, "dirty", True))
        pg.xform_all = Var(kw.get("all_on", False))
        return pg

    class ApplyAll(unittest.TestCase):
        def drag_inside(self, pg, dx=60):
            x, y, w, h = pg.geom()
            g = pg._xform_geo(x, y, w, h)
            pg.p_press(ev(g["cx"], g["cy"]))
            pg.p_motion(ev(g["cx"] + dx // 2, g["cy"]))
            pg.p_motion(ev(g["cx"] + dx, g["cy"]))
            pg.release(ev(g["cx"] + dx, g["cy"]))
            return w

        def test_switch_off_only_the_dragged_clip_changes(self):
            pg = make_many(all_on=False)
            self.drag_inside(pg)
            self.assertIn("ox", pg.p["clips"][0])
            self.assertTrue(all("ox" not in c for c in pg.p["clips"][1:]))

        def test_switch_on_drag_moves_every_video_clip_by_the_same_amount_in_one_undo_step(self):
            pg = make_many(all_on=True)
            w = self.drag_inside(pg)
            xs = [c.get("ox") for c in pg.p["clips"]]
            self.assertTrue(all(abs(x - 60 / w) < 1e-3 for x in xs), xs)
            self.assertEqual(len(pg.undo), 1)
            self.assertNotIn("ox", pg.undo[0]["clips"][2], "buoc hoan tac giu nguyen trang thai truoc khi keo cho moi clip")
            self.assertIn("thêm 3 clip", pg.message.get())

        def test_corner_zoom_is_copied_to_all(self):
            pg = make_many(all_on=True)
            x, y, w, h = pg.geom()
            g = pg._xform_geo(x, y, w, h)
            bx0, by0, bx1, by1 = g["box"]
            pg.p_press(ev(bx1, by1))
            pg.p_motion(ev(bx1 + 40, by1 + 30))
            pg.p_motion(ev(bx1 + 80, by1 + 60))
            pg.release(ev(bx1 + 80, by1 + 60))
            zs = {c.get("zoom") for c in pg.p["clips"]}
            self.assertEqual(len(zs), 1)
            self.assertGreater(next(iter(zs)), 1.0)

        def test_gaps_and_locked_clips_are_skipped(self):
            pg = make_many(all_on=True)
            pg.p["clips"][1] = {"gap": True, "out": 6., "in": 0., "path": ""}
            pg._locked = lambda key, say=True: key == ("clips", 3)
            self.drag_inside(pg)
            self.assertIn("ox", pg.p["clips"][2])
            self.assertNotIn("ox", pg.p["clips"][1])
            self.assertNotIn("ox", pg.p["clips"][3])

        def test_marquee_group_applies_only_to_the_group_even_when_switch_is_off(self):
            pg = make_many(n=5, all_on=False)
            pg._group_selection = frozenset({("clips", 0), ("clips", 1), ("clips", 4)})
            pg.sel = None
            x, y, w, h = pg.geom()
            pg.sel = ("clips", 0)
            g = pg._xform_geo(x, y, w, h)
            pg.sel = None
            pg.p_press(ev(g["cx"], g["cy"]))                                # bam vao hinh: chon clip tai vach phat, cum quet chon duoc nho cho lan keo nay
            pg.p_motion(ev(g["cx"] + 30, g["cy"]))
            pg.p_motion(ev(g["cx"] + 70, g["cy"]))
            pg.release(ev(g["cx"] + 70, g["cy"]))
            have = [i for i, c in enumerate(pg.p["clips"]) if "ox" in c]
            self.assertEqual(have, [0, 1, 4])
            self.assertIsNone(pg.__dict__.get("_xform_scope"))

        def test_apply_now_button_copies_to_all_even_with_switch_off_and_is_undoable(self):
            pg = make_many(all_on=False)
            pg.p["clips"][0].update(zoom=1.4, ox=.1)
            pg.apply_xform_all()
            self.assertTrue(all(c.get("zoom") == 1.4 and c.get("ox") == .1 for c in pg.p["clips"]))
            self.assertEqual(len(pg.undo), 1)
            pg.undo.clear()
            pg.apply_xform_all()                                            # da giong het: khong them buoc hoan tac
            self.assertEqual(pg.undo, [])
            self.assertIn("cùng", pg.message.get())

        def test_fit_fill_uses_each_clips_own_aspect(self):
            pg = make_many(all_on=True)
            pg._asp_cache["/x/1.png"] = 16 / 9
            pg.fit_clip("fill")
            z = [c.get("zoom") for c in pg.p["clips"]]
            self.assertGreater(z[0], 1.0)                                   # 4:3 trong khung 16:9: phong de lap day
            self.assertIsNone(z[1])                                         # 16:9 da vua khung
            self.assertEqual(z[0], z[2])


    class Inspector(unittest.TestCase):
        def setUp(self):
            self.pg = make()
            pg = self.pg
            pg.current = lambda: pg.p[pg.sel[0]][pg.sel[1]]
            pg.fields.update(start=Var("0"), end=Var("6"), speed=Var("1"))

        def test_typed_numbers_are_applied_and_defaults_are_dropped(self):
            pg = self.pg
            pg.fields["zoom"].set("150");pg.fields["ox"].set("10");pg.fields["oy"].set("-5,5")
            self.assertTrue(pg.apply())
            c = pg.p["clips"][0]
            self.assertEqual((c["zoom"], c["ox"], c["oy"]), (1.5, .1, -.055))
            pg.fields["zoom"].set("100");pg.fields["ox"].set("0");pg.fields["oy"].set("0")
            self.assertTrue(pg.apply())
            c = pg.p["clips"][0]
            self.assertTrue(all(k not in c for k in ("zoom", "ox", "oy")))

        def test_out_of_range_numbers_are_refused(self):
            pg = self.pg
            for zoom, ox in (("500", "0"), ("5", "0"), ("100", "150"), ("abc", "0")):
                pg.fields["zoom"].set(zoom);pg.fields["ox"].set(ox);pg.fields["oy"].set("0")
                with self.assertRaises(Exception):
                    pg.apply()
            self.assertNotIn("zoom", pg.p["clips"][0])

        def test_fit_and_fill_buttons(self):
            pg = self.pg
            pg.fit_clip("fill")                                            # anh 4:3 trong khung 16:9 -> phong 16/9 / 4/3 = 1.333 de het vien den
            self.assertAlmostEqual(pg.p["clips"][0]["zoom"], (16 / 9) / (4 / 3), places=3)
            self.assertEqual(len(pg.undo), 1)
            pg.p["clips"][0]["ox"] = .2
            pg.fit_clip("fit")
            self.assertTrue(all(k not in pg.p["clips"][0] for k in ("zoom", "ox", "oy")))
            n = len(pg.undo)
            pg.fit_clip("fit")                                             # da vua khung: khong them buoc hoan tac
            self.assertEqual(len(pg.undo), n)

        def test_fill_for_a_wide_picture_in_a_portrait_frame(self):
            pg = make(size="1080 × 1920", pic=(16, 9))
            pg.current = lambda: pg.p[pg.sel[0]][pg.sel[1]]
            pg.fit_clip("fill")
            self.assertAlmostEqual(pg.p["clips"][0]["zoom"], (16 / 9) / (9 / 16), places=2)       # 3.16

    class Preview(unittest.TestCase):
        """draw() dung lai dung cong thuc: hinh xem trong khung xem nam o hop xform_rect."""

        def test_click_on_overlapping_layers_takes_the_smaller_one_first(self):
            pg = make()
            pg.boxes = [(0, (100, 100, 200, 140)), (1, (0, 90, 600, 150))]          # lop 1 (chu) ve sau, to hon, de len lop 0
            self.assertEqual([j for j, _ in pg._layers_at(150, 120)], [0, 1])
            self.assertEqual([j for j, _ in pg._layers_at(400, 120)], [1])
            pg.boxes = [(0, (100, 100, 200, 140)), (1, (100, 100, 200, 140))]       # bang nhau: lop o tren truoc
            self.assertEqual([j for j, _ in pg._layers_at(150, 120)], [1, 0])

        def drawn(self, **kw):
            pg = make(pic=(4, 3))
            pg.p["clips"][0].update(kw)
            pg.draw = lambda request=True: edit_tab.Page.draw(pg, request)
            pg.frame = Image.new("RGB", (464, 348), (200, 30, 30))          # khung that vua hinh 4:3 trong khung xem 618 x 348
            pg.frame_request = lambda w, h: None
            pg._tl_store = lambda: None
            pg.hidden = set()
            edit_tab.ImageTk.PhotoImage.reset_mock()
            pg.draw()
            return pg, edit_tab.ImageTk.PhotoImage.call_args[0][0]

        def test_default_shows_the_picture_centred(self):
            pg, im = self.drawn()
            w, h = im.size
            self.assertEqual(im.getpixel((w // 2, h // 2)), (200, 30, 30))
            self.assertEqual(im.getpixel((3, h // 2)), (0, 0, 0))

        def test_zoom_fills_the_frame_and_shift_reveals_black(self):
            pg, im = self.drawn(zoom=1.4)
            w, h = im.size
            self.assertEqual(im.getpixel((3, h // 2)), (200, 30, 30))
            pg, im = self.drawn(ox=.4)
            w, h = im.size
            self.assertEqual(im.getpixel((w - 4, h // 2)), (200, 30, 30))
            self.assertEqual(im.getpixel((3, h // 2)), (0, 0, 0))

        def test_selection_box_and_four_handles_are_drawn(self):
            pg, im = self.drawn(zoom=.7)
            ovals = [c for c in pg.preview.calls if c[0] == "create_oval"]
            self.assertEqual(len(ovals), 4)
            rects = [c for c in pg.preview.calls if c[0] == "create_rectangle" and c[2].get("outline") == "#ffffff"]
            self.assertTrue(rects)

        def test_no_hint_text_when_the_playhead_is_outside_the_selected_clip(self):
            pg = make()
            pg.t = 7.
            pg.draw = lambda request=True: edit_tab.Page.draw(pg, request)
            pg.frame = Image.new("RGB", (618, 348))
            pg.frame_request = lambda w, h: None
            pg._tl_store = lambda: None
            pg.draw()
            texts = [c[2].get("text", "") for c in pg.preview.calls if c[0] == "create_text"]
            self.assertFalse(any("vạch phát" in t for t in texts))                   # khong de chu nhac len video nua
            self.assertEqual([c for c in pg.preview.calls if c[0] == "create_oval"], [])


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_headless_ui_logic(self):
        env = dict(os.environ, AUTOSTUDIO_FAKE_TK="1")
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_xform.Ratio", "test_edit_xform.Geometry", "test_edit_xform.Dragging", "test_edit_xform.ApplyAll",
                            "test_edit_xform.Inspector", "test_edit_xform.Preview"], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-4000:])


if __name__ == "__main__":
    unittest.main()
