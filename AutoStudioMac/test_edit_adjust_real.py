"""Tab Edit voi Tk THAT: o chinh mau / bo loc / mo dan / xoay hien trong bang thuoc tinh, ap vao clip, khung xem xoay dung, nut dat lai, bao loi tieng Viet.
Bo qua neu may khong co man hinh / Tk (vd. may thu Linux khong co Xvfb); tren Windows CI chay that."""
import os, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import tkinter as tk
    from PIL import Image, ImageChops
    ROOT = tk.Tk()
    ROOT.withdraw()
    ROOT.destroy()
    HAVE_TK = True
except Exception:  # khong co tkinter / khong mo duoc man hinh
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "can Tk that va man hinh")
class RealTk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import edit_tab
        import edit_adjust
        cls.edit_tab, cls.A = edit_tab, edit_adjust
        cls.d = Path(tempfile.mkdtemp(prefix="adjtk-"))
        im = Image.new("RGB", (640, 360), (60, 120, 200))
        im.paste((230, 60, 60), (0, 0, 320, 180))
        cls.png = cls.d / "pic.png"
        im.save(cls.png)
        cls.root = tk.Tk()
        cls.root.geometry("1420x820+10+10")
        cls.root.configure(bg=edit_tab.BG)
        cls.page = edit_tab.Page(cls.root, SimpleNamespace())
        cls.page.pack(fill="both", expand=True)
        cls.shown = []
        real = edit_tab.ImageTk.PhotoImage
        cls.real_photo = real

        def spy(*a, **k):
            if a and hasattr(a[0], "getbbox"):
                cls.shown.append(a[0])
            return real(*a, **k)
        edit_tab.ImageTk.PhotoImage = spy
        cls.root.update_idletasks()
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.edit_tab.ImageTk.PhotoImage = cls.real_photo
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        pg = self.page
        pg.p["clips"] = [dict(path=str(self.png), **{"in": 0., "out": 6.}, max=3600., audio=False),
                         dict(path=str(self.png), **{"in": 0., "out": 4.}, max=3600., audio=False)]
        pg.p["audio"], pg.p["layers"] = [], []
        pg.undo, pg.redo = [], []
        pg.sel, pg.t = ("clips", 0), 1.
        pg.frame = None
        pg.frame_key = None
        pg.refresh()
        self.pump(lambda: pg.frame is not None)

    def pump(self, cond, secs=15):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            self.root.update()
            if cond():
                return True
            time.sleep(.03)
        self.fail("khung xem khong tai duoc")

    def content_box(self):
        pg = self.page
        self.shown.clear()
        pg.draw()
        self.root.update()
        big = max(q.width * q.height for q in self.shown)                 # anh khung xem (lon nhat); o mau hieu ung nap ngam cung tao anh nho
        return [p for p in self.shown if p.width * p.height == big][-1].getbbox()

    def row_shown(self, k):
        """2.6.39: bang thuoc tinh chia tab kieu CapCut - hang co hien o MOT tab nao do khong."""
        pg = self.page
        old = pg.__dict__.get("_clip_tab", "basic")
        try:
            for tab, _ in pg.CLIP_TABS:
                pg._clip_tab = tab; pg.inspect()
                if pg.inspect_rows[k].winfo_manager():
                    return True
            return False
        finally:
            pg._clip_tab = old; pg.inspect()

    def test_rows_exist_and_show_for_a_picture_clip(self):
        pg = self.page
        for k in self.edit_tab.ADJ_FIELDS:
            self.assertIn(k, pg.fields)
            if k in ("adj_vfx", "adj_tr", "adj_vfxa", "adj_vfxs", "adj_flta", "adj_trd"):        # 2.6.39: tab «Hoạt ảnh» chon bang luoi o; thanh cuong do loc chi hien khi co bo loc
                continue
            self.assertTrue(self.row_shown(k), k)
        pg._clip_tab = "fx"; pg._canim = "combo"; pg.inspect()
        self.assertTrue(pg.canim_box.winfo_manager())
        self.assertFalse(pg.inspect_rows["adj_vfxa"].winfo_manager())       # chua chon hieu ung: chua co thanh
        pg.pick_look("Rung", kind="vfx")                                     # chon tu kho ben trai: ben phai hien ngay thanh Cuong do / Toc do
        self.assertEqual((pg._clip_tab, pg._canim), ("fx", "combo"))
        for k in ("adj_vfxa", "adj_vfxs"):
            self.assertTrue(pg.inspect_rows[k].winfo_manager(), k)
        pg.pick_look("Cổ điển", kind="flt")
        self.assertEqual(pg._clip_tab, "adjust")
        self.assertTrue(pg.inspect_rows["adj_flta"].winfo_manager())
        import edit_vfx
        pg.pick_look(edit_vfx.TRANS_NAMES[1], kind="tr")
        self.assertEqual((pg._clip_tab, pg._canim), ("fx", "in"))
        self.assertTrue(pg.inspect_rows["adj_trd"].winfo_manager())
        pg.pick_look("Không", kind="tr"); pg.pick_look("Không", kind="flt"); pg.pick_look("Không", kind="vfx")
        self.assertNotIn("flta", pg.p["clips"][0])
        pg._clip_tab = "basic"; pg._canim = "in"; pg.inspect()
        self.assertEqual(pg.fields["adj_flt"].get(), "Không")
        self.assertEqual(pg.fields["adj_turn"].get(), "0")

    def test_apply_writes_the_clip_and_rotates_the_preview(self):
        pg = self.page
        before = self.content_box()
        wide = before[2] - before[0]
        pg.fields["adj_flt"].set("Cổ điển")
        pg.fields["adj_wm"].set("30")
        pg.fields["adj_fi"].set("0,5")
        pg.fields["adj_turn"].set("90")
        self.assertTrue(pg.apply())
        c = pg.p["clips"][0]
        self.assertEqual((c["flt"], c["wm"], c["fi"], c["turn"]), ("Cổ điển", 30., .5, 90))
        self.assertEqual(len(pg.undo), 1)
        self.pump(lambda: pg.frame is not None)
        box = self.content_box()
        self.assertLess((box[2] - box[0]) * 1.6, wide, "xoay 90 do: hinh phai thanh dung, hep hon ban dau")
        pg.sel, pg.t = ("clips", 1), 7.                                       # playhead sang clip thu hai (khong chinh): van binh thuong
        pg.frame, pg.frame_key = None, None
        pg.refresh()
        self.pump(lambda: pg.frame is not None)
        self.assertTrue(self.A.is_default(pg.p["clips"][1]))
        box2 = self.content_box()
        self.assertGreaterEqual(box2[2] - box2[0], wide * .95)

    def test_marker_reset_and_error(self):
        pg = self.page
        pg.fields["adj_br"].set("20")
        self.assertTrue(pg.apply())
        self.assertFalse(self.A.is_default(pg.p["clips"][0]))
        pg.reset_adjust()
        self.assertTrue(self.A.is_default(pg.p["clips"][0]))
        self.assertEqual(pg.fields["adj_br"].get(), "0")                       # o nhap cung ve 0 sau khi dat lai
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            pg.sel = ("clips", 0)
            pg.inspect()
            pg.fields["adj_br"].set("500")
            before = dict(pg.p["clips"][0])
            self.assertFalse(pg.apply())
            self.assertEqual(errors, ["Độ sáng từ -100 đến 100."])
            self.assertEqual(pg.p["clips"][0], before)
        finally:
            del pg.err

    def test_add_shape_edit_and_preview(self):
        """Hinh ve 2D: them tu menu, hien o khung xem, doi mau / dang trong bang thuoc tinh, bao loi, co giac ve lai, lui lai duoc."""
        import edit_shapes as S
        pg = self.page
        n0 = len(pg.p["layers"])
        pg.t = 1.
        pg.add_shape("ellipse")
        self.assertEqual(len(pg.p["layers"]), n0 + 1)
        lay = pg.p["layers"][-1]
        self.assertEqual((lay["kind"], lay["shape"]["t"]), ("image", "ellipse"))
        self.assertTrue(Path(lay["path"]).is_file())
        self.assertEqual(pg.sel, ("layers", n0))
        pg.refresh()
        self.root.update()
        for k in self.edit_tab.SHP_FIELDS:
            if k != "shp_rad":
                self.assertTrue(pg.inspect_rows[k].winfo_manager(), k)
        self.assertFalse(pg.inspect_rows["shp_rad"].winfo_manager())                   # bo goc chi hien cho «Bo góc»
        self.assertEqual(pg.fields["shp_t"].get(), "Elip")
        self.assertFalse(pg.inspect_rows["adj_flt"].winfo_manager())                    # hang chinh mau chi cho clip
        # doi sang chu nhat xanh la co vien trang, ap dung
        pg.fields["shp_t"].set("Chữ nhật");pg.fields["shp_fill"].set("Xanh lá");pg.fields["shp_line"].set("#ffffff");pg.fields["shp_lw"].set("2")
        self.assertTrue(pg.apply())
        lay = pg.p["layers"][-1]
        self.assertEqual((lay["shape"]["t"], lay["shape"]["fill"], lay["shape"]["line"], lay["shape"]["lw"]), ("rect", "#43a047", "#ffffff", 2.0))
        with Image.open(lay["path"]) as im:
            self.assertEqual(im.size, tuple(self.edit_tab.core.rect(lay, *self.edit_tab.core.SIZES[pg.p["size"]], False)[2:]))
        self.pump(lambda: pg.frame is not None)
        self.shown.clear()
        pg.draw()
        self.root.update()
        im = [p for p in self.shown if p.width * p.height == max(q.width * q.height for q in self.shown)][-1].convert("RGB")
        cx, cy = round(im.width * lay["x"]), round(im.height * lay["y"])
        r, g, b = im.getpixel((cx, cy))
        self.assertTrue(g > r + 40 and g > b + 40, (r, g, b))                            # giua hop: xanh la
        # co giac hop to gap doi: hinh van lap day hop moi (khong meo / khong de nguyen cu)
        pg.p["layers"][-1].update(w=lay["w"] * 1.5, h=lay["h"] * 1.5)
        pg.draw()
        self.root.update()
        im2 = [p for p in self.shown if p.width * p.height == max(q.width * q.height for q in self.shown)][-1].convert("RGB")
        a, b2, ww, hh = self.edit_tab.core.rect(pg.p["layers"][-1], im2.width, im2.height, False)
        inner = im2.getpixel((a + 12, b2 + 12))
        self.assertTrue(inner[1] > inner[0] + 40, inner)
        # loi tieng Viet, hop khong doi
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            before = dict(pg.p["layers"][-1])
            pg.fields["shp_fill"].set("Không");pg.fields["shp_line"].set("Không")
            self.assertFalse(pg.apply())
            self.assertTrue(errors and "màu nền" in errors[0], errors)
            self.assertEqual(pg.p["layers"][-1], before)
        finally:
            del pg.err
        pg.do_undo()
        self.root.update()
        self.assertEqual(len(pg.p["layers"]), n0 + 1)                                    # lui lai duoc tung buoc

    def test_video_clip_shows_speed_and_volume_and_applies_them(self):
        """Clip video: o «Toc do ×» va «Am luong ×» phai HIEN (truoc day ca hang bi an) va ghi dung vao clip; clip anh thi khong co ca hai."""
        pg = self.page
        vid = self.d / "v.mp4"
        vid.write_bytes(b"\0" * 64)                                              # chi can duoi .mp4 de bang thuoc tinh hien o video (khong giai ma o day)
        pg.p["clips"] = [dict(path=str(vid), **{"in": 0., "out": 6.}, max=8., audio=True), dict(path=str(vid), **{"in": 0., "out": 4.}, max=8., audio=False),
                         dict(path=str(self.png), **{"in": 0., "out": 3.}, max=3600., audio=False)]
        pg.p["source_gain"] = .25
        pg.sel = ("clips", 0)
        pg.inspect()
        self.root.update()
        self.assertTrue(self.row_shown("speed"), "hang Toc do phai hien cho clip video")
        self.assertTrue(self.row_shown("gain"), "Am luong: thanh keo hien cho clip co tieng")
        self.assertEqual(pg.fields["gain"].get(), "0.25")                         # hien am luong dang ap dung (goc chung)
        pg.fields["speed"].set("1,5");pg.fields["gain"].set("1")
        self.assertTrue(pg.apply())
        c = pg.p["clips"][0]
        self.assertEqual((c["speed"], c["gain"]), (1.5, 1.0))
        self.assertEqual(len(pg.undo), 1)
        pg.fields["gain"].set("0,25")                                             # bang am luong chung: bo khoa rieng
        self.assertTrue(pg.apply())
        self.assertNotIn("gain", pg.p["clips"][0])
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            pg.fields["gain"].set("9")
            self.assertFalse(pg.apply())
            pg.fields["gain"].set("abc")
            self.assertFalse(pg.apply())
            self.assertEqual(len(errors), 2)
            self.assertIn("Âm lượng clip", errors[0])
        finally:
            del pg.err
        pg.sel = ("clips", 1)                                                     # clip video khong co tieng: chi con toc do
        pg.inspect()
        self.root.update()
        self.assertTrue(self.row_shown("speed"))
        self.assertFalse(self.row_shown("gain"))
        pg.sel = ("clips", 2)                                                     # clip anh: khong toc do, khong am luong
        pg.inspect()
        self.root.update()
        self.assertFalse(self.row_shown("speed"))


if __name__ == "__main__":
    unittest.main()
